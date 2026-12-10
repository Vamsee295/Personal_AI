"""
services/outlook_calendar.py – Outlook Calendar via Microsoft Graph (uses the Outlook sign-in).

Times in and out are the user's local time; Graph is spoken to in UTC.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.email_accounts import graph, outlook_status


def connected() -> bool:
    s = outlook_status()
    return bool(s.get("connected") and s.get("calendar"))


def _require() -> None:
    s = outlook_status()
    if not s.get("connected"):
        raise RuntimeError("Outlook isn't connected. Settings → Inboxes → Connect Outlook.")
    if not s.get("calendar"):
        raise RuntimeError("Calendar access isn't granted yet. Settings → Inboxes → Reconnect Outlook once.")


def _utc(local: datetime) -> str:
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def event_to_row(e: dict) -> dict:
    """Graph event (times in UTC) -> local-time row."""
    def local(t: dict) -> datetime:
        return datetime.fromisoformat(t["dateTime"][:19]).replace(tzinfo=timezone.utc).astimezone()
    return {
        "id": e.get("id"),
        "subject": e.get("subject") or "(no title)",
        "start": local(e["start"]),
        "end": local(e["end"]),
        "all_day": bool(e.get("isAllDay")),
        "location": (e.get("location") or {}).get("displayName") or "",
        "organizer": ((e.get("organizer") or {}).get("emailAddress") or {}).get("name") or "",
        "online": bool(e.get("isOnlineMeeting")),
    }


async def events(days_ahead: int = 7, days_back: int = 0) -> list[dict]:
    _require()
    now = datetime.now().astimezone()
    start = (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = now.replace(hour=23, minute=59, second=59, microsecond=0) + timedelta(days=days_ahead)
    data = await graph("GET", "/me/calendarView", params={
        "startDateTime": _utc(start), "endDateTime": _utc(end), "$orderby": "start/dateTime", "$top": "100",
        "$select": "subject,start,end,isAllDay,location,organizer,isOnlineMeeting"},
        headers={"Prefer": 'outlook.timezone="UTC"'})
    return [event_to_row(e) for e in data.get("value", [])]


def format_events(rows: list[dict]) -> str:
    if not rows:
        return "No events in that range."
    out, day = [], None
    for r in rows:
        d = r["start"].strftime("%A %d %b")
        if d != day:
            out.append(f"\n{d}")
            day = d
        when = "all day" if r["all_day"] else f"{r['start']:%H:%M}–{r['end']:%H:%M}"
        extra = " · ".join(x for x in (r["location"], "online" if r["online"] else "", r["organizer"] and f"by {r['organizer']}") if x)
        out.append(f"- {when}  {r['subject']}" + (f"  ({extra})" if extra else ""))
    return "\n".join(out).strip()


async def add_event(subject: str, start: str, end: str | None = None, location: str = "") -> str:
    _require()
    s = datetime.fromisoformat(start.strip().replace(" ", "T"))
    e = datetime.fromisoformat(end.strip().replace(" ", "T")) if end else s + timedelta(hours=1)
    if e <= s:
        raise ValueError("End must be after start.")
    body = {"subject": subject, "start": {"dateTime": _utc(s), "timeZone": "UTC"},
            "end": {"dateTime": _utc(e), "timeZone": "UTC"}}
    if location:
        body["location"] = {"displayName": location}
    await graph("POST", "/me/events", json_body=body)
    return f"Added to Outlook Calendar: {subject}, {s:%a %d %b %H:%M}–{e:%H:%M}" + (f" at {location}" if location else "")
