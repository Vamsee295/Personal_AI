# Ultron – Local AI Agent & IDE

Ultron is a powerful, locally-hosted AI coding assistant and system agent (similar to Cursor and Antigravity IDE). It combines a sleek React/Next.js frontend with a modular FastAPI backend, orchestrating local LLMs (via Ollama) and system-level tools to provide a highly interactive, autonomous development and OS-automation experience.

---

## 🏗️ System Architecture

Ultron operates on a decoupled client-server model optimized for **local-first execution** with zero external cloud dependencies. 

```mermaid
graph TD
    A["Frontend UI: Next.js + React"] <-->|"HTTP REST & WebSockets"| B["Backend Server: FastAPI"]
    B <-->|"Local API Port 11434"| C["Local LLM: Ollama"]
    B <-->|"SQLite via aiosqlite"| D[("Database: ultron.db")]
    B -->|"OS Commands / Subprocess"| E["Desktop Control: PyAutoGUI / MSS"]
    B -->|"Browser Automation"| F["Web Control: Playwright"]
    B -->|"Voice Engine"| G["Voice: Whisper + Piper TTS"]
    B -->|"Diagnostics"| H["Tool Health & Performance Monitor"]
```

### Tech Stack
*   **Frontend**: Next.js (React 18), Tailwind CSS, Shadcn / Radix UI, Framer Motion (for smooth micro-animations), and WebSockets for real-time streaming (timeline logs, execution trace).
*   **Backend**: FastAPI (Asynchronous Python), SQLite (via `aiosqlite` for task persistence and configuration), WebSockets, and Pydantic v2 for validation.
*   **Local AI Core**: Ollama running locally, utilizing `qwen2.5:7b` or `qwen2.5-coder:7b` as the default intelligence models.
*   **Desktop & Browser Automation**: Playwright (Chromium web automation), Selenium (WhatsApp Web automation), and PyAutoGUI / MSS (native mouse clicks, keystrokes, and screen capture).
*   **Voice Engine**: Faster-Whisper for Speech-to-Text (STT) and Piper TTS / `pyttsx3` for speech synthesis.
*   **Logging & Metrics**: Custom JSON Lines formatting (`logs/backend.jsonl`) and dynamic performance reports (`logs/performance_report.json`).

---

## 🧠 Autonomous Agent Workflow

Ultron's Core Agent Engine relies on a continuous, self-healing **Observe → Plan → Execute → Observe → Replan** cycle.

```mermaid
sequenceDiagram
    participant OS as System / Browser
    participant AL as Agent Loop
    participant B as Brain (Ollama)
    participant E as Executor

    rect rgb(240, 245, 255)
        note right of AL: 1. Observe Phase
        AL->>OS: Capture screen (OCR) & Browser DOM state
        OS-->>AL: Combined text/URL context
    end

    rect rgb(245, 240, 255)
        note right of AL: 2. Plan Phase
        AL->>B: Send context + Task history (Context window)
        B-->>AL: Return structured tool JSON (arguments/tool name)
    end

    rect rgb(240, 255, 240)
        note right of AL: 3. Execute Phase
        AL->>E: Dispatch action dict
        E->>OS: Trigger OS click/type or Browser search/fill
        OS-->>E: Result (Success / Error message)
        E-->>AL: Return execution result
    end

    rect rgb(255, 240, 240)
        note right of AL: 4. Replan & Self-Heal Phase
        AL->>AL: Log to task history & checkpoint
        alt Execution Failed
            AL->>B: Feed back error response
            B-->>AL: Generate alternate recovery action
        end
    end
```

### 1. Observe Phase
The agent captures the current context of the user's workspace:
*   **Screen OCR**: Extracts text from the physical screen using `mss` (screenshots) and `pytesseract`.
*   **Browser DOM State**: Dynamically reads the current URL, page title, and DOM content from the active Playwright instance.
*   **Memory Context**: Merges relational logs and user preferences retrieved from the SQLite database.

### 2. Plan Phase
The observations are structured into an engineered system prompt.
*   The system uses **Structured Tool Calling** (mapped via Pydantic schemas) to force Ollama to return a single, deterministic JSON action object.
*   If the LLM output is malformed, a multi-stage **fallback parser** (regex and brace matcher) extracts the JSON, preventing the agent loop from crashing.

