import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_ollama import OllamaLLM

try:
    from .email_service import build_helpdesk_reply, is_smtp_configured, send_helpdesk_email
    from .supabase_client import supabase
except ImportError:
    from email_service import build_helpdesk_reply, is_smtp_configured, send_helpdesk_email
    from supabase_client import supabase


VALID_SEVERITIES = ("P1", "P2", "P3")
VALID_TEAMS = ("network", "hardware", "software", "security")
USER_SEVERITY_TO_DB = {
    "low": "P3",
    "moderate": "P2",
    "medium": "P1",
}
DB_SEVERITY_TO_USER = {value: key for key, value in USER_SEVERITY_TO_DB.items()}


parser = JsonOutputParser()
llm = OllamaLLM(model="llama3", base_url="http://localhost:11434")
prompt = PromptTemplate(
    template="""
You are an IT helpdesk triage assistant.

Classify the following helpdesk ticket and return ONLY valid JSON.
Do not include markdown, code fences, commentary, or extra text.

The JSON object must contain exactly these keys:
- severity: one of {valid_severities}
- category: a short label like "VPN Issue" or "Printer Down"
- assigned_team: one of {valid_teams}
- draft_reply: a professional helpdesk reply that an engineer can edit

Ticket title: {title}
Ticket description: {description}
""".strip(),
    input_variables=["title", "description"],
    partial_variables={
        "valid_severities": json.dumps(list(USER_SEVERITY_TO_DB.keys())),
        "valid_teams": json.dumps(list(VALID_TEAMS)),
    },
)
classification_chain = prompt | llm | parser


SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")


def _base64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _verify_supabase_jwt(token: str) -> dict[str, Any]:
    if not SUPABASE_JWT_SECRET:
        raise ValueError("SUPABASE_JWT_SECRET must be set in the environment.")

    parts = token.split(".")
    if len(parts) != 3:
        raise PermissionError("Invalid bearer token.")

    signing_input = f"{parts[0]}.{parts[1]}".encode("utf-8")
    expected_signature = hmac.new(
        SUPABASE_JWT_SECRET.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    actual_signature = _base64url_decode(parts[2])
    if not hmac.compare_digest(expected_signature, actual_signature):
        raise PermissionError("Invalid bearer token signature.")

    payload = json.loads(_base64url_decode(parts[1]).decode("utf-8"))
    expires_at = payload.get("exp")
    if expires_at and int(expires_at) < int(time.time()):
        raise PermissionError("Bearer token has expired.")
    return payload


def _verify_supabase_token_with_auth_api(token: str) -> dict[str, Any]:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment.")

    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/user",
        headers={
            "apikey": SUPABASE_SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {token}",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            user = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8") or "{}")
        raise PermissionError(body.get("message") or body.get("msg") or "Invalid bearer token.") from exc

    user_id = user.get("id")
    if not user_id:
        raise PermissionError("Bearer token is missing a user id.")
    return {"sub": user_id}


def _require_admin_token(authorization: str | None) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise PermissionError("Missing bearer token.")

    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = _verify_supabase_jwt(token)
    except PermissionError:
        payload = _verify_supabase_token_with_auth_api(token)
    user_id = payload.get("sub")
    if not user_id:
        raise PermissionError("Bearer token is missing a user id.")

    profile = _fetch_profile(user_id)
    if profile.get("role") != "admin":
        raise PermissionError("Only admins can invite engineers.")
    return payload


def _is_existing_user_error(status_code: int, body: dict[str, Any]) -> bool:
    message = str(body.get("msg") or body.get("message") or body.get("error") or "").lower()
    return status_code == 409 or "already" in message or "registered" in message or "exists" in message


def _invite_supabase_auth_user(email: str) -> dict[str, Any]:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment.")

    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/invite?redirect_to={urllib.parse.quote(FRONTEND_URL, safe='')}",
        data=json.dumps(
            {
                "email": email,
                "data": {
                    "full_name": email.split("@")[0],
                    "role": "engineer",
                },
            }
        ).encode("utf-8"),
        headers={
            "apikey": SUPABASE_SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8") or "{}")
        if _is_existing_user_error(exc.code, body):
            raise FileExistsError(f"A user with email {email} already exists.") from exc
        raise ValueError(body.get("message") or body.get("msg") or body.get("error") or "Failed to create auth user.") from exc


def _delete_supabase_auth_user(user_id: str) -> None:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        return

    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/admin/users/{user_id}",
        headers={
            "apikey": SUPABASE_SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
        },
        method="DELETE",
    )

    try:
        urllib.request.urlopen(request, timeout=20).close()
    except Exception:
        pass


