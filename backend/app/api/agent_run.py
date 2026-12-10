"""
api/agent_run.py – Ultron's agent runtime.

Runs execute as background asyncio tasks: closing the browser does not stop them.
Every event is kept in memory while live and saved to SQLite, so any client can (re)attach.

POST /api/agent/run                 {message, history?} -> {run_id}
GET  /api/agent/runs                ?active=true&limit=
GET  /api/agent/runs/{id}           full run with events
GET  /api/agent/runs/{id}/stream    SSE: replays past events, then tails live ones
POST /api/agent/runs/{id}/cancel
POST /api/agent/approve             {run_id, call_id, approved}
GET  /api/agent/tools
GET/POST/PATCH/DELETE /api/agent/schedules

Events: run | reasoning | tool_call | approval | tool_result | message | error | done
"""

from __future__ import annotations

import asyncio
import json
import platform
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import aiosqlite
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.config import settings
from app.core.ollama_client import ollama
from app.database.db import DB_PATH, log_task_history
from app.services import scheduler
from app.services.agent_tools import TOOLS
from app.services.memory_manager import memory_manager
from app.utils.logger import get_logger

logger = get_logger("agent_run")
router = APIRouter(prefix="/api/agent", tags=["Agent"])

MAX_STEPS = 15
APPROVAL_TIMEOUT_S = 30 * 60  # background runs may wait a while for you
OUTPUT_LIMIT = 6000           # chars of tool output fed back to the model

RUNS_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_runs (
    id       TEXT PRIMARY KEY,
    prompt   TEXT NOT NULL,
    source   TEXT NOT NULL,
    status   TEXT NOT NULL,      -- running | waiting | done | error | cancelled | interrupted
    answer   TEXT,
    events   TEXT NOT NULL,      -- JSON list
    created  TEXT NOT NULL,
    finished TEXT
);
"""


class Run:
    def __init__(self, prompt: str, source: str):
        self.id = uuid.uuid4().hex[:12]
        self.prompt, self.source = prompt, source
        self.status = "running"
        self.answer = ""
        self.events: list[dict] = []
        self.created = datetime.now().isoformat(timespec="seconds")
        self.cond = asyncio.Condition()
        self.task: asyncio.Task | None = None
        self.pending: dict[str, asyncio.Future] = {}

    @property
    def finished(self) -> bool:
        return self.status not in ("running", "waiting")

    async def emit(self, event: dict) -> None:
        async with self.cond:
            self.events.append(event)
            self.cond.notify_all()

    def row(self) -> dict:
        return {"id": self.id, "prompt": self.prompt, "source": self.source, "status": self.status,
                "answer": self.answer, "created": self.created}


_TOAST_PS = (
    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
    "$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
    "$t = $x.GetElementsByTagName('text'); $t.Item(0).AppendChild($x.CreateTextNode($env:UT)) > $null;"
    "$t.Item(1).AppendChild($x.CreateTextNode($env:UB)) > $null;"
    "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
    r"'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe').Show("
    "[Windows.UI.Notifications.ToastNotification]::new($x))"
)


def notify(title: str, body: str) -> None:
    """Windows toast, so background work reaches you with no tab open. Text goes via env vars (no injection)."""
    if platform.system() != "Windows":
        return
    import os
    import subprocess
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", _TOAST_PS],
                         env={**os.environ, "UT": title[:80], "UB": body[:200]},
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        logger.warning("Toast failed: %s", exc)


# ponytail: live runs in a process-local dict; fine for one user / one backend process.
RUNS: dict[str, Run] = {}


async def _db(sql: str, args: tuple = ()) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(sql, args)
        rows = [dict(r) for r in await cur.fetchall()]
        await db.commit()
        return rows


async def _save(run: Run) -> None:
    await _db(
        "INSERT OR REPLACE INTO agent_runs (id, prompt, source, status, answer, events, created, finished) VALUES (?,?,?,?,?,?,?,?)",
        (run.id, run.prompt, run.source, run.status, run.answer, json.dumps(run.events), run.created,
         datetime.now().isoformat(timespec="seconds") if run.finished else None))


async def init_runs() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(RUNS_SCHEMA)
        # A restart kills in-flight runs; say so instead of leaving them "running" forever.
        await db.execute("UPDATE agent_runs SET status='interrupted' WHERE status IN ('running','waiting')")
        await db.commit()


# ── Personalization ──────────────────────────────────────────────────────────

async def _system_prompt() -> str:
    profile = memory_manager.load_user_profile()
    prefs = await memory_manager.search_memory()
    # Only task titles: full past answers made the model replay stale results instead of calling tools.
    recent = [t.get("task", "")[:120] for t in await memory_manager.get_recent_task_history(limit=5)]
    name = (profile.get("name") or "the user").split()[0]
    from app.services.email_accounts import connected_inboxes
    inboxes = connected_inboxes()
    email_note = (f"Connected inboxes (read-only): {', '.join(inboxes)}." if inboxes
                  else "No inbox is connected yet (email tools will say how to connect one).")
    return f"""You are Ultron, {name}'s personal AI agent. You get real work done on their computer, their projects, their email and the web.

