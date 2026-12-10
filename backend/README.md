# 🧠 Ultron – Backend

A high-performance, modular Intelligence Engine built with **Python** and **FastAPI**. It serves as the core "brain" for the Ultron IDE, orchestrating LLM communication, autonomous task execution, and system automation.

---

## 🚀 Tech Stack
- **Framework:** FastAPI (Asynchronous Python)
- **ASGI Server:** Uvicorn (Hot-reloading enabled in development)
- **AI Integration:** Ollama (Local LLM execution with `qwen2.5:7b` / `qwen2.5-coder:7b`)
- **Automation:** 
  - Playwright (Headless/headful browser automation)
  - Selenium & WebDriver Manager (WhatsApp Web automation)
  - PyAutoGUI & MSS (Native desktop input, window management, screen capture)
- **Computer Vision:** Tesseract OCR (`pytesseract`), OpenCV, and Pillow
- **Database:** SQLite (via `aiosqlite` for asynchronous task persistence, memory, and checkpoints)
- **Voice:** Whisper (`faster-whisper`), Piper TTS, `pyttsx3`, SpeechRecognition
- **Networking:** WebSockets for real-time streaming, Pydantic v2 for data validation

---

## 🛠️ Prerequisites

Before running the backend, ensure the following are installed:

1. **Python 3.10+** (Python 3.10 - 3.13 supported)
2. **Ollama**: [Download & Install](https://ollama.com/)
   ```bash
   # Ensure Ollama service is running
   ollama serve

   # Pull the default models
   ollama pull qwen2.5:7b
   ollama pull qwen2.5-coder:7b
   ```
3. **Tesseract OCR** (For Screen Vision & OCR modules):
   - **Windows:**
     ```powershell
     winget install UB-Mannheim.TesseractOCR
     ```
     *Or set `TESSERACT_PATH` in `.env` if installed in a custom location (e.g. `C:\Program Files\Tesseract-OCR\tesseract.exe`).*
   - **Linux:**
     ```bash
     sudo apt update && sudo apt install -y tesseract-ocr
     ```
   - **macOS:**
     ```bash
     brew install tesseract
     ```

---

## 🏗️ Setup & Installation

Navigate to the `backend` directory:

```bash
cd backend
```

### 1. Create and Activate Virtual Environment

- **Windows (PowerShell):**
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  ```
- **Windows (Command Prompt):**
  ```cmd
  python -m venv venv
  .\venv\Scripts\activate.bat
  ```
- **Linux / macOS:**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

> [!NOTE]
> On Windows, if `pyaudio` fails to compile during voice setup, run:
> ```powershell
> pip install pipwin
> pipwin install pyaudio
> ```

### 3. Install Playwright Browsers

Playwright powers browser automation features. Install the required browser binaries:

```bash
playwright install chromium
```

### 4. Configure Environment Variables

Copy the example environment configuration:

- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
- **Windows (CMD):**
  ```cmd
  copy .env.example .env
  ```
- **Linux / macOS:**
  ```bash
  cp .env.example .env
  ```

Review and update `.env` settings as needed:
- `ALLOWED_WORKSPACE_ROOTS`: List of directories where the agent is allowed to access and modify files.
- `DEFAULT_MODEL`: Target Ollama model name (default: `qwen2.5:7b` or `qwen2.5-coder:7b`).
- `OLLAMA_BASE_URL`: Local Ollama API URL (default: `http://localhost:11434`).
- `TESSERACT_PATH`: Path to your `tesseract.exe` binary if not in your system PATH.

---

## ⚡ Running the Backend

### 1. Start the API Server
Runs the FastAPI server with hot-reload for UI requests, chat orchestration, and tool execution:

```bash
python run.py
```

*Or run directly via Uvicorn:*
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **API Endpoint:** `http://localhost:8000`
- **Interactive Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc Alternative:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

### 2. Start the Agent Daemon (Optional Background Service)
Runs background autonomous processes such as continuous voice listening, periodic task reminders, and screen monitoring:

```bash
python agent_daemon.py
```

---

## 🧪 Test & Verification Commands

All test scripts can be executed directly from the `backend/` directory with the virtual environment activated:

| Command | Purpose |
| :--- | :--- |
| `python verify_env.py` | Validates environment packages (`mss`, `numpy`, `pytesseract`, Pillow) and Tesseract binary path. |
| `python test_executor.py` | Smoke-tests action execution (opens Notepad, types text, presses keys). |
| `python test_actions_fixed.py` | Tests smart action routing (`open_url`, YouTube redirection, and app launch). |
| `pytest test_actions_fixed.py` | Runs action executor test assertions using `pytest`. |
| `python memory_test.py` | Tests SQLite memory storage, preference retrieval, context injection, and similarity search. |
| `python vision_test.py` | Tests full-screen capture, active window capture, and OCR extraction. |
| `python test_screen.py` | Captures primary monitor with `mss` and verifies OCR pipeline. |
| `python whatsapp_test.py` | Validates WhatsApp Web automation via Selenium (requires Chrome). |
| `pytest` | Runs all discovered unit and integration tests across the backend. |

---

## 📁 Directory Structure

```text
backend/
├── app/
│   ├── agents/           # Specialized sub-agents (Voice, Vision, File, Job)
│   ├── api/              # FastAPI router endpoints & WebSocket handlers
│   ├── core/             # Ollama client and foundational abstractions
│   ├── database/         # SQLite schema, async queries, activity logs
│   ├── services/         # Action Executor, Memory Manager, and Job Scoring
│   ├── system/           # Diagnostics, app control, and system health
│   └── utils/            # Structured logging, retry framework, metrics
├── automation/           # Browser automation (Playwright & Selenium)
├── autonomous/           # Core loop: Brain, Planner, Executor, and AgentLoop
├── logs/                 # JSONL backend logs and performance reports
├── screenshots/          # Captured screen images for vision inspection
├── .env.example          # Template environment variable configuration
├── agent_daemon.py       # Standalone daemon for background automation
├── requirements.txt      # Python dependencies
├── run.py                # Server entry point
└── verify_env.py         # Environment readiness diagnostic
```
