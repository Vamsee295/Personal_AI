# Ultron — UI Rebuild, Cleanup & Prior-Art Plan

_2026-11-09. Based on running the app locally, screenshots in `docs/ui-audit/`, and live inspection of vamsee.tech and mimo-music.vercel.app._

---

## 1. Current UI — what running it showed

Ran backend (FastAPI, port 8001) + frontend (Next 16 dev, port 3000). Ollama was **not** running.
Screenshots: `docs/ui-audit/current/00–09`.

| Page | What you see | Reality |
|---|---|---|
| `/` | Shows the **File Manager** page, not a home | Route mix-up |
| `/dashboard` | "Good afternoon, Vamsee", 4 tasks, 3 calls, 18 files, 99% uptime | **Hard-coded mock numbers**, activity list fake |
| `/control` (872 LOC) | Crashes into Next error overlay | **Hydration error**: clock rendered on server ≠ client (`AgentLog`) |
| `/chat` | Chat UI, sends to `/api/chat` | Hangs on "Responding…" forever when Ollama is down — no error, no timeout |
| `/voice` | Mic button + quick commands | Separate pipeline from chat |
| `/tasks`, `/calls` | Task list, call logs (Rahul, Priya…) | **Mock data**; there is no call-handling backend at all |
| `/files` | "Organise now" + fake category stats | Mock stats |
| `/screen-ai` | Capture + AI insight panels | Works against `/api/screen/*` |
| `/settings` | Model card + toggles | Toggles not persisted to backend |
| Global | Floating bubble with error badge | Shows the hydration errors |

**Visual:** generic dark-violet shadcn dashboard (Inter, `#7c50ff` glow). Looks like every AI template. ~45 shadcn `ui/*` files, most unused. Hard-coded `localhost:8000` in `control/index.tsx` (5 places).

**Verdict:** nothing worth porting visually. Keep only the *logic* worth keeping: `useOrchestrator.ts` (WS + execute), `ExecutionTimeline` data shape, `SafetyDialog` behavior, `lib/api.ts` client.

---

## 2. The reference design system (your portfolio + Mimo)

Both sites share one system: **warm paper neo-brutalism**. Screenshots: `docs/ui-audit/reference/`.

### Tokens (extracted live from vamsee.tech CSS)
```css
--paper:  #f5efe6;  /* page bg, with faint dotted grid */
--paper2: #ece3d4;  /* secondary bg */
--card:   #fbf8f2;  /* surfaces */
--ink:    #191614;  /* text, borders, shadows */
--night:  #151311;  /* dark panels / marquee band */
--body:   #191614c7; --mute: #1916148f; --line: #19161424;
--accent: #c8603a;  /* burnt orange */  --accent-d: #a34a28; --accent-l: #f08a5d;
--accent-light: #f6d9cb; --accent-muted: #fbede5;
--gold: #e3a72f; --mint: #7cc9b2; --teal: #2f6f6a;
--bw: 2.5px;                    /* border width */
--sh: 5px 6px 0 var(--ink);     /* hard offset shadow (Mimo player: 4px 5px) */
radius: 16px cards, 4px small controls
```

### Type
| Role | Font | Usage |
|---|---|---|
| Display | **Anton**, uppercase, tight negative tracking | Page titles ("MUSIC THAT MOVES YOU", "THINGS I'VE BUILT") |
| Label / button / nav | **Barlow Condensed** 700, uppercase, +0.08em | Buttons, nav, section kickers |
| Body | **Inter** | Paragraphs, list rows |
| Code / meta | **JetBrains Mono** | `01 / SELECTED WORK`, command input, tool names |
| Handwritten aside | **Caveat**, accent color, slight rotate | "hi, here's what India is playing" — personality notes |

### Signature moves
- Ink-bordered cards with hard offset shadow; key word in title boxed in accent (`INTELLIGENT`, `MOVES`, `BUILT`).
- Dark ink marquee strip of tags between sections.
- Numbered section kickers in mono (`02 / THE CHART`).
- Tilted "sticker" cards and round rotating badge.
- **Mimo app shell**: left sidebar, active item = solid ink pill; **floating bordered player bar pinned to bottom**.