### 3. Execute Phase
The Action Executor translates the JSON plan into native python function calls:
*   **Desktop Controls**: Moves mouse, triggers clicks, types keystrokes, scrolls, or captures screenshots.
*   **Web Controls**: Navigates, clicks elements, or fills forms inside the browser via Playwright.
*   **Job & File Intelligence**: Searches job boards, scores postings, and organizes files.

### 4. Self-Healing & Reliability
*   **Browser Recovery**: If a browser instance fails or is closed manually, the agent tears down the remaining Playwright structure and rebuilds the context gracefully.
*   **Exponential Retry Framework**: Network-sensitive browser operations automatically retry using an exponential backoff decorator.
*   **Tool Health Manager**: Startup diagnostics check the health of all subsystems (Database, Ollama, Browser, Voice). Unavailable tools are dynamically filtered out of the prompt schema so the LLM does not attempt to invoke them.
*   **Persistent Checkpoints**: The database records task progression (`task_checkpoints`). In the event of a crash, the agent can recover and verify where execution was interrupted.

### 5. Safety Interception (`SAFETY HALT`)
To protect user data and prevent dangerous autonomous operations:
*   Critical actions like **Job Application submissions** are hard-blocked by the executor.
*   When a submission is proposed, the system triggers a `SAFETY HALT` status, suspending the agent's execution until the user reviews and clicks "Submit" manually in the UI.
*   A terminal blocker prevents execution of destructive commands (e.g. `rm`, `del`, `format`, `regedit`).

---

## 📂 Project Directory Structure

```text
personal_agent/
├── backend/                       # FastAPI Server & Agent Engine
│   ├── app/
│   │   ├── agents/                # Domain specific sub-agents (Vision, Voice, Job, File)
│   │   ├── api/                   # REST/WebSocket API endpoints (routes)
│   │   ├── core/                  # Ollama client wrappers & configurations
│   │   ├── database/              # SQLite database schema, initialization, and CRUD
│   │   ├── services/              # Action Executor, Memory Manager, and Job Scoring
│   │   ├── system/                # Diagnostics & App Control
│   │   └── utils/                 # Structured Logger, Performance Metrics, and Retry Framework
│   ├── autonomous/                # Autonomous Agent Loop, Brain, Planner, and Executor
│   ├── automation/                # Playwright Browser Agent & Selenium automation
│   ├── logs/                      # Performance logs and JSON structured output
│   ├── run.py                     # API Server entry point
│   ├── agent_daemon.py            # Background agent loop launcher
│   └── verify_env.py              # Environment diagnostic script
├── frontend/                      # Next.js UI Workspace
│   ├── public/                    # Static UI assets
│   ├── src/
│   │   ├── components/            # UI components (SafetyDialog, ExecutionTimeline)
│   │   ├── pages/                 # UI views (Chat, Files, Voice, Control, Tasks)
│   │   └── lib/                   # WebSocket connection & backend API clients
│   ├── tailwind.config.ts         # Style configurations
│   └── package.json               # Frontend dependencies
└── README.md                      # Project documentation (This file)
```

---

## ⚡ Quick Start (Run in 3 Terminals)

If you have already installed the prerequisites, you can launch the complete system with these commands:

### Terminal 1: Local AI (Ollama)
```bash
ollama serve
```

### Terminal 2: Backend (FastAPI API Server)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
python run.py
```
> *API runs at [http://localhost:8000](http://localhost:8000) (Swagger Docs: [http://localhost:8000/docs](http://localhost:8000/docs))*

### Terminal 3: Frontend (Next.js Web UI)
```bash
cd frontend
npm run dev
```
> *Open [http://localhost:3000](http://localhost:3000) in your browser.*

---

## 🛠️ Prerequisites & Installation

Ensure you have the following installed on your machine:

1. **Ollama**: [Download & Install](https://ollama.com/)
2. **Python**: Version 3.10+ (tested up to 3.13)
3. **Node.js**: Version 18+ (v20+ or v22 LTS recommended)
4. **Tesseract OCR**: Required for Screen Vision & OCR modules
   - **Windows:**
     ```powershell
     winget install UB-Mannheim.TesseractOCR
     ```
   - **Linux:**
     ```bash
     sudo apt update && sudo apt install -y tesseract-ocr
     ```
   - **macOS:**
     ```bash
     brew install tesseract
     ```

---

## 📖 Step-by-Step Setup & Run Commands

### 1. Start Ollama and Pull Models
Ensure the Ollama service is running locally, then pull the required models:
```bash
# Start Ollama service (if not already running as a background service)
ollama serve

