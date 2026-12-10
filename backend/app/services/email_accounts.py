"""
services/email_accounts.py – read-only access to the user's inboxes.

Gmail   : IMAP with an App Password (EMAIL_ADDRESS + EMAIL_APP_PASSWORD in .env).
Outlook : Microsoft Graph, signed in with the OAuth device-code flow (OUTLOOK_CLIENT_ID in .env).
          Tokens live in backend/memory/outlook_token.json (gitignored) and refresh themselves.

Message ids are prefixed with their inbox ("gmail:123", "outlook:AAMk…") so one tool can read either.
Nothing here can send, delete, move or mark mail.
"""

from __future__ import annotations

import asyncio
import email
import email.utils
import imaplib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from email.policy import default as email_policy
from pathlib import Path

import aiohttp

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger("email")

TOKEN_FILE = Path(__file__).resolve().parents[2] / "memory" / "outlook_token.json"
AUTH = "https://login.microsoftonline.com/common/oauth2/v2.0"
GRAPH = "https://graph.microsoft.com/v1.0"
SCOPE = "Mail.Read Calendars.ReadWrite Tasks.ReadWrite User.Read offline_access"


def html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", html)
    text = re.sub(r"<[^>]+>", " ", html)
    text = (text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
            .replace("&#39;", "'").replace("&quot;", '"'))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()


# ── Gmail (IMAP) ─────────────────────────────────────────────────────────────

def gmail_connected() -> bool:
    return bool(settings.EMAIL_ADDRESS and settings.EMAIL_APP_PASSWORD)


_gmail_check: tuple[float, str | None] | None = None  # (checked_at, error or None)


def gmail_login_error() -> str | None:
    """Actually log in (cached 5 min) so Settings shows a real status, not just 'password present'."""
    global _gmail_check
    if not gmail_connected():
        return None
    if _gmail_check and time.time() - _gmail_check[0] < 300:
        return _gmail_check[1]
    try:
        _imap().logout()
        err = None
    except Exception as exc:
        err = str(exc)
        if "Application-specific password" in err:
            err = "Google needs an App Password here, not your normal password (myaccount.google.com/apppasswords)."
    _gmail_check = (time.time(), err)
    return err


def _imap() -> imaplib.IMAP4_SSL:
    m = imaplib.IMAP4_SSL(settings.IMAP_HOST)
    m.login(settings.EMAIL_ADDRESS, settings.EMAIL_APP_PASSWORD)
    m.select("INBOX", readonly=True)  # readonly: reading never marks mail as seen
    return m


def _gmail_search(query: str, unread_only: bool, days: int, limit: int) -> list[dict]:
    m = _imap()
    try:
        if "gmail" in settings.IMAP_HOST:
            raw = f"newer_than:{days}d" + (" is:unread" if unread_only else "") + (f" {query}" if query else "")
            _, data = m.uid("search", None, "X-GM-RAW", f'"{raw}"')
        else:
            crit = ["SINCE", (datetime.now() - timedelta(days=days)).strftime("%d-%b-%Y")]
            crit += ["UNSEEN"] if unread_only else []
            crit += ["TEXT", f'"{query}"'] if query else []
            _, data = m.uid("search", None, *crit)
        uids = data[0].split()[-limit:] if data and data[0] else []
        if not uids:
            return []
        _, rows = m.uid("fetch", b",".join(uids), "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
        out = []
        for part in rows:
            if not isinstance(part, tuple):
                continue
            meta = part[0].decode(errors="replace")
            uid = re.search(r"UID (\d+)", meta)
            msg = email.message_from_bytes(part[1], policy=email_policy)
            try:
                when = email.utils.parsedate_to_datetime(msg["date"]).astimezone(timezone.utc)
            except (TypeError, ValueError):
                when = datetime.now(timezone.utc)
            out.append({"id": f"gmail:{uid.group(1) if uid else '?'}", "inbox": "Gmail", "date": when,
                        "from": str(msg["from"]), "subject": str(msg["subject"]), "unread": "\\Seen" not in meta, "preview": ""})
        return out
    finally:
        m.logout()


def _gmail_read(uid: str) -> str:
    m = _imap()
    try:
        _, rows = m.uid("fetch", uid.encode(), "(BODY.PEEK[])")
        part = next((p for p in rows if isinstance(p, tuple)), None)
        if not part:
            return f"No Gmail message with id {uid}."
        msg = email.message_from_bytes(part[1], policy=email_policy)
        body = msg.get_body(preferencelist=("plain", "html"))
        text = ""
        if body:
            text = body.get_content()
            if body.get_content_type() == "text/html":
                text = html_to_text(text)
        attachments = [a.get_filename() for a in msg.iter_attachments() if a.get_filename()]
        return (f"Inbox: Gmail\nFrom: {msg['from']}\nTo: {msg['to']}\nDate: {msg['date']}\nSubject: {msg['subject']}\n"
                f"Attachments: {', '.join(attachments) or 'none'}\n\n{text.strip()[:8000]}")
    finally:
        m.logout()


# ── Outlook (Microsoft Graph, device-code OAuth) ─────────────────────────────

_pending_login: dict | None = None  # {user_code, verification_uri, expires_at, error?}


def _load_token() -> dict | None:
    try:
        return json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save_token(tok: dict, account: str | None = None) -> None:
    old = _load_token() or {}
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({
        "access_token": tok["access_token"],
        "refresh_token": tok.get("refresh_token") or old.get("refresh_token"),
        "expires_at": time.time() + int(tok.get("expires_in", 3600)) - 60,
        "account": account or old.get("account"),
        "scope": tok.get("scope") or old.get("scope", ""),
    }), encoding="utf-8")