### Dark mode
Neither site has one. Ultron is used all day, so define a dark variant: `--paper → --night #151311`, `--card → #1f1c19`, `--ink → #f5efe6` (borders/shadows invert to paper), accent unchanged. Same system, not a different theme.

---

## 3. New Ultron UI — information architecture

Cut 10 routes to **5**, modeled on Mimo:

```
┌ Sidebar ─────────┐┌ Main ──────────────────────────────────────────┐
│ ULTRON [AI/OS]   ││ hi vamsee — here's your day  (Caveat)           │
│ ■ Home           ││ GOOD EVENING. 3 THINGS NEED YOU.  (Anton)       │
│   Command        ││ [briefing cards] [approvals] [running tasks]    │
│   Memory         ││                                                 │
│   Skills         ││                                                 │
│   Activity       ││                                                 │
│ ─────            ││                                                 │
│   Settings       │└─────────────────────────────────────────────────┘
└──────────────────┘┌ DOCK (Mimo player bar) ─────────────────────────┐
                    │ ◉ mic │ > ask ultron anything…  │ state: idle │ ⏹ │
                    └─────────────────────────────────────────────────┘
```

| Page | Replaces | Content |
|---|---|---|
| **Home** | dashboard, `/` | Briefing (real data only), pending **approvals** (SAFETY HALT queue), running tasks, recent memories |
| **Command** | chat, control, voice | One conversation; each agent turn expands into the live **step timeline** (plan → tool → result), screenshots inline |
| **Memory** | — (new) | Profile facts (editable), learned prefs awaiting approval, episode search |
| **Skills** | screen-ai, files, tasks, calls | Every tool/skill: health dot, risk level (read/act/irreversible), last run, enable toggle |
| **Activity** | AgentLog | Audit log of every tool call, filterable |
| **Settings** | settings | Model/provider, voice, wake word, permissions — persisted to backend |
| **Dock** (global) | FloatingBubble, voice page | Always-visible command line + mic + agent state (listening/thinking/acting/waiting) + stop. This is Ultron's "presence". |

Deleted pages: **Calls** (no backend exists), **Files** & **Tasks** (become skills/commands), **Screen AI** & **Voice** (become skills + dock).

---

## 4. Frontend stack decision

**Recommend: Vite + React 18 + React Router + Tailwind + a handful of Radix primitives**, replacing Next.js.
- It's a local app talking to a local API: no SSR/SEO need; SSR is what causes the `/control` hydration crash.
- Static `dist/` drops straight into Tauri later (Phase 4 tray app).
- `package.json` is already named `vite_react_shadcn_ts`, has vitest — it was a Vite app once.
- Keep only Radix primitives actually used (dialog, dropdown, switch, tooltip, toast/sonner). Delete the other ~40 `ui/*` files.
- One lockfile (npm). Delete `bun.lock`, `bun.lockb`, `pnpm-lock.yaml`.
- One `VITE_API_URL` env, no hard-coded ports.

---

## 5. Prior art — what to borrow (researched)