# Pull intelligence models
ollama pull qwen2.5:7b
ollama pull qwen2.5-coder:7b
```

---

### 2. Configure and Run the Backend

Navigate to the `backend` directory, create a Python virtual environment, install dependencies, and launch the server:

```powershell
# 1. Navigate to backend directory
cd backend

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Windows Command Prompt:
.\venv\Scripts\activate.bat
# Linux / macOS:
source venv/bin/activate

# 4. Install Python dependencies
pip install -r requirements.txt

# 5. Install Playwright browser binaries (Chromium)
playwright install chromium

# 6. Copy environment configuration
# Windows PowerShell:
Copy-Item .env.example .env
# Windows Command Prompt:
copy .env.example .env
# Linux / macOS:
cp .env.example .env

# 7. Verify system & environment dependencies
python verify_env.py

# 8. Start the FastAPI backend server
python run.py
```

*Alternative command to run directly via Uvicorn:*
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Backend API:** `http://localhost:8000`
- **Interactive Swagger Docs:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

---

### 3. Run the Agent Daemon (Optional Background Loop)

To run autonomous background tasks (such as periodic task reminders or continuous voice listening) independently of the UI:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python agent_daemon.py
```

---

### 4. Configure and Run the Frontend

In a new terminal window, navigate to the `frontend` directory, install packages, and boot the web application:

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install dependencies
npm install

# 3. Start development server (with hot-reloading)
npm run dev
```

*The UI will be accessible at:* `http://localhost:3000`

#### Frontend Production Build Commands:
```bash
# Compile and optimize production build
npm run build

# Start production server
npm run start
```

---

## 🧪 Comprehensive Commands Reference

### Backend Commands (run from `backend/` directory)

| Task | Command | Description |
| :--- | :--- | :--- |
| **Start API Server** | `python run.py` | Starts the FastAPI server on port 8000 with hot-reload. |
| **Start Background Daemon** | `python agent_daemon.py` | Starts the autonomous background task and voice listener loop. |
| **Verify Environment** | `python verify_env.py` | Validates installed packages and Tesseract OCR binary path. |
| **Action Executor Smoke Test** | `python test_executor.py` | Smoke tests native actions (opens Notepad, types text, sends keystrokes). |
| **Smart Action Routing Test** | `python test_actions_fixed.py` | Tests smart action routing (`open_url`, YouTube redirection, app launch). |
| **Memory Manager Test** | `python memory_test.py` | Tests SQLite memory storage, preference retrieval, context injection, and similarity search. |
| **Vision & OCR Test** | `python vision_test.py` | Tests full-screen capture, active window capture, and OCR text extraction. |
| **Screen Capture Test** | `python test_screen.py` | Captures primary monitor with `mss` and tests OCR text detection. |
| **WhatsApp Automation Test** | `python whatsapp_test.py` | Tests automated message delivery via Selenium on WhatsApp Web. |
| **Run Pytest Suite** | `pytest` | Runs all unit and integration tests across the backend. |

### Frontend Commands (run from `frontend/` directory)

| Task | Command | Description |
| :--- | :--- | :--- |
| **Development Server** | `npm run dev` | Starts Next.js development server on [http://localhost:3000](http://localhost:3000). |
| **Production Build** | `npm run build` | Compiles and optimizes the React/Next.js application for production. |
| **Production Start** | `npm run start` | Runs the built production server. |
| **Run Unit Tests** | `npm run test` | Executes unit tests with Vitest. |
| **Watch Unit Tests** | `npm run test:watch` | Runs Vitest in interactive watch mode for TDD. |
| **Lint Code** | `npm run lint` | Runs ESLint to inspect code quality and conventions. |
| **TypeScript Typecheck** | `npx tsc --noEmit` | Validates TypeScript types across the entire frontend without emitting files. |
| **E2E Browser Tests** | `npx playwright test` | Executes end-to-end browser test suites with Playwright. |

---

Built with ❤️ by Vamsee.