def outlook_status() -> dict:
    tok = _load_token()
    return {
        "configured": bool(settings.OUTLOOK_CLIENT_ID),
        "connected": bool(tok and tok.get("refresh_token")),
        "account": tok.get("account") if tok else None,
        # Older sign-ins only granted Mail.Read; calendar/To Do need one re-connect.
        "calendar": bool(tok and "calendars.readwrite" in tok.get("scope", "").lower()),
        "pending": _pending_login,
    }


async def _token_post(session: aiohttp.ClientSession, data: dict) -> dict:
    async with session.post(f"{AUTH}/token", data={"client_id": settings.OUTLOOK_CLIENT_ID, **data}) as r:
        return await r.json(content_type=None)


async def outlook_start_login() -> dict:
    """Begin device-code sign-in. The user opens verification_uri and types user_code; we poll in the background."""
    global _pending_login
    if not settings.OUTLOOK_CLIENT_ID:
        raise RuntimeError("Set OUTLOOK_CLIENT_ID in backend/.env first (see docs/OUTLOOK_SETUP.md).")
    async with aiohttp.ClientSession() as s:
        async with s.post(f"{AUTH}/devicecode", data={"client_id": settings.OUTLOOK_CLIENT_ID, "scope": SCOPE}) as r:
            dc = await r.json(content_type=None)
    if "device_code" not in dc:
        raise RuntimeError(dc.get("error_description") or str(dc))
    _pending_login = {"user_code": dc["user_code"], "verification_uri": dc["verification_uri"],
                      "expires_at": time.time() + int(dc["expires_in"])}
    asyncio.create_task(_poll_login(dc["device_code"], int(dc.get("interval", 5)), int(dc["expires_in"])))
    return _pending_login


