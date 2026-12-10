"""
services/todos.py – Ultron's built-in to-do list (SQLite), with optional Microsoft To Do sync.

Due times are local, stored as ISO 'YYYY-MM-DDTHH:MM' (or 'YYYY-MM-DD' for all-day).
The scheduler loop calls `due_reminders()` to toast tasks when they come due.
"""

from __future__ import annotations

from datetime import datetime, timezone

import aiosqlite

from app.database.db import DB_PATH
from app.utils.logger import get_logger

logger = get_logger("todos")

SCHEMA = """
CREATE TABLE IF NOT EXISTS todos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    notes     TEXT NOT NULL DEFAULT '',
    due       TEXT,
    priority  TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low','normal','high')),
    done      INTEGER NOT NULL DEFAULT 0,
    reminded  INTEGER NOT NULL DEFAULT 0,
    ms_id     TEXT,                -- Microsoft To Do task id when synced
    created   TEXT NOT NULL,
    done_at   TEXT
);
"""


def parse_due(due: str | None) -> str | None:
    """Accept 'YYYY-MM-DD' or 'YYYY-MM-DD HH:MM' / ISO; return normalized ISO or None."""
    if not due or not str(due).strip():
        return None
    d = str(due).strip().replace(" ", "T")
    try:
        dt = datetime.fromisoformat(d)
    except ValueError:
        raise ValueError(f"Due must look like 2026-11-14 or 2026-11-14T18:00, got {due!r}")
    return dt.strftime("%Y-%m-%d") if len(d) == 10 else dt.strftime("%Y-%m-%dT%H:%M")


def due_moment(due: str) -> datetime:
    """All-day tasks are 'due' at 09:00 for reminders."""
    return datetime.fromisoformat(due + "T09:00" if len(due) == 10 else due)


def bucket(t: dict, now: datetime) -> str:
    if t["done"]:
        return "done"
    if not t["due"]:
        return "someday"
    d = due_moment(t["due"])
    if d.date() < now.date() or (len(t["due"]) > 10 and d < now):
        return "overdue"
    return "today" if d.date() == now.date() else "upcoming"


async def _rows(sql: str, args: tuple = ()) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(sql, args)
        rows = [dict(r) for r in await cur.fetchall()]
        await db.commit()
        return rows


async def init() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()


async def list_todos(include_done: bool = False) -> list[dict]:
    where = "" if include_done else "WHERE done = 0"
    rows = await _rows(f"SELECT * FROM todos {where} ORDER BY done, due IS NULL, due, "
                       "CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, id")
    now = datetime.now()
    return [{**r, "bucket": bucket(r, now)} for r in rows]


async def get(tid: int) -> dict | None:
    rows = await _rows("SELECT * FROM todos WHERE id=?", (tid,))
    return rows[0] if rows else None


async def add(title: str, due: str | None = None, priority: str = "normal", notes: str = "") -> dict:
    if not title.strip():
        raise ValueError("Title is empty")
    priority = priority if priority in ("low", "normal", "high") else "normal"
    row = (await _rows("INSERT INTO todos (title, notes, due, priority, created) VALUES (?,?,?,?,?) RETURNING *",
                       (title.strip(), notes, parse_due(due), priority, datetime.now().isoformat(timespec="seconds"))))[0]
    await _sync_add(row)
    return row


async def set_done(tid: int, done: bool = True) -> dict:
    t = await get(tid)
    if not t:
        raise ValueError(f"No task #{tid}")
    await _rows("UPDATE todos SET done=?, done_at=? WHERE id=?",
                (int(done), datetime.now().isoformat(timespec="seconds") if done else None, tid))
    await _sync_status(t, done)
    return {**t, "done": int(done)}


async def update(tid: int, title: str | None = None, due: str | None = "__keep__", priority: str | None = None) -> None:
    t = await get(tid)
    if not t:
        raise ValueError(f"No task #{tid}")
    await _rows("UPDATE todos SET title=?, due=?, priority=?, reminded=0 WHERE id=?",
                (title.strip() if title else t["title"], t["due"] if due == "__keep__" else parse_due(due),
                 priority or t["priority"], tid))


async def delete(tid: int) -> dict:
    t = await get(tid)
    if not t:
        raise ValueError(f"No task #{tid}")
    await _rows("DELETE FROM todos WHERE id=?", (tid,))
    return t


async def due_reminders(now: datetime | None = None) -> list[dict]:
    """Tasks that just came due and haven't been reminded; marks them reminded."""
    now = now or datetime.now()
    out = []
    for t in await _rows("SELECT * FROM todos WHERE done=0 AND reminded=0 AND due IS NOT NULL"):
        if due_moment(t["due"]) <= now:
            await _rows("UPDATE todos SET reminded=1 WHERE id=?", (t["id"],))
            out.append(t)
    return out


# ── Microsoft To Do sync (best effort: local list is the source of truth) ─────

async def _ms_list_id() -> str | None:
    from app.services.email_accounts import graph, outlook_status
    if not outlook_status().get("calendar"):  # same reconnect grants Tasks.ReadWrite
        return None
    lists = (await graph("GET", "/me/todo/lists")).get("value", [])
    default = next((l for l in lists if l.get("wellknownListName") == "defaultList"), lists[0] if lists else None)
    return default["id"] if default else None


async def _sync_add(row: dict) -> None:
    from app.services.email_accounts import graph
    try:
        list_id = await _ms_list_id()
        if not list_id:
            return
        body: dict = {"title": row["title"], "importance": {"high": "high", "low": "low"}.get(row["priority"], "normal")}
        if row["due"]:
            utc = due_moment(row["due"]).astimezone(timezone.utc)  # naive local -> UTC
            body["dueDateTime"] = {"dateTime": utc.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}
        created = await graph("POST", f"/me/todo/lists/{list_id}/tasks", json_body=body)
        await _rows("UPDATE todos SET ms_id=? WHERE id=?", (f"{list_id}|{created['id']}", row["id"]))
    except Exception as exc:
        logger.warning("Microsoft To Do sync (add) failed: %s", exc)


async def _sync_status(t: dict, done: bool) -> None:
    from app.services.email_accounts import graph
    if not t.get("ms_id"):
        return
    try:
        list_id, task_id = t["ms_id"].split("|", 1)
        await graph("PATCH", f"/me/todo/lists/{list_id}/tasks/{task_id}",
                    json_body={"status": "completed" if done else "notStarted"})
    except Exception as exc:
        logger.warning("Microsoft To Do sync (status) failed: %s", exc)
