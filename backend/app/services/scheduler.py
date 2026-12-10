"""
services/scheduler.py – recurring background tasks ("Automations").

A schedule is either daily at HH:MM (local time) or every N minutes.
The loop checks every 30 s and starts an agent run for each due schedule.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timedelta

import aiosqlite

from app.database.db import DB_PATH
from app.utils.logger import get_logger

logger = get_logger("scheduler")

SCHEMA = """
CREATE TABLE IF NOT EXISTS schedules (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    task      TEXT NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN ('daily', 'interval')),
    at        TEXT,              -- 'HH:MM' for daily
    every_min INTEGER,           -- minutes for interval
    enabled   INTEGER NOT NULL DEFAULT 1,
    last_run  TEXT,              -- ISO timestamp
    created   TEXT NOT NULL
);
"""


def parse_when(when: str) -> tuple[str, str | None, int | None]:
    """'daily 09:00' -> ('daily','09:00',None); 'every 30 minutes' -> ('interval',None,30)."""
    w = when.strip().lower()
    if m := re.fullmatch(r"(?:daily|every day)(?: at)? (\d{1,2}):(\d{2})", w):
        h, mi = int(m[1]), int(m[2])
        if h > 23 or mi > 59:
            raise ValueError(f"Bad time in {when!r}")
        return "daily", f"{h:02d}:{mi:02d}", None
    if m := re.fullmatch(r"every (\d+) ?(?:m|min|mins|minute|minutes)", w):
        return "interval", None, max(5, int(m[1]))
    if m := re.fullmatch(r"every (\d+) ?(?:h|hr|hrs|hour|hours)", w):
        return "interval", None, int(m[1]) * 60
    raise ValueError("Use 'daily HH:MM' or 'every N minutes' / 'every N hours'.")


def is_due(s: dict, now: datetime) -> bool:
    if not s["enabled"]:
        return False
    last = datetime.fromisoformat(s["last_run"]) if s["last_run"] else None
    if s["kind"] == "interval":
        return last is None or now - last >= timedelta(minutes=s["every_min"])
    h, m = map(int, s["at"].split(":"))
    today_at = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return now >= today_at and (last is None or last < today_at)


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


async def list_schedules() -> list[dict]:
    return await _rows("SELECT * FROM schedules ORDER BY id")


async def create_schedule(task: str, kind: str, at: str | None, every_min: int | None) -> dict:
    now = datetime.now().isoformat(timespec="seconds")
    # last_run = now: first run happens at the next occurrence, not instantly.
    rows = await _rows(
        "INSERT INTO schedules (task, kind, at, every_min, last_run, created) VALUES (?,?,?,?,?,?) RETURNING *",
        (task.strip(), kind, at, every_min, now, now))
    return rows[0]


async def set_enabled(sid: int, enabled: bool) -> None:
    await _rows("UPDATE schedules SET enabled=? WHERE id=?", (int(enabled), sid))


async def delete_schedule(sid: int) -> None:
    await _rows("DELETE FROM schedules WHERE id=?", (sid,))


async def mark_ran(sid: int) -> None:
    await _rows("UPDATE schedules SET last_run=? WHERE id=?", (datetime.now().isoformat(timespec="seconds"), sid))


async def loop() -> None:
    from app.api.agent_run import notify, start_run  # late import: agent_run imports tools that import us
    from app.services import todos
    await init()
    await todos.init()
    logger.info("Scheduler started.")
    while True:
        try:
            now = datetime.now()
            for s in await list_schedules():
                if is_due(s, now):
                    await mark_ran(s["id"])
                    logger.info("Running schedule #%s: %s", s["id"], s["task"])
                    await start_run(s["task"], [], source=f"schedule #{s['id']}")
            for t in await todos.due_reminders(now):
                notify("Task due (high priority)" if t["priority"] == "high" else "Task due", t["title"])
        except Exception as exc:  # never let one bad row kill the loop
            logger.error("Scheduler tick failed: %s", exc)
        await asyncio.sleep(30)