def _list_supabase_auth_users() -> list[dict[str, Any]]:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment.")

    request = urllib.request.Request(
        f"{SUPABASE_URL}/auth/v1/admin/users?per_page=1000",
        headers={
            "apikey": SUPABASE_SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8") or "{}")
        raise ValueError(body.get("message") or body.get("msg") or "Failed to list auth users.") from exc

    return data.get("users") if isinstance(data, dict) else data


def invite_engineer(email: str, authorization: str | None) -> dict[str, Any]:
    _require_admin_token(authorization)
    cleaned_email = email.strip().lower()
    if not cleaned_email:
        raise ValueError("email is required.")

    existing_profile = (
        supabase.table("profiles")
        .select("id")
        .eq("email", cleaned_email)
        .limit(1)
        .execute()
    )
    if existing_profile.data:
        raise FileExistsError(f"A user with email {cleaned_email} already exists.")

    auth_user = _invite_supabase_auth_user(cleaned_email)
    user = auth_user.get("user") if isinstance(auth_user.get("user"), dict) else auth_user
    user_id = user.get("id")
    if not user_id:
        raise ValueError("Supabase did not return a new user id.")

    response = (
        supabase.table("profiles")
        .insert(
            {
                "id": user_id,
                "full_name": cleaned_email.split("@")[0],
                "role": "engineer",
                "email": cleaned_email,
            }
        )
        .execute()
    )
    if not response.data:
        _delete_supabase_auth_user(user_id)
        raise ValueError("Failed to insert engineer profile.")

    return {"success": True, "message": f"Invite sent to {cleaned_email}"}


def list_engineers(authorization: str | None) -> list[dict[str, Any]]:
    _require_admin_token(authorization)
    profiles_response = (
        supabase.table("profiles")
        .select("id, full_name, email, role, team")
        .eq("role", "engineer")
        .order("email")
        .execute()
    )
    auth_users_by_id = {user.get("id"): user for user in _list_supabase_auth_users()}

    engineers = []
    for profile in profiles_response.data or []:
        auth_user = auth_users_by_id.get(profile["id"], {})
        accepted_at = auth_user.get("last_sign_in_at") or auth_user.get("email_confirmed_at")
        engineers.append(
            {
                **profile,
                "invited_at": auth_user.get("invited_at") or auth_user.get("created_at"),
                "accepted_at": accepted_at,
                "invite_status": "accepted" if accepted_at else "invited",
            }
        )
    return engineers


def _fetch_ticket(ticket_id: str) -> dict[str, Any]:
    response = (
        supabase.table("tickets")
        .select("id, ticket_number, raised_by, title, description, status")
        .eq("id", ticket_id)
        .limit(1)
        .execute()
    )
    if not response.data:
        raise ValueError(f"Ticket not found for id: {ticket_id}")
    return response.data[0]


def _fetch_ai_analysis(ticket_id: str) -> dict[str, Any] | None:
    response = (
        supabase.table("ai_analysis")
        .select(
            "id, ticket_id, severity, category, assigned_team, assigned_engineer, draft_reply, analyzed_at"
        )
        .eq("ticket_id", ticket_id)
        .order("analyzed_at", desc=True)
        .limit(1)
        .execute()
    )
    if not response.data:
        return None
    return _serialize_ai_analysis(response.data[0])


def _generate_ticket_number() -> str:
    response = (
        supabase.table("tickets")
        .select("ticket_number")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    if not response.data:
        return "TKT-0001"

    latest_ticket_number = str(response.data[0].get("ticket_number", "")).strip()
    match = re.search(r"(\d+)$", latest_ticket_number)
    if not match:
        return "TKT-0001"

    return f"TKT-{int(match.group(1)) + 1:04d}"


def _validate_classification(data: dict[str, Any]) -> dict[str, str]:
    severity = str(data.get("severity", "")).strip().lower()
    category = str(data.get("category", "")).strip()
    assigned_team = str(data.get("assigned_team", "")).strip().lower()
    draft_reply = str(data.get("draft_reply", "")).strip()

    if severity not in USER_SEVERITY_TO_DB:
        raise ValueError(f"Invalid severity returned by model: {severity}")
    if assigned_team not in VALID_TEAMS:
        raise ValueError(f"Invalid assigned_team returned by model: {assigned_team}")
    if not category:
        raise ValueError("Model returned an empty category.")
    if not draft_reply:
        raise ValueError("Model returned an empty draft_reply.")

    return {
        "severity": severity,
        "category": category,
        "assigned_team": assigned_team,
        "draft_reply": draft_reply,
    }


def _serialize_ai_analysis(analysis: dict[str, Any]) -> dict[str, Any]:
    serialized = dict(analysis)
    serialized["severity"] = DB_SEVERITY_TO_USER.get(
        serialized.get("severity"), serialized.get("severity")
    )
    return serialized


def _find_engineer(assigned_team: str) -> dict[str, Any] | None:
    response = (
        supabase.table("profiles")
        .select("id, full_name, email, role, team")
        .eq("role", "engineer")
        .eq("team", assigned_team)
        .limit(1)
        .execute()
    )
    return response.data[0] if response.data else None


def _update_ticket_status(ticket_id: str, status: str) -> None:
    supabase.table("tickets").update({"status": status}).eq("id", ticket_id).execute()


def _fetch_profile(profile_id: str) -> dict[str, Any]:
    response = (
        supabase.table("profiles")
        .select("id, full_name, email, role, team")
        .eq("id", profile_id)
        .limit(1)
        .execute()
    )
    if not response.data:
        raise ValueError(f"Profile not found for id: {profile_id}")
    return response.data[0]


def _fetch_latest_reply(ticket_id: str) -> dict[str, Any]:
    response = (
        supabase.table("ticket_replies")
        .select("id, ticket_id, replied_by, reply_text, email_sent, replied_at")
        .eq("ticket_id", ticket_id)
        .order("replied_at", desc=True)
        .limit(1)
        .execute()
    )
    if not response.data:
        raise ValueError(f"No reply found for ticket id: {ticket_id}")
    return response.data[0]


def _fetch_replies(ticket_id: str) -> list[dict[str, Any]]:
    response = (
        supabase.table("ticket_replies")
        .select(
            "id, ticket_id, replied_by, reply_text, email_sent, email_sent_at, replied_at"
        )
        .eq("ticket_id", ticket_id)
        .order("replied_at", desc=True)
        .execute()
    )
    return response.data or []


def _fetch_ticket_owner(ticket: dict[str, Any]) -> dict[str, Any]:
    raised_by = ticket.get("raised_by")
    if not raised_by:
        raise ValueError("Ticket has no raised_by user, so email cannot be sent.")
    return _fetch_profile(raised_by)


def _get_email_log_recipient(ticket: dict[str, Any], engineer: dict[str, Any]) -> str:
    raised_by = ticket.get("raised_by")
    if raised_by:
        try:
            return _fetch_profile(raised_by)["email"]
        except ValueError:
            pass
    return engineer.get("email") or "no-recipient@local"


def _log_email(ticket_id: str, sent_to: str, subject: str, body: str, status: str) -> dict[str, Any]:
    response = (
        supabase.table("email_logs")
        .insert(
            {
                "ticket_id": ticket_id,
                "sent_to": sent_to,
                "subject": subject,
                "body": body,
                "status": status,
            }
        )
        .execute()
    )
    if not response.data:
        raise ValueError("Failed to insert email log.")
    return response.data[0]


def _mark_reply_emailed(reply_id: str) -> None:
    (
        supabase.table("ticket_replies")
        .update(
            {
                "email_sent": True,
                "email_sent_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .eq("id", reply_id)
        .execute()
    )


def process_ticket(ticket_id: str) -> dict[str, Any]:
    ticket = _fetch_ticket(ticket_id)
    _update_ticket_status(ticket_id, "Analyzing")
    classification = classification_chain.invoke(
        {
            "title": ticket.get("title", "") or "",
            "description": ticket.get("description", "") or "",
        }
    )
    parsed = _validate_classification(classification)
    engineer = _find_engineer(parsed["assigned_team"])

    ai_analysis = {
        "ticket_id": ticket["id"],
        "severity": USER_SEVERITY_TO_DB[parsed["severity"]],
        "category": parsed["category"],
        "assigned_team": parsed["assigned_team"],
        "assigned_engineer": engineer["id"] if engineer else None,
        "draft_reply": parsed["draft_reply"],
    }

    insert_response = supabase.table("ai_analysis").insert(ai_analysis).execute()
    if not insert_response.data:
        raise ValueError("Failed to insert ai_analysis row.")

    _update_ticket_status(ticket_id, "Assigned")
    return _serialize_ai_analysis(insert_response.data[0])


def create_ticket(
    ticket_number: str | None,
    title: str,
    description: str,
    raised_by: str | None = None,
) -> dict[str, Any]:
    cleaned_ticket_number = (ticket_number or "").strip() or _generate_ticket_number()
    cleaned_title = title.strip()
    cleaned_description = description.strip()

    if not cleaned_title:
        raise ValueError("title cannot be empty.")
    if not cleaned_description:
        raise ValueError("description cannot be empty.")

    response = (
        supabase.table("tickets")
        .insert(
            {
                "ticket_number": cleaned_ticket_number,
                "raised_by": raised_by,
                "title": cleaned_title,
                "description": cleaned_description,
            }
        )
        .execute()
    )
    if not response.data:
        raise ValueError("Failed to create ticket.")
    return response.data[0]


def create_ticket_and_process(
    ticket_number: str | None,
    title: str,
    description: str,
    raised_by: str | None = None,
) -> dict[str, Any]:
    ticket = create_ticket(
        ticket_number=ticket_number,
        title=title,
        description=description,
        raised_by=raised_by,
    )

    triage_error = None
    ai_analysis = None
    try:
        ai_analysis = process_ticket(ticket["id"])
    except Exception as exc:
        triage_error = str(exc)

    return {
        "ticket": _fetch_ticket(ticket["id"]),
        "ai_analysis": ai_analysis or _fetch_ai_analysis(ticket["id"]),
        "triage_error": triage_error,
    }


def list_tickets(raised_by: str | None = None) -> list[dict[str, Any]]:
    query = (
        supabase.table("tickets")
        .select("id, ticket_number, raised_by, title, description, status, created_at, updated_at")
        .order("created_at", desc=True)
    )
    if raised_by:
        query = query.eq("raised_by", raised_by)
    response = query.execute()
    return response.data or []


def get_ticket_details(ticket_id: str) -> dict[str, Any]:
    ticket = _fetch_ticket(ticket_id)
    ai_analysis = _fetch_ai_analysis(ticket_id)
    assigned_engineer = None

    if ai_analysis and ai_analysis.get("assigned_engineer"):
        assigned_engineer = _fetch_profile(ai_analysis["assigned_engineer"])

    return {
        "ticket": ticket,
        "ai_analysis": ai_analysis,
        "assigned_engineer": assigned_engineer,
        "replies": _fetch_replies(ticket_id),
    }


def submit_reply(ticket_id: str, replied_by: str, reply_text: str) -> dict[str, Any]:
    ticket = _fetch_ticket(ticket_id)
    engineer = _fetch_profile(replied_by)

    if engineer.get("role") not in {"engineer", "admin"}:
        raise ValueError("Only engineers or admins can submit replies.")

    cleaned_reply = reply_text.strip()
    if not cleaned_reply:
        raise ValueError("reply_text cannot be empty.")

    reply_payload = {
        "ticket_id": ticket["id"],
        "replied_by": engineer["id"],
        "reply_text": cleaned_reply,
        "email_sent": True,
        "email_sent_at": datetime.now(timezone.utc).isoformat(),
    }
    insert_response = supabase.table("ticket_replies").insert(reply_payload).execute()
    if not insert_response.data:
        raise ValueError("Failed to insert ticket reply.")

    _update_ticket_status(ticket_id, "Replied")
    reply_record = insert_response.data[0]
    subject, body = build_helpdesk_reply(ticket["ticket_number"], cleaned_reply)
    email_log = _log_email(
        ticket_id=ticket["id"],
        sent_to=_get_email_log_recipient(ticket, engineer),
        subject=subject,
        body=body,
        status="sent",
    )

    return {
        "ticket_reply": reply_record,
        "email_delivery": {
            "status": "sent",
            "mode": "stubbed",
            "email_log": email_log,
        },
        "email_error": None,
        "ticket": _fetch_ticket(ticket_id),
    }


def send_reply_email(ticket_id: str) -> dict[str, Any]:
    ticket = _fetch_ticket(ticket_id)
    recipient = _fetch_ticket_owner(ticket)
    reply = _fetch_latest_reply(ticket_id)

    subject, body = build_helpdesk_reply(ticket["ticket_number"], reply["reply_text"])

    try:
        send_helpdesk_email(recipient["email"], subject, body)
    except Exception:
        email_log = _log_email(ticket_id, recipient["email"], subject, body, "failed")
        raise

    _mark_reply_emailed(reply["id"])
    email_log = _log_email(ticket_id, recipient["email"], subject, body, "sent")
    _update_ticket_status(ticket_id, "Closed")

    return {
        "ticket_id": ticket_id,
        "ticket_reply_id": reply["id"],
        "email_log": email_log,
        "status": "Closed",
    }
