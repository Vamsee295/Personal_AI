# Ultron — Ground-Truth Analysis & Roadmap to a JARVIS-class Agent

_Written 2026-11-09 after reading all 25 root docs, both sub-READMEs, `jarvis_upgrade.patch`, and checking their claims against the code and git history._

---

## 1. What the project is today

A local-first personal agent: **FastAPI backend** (≈10k LOC Python, 13 routers) + **Next.js UI** (dashboard, chat, control, voice, screen-AI, files, tasks) + **Ollama** (`qwen2.5-coder:7b`) + Playwright / PyAutoGUI / MSS / Tesseract / faster-whisper / Piper. Persistence is SQLite (`ultron.db`, 12 tables).

Sub-agents that exist as code: browser (Playwright), job search + scoring + resume parsing, application prep (with a SAFETY HALT), YouTube, vision/OCR, file organizer, WhatsApp (Selenium + desktop), voice, terminal (blocklist), memory manager.

## 2. The docs vs. reality

Most of the 25 root `.md` files were written by an automated agent (Jules) and describe **intended** behavior as if shipped. Several key claims are false:

| Doc claim | Reality |
|---|---|
| "Unified Orchestrator, `AgentContext`, `brain_manager`" (AGENT_V1_PRODUCTION_CHECKLIST) | `brain_manager` is imported by `autonomous/agent_loop.py` but **never defined anywhere in git history**. |
| Live timeline via `/ws/events` + `POST /api/brain/execute` (FRONTEND_INTEGRATION_REPORT) | **Neither route exists in the backend.** Frontend `useOrchestrator.ts` calls them → 404 / WS fail. Chat, Control, Dashboard, Tasks, Files, Voice all route through it. |
| Event stream powers the timeline | `app/events/stream.py` and `app/api/ws_routes.py` were **deleted** in commit `16bb19b` ("RC1 Stability…"). `agent_loop.py` still imports `app.events.stream` → **ImportError**. |
| Pydantic tool registry `core_tools.py` | Doesn't exist. Tools are a hand-written dict list in `autonomous/planner.py`. |
| Release Candidate, all tests ✅ | Validation ran in CI **with Ollama mocked and no display**. The autonomous loop is never started by `run.py` and can't import. |
| "Semantic memory / similarity search" | Memory is key-value prefs + last-5 rows of task/job history. No embeddings. |
| User profile drives applications | `backend/memory/user_profile.json` is placeholder "Jane Doe", resume at `/home/jules/...`. |

**Net:** individual tools mostly work in isolation (direct REST endpoints, `/api/chat`, `/api/execute`, vision, voice WS). The "autonomous brain" that ties them together is not runnable.

### Other structural issues
- **Three parallel execution paths** doing the same job: `services/agent_service.py`, `services/action_executor.py` (via `executor_routes`), and `autonomous/{brain,planner,executor}.py`. Each has its own tool list and parser.
- **Polling loop**: the autonomous loop OCRs the whole screen + dumps the DOM every tick, even for tasks that don't need it. Slow and burns CPU alongside a local LLM.
- **Doc sprawl**: 25 root markdown files, mostly stale test plans. `jarvis_upgrade.patch` (3.6k lines) is already applied. `backend/.pytest_cache/` and `screen_test.png` are tracked in git.
- `frontend/package.json` is named `vite_react_shadcn_ts` but runs Next; vitest + playwright + 3 lockfiles (npm, pnpm, bun).
- Model is a 7B local model. Good for privacy and cheap steps; not enough reasoning for reliable multi-step, JARVIS-grade autonomy.
- Safety is a terminal blocklist + a string check for "SAFETY HALT". No general permission model.

---

## 3. Target: what "JARVIS-class" actually means

Strip away the movie and it's five properties:

1. **One brain** — every input (voice, chat, hotkey, schedule, event) goes to one agent loop with one tool registry.
2. **Remembers you** — durable facts, preferences, people, projects, and past episodes, recalled by meaning, not by "last 5 rows".
3. **Can act anywhere** — desktop, browser, files, terminal, email, calendar, code, messaging — via a pluggable tool layer.
4. **Always present** — wake word, fast streaming voice, interruptible, a small always-on HUD.
5. **Proactive but safe** — runs scheduled/triggered work, briefs you, and asks before anything irreversible.

---

## 4. Roadmap

Each phase ends with something you can demo. Don't start a phase until the previous demo works on your real machine (not mocked).