| Project | What it is | Borrow |
|---|---|---|
| [open-jarvis/OpenJarvis](https://github.com/open-jarvis/openjarvis) | Stanford, Apache-2.0, ~14k★. Python + Rust ext, Ollama, browser GUI + **Tauri** desktop, 8 agents (on-demand/scheduled/continuous), morning digest with TTS, skills via **agentskills.io** standard | "Local by default, cloud when needed" routing; scheduled + continuous agent modes; morning digest; skill format |
| Hermes Agent (Nous Research, MIT) | Popular self-hosted personal agent; **3 memory layers** (session, episodic in SQLite, procedural skills) and **writes its own skills** as it works; reaches you via WhatsApp/Telegram/Slack | Memory model for our Phase 2; auto-skill creation; chat-app channels instead of custom WhatsApp automation |
| OpenClaw (MIT) | The agent that started the "personal agent" wave; hand-authored skills in a workspace | Skill folder layout, gateway pattern |
| [modelscope/ultron](https://github.com/modelscope/ultron) | Apache-2.0, ~200★. Memory/Skill/Harness hubs, HOT/WARM/COLD memory tiers, PII redaction before storage, promotes validated memories into skills | Memory tiering + PII redaction idea. Name clash worth knowing about. |
| Other "Ultron" repos ([Xenometon](https://github.com/Xenometon/Ultron-AI), [Akarshit-Bansal](https://github.com/Akarshit-Bansal/ultron-voice-assistant), [prp-e](https://github.com/prp-e/ultron)) | Small hobby voice assistants | Nothing beyond what we have |
| [Mano11x/JARVIS](https://github.com/Mano11x/JARVIS) | Django + Ollama hobby assistant | Nothing new |

**Key takeaway:** our backend engine is behind OpenJarvis/Hermes, and they're permissively licensed. Our differentiator is **our UI, our skills (jobs, resume, desktop control), and our memory of you** — not re-inventing the loop.

---

## 6. Decision: build the engine or stand on one?

| Option | Pros | Cons |
|---|---|---|
| **A. Keep & fix our backend** (current roadmap Phase 0–5) | Full control, we know every line | Rebuilding what OpenJarvis/Hermes already ship; slow |
| **B. Use OpenJarvis/Hermes as the engine**, our FastAPI becomes a thin skills + UI API | Memory, scheduling, skills, channels for free; we focus on UI + our skills | Learn their internals; tied to their direction |
| **C. Hybrid**: our backend, but adopt their **formats** (agentskills.io `SKILL.md`, Hermes 3-layer memory) so we can switch later | Low lock-in, compatible ecosystem | Still building the loop ourselves |

**Recommendation: C**, re-evaluated after Phase 1. Spend one spike day running OpenJarvis and Hermes locally before committing.

---

## 7. Deletion list (to execute during rebuild)

**Root**
- 25 stale `*.md` reports → `docs/archive/` (keep `README.md`, `ULTRON_ROADMAP.md`)
- `jarvis_upgrade.patch` (already applied)

**Frontend**
- Pages: `calls/`, `files/`, `tasks/`, `screen-ai/`, `voice/`, `control/`, `dashboard/`, `index.tsx` (all replaced)
- `components/ui/*` unused (~40 files), `FloatingBubble.tsx`, `AgentLog.tsx`
- `bun.lock`, `bun.lockb`, `pnpm-lock.yaml`, `playwright-fixture.ts`, Next config/`next-env.d.ts`

**Backend**
- `automation/whatsapp_automation.py` (Selenium) + `whatsapp_desktop_automation.py` + `whatsapp_routes.py` → replace with a channel (Telegram/WhatsApp bot) later
- Duplicate executors: `services/agent_service.py`, `agent_routes.py`'s parallel path, `voice_routes.py` (legacy; keep `voice_ws_routes.py`)
- `voice/voice_test.py`, `voice/diagnostic_voice.py`, `voice/list_audio_devices.py` → one `scripts/` dir or delete
- Root scripts: `memory_test.py`, `test_actions_fixed.py`, `test_screen.py`, `vision_test.py`, `whatsapp_test.py`, `screen_test.png` → real tests go in `backend/tests/`
- Untrack `backend/.pytest_cache/`
- Deps: `selenium`, `webdriver-manager`, `SpeechRecognition`, `pyttsx3`

**Keep:** `browser_agent.py`, job/application/resume/scoring agents, `vision_module.py`, `file_agent.py`, `ollama_client.py`, `db.py`, memory manager, logger/retry/performance utils, voice input/output (faster-whisper + Piper).

---

## 8. Build order

1. **Design system** — `tokens.css` (light + dark), fonts, 8 primitives: `Card`, `Button`, `Kicker`, `Display` (with accent-boxed word), `Pill`, `Toggle`, `Marquee`, `Sticker`. One showcase route to eyeball them.
2. **Shell** — sidebar + Dock + router, wired to the restored `/ws/events` + `/api/brain/execute` (Phase 0 backend work lands here).
3. **Command** page with live step timeline + approval cards.
4. **Home**, **Skills**, **Activity**, **Memory**, **Settings**.
5. Delete old frontend + backend items from §7. Screenshot every page light/dark, desktop + mobile, into `docs/ui-audit/new/`.
