"""
api/email_routes.py – inbox connection status and Outlook sign-in.

GET  /api/email/status
POST /api/email/outlook/connect      -> {user_code, verification_uri}; sign-in completes in the background
POST /api/email/outlook/disconnect
"""

import asyncio

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.services import email_accounts

router = APIRouter(prefix="/api/email", tags=["Email"])


@router.get("/status")
async def status():
    return {
        "gmail": {"connected": email_accounts.gmail_connected(), "account": settings.EMAIL_ADDRESS,
                  "error": await asyncio.to_thread(email_accounts.gmail_login_error)},
        "outlook": email_accounts.outlook_status(),
    }


@router.post("/outlook/connect")
async def connect_outlook():
    try:
        return await email_accounts.outlook_start_login()
    except RuntimeError as e:
        raise HTTPException(400, str(e))


@router.post("/outlook/disconnect")
async def disconnect_outlook():
    email_accounts.outlook_disconnect()
    return {"ok": True}