async def _poll_login(device_code: str, interval: int, expires_in: int) -> None:
    global _pending_login
    deadline = time.time() + expires_in
    async with aiohttp.ClientSession() as s:
        while time.time() < deadline:
            await asyncio.sleep(interval)
            tok = await _token_post(s, {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": device_code})
            err = tok.get("error")
            if err == "authorization_pending":
                continue
            if err == "slow_down":
                interval += 5
                continue
            if err:
                _pending_login = {**(_pending_login or {}), "error": tok.get("error_description", err)}
                return
            async with s.get(f"{GRAPH}/me", headers={"Authorization": f"Bearer {tok['access_token']}"}) as r:
                me = await r.json(content_type=None)
            _save_token(tok, me.get("mail") or me.get("userPrincipalName"))
            _pending_login = None
            logger.info("Outlook connected: %s", me.get("userPrincipalName"))
            return
    _pending_login = {**(_pending_login or {}), "error": "Sign-in code expired. Try again."}


def outlook_disconnect() -> None:
    TOKEN_FILE.unlink(missing_ok=True)


async def _access_token(s: aiohttp.ClientSession) -> str:
    tok = _load_token()
    if not tok or not tok.get("refresh_token"):
        raise RuntimeError("Outlook isn't connected. Connect it in Settings.")
    if time.time() < tok["expires_at"]:
        return tok["access_token"]
    fresh = await _token_post(s, {"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "scope": SCOPE})
    if "access_token" not in fresh:
        raise RuntimeError(f"Outlook sign-in expired; reconnect in Settings. ({fresh.get('error_description', fresh.get('error'))})")
    _save_token(fresh)
    return fresh["access_token"]


async def graph(method: str, path: str, params: dict | None = None, json_body: dict | None = None,
                headers: dict | None = None) -> dict:
    async with aiohttp.ClientSession() as s:
        token = await _access_token(s)
        async with s.request(method, f"{GRAPH}{path}", params=params, json=json_body,
                             headers={"Authorization": f"Bearer {token}", **(headers or {})},
                             timeout=aiohttp.ClientTimeout(total=30)) as r:
            data = await r.json(content_type=None) if r.status != 204 else {}
            if r.status >= 400:
                msg = (data or {}).get("error", {}).get("message", data) if isinstance(data, dict) else data
                hint = " Reconnect Outlook in Settings to grant calendar/To Do access." if r.status == 403 else ""
                raise RuntimeError(f"Microsoft error {r.status}: {msg}.{hint}")
            return data or {}


async def _graph(path: str, params: dict | None = None, headers: dict | None = None) -> dict:
    return await graph("GET", path, params=params, headers=headers)


def graph_to_row(m: dict) -> dict:
    sender = (m.get("from") or {}).get("emailAddress", {})
    return {
        "id": f"outlook:{m['id']}", "inbox": "Outlook",
        "date": datetime.fromisoformat(m["receivedDateTime"].replace("Z", "+00:00")),
        "from": f"{sender.get('name', '')} <{sender.get('address', '')}>".strip(),
        "subject": m.get("subject") or "(no subject)",
        "unread": not m.get("isRead", True),
        "preview": (m.get("bodyPreview") or "")[:160].replace("\n", " "),
    }


async def _outlook_search(query: str, unread_only: bool, days: int, limit: int) -> list[dict]:
    select = "id,subject,from,receivedDateTime,isRead,bodyPreview"
    since = datetime.now(timezone.utc) - timedelta(days=days)
    if query:  # Graph can't combine $search with $filter/$orderby, so filter locally
        data = await _graph("/me/messages", {"$search": f'"{query}"', "$top": "50", "$select": select})
        rows = [graph_to_row(m) for m in data.get("value", [])]
        rows = [r for r in rows if r["date"] >= since and (r["unread"] or not unread_only)]
    else:
        flt = f"receivedDateTime ge {since.strftime('%Y-%m-%dT%H:%M:%SZ')}" + (" and isRead eq false" if unread_only else "")
        data = await _graph("/me/mailFolders/inbox/messages",
                            {"$filter": flt, "$orderby": "receivedDateTime desc", "$top": str(limit), "$select": select})
        rows = [graph_to_row(m) for m in data.get("value", [])]
    return rows[:limit]


async def _outlook_read(msg_id: str) -> str:
    m = await _graph(f"/me/messages/{msg_id}",
                     {"$select": "subject,from,toRecipients,receivedDateTime,body,hasAttachments"},
                     {"Prefer": 'outlook.body-content-type="text"'})
    sender = (m.get("from") or {}).get("emailAddress", {})
    to = ", ".join(r["emailAddress"]["address"] for r in m.get("toRecipients", []))
    return (f"Inbox: Outlook\nFrom: {sender.get('name')} <{sender.get('address')}>\nTo: {to}\n"
            f"Date: {m.get('receivedDateTime')}\nSubject: {m.get('subject')}\n"
            f"Attachments: {'yes' if m.get('hasAttachments') else 'none'}\n\n{(m.get('body') or {}).get('content', '').strip()[:8000]}")


# ── Unified ──────────────────────────────────────────────────────────────────

def connected_inboxes() -> list[str]:
    return [n for n, ok in (("Gmail", gmail_connected()), ("Outlook", outlook_status()["connected"])) if ok]


async def search(query: str, unread_only: bool, days: int, limit: int, inbox: str = "all") -> str:
    want = inbox.lower()
    jobs, names = [], []
    if gmail_connected() and want in ("all", "gmail"):
        jobs.append(asyncio.to_thread(_gmail_search, query, unread_only, days, limit)); names.append("Gmail")
    if outlook_status()["connected"] and want in ("all", "outlook"):
        jobs.append(_outlook_search(query, unread_only, days, limit)); names.append("Outlook")
    if not jobs:
        return ("No inbox is connected. Tell the user exactly this (keep the variable names verbatim):\n"
                "Gmail: add these two lines to backend/.env, then restart Ultron:\n"
                "  EMAIL_ADDRESS=you@gmail.com\n  EMAIL_APP_PASSWORD=<16-character Google App Password>\n"
                "Outlook: set OUTLOOK_CLIENT_ID in backend/.env (docs/OUTLOOK_SETUP.md), then Settings → Connect Outlook.")
    rows, notes = [], []
    for name, res in zip(names, await asyncio.gather(*jobs, return_exceptions=True)):
        if isinstance(res, Exception):
            notes.append(f"{name} failed: {res}")
        else:
            rows += res
    rows.sort(key=lambda r: r["date"], reverse=True)
    lines = [f"{r['id']} | {r['inbox']}{' | UNREAD' if r['unread'] else ''} | {r['date']:%Y-%m-%d %H:%M} UTC | "
             f"{r['from']} | {r['subject']}" + (f" | {r['preview']}" if r["preview"] else "") for r in rows]
    ok_names = [n for n in names if not any(x.startswith(n) for x in notes)]
    if "Application-specific password required" in " ".join(notes):
        notes.append("Fix: EMAIL_APP_PASSWORD must be a Google App Password (myaccount.google.com/apppasswords), "
                     "not the normal Gmail password.")
    if not ok_names:  # every inbox failed: say so instead of a misleading "0 emails"
        return "Couldn't read email.\n" + "\n".join(notes)
    if not rows:
        return "\n".join([f"No matching emails in {', '.join(ok_names)}.", *notes])
    head = f"{len(rows)} emails from {', '.join(ok_names)} (newest first)"
    return "\n".join([head, *lines, *notes])


async def read(msg_id: str) -> str:
    inbox, _, raw = msg_id.partition(":")
    if inbox == "gmail":
        return await asyncio.to_thread(_gmail_read, raw)
    if inbox == "outlook":
        return await _outlook_read(raw)
    raise ValueError(f"Email ids look like 'gmail:123' or 'outlook:AAMk…', got {msg_id!r}")