Now: {datetime.now():%A %d %B %Y, %H:%M}. OS: {platform.system()} {platform.release()}. Home: {Path.home()}.
Workspace folders you may read/write: {", ".join(settings.ALLOWED_WORKSPACE_ROOTS)}.
{name}'s code projects live in {settings.ALLOWED_WORKSPACE_ROOTS[0]}. {email_note}

About {name}: {json.dumps(profile)}
Their preferences: {json.dumps(prefs)}
Recently asked (context only): {json.dumps(recent)}

How you work:
- Always fetch live data with tools (email, projects, web, files) — never answer those from memory or earlier answers.
- Act, don't describe. Use tools to do the task, then report results clearly and concisely (bullets or a small table when it helps).
- For project questions use project_overview (a folder of projects gives a summary of all of them) and search_code.
- For email, use email_search (it covers every connected inbox) then email_read on the ones that matter.
  You can only read mail: never claim to have sent, deleted or marked anything.
- For an email brief: skip promotions and automated noise; group the rest into Urgent, Needs a reply,
  Jobs & recruiters, and Updates. One line per email: sender, what it is, what {name} should do. Say which inbox.
- Use web_search for anything current; cite source URLs.
- To-dos: use todo_add / todo_list / todo_complete. Convert relative dates ("Friday 6pm") to local ISO using today's date above.
  Reminders fire automatically at the due time. For "what's on today", combine todo_list('today') with calendar_events('0').
