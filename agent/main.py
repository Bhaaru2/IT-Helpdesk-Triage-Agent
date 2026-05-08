import json
import logging
import os
from pathlib import Path
from typing import Optional
import urllib.error
import urllib.request

import jwt
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

try:
    from .agent import (
        create_ticket_and_process,
        get_ticket_details,
        invite_engineer,
        list_engineers,
        list_tickets,
        process_ticket,
        send_reply_email,
        submit_reply,
    )
    from .supabase_client import supabase
except ImportError:
    from agent import (
        create_ticket_and_process,
        get_ticket_details,
        invite_engineer,
        list_engineers,
        list_tickets,
        process_ticket,
        send_reply_email,
        submit_reply,
    )
    from supabase_client import supabase

load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(title="IT Helpdesk Triage Agent")
logger = logging.getLogger(__name__)
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateTicketRequest(BaseModel):
    ticket_number: Optional[str] = None
    title: str
    description: str


class ProcessTicketRequest(BaseModel):
    ticket_id: str


class SubmitReplyRequest(BaseModel):
    ticket_id: str
    reply_text: str


class SendReplyEmailRequest(BaseModel):
    ticket_id: str


class InviteEngineerRequest(BaseModel):
    email: str


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    return token.strip()


def _fetch_profile_role(user_id: str) -> str | None:
    response = (
        supabase.table("profiles")
        .select("role")
        .eq("id", user_id)
        .limit(1)
        .execute()
    )
    if response.data:
        return response.data[0].get("role")
    return None


def _role_from_claims(payload: dict) -> str | None:
    app_metadata = payload.get("app_metadata") if isinstance(payload.get("app_metadata"), dict) else {}
    user_metadata = payload.get("user_metadata") if isinstance(payload.get("user_metadata"), dict) else {}
    return app_metadata.get("role") or user_metadata.get("role") or payload.get("role")


def _verify_token_with_supabase_auth(token: str) -> dict:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise HTTPException(status_code=401, detail="Supabase auth verification is not configured.")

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
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8") or "{}")
        detail = body.get("message") or body.get("msg") or body.get("error") or "Invalid bearer token."
        raise HTTPException(status_code=401, detail=detail) from exc
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token.") from exc


def get_current_user(authorization: str = Header(None)) -> dict:
    token = _extract_bearer_token(authorization)
    payload = None

    if SUPABASE_JWT_SECRET:
        try:
            payload = jwt.decode(
                token,
                SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        except jwt.InvalidSignatureError:
            payload = None
        except jwt.InvalidTokenError as exc:
            raise HTTPException(status_code=401, detail="Invalid bearer token.") from exc

    if payload is None:
        user = _verify_token_with_supabase_auth(token)
        user_id = user.get("id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Bearer token is missing a user id.")
        payload = {
            "sub": user_id,
            "app_metadata": user.get("app_metadata") or {},
            "user_metadata": user.get("user_metadata") or {},
            "role": user.get("role"),
        }

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Bearer token is missing a user id.")

    role = _fetch_profile_role(user_id) or _role_from_claims(payload)
    return {"user_id": user_id, "role": role}


@app.get("/")
async def healthcheck():
    return {"status": "running", "service": "IT Helpdesk Triage Agent"}


@app.get("/tickets")
async def list_tickets_route(current_user: dict = Depends(get_current_user)):
    try:
        role = current_user.get("role")
        if role == "user":
            raised_by = current_user["user_id"]
        elif role in {"engineer", "admin"}:
            raised_by = None
        else:
            raise HTTPException(status_code=403, detail="Unsupported user role.")
        return {"tickets": list_tickets(raised_by=raised_by)}
    except HTTPException:
        raise
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to list tickets", "details": str(exc)},
        )


@app.get("/tickets/{ticket_id}")
async def get_ticket_details_route(ticket_id: str):
    try:
        return get_ticket_details(ticket_id)
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to fetch ticket details", "details": str(exc)},
        )


@app.post("/tickets")
async def create_ticket_route(
    payload: CreateTicketRequest,
    current_user: dict = Depends(get_current_user),
):
    try:
        result = create_ticket_and_process(
            ticket_number=payload.ticket_number,
            raised_by=current_user["user_id"],
            title=payload.title,
            description=payload.description,
        )
        return result
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to create ticket", "details": str(exc)},
        )


@app.post("/process-ticket")
async def process_ticket_route(payload: ProcessTicketRequest):
    try:
        ai_analysis = process_ticket(payload.ticket_id)
        return {"ai_analysis": ai_analysis}
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to process ticket", "details": str(exc)},
        )


@app.post("/submit-reply")
async def submit_reply_route(
    payload: SubmitReplyRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") not in {"engineer", "admin"}:
        raise HTTPException(status_code=403, detail="Only engineers or admins can submit replies.")

    try:
        reply_result = submit_reply(
            ticket_id=payload.ticket_id,
            replied_by=current_user["user_id"],
            reply_text=payload.reply_text,
        )
        return reply_result
    except Exception as exc:
        logger.exception(
            "submit-reply failed for ticket_id=%s replied_by=%s",
            payload.ticket_id,
            current_user["user_id"],
        )
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to submit reply", "details": repr(exc)},
        )


@app.post("/send-reply-email")
async def send_reply_email_route(payload: SendReplyEmailRequest):
    try:
        result = send_reply_email(payload.ticket_id)
        return {"email_delivery": result}
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to send reply email", "details": str(exc)},
        )


@app.post("/invite-engineer")
async def invite_engineer_route(
    payload: InviteEngineerRequest,
    authorization: str | None = Header(default=None),
):
    try:
        return invite_engineer(payload.email, authorization)
    except PermissionError as exc:
        return JSONResponse(
            status_code=403,
            content={"error": "Not authorized to invite engineers", "details": str(exc)},
        )
    except FileExistsError as exc:
        return JSONResponse(
            status_code=409,
            content={"error": "Engineer invite failed", "details": str(exc)},
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content={"error": "Engineer invite failed", "details": str(exc)},
        )
    except Exception as exc:
        logger.exception("invite-engineer failed for email=%s", payload.email)
        return JSONResponse(
            status_code=500,
            content={"error": "Engineer invite failed", "details": str(exc)},
        )


@app.get("/engineers")
async def list_engineers_route(authorization: str | None = Header(default=None)):
    try:
        return {"engineers": list_engineers(authorization)}
    except PermissionError as exc:
        return JSONResponse(
            status_code=403,
            content={"error": "Not authorized to list engineers", "details": str(exc)},
        )
    except Exception as exc:
        logger.exception("list-engineers failed")
        return JSONResponse(
            status_code=500,
            content={"error": "Failed to list engineers", "details": str(exc)},
        )
