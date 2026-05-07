import logging
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Header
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

load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(title="IT Helpdesk Triage Agent")
logger = logging.getLogger(__name__)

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
    raised_by: Optional[str] = None
    title: str
    description: str


class ProcessTicketRequest(BaseModel):
    ticket_id: str


class SubmitReplyRequest(BaseModel):
    ticket_id: str
    replied_by: str
    reply_text: str


class SendReplyEmailRequest(BaseModel):
    ticket_id: str


class InviteEngineerRequest(BaseModel):
    email: str


@app.get("/")
async def healthcheck():
    return {"status": "running", "service": "IT Helpdesk Triage Agent"}


@app.get("/tickets")
async def list_tickets_route(raised_by: Optional[str] = None):
    try:
        return {"tickets": list_tickets(raised_by=raised_by)}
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
async def create_ticket_route(payload: CreateTicketRequest):
    try:
        result = create_ticket_and_process(
            ticket_number=payload.ticket_number,
            raised_by=payload.raised_by,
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
async def submit_reply_route(payload: SubmitReplyRequest):
    try:
        reply_result = submit_reply(
            ticket_id=payload.ticket_id,
            replied_by=payload.replied_by,
            reply_text=payload.reply_text,
        )
        return reply_result
    except Exception as exc:
        logger.exception(
            "submit-reply failed for ticket_id=%s replied_by=%s",
            payload.ticket_id,
            payload.replied_by,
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
