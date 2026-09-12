# Ultron – Local AI Agent & IDE

Ultron is a powerful, locally-hosted AI coding assistant and system agent (similar to Cursor and Antigravity IDE). It combines a sleek React/Next.js frontend with a modular FastAPI backend, orchestrating local LLMs (via Ollama) and system-level tools to provide a highly interactive, autonomous development and OS-automation experience.

---

## 🏗️ System Architecture

Ultron operates on a decoupled client-server model optimized for **local-first execution** with zero external cloud dependencies. 

```mermaid
graph TD
    A[Frontend UI: Next.js + React] <-->|HTTP REST & WebSockets| B[Backend Server: FastAPI]
    B <-->|Local API Port 11434| C[Local LLM: Ollama]
    B <-->|SQLite via aiosqlite| D[(Database: ultron.db)]
    B -->|OS Commands / Subprocess| E[Desktop Control: PyAutoGUI / MSS]
    B -->|Browser Automation| F[Web Control: Playwright]
    B -->|Voice Engine| G[Voice: Whisper + Piper TTS]
    B -->|Diagnostics| H[Tool Health & Performance Monitor]
```

### Tech Stack
*   **Frontend**: Next.js 14, React 18, Tailwind CSS, Shadcn UI, Framer Motion (for smooth micro-animations), and WebSockets for real-time streaming (timeline logs, execution trace).
*   **Backend**: FastAPI (Asynchronous Python), SQLite (via `aiosqlite` for task persistence and configuration), WebSockets, and Pydantic for validation.
*   **Local AI Core**: Ollama running locally, utilizing `qwen2.5-coder:7b` (or similar models) as the default intelligence model.
*   **Desktop & Browser Automation**: Playwright (for web interaction) and PyAutoGUI / MSS (for native mouse clicks, keyboard typing, and screen capture).
*   **Voice Engine**: Faster-Whisper for Speech-to-Text (STT) and Piper TTS / `pyttsx3` for Speech synthesis.
*   **Logging & Metrics**: Custom JSON Lines formatting (`logs/backend.jsonl`) and dynamic performance reports (`logs/performance_report.json`).

---

## 🧠 Autonomous Agent Workflow

Ultron's Core Agent Engine relies on a continuous, self-healing **Observe → Plan → Execute → Observe → Replan** cycle.

```mermaid
    am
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
*   **Web Controls**: Navigates, clicks elements, or fills forms inside the browser.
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

## ⚡ Setup & Run Commands

### 📋 Prerequisites
Ensure you have the following installed on your machine:
*   **Ollama**: [Download & Install](https://ollama.com/)
*   **Python**: Version 3.10+
*   **Node.js**: Version 18+
*   **Tesseract OCR**: (For Screen Vision). Install and ensure the binary is set in your path or configured in `backend/.env`.

---

### 1. Start Ollama
Ensure the Ollama service is running locally, then pull the default model:
```bash
# Pull the default coder model
ollama pull qwen2.5-coder:7b
```

---

### 2. Configure and Run the Backend
Navigate to the `backend` directory, setup the environment, and boot the server:

```powershell
# Move to backend
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
copy .env.example .env

# Verify environment dependencies
python verify_env.py

# Run the API Server
python run.py
```
*Backend API documentation is available at:* `http://localhost:8000/docs`

---

### 3. Run the Agent Daemon (Background Loop)
To start autonomous background operations (such as voice listening or periodic screenshot diagnostics) independent of the UI, run the background daemon in a separate terminal:
```powershell
# Ensure virtual environment is active
cd backend
.\venv\Scripts\Activate.ps1

# Run the background daemon
python agent_daemon.py
```

---

### 4. Configure and Run the Frontend
Navigate to the `frontend` directory, install packages, and start the development server:

```bash
# Move to frontend
cd frontend

# Install packages
npm install

# Start development server
npm run dev
```
*The UI will be accessible at:* `http://localhost:3000`

---

### 5. Running Tests & Diagnostics
To ensure the application is configured properly and verify component integrations:

#### Validate Environment Setup
Checks if libraries like `mss`, `tesseract`, and `numpy` are installed and visible:
```bash
cd backend
python verify_env.py
```

#### Run Backend Test Suite
Runs tests verifying the Planner/Executor actions, recovery paths, and safety bounds:
```bash
cd backend
pytest test_executor.py
```

#### Run Frontend Typechecks & UI Tests
Validates the React components and checks for build errors:
```bash
cd frontend
npm run test
npm run build
```

---

Built with ❤️ by Vamsee.
