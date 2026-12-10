"""Agent runtime checks: approval safety and scheduler timing."""
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api import agent_run  # noqa: E402
from app.services import scheduler  # noqa: E402


def test_declined_command_never_runs(monkeypatch):
    ran = []
    replies = iter([
        {"content": "", "tool_calls": [{"id": "c1", "function": {"name": "run_command", "arguments": {"command": "echo hi"}}}]},
        {"content": "Okay, I won't run it."},
    ])

    async def fake_chat(**_):
        return next(replies)

    async def fake_cmd(**kw):
        ran.append(kw)
        return "ran"

    async def noop(*_, **__):
        return None

    async def fake_prompt():
        return "test"

    monkeypatch.setattr(agent_run.ollama, "chat", fake_chat)
    monkeypatch.setattr(agent_run, "_system_prompt", fake_prompt)
    monkeypatch.setattr(agent_run, "log_task_history", noop)
    monkeypatch.setattr(agent_run, "_save", noop)
    monkeypatch.setitem(agent_run.TOOLS, "run_command", (fake_cmd, "irreversible", agent_run.TOOLS["run_command"][2]))

    async def drive():
        run = await agent_run.start_run("run echo", [])
        events = []
        async for chunk in agent_run._tail(run.id):
            ev = json.loads(chunk[6:])
            events.append(ev)
            if ev["type"] == "approval":  # user clicks "Deny"
                run.pending[ev["id"]].set_result(False)
        return run, events

    run, events = asyncio.run(drive())
    types = [e["type"] for e in events]
    assert ran == [], "declined command must not execute"
    assert "approval" in types and types[-1] == "done"
    result = next(e for e in events if e["type"] == "tool_result")
    assert result["ok"] is False and "declined" in result["output"]
    assert run.status == "done"


def test_schedule_due_logic():
    now = datetime(2026, 11, 9, 9, 30)
    daily = {"enabled": 1, "kind": "daily", "at": "09:00", "every_min": None}
    assert scheduler.is_due({**daily, "last_run": "2026-11-08T09:00:05"}, now)       # not yet today
    assert not scheduler.is_due({**daily, "last_run": "2026-11-09T09:00:05"}, now)   # already ran today
    assert not scheduler.is_due({**daily, "last_run": None}, datetime(2026, 11, 9, 8, 59))  # too early
    assert not scheduler.is_due({**daily, "enabled": 0, "last_run": None}, now)
    every = {"enabled": 1, "kind": "interval", "at": None, "every_min": 60}
    assert scheduler.is_due({**every, "last_run": "2026-11-09T08:29:00"}, now)
    assert not scheduler.is_due({**every, "last_run": "2026-11-09T09:00:00"}, now)
    assert scheduler.parse_when("daily 7:05") == ("daily", "07:05", None)
    assert scheduler.parse_when("every 2 hours") == ("interval", None, 120)
