"""
api/planner_routes.py – to-do list and calendar for the UI.

GET    /api/todos?include_done=      POST /api/todos {title, due?, priority?}
PATCH  /api/todos/{id} {done?|title?|due?|priority?}   DELETE /api/todos/{id}
GET    /api/calendar?days=7          -> {connected, needs_reconnect, events}
"""

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import outlook_calendar, todos
from app.services.email_accounts import outlook_status

router = APIRouter(prefix="/api", tags=["Planner"])


class TodoIn(BaseModel):
    title: str
    due: Optional[str] = None
    priority: str = "normal"


class TodoPatch(BaseModel):
    done: Optional[bool] = None
    title: Optional[str] = None
    due: Optional[str] = "__keep__"
    priority: Optional[str] = None


@router.get("/todos")
async def list_todos(include_done: bool = False):
    return {"todos": await todos.list_todos(include_done)}


@router.post("/todos")
async def add_todo(t: TodoIn):
    try:
        return await todos.add(t.title, t.due, t.priority)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.patch("/todos/{tid}")
async def patch_todo(tid: int, p: TodoPatch):
    try:
        if p.done is not None:
            await todos.set_done(tid, p.done)
        if p.title or p.priority or p.due != "__keep__":
            await todos.update(tid, p.title, p.due, p.priority)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@router.delete("/todos/{tid}")
async def delete_todo(tid: int):
    try:
        await todos.delete(tid)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return {"ok": True}


@router.get("/calendar")
async def calendar(days: int = 7):
    s = outlook_status()
    if not outlook_calendar.connected():
        return {"connected": False, "needs_reconnect": bool(s.get("connected")), "events": []}
    try:
        rows = await outlook_calendar.events(days)
    except RuntimeError as e:
        raise HTTPException(502, str(e))
    return {"connected": True, "needs_reconnect": False, "events": [
        {**r, "start": r["start"].isoformat(), "end": r["end"].isoformat()} for r in rows]}
