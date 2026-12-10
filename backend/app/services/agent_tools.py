"""
services/agent_tools.py – every tool Ultron's agent can call.

TOOLS maps name -> (async function, risk, JSON schema).
risk: "read" runs automatically, "act" runs and is shown, "irreversible" waits for user approval.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import webbrowser
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Awaitable, Callable

import aiohttp

from app.config import settings
from app.core.ollama_client import ollama
from app.core.security import assert_command_safe, assert_path_allowed
from app.services.memory_manager import memory_manager

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build", ".next", ".turbo",
             "target", ".idea", ".vscode", "coverage", ".pytest_cache", ".mypy_cache", "out", ".gradle", "bin", "obj"}
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".kt", ".go", ".rs", ".c", ".cpp", ".cs", ".rb", ".php",
            ".swift", ".dart", ".html", ".css", ".scss", ".vue", ".svelte", ".sql", ".ipynb", ".sh", ".md"}


# ── Web ──────────────────────────────────────────────────────────────────────

async def _ollama_cloud(path: str, body: dict) -> dict:
    async with aiohttp.ClientSession(headers=ollama.headers) as s:
        async with s.post(f"https://ollama.com{path}", json=body, timeout=aiohttp.ClientTimeout(total=30)) as r:
            if r.status >= 400:
                raise RuntimeError(f"{path} failed ({r.status}): {(await r.text())[:200]}")
            return await r.json(content_type=None)  # body is JSON but served as text/html


async def web_search(query: str, max_results: str = "5") -> str:
    data = await _ollama_cloud("/api/web_search", {"query": query, "max_results": min(int(max_results), 8)})
    return "\n\n".join(f"## {r['title']}\n{r['url']}\n{r['content'][:800]}" for r in data.get("results", [])) or "No results."


async def web_fetch(url: str) -> str:
    data = await _ollama_cloud("/api/web_fetch", {"url": url})
    return f"# {data.get('title', '')}\n{data.get('content', '')}"


async def open_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opened {url} in the default browser."


# ── Desktop (reuses the existing executor) ───────────────────────────────────

async def _legacy(action: str, **args) -> str:
    from autonomous.executor import execute_plan
    return str(await execute_plan({"action": action, "args": args}))


async def open_app(app_name: str) -> str:
    return await _legacy("open_app", app_name=app_name)


async def type_text(text: str) -> str:
    return await _legacy("type_text", text=text)


async def press_key(combo: str) -> str:
    return await _legacy("press_key", combo=combo)


async def read_screen() -> str:
    return await _legacy("vision_describe_screen")


# ── Files & commands ─────────────────────────────────────────────────────────

async def list_files(path: str) -> str:
    p = assert_path_allowed(path)
    if not p.is_dir():
        raise ValueError(f"Not a directory: {p}")
    rows = [f"{'[dir] ' if c.is_dir() else ''}{c.name}" for c in sorted(p.iterdir())[:200]]
    return f"{p} ({len(rows)} entries)\n" + "\n".join(rows)


async def read_file(path: str) -> str:
    return assert_path_allowed(path).read_text(encoding="utf-8", errors="replace")


async def write_file(path: str, content: str) -> str:
    p = assert_path_allowed(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} chars to {p}"


async def run_command(command: str, cwd: str | None = None) -> str:
    assert_command_safe(command)
    # Every command is user-approved, so any existing folder is fine as cwd.
    workdir = cwd if cwd and Path(cwd).is_dir() else settings.ALLOWED_WORKSPACE_ROOTS[0]
    r = await asyncio.to_thread(subprocess.run, command, shell=True, cwd=workdir,
                                capture_output=True, text=True, timeout=120, errors="replace")
    return f"exit {r.returncode}\n{r.stdout}\n{r.stderr}".strip()


# ── Projects (read-only) ─────────────────────────────────────────────────────

def _git(repo: Path, *args: str) -> str:
    """Fixed, read-only git invocations only (no user-supplied args reach the shell)."""
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=15, errors="replace")
        return r.stdout.strip()
    except Exception:
        return ""


def _walk(root: Path, limit: int = 20000):
    n = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in filenames:
            n += 1
            if n > limit:
                return
            yield Path(dirpath) / f


def _repo_summary(repo: Path) -> dict:
    exts = Counter(f.suffix.lower() for f in _walk(repo) if f.suffix.lower() in CODE_EXT)
    readme = next((repo / n for n in ("README.md", "readme.md", "README.MD", "README") if (repo / n).exists()), None)
    first_line = ""
    if readme:
        first_line = next((ln.strip("# ").strip() for ln in readme.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip() and not ln.lstrip().startswith(("<", "!", "[!"))), "")
    is_git = (repo / ".git").exists()
    return {
        "name": repo.name,
        "git": is_git,
        "last_commit": _git(repo, "log", "-1", "--format=%cs %s") if is_git else "",
        "uncommitted_files": len(_git(repo, "status", "--porcelain").splitlines()) if is_git else None,
        "top_languages": dict(exts.most_common(4)),
        "readme": first_line[:120],
    }


def _project_overview(path: str) -> str:
    root = assert_path_allowed(path)
    if not root.is_dir():
        raise ValueError(f"Not a folder: {root}")
    markers = (".git", "package.json", "requirements.txt", "pyproject.toml", "pom.xml", "README.md")
    children = [d for d in root.iterdir() if d.is_dir() and not d.name.startswith(".")]
    # A folder holding several projects (even if it has its own .git) gets the one-line-per-project view.
    if sum(any((d / m).exists() for m in markers) for d in children) >= 2:
        rows = [_repo_summary(d) for d in sorted(root.iterdir()) if d.is_dir() and not d.name.startswith(".")]
        rows.sort(key=lambda r: r["last_commit"] or "", reverse=True)
        return f"{root} — {len(rows)} projects (most recently committed first)\n" + "\n".join(json.dumps(r) for r in rows)

    s = _repo_summary(root)
    out = [f"# {root.name}", json.dumps(s)]
    readme = next((root / n for n in ("README.md", "readme.md") if (root / n).exists()), None)
    if readme:
        out.append("## README (start)\n" + readme.read_text(encoding="utf-8", errors="replace")[:1500])
    for manifest in ("package.json", "requirements.txt", "pyproject.toml", "pom.xml"):
        if (root / manifest).exists():
            text = (root / manifest).read_text(encoding="utf-8", errors="replace")
            if manifest == "package.json":
                try:
                    pj = json.loads(text)
                    text = json.dumps({k: pj.get(k) for k in ("name", "scripts", "dependencies", "devDependencies")})
                except ValueError:
                    pass
            out.append(f"## {manifest}\n{text[:1200]}")
    if s["git"]:
        out.append("## git\nbranch: " + _git(root, "branch", "--show-current"))
        out.append("status:\n" + (_git(root, "status", "--short")[:1500] or "clean"))
        out.append("recent commits:\n" + _git(root, "log", "-8", "--format=%cs %h %s"))
    top = sorted({str(f.relative_to(root)).split(os.sep)[0] for f in _walk(root, 3000)})
    out.append("## top-level\n" + ", ".join(top[:60]))
    return "\n\n".join(out)


async def project_overview(path: str) -> str:
    return await asyncio.to_thread(_project_overview, path)


def _search_code(path: str, query: str) -> str:
    root = assert_path_allowed(path)
    pat = re.compile(re.escape(query), re.IGNORECASE)
    hits = []
    for f in _walk(root):
        if f.suffix.lower() not in CODE_EXT or f.stat().st_size > 1_000_000:
            continue
        try:
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if pat.search(line):
                    hits.append(f"{f.relative_to(root)}:{i}: {line.strip()[:160]}")
                    if len(hits) >= 60:
                        return "\n".join(hits) + "\n(first 60 matches)"
        except OSError:
            continue
    return "\n".join(hits) or f"No matches for {query!r}."


async def search_code(path: str, query: str) -> str:
    return await asyncio.to_thread(_search_code, path, query)


# ── Email (read-only; Gmail + Outlook, see services/email_accounts.py) ────────

async def email_search(query: str = "", unread_only: str = "false", days: str = "7", limit: str = "20", inbox: str = "all") -> str:
    from app.services import email_accounts
    return await email_accounts.search(query, str(unread_only).lower() == "true", max(1, int(days)),
                                       min(max(1, int(limit)), 50), inbox)


async def email_read(id: str) -> str:
    from app.services import email_accounts
    return await email_accounts.read(str(id))


# ── Tasks & calendar ─────────────────────────────────────────────────────────

def _fmt_todo(t: dict) -> str:
    due = f" · due {t['due'].replace('T', ' ')}" if t.get("due") else ""
    pri = " · HIGH" if t.get("priority") == "high" else ""
    sync = " · synced to Microsoft To Do" if t.get("ms_id") else ""
    return f"#{t['id']} [{t.get('bucket', '')}] {t['title']}{due}{pri}{sync}"


async def todo_list(which: str = "open") -> str:
    from app.services import todos
    rows = await todos.list_todos(include_done=which in ("all", "done"))
    want = {"open": None, "all": None, "today": {"today", "overdue"}, "overdue": {"overdue"},
            "upcoming": {"upcoming"}, "done": {"done"}}.get(which.lower())
    rows = [r for r in rows if want is None or r["bucket"] in want]
    return "\n".join(_fmt_todo(r) for r in rows) or "No tasks."


async def todo_add(title: str, due: str = "", priority: str = "normal") -> str:
    from app.services import todos
    t = await todos.add(title, due or None, priority)
    return "Added " + _fmt_todo(await todos.get(t["id"]))


async def todo_complete(id: str) -> str:
    from app.services import todos
    t = await todos.set_done(int(str(id).lstrip("#")))
    return f"Completed #{t['id']}: {t['title']}"


async def todo_delete(id: str) -> str:
    from app.services import todos
    t = await todos.delete(int(str(id).lstrip("#")))
    return f"Deleted #{t['id']}: {t['title']}"


async def calendar_events(days_ahead: str = "7", days_back: str = "0") -> str:
    from app.services import outlook_calendar as cal
    return cal.format_events(await cal.events(int(days_ahead), int(days_back)))


async def calendar_add_event(subject: str, start: str, end: str = "", location: str = "") -> str:
    from app.services import outlook_calendar as cal
    return await cal.add_event(subject, start, end or None, location)


# ── Memory & automation ──────────────────────────────────────────────────────

async def remember(key: str, value: str) -> str:
    await memory_manager.save_memory(key.strip(), value.strip())
    return f"Remembered {key} = {value}"


async def schedule_task(task: str, when: str) -> str:
    from app.services.scheduler import create_schedule, parse_when  # local import: scheduler imports the agent
    kind, at, every = parse_when(when)
    s = await create_schedule(task, kind, at, every)
    return f"Scheduled #{s['id']}: {task!r} ({when}). Manage it on the Automations page."


# ── Registry ─────────────────────────────────────────────────────────────────

def _fn(name: str, desc: str, props: dict[str, str], required: list[str] | None = None) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object",
                       "properties": {k: {"type": "string", "description": d} for k, d in props.items()},
                       "required": required if required is not None else list(props)}}}


TOOLS: dict[str, tuple[Callable[..., Awaitable[str]], str, dict]] = {
    # read
    "web_search": (web_search, "read", _fn("web_search", "Search the web for current information.", {"query": "search query"})),
    "web_fetch": (web_fetch, "read", _fn("web_fetch", "Fetch and read the text of a web page.", {"url": "full URL"})),
    "read_screen": (read_screen, "read", _fn("read_screen", "Describe what is currently visible on the user's screen.", {})),
    "list_files": (list_files, "read", _fn("list_files", "List a folder's contents.", {"path": "absolute folder path"})),
    "read_file": (read_file, "read", _fn("read_file", "Read a text file.", {"path": "absolute file path"})),
    "project_overview": (project_overview, "read", _fn(
        "project_overview",
        "Analyze a code project (README, stack, dependencies, git status, recent commits). "
        "Given a folder of projects, summarizes every project in it (languages, last commit, uncommitted changes).",
        {"path": "absolute path to a project or to a folder of projects"})),
    "search_code": (search_code, "read", _fn("search_code", "Case-insensitive text search across a project's source files.",
                                             {"path": "absolute project path", "query": "text to find"})),
    "email_search": (email_search, "read", _fn(
        "email_search", "List emails across the user's connected inboxes (Gmail and/or Outlook), newest first, read-only. "
        "Returns id, inbox, unread flag, date, sender, subject and a preview.",
        {"query": "optional search words, e.g. 'interview' or 'from:linkedin'", "unread_only": "'true' or 'false'",
         "days": "look back this many days (default 7)", "limit": "max emails per inbox (default 20)",
         "inbox": "'all' (default), 'gmail' or 'outlook'"}, [])),
    "email_read": (email_read, "read", _fn("email_read", "Read one email's full text by its id from email_search (e.g. 'gmail:123').", {"id": "email id"})),
    "todo_list": (todo_list, "read", _fn("todo_list", "List the user's to-do tasks.",
                                         {"which": "'open' (default), 'today' (due today + overdue), 'overdue', 'upcoming', 'done' or 'all'"}, [])),
    "calendar_events": (calendar_events, "read", _fn(
        "calendar_events", "List Outlook Calendar events in local time.",
        {"days_ahead": "days ahead including today (default 7; 0 = today only)", "days_back": "days back (default 0)"}, [])),
    # act
    "todo_add": (todo_add, "act", _fn("todo_add", "Add a task to the user's to-do list (also syncs to Microsoft To Do when connected).",
                                      {"title": "short task title", "due": "optional local due time: 'YYYY-MM-DD' or 'YYYY-MM-DDTHH:MM'",
                                       "priority": "'low', 'normal' (default) or 'high'"}, ["title"])),
    "todo_complete": (todo_complete, "act", _fn("todo_complete", "Mark a task done by its id (from todo_list).", {"id": "task id, e.g. 3"})),
    "open_url": (open_url, "act", _fn("open_url", "Open a URL in the user's browser (e.g. a YouTube search, a site).", {"url": "URL"})),
    "open_app": (open_app, "act", _fn("open_app", "Open a desktop application by name (notepad, code, chrome, calculator, spotify…).", {"app_name": "app name"})),
    "type_text": (type_text, "act", _fn("type_text", "Type text into the focused window.", {"text": "text to type"})),
    "press_key": (press_key, "act", _fn("press_key", "Press a key or combo, e.g. 'enter', 'ctrl+s'.", {"combo": "key combo"})),
    "remember": (remember, "act", _fn("remember", "Save a durable fact or preference about the user for future tasks.", {"key": "short key", "value": "value"})),
    "schedule_task": (schedule_task, "act", _fn(
        "schedule_task", "Schedule a task to run automatically in the background, e.g. a daily briefing.",
        {"task": "the instruction to run, written as the user would ask it",
         "when": "'daily HH:MM' (24h) or 'every N minutes'"})),
    # irreversible
    "todo_delete": (todo_delete, "irreversible", _fn("todo_delete", "Delete a task permanently.", {"id": "task id"})),
    "calendar_add_event": (calendar_add_event, "irreversible", _fn(
        "calendar_add_event", "Create an event in the user's Outlook Calendar.",
        {"subject": "event title", "start": "local start 'YYYY-MM-DDTHH:MM'", "end": "optional local end (default +1h)",
         "location": "optional place or link"}, ["subject", "start"])),
    "write_file": (write_file, "irreversible", _fn("write_file", "Create or overwrite a text file.", {"path": "absolute file path", "content": "full file content"})),
    "run_command": (run_command, "irreversible", _fn("run_command", "Run a shell command (Windows cmd) and return its output.",
                                                     {"command": "command line", "cwd": "optional working folder"}, ["command"])),
}