### Phase 0 — Make it actually run (1–3 days) ← start here
- Restore `app/events/stream.py` (it's in git: `git show 16bb19b^:backend/app/events/stream.py`).
- Add the routes the frontend already expects: `WS /ws/events` (subscribe to event_stream) and `POST /api/brain/execute` (push `{command, task_id, source}` onto the orchestrator queue).
- Define `brain_manager` (dict of task_id → context: goal, history, done flag) and fix the `think()` signature mismatch.
- Start `run_autonomous_loop()` from the FastAPI `lifespan`, alongside the screen loop.
- Replace Jane Doe with your real profile; move it out of git (`.gitignore`) since it holds personal data.
- Add one real test: import `app.main`, POST `/api/brain/execute` with a stubbed LLM, assert an event arrives on `/ws/events`.
- Housekeeping: move the 25 docs to `docs/archive/`, delete `jarvis_upgrade.patch`, untrack `.pytest_cache` and `screen_test.png`, keep one lockfile.

**Demo:** type "open notepad and type hello" in Chat → watch the timeline stream plan → tool → result.

### Phase 1 — One brain, one tool registry (1 week)
- Single `tools/` registry: each tool = name, JSON schema, function, `risk` level (`read` / `act` / `irreversible`). Generate the Ollama/Claude tool schema from it.
- Delete the two redundant paths (`agent_service`, `action_executor` routing) — keep the functions, route them through the registry.
- Change the loop from "observe everything every tick" to **ReAct on demand**: the model calls `read_screen` / `read_page` only when it needs to.
- Max-steps + loop detection per task; every step emitted as an event.

**Demo:** "Search Wellfound for React internships, score them against my resume, save the top 3" — runs end to end.

### Phase 2 — Real memory (1 week)
Three layers in the same SQLite file:
- **Profile facts** (structured: name, skills, people, preferences) — editable in Settings.
- **Episodic** — every finished task: goal, steps, outcome, a one-paragraph summary.
- **Semantic recall** — embeddings via `ollama pull nomic-embed-text` stored with `sqlite-vec`; top-k relevant memories injected into each plan instead of "last 5".
- **Reflection** after each task: LLM extracts new durable facts → proposes them → you approve in UI (prevents hallucinated memories).

**Demo:** "What did I apply to last week, and which ones haven't replied?" answered from memory.

### Phase 3 — A smarter brain + pluggable tools (1–2 weeks)
- **Model router**: a frontier model for planning/hard reasoning, local Ollama for cheap/private steps (summaries, classification, embeddings), automatic fallback to local when offline. **Decision needed** (see §6).
- **MCP client**: let Ultron load MCP servers (filesystem, GitHub, Gmail, Calendar, Notion, browser). This replaces writing a custom integration per app and is the single biggest capability multiplier.
- Swap Tesseract-only vision for a VLM (`qwen2.5-vl` locally, or the frontier model) for "what's on my screen / click the blue button".

**Demo:** "Read my unread email, draft replies to anything from recruiters, and put interviews on my calendar" (drafts only, you approve).

### Phase 4 — Presence (1–2 weeks)
- Local wake word with **openWakeWord** ("Hey Ultron") — drops the Picovoice key dependency.
- Streaming STT (faster-whisper with VAD) → streaming LLM → streaming Piper TTS, with **barge-in** (talking interrupts it). Target < 1.5 s to first spoken word.
- Global hotkey + small always-on-top HUD (reuse `FloatingBubble.tsx`) showing state: listening / thinking / acting / waiting-for-approval.
- Later, optional: wrap the UI in Tauri for a tray app (the TECHNICAL_AUDIT's Rust rewrite is not worth it before Phases 0–3 work).

**Demo:** walk away from the keyboard, "Hey Ultron, what's on my calendar, and play some focus music."

### Phase 5 — Proactive Ultron (ongoing)
- Scheduler + triggers: time (morning briefing), file watcher, new email, calendar event in 10 min, job-board new matches.
- **Permission tiers** enforced by the registry: `read` auto, `act` auto with notification, `irreversible` (send, submit, delete, pay, post) always waits for approval in HUD/voice. Global kill switch.
- Full audit log of every tool call, viewable in the Dashboard.
- Daily self-report: what it did, what it learned, what's waiting on you.

**Demo:** at 9 AM it speaks a briefing (calendar, important mail, 3 new job matches, yesterday's open tasks) without being asked.

---

## 5. What to keep vs. drop

| Keep | Drop / defer |
|---|---|
| FastAPI + Next.js UI, SQLite, Playwright browser agent, job/resume/scoring agents, vision module, Piper + faster-whisper, SAFETY HALT concept, structured JSON logging, retry decorator | Selenium WhatsApp (move to Playwright or MCP), `SpeechRecognition` + `pyttsx3`, Picovoice, the three duplicate executors, Tauri/Rust rewrite (defer), stale root docs |

## 6. Decisions only you can make
1. **Local-only vs. hybrid brain.** The docs treat "no cloud dependencies" as a rule. A 7B local model will cap how smart Ultron gets. Hybrid (frontier model for planning, local for everything else) is the realistic path to JARVIS-level; pure local is the private path.
2. **Desktop app vs. browser tab.** Fine as a web UI through Phase 3; a tray app matters for Phase 4.
3. **Which integrations first** (email, calendar, WhatsApp, GitHub, Notion…) — this decides which MCP servers Phase 3 targets.