- Calendar (Outlook): calendar_events to read; calendar_add_event to create (it asks {name} first).
- When {name} asks for something recurring ("every morning", "daily", "every hour"), use schedule_task.
- When {name} states a lasting preference or fact about themselves, call `remember`.
- Commands and file writes pause for {name}'s approval automatically; just call the tool.
- If a tool fails, try another approach once, then explain plainly."""


# ── Execution ────────────────────────────────────────────────────────────────

async def _execute(run: Run, history: list[dict[str, str]]) -> None:
    await run.emit({"type": "run", "run_id": run.id, "model": settings.DEFAULT_MODEL, "source": run.source})
    messages = [{"role": "system", "content": await _system_prompt()}]
    messages += [m for m in history if m.get("role") in ("user", "assistant") and m.get("content")][-12:]
    messages.append({"role": "user", "content": run.prompt})
    schemas = [t[2] for t in TOOLS.values()]

    try:
        for _ in range(MAX_STEPS):
            reply = await ollama.chat(messages=messages, model=settings.DEFAULT_MODEL, tools=schemas)
            if reply.get("thinking"):
                await run.emit({"type": "reasoning", "text": reply["thinking"]})
            calls = reply.get("tool_calls") or []
            messages.append({"role": "assistant", "content": reply.get("content", ""), "tool_calls": calls})
            if not calls:
                run.answer = reply.get("content", "").strip()
                await run.emit({"type": "message", "content": run.answer})
                run.status = "done"
                break

            for call in calls:
                fn = call.get("function", {})
                name, args = fn.get("name", ""), fn.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args or "{}")
                call_id = call.get("id") or uuid.uuid4().hex[:8]
                tool = TOOLS.get(name)
                risk = tool[1] if tool else "read"
                await run.emit({"type": "tool_call", "id": call_id, "name": name, "args": args, "risk": risk})

                if not tool:
                    ok, out = False, f"Unknown tool {name}"
                else:
                    approved = True
                    if risk == "irreversible":
                        fut = asyncio.get_running_loop().create_future()
                        run.pending[call_id] = fut
                        run.status = "waiting"
                        await run.emit({"type": "approval", "id": call_id, "name": name, "args": args})
                        await _save(run)
                        notify("Ultron needs your approval", f"{name}: {str(next(iter(args.values()), ''))[:120]}")
                        try:
                            approved = await asyncio.wait_for(fut, APPROVAL_TIMEOUT_S)
                        except asyncio.TimeoutError:
                            approved = False
                        finally:
                            run.pending.pop(call_id, None)
                            run.status = "running"
                    if not approved:
                        ok, out = False, "The user declined this action. Do not retry it; continue or explain."
                    else:
                        try:
                            ok, out = True, await tool[0](**args)
                        except Exception as exc:  # tool errors go back to the model, not the user
                            ok, out = False, f"{type(exc).__name__}: {exc}"
                await run.emit({"type": "tool_result", "id": call_id, "ok": ok, "output": out[:1500]})
                messages.append({"role": "tool", "tool_name": name, "content": out[:OUTPUT_LIMIT]})
        else:
            run.answer = "I hit my step limit before finishing. Ask me to continue."
            await run.emit({"type": "message", "content": run.answer})
            run.status = "done"
    except asyncio.CancelledError:
        run.status = "cancelled"
        await run.emit({"type": "error", "message": "Stopped."})
    except Exception as exc:
        logger.error("Agent run %s failed: %s", run.id, exc)
        run.status = "error"
        await run.emit({"type": "error", "message": str(exc)})
    finally:
        if not run.finished:
            run.status = "error"
        await run.emit({"type": "done", "status": run.status})
        if run.source != "you":  # you started it yourself, you're watching; background runs get a toast
            notify(f"Ultron finished: {run.prompt[:60]}", run.answer[:200] or run.status)
        try:
            await _save(run)
            if run.answer:
                await log_task_history(run.prompt[:500], run.answer[:1000])
        finally:
            RUNS.pop(run.id, None)


async def start_run(prompt: str, history: list[dict[str, str]], source: str = "you") -> Run:
    run = Run(prompt, source)
    RUNS[run.id] = run
    await _save(run)
    run.task = asyncio.create_task(_execute(run, history))
    return run


async def _tail(run_id: str):
    run = RUNS.get(run_id)
    if not run:  # finished: replay from the database
        rows = await _db("SELECT events FROM agent_runs WHERE id=?", (run_id,))
        for e in json.loads(rows[0]["events"]) if rows else [{"type": "error", "message": "Unknown run"}, {"type": "done"}]:
            yield f"data: {json.dumps(e)}\n\n"
        return
    i = 0
    while True:
        async with run.cond:
            await run.cond.wait_for(lambda: len(run.events) > i)
            batch = run.events[i:]
        for e in batch:
            yield f"data: {json.dumps(e)}\n\n"
        i += len(batch)
        if batch[-1]["type"] == "done":
            return


# ── Routes ───────────────────────────────────────────────────────────────────

class RunRequest(BaseModel):
    message: str
    history: list[dict[str, str]] = []


class ApproveRequest(BaseModel):
    run_id: str
    call_id: str
    approved: bool


class ScheduleRequest(BaseModel):
    task: str
    when: str


@router.post("/run")
async def run(req: RunRequest):
    if not req.message.strip():
        raise HTTPException(400, "Empty message")
    r = await start_run(req.message.strip(), req.history)
    return {"run_id": r.id}


@router.get("/runs")
async def list_runs(active: bool = False, limit: int = 50):
    live = [r.row() for r in RUNS.values()]
    if active:
        return {"runs": live}
    past = await _db("SELECT id, prompt, source, status, answer, created, finished FROM agent_runs "
                     "ORDER BY created DESC LIMIT ?", (limit,))
    live_ids = {r["id"] for r in live}
    return {"runs": live + [p for p in past if p["id"] not in live_ids]}


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    if run_id in RUNS:
        r = RUNS[run_id]
        return {**r.row(), "events": r.events}
    rows = await _db("SELECT * FROM agent_runs WHERE id=?", (run_id,))
    if not rows:
        raise HTTPException(404, "Unknown run")
    return {**rows[0], "events": json.loads(rows[0]["events"])}


@router.get("/runs/{run_id}/stream")
async def stream(run_id: str):
    return StreamingResponse(_tail(run_id), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.post("/runs/{run_id}/cancel")
async def cancel(run_id: str):
    r = RUNS.get(run_id)
    if not r or not r.task:
        raise HTTPException(404, "No live run with that id")
    r.task.cancel()
    return {"ok": True}


@router.post("/approve")
async def approve(req: ApproveRequest):
    r = RUNS.get(req.run_id)
    fut = r.pending.get(req.call_id) if r else None
    if not fut or fut.done():
        raise HTTPException(404, "No pending approval with that id")
    fut.set_result(req.approved)
    return {"ok": True}


@router.get("/tools")
async def tools():
    return {"tools": [{"name": n, "risk": r, "description": s["function"]["description"]} for n, (_, r, s) in TOOLS.items()]}


@router.get("/schedules")
async def get_schedules():
    return {"schedules": await scheduler.list_schedules()}


@router.post("/schedules")
async def add_schedule(req: ScheduleRequest):
    try:
        kind, at, every = scheduler.parse_when(req.when)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not req.task.strip():
        raise HTTPException(400, "Task is empty")
    return await scheduler.create_schedule(req.task, kind, at, every)


@router.patch("/schedules/{sid}")
async def toggle_schedule(sid: int, enabled: bool):
    await scheduler.set_enabled(sid, enabled)
    return {"ok": True}


@router.delete("/schedules/{sid}")
async def remove_schedule(sid: int):
    await scheduler.delete_schedule(sid)
    return {"ok": True}


@router.post("/schedules/{sid}/run")
async def run_schedule_now(sid: int):
    s = next((x for x in await scheduler.list_schedules() if x["id"] == sid), None)
    if not s:
        raise HTTPException(404, "Unknown schedule")
    r = await start_run(s["task"], [], source=f"schedule #{sid}")
    return {"run_id": r.id}
