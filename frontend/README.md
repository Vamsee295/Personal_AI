# 💻 Ultron – Frontend

The frontend of Ultron is a modern, responsive, and aesthetic user interface built with **Next.js** and **React**. It serves as the primary workspace for the AI-powered IDE experience, offering real-time streaming, autonomous agent status tracking, and native OS controls.

---

## 🚀 Features & Capabilities

- **IDE Workspace:** Integrated file explorer, multi-tab editor view, and embedded terminal interface.
- **AI Chat & Copilot:** Dedicated chat panel and floating assistant bubble with real-time token streaming and tool inspection.
- **Agent Timeline & Execution Tracing:** Visual progress viewer for multi-step autonomous planning (`Observe → Plan → Execute`).
- **System Control Panel:** Trigger system-level actions including screen OCR capture, voice assistance, WhatsApp automation, and workspace cleanup.
- **Safety Dialog Interception:** Human-in-the-loop review modal for suspended or high-risk tasks (`SAFETY HALT`).

---

## 🛠️ Tech Stack

- **Framework:** Next.js (Pages / App hybrid) with React 18
- **Styling:** Tailwind CSS, Tailwind Animate, and custom glassmorphism styles
- **Components:** Radix UI primitives / Shadcn UI
- **Icons:** Lucide React
- **Animations:** Framer Motion
- **State & Query:** `@tanstack/react-query`
- **Real-Time Streaming:** WebSockets via `react-use-websocket`
- **Testing:** Vitest, Testing Library (`@testing-library/react`), and Playwright

---

## 📋 Prerequisites

1. **Node.js**: Version 18.0.0 or higher (v20+ or v22 LTS recommended)
2. **Package Manager**: `npm` (comes with Node), `pnpm`, or `bun`
3. **Backend Service**: Ensure the Ultron Backend is running on `http://localhost:8000`

---

## 🏗️ Installation & Setup

Navigate to the `frontend` directory:

```bash
cd frontend
```

Install dependencies using your preferred package manager:

```bash
# Using npm
npm install

# Or using pnpm
pnpm install

# Or using bun
bun install
```

---

## ⚙️ Environment Configuration

The frontend communicates with the backend via REST and WebSockets. By default, it targets `http://localhost:8000`.

To customize the backend endpoint, create a `.env.local` file in the `frontend` folder:

```env
# URL of the running FastAPI backend
NEXT_PUBLIC_BACKEND_URL=http://localhost:8000
```

---

## ⚡ Available Commands & Scripts

Run these commands inside the `frontend` directory:

| Command | Description |
| :--- | :--- |
| `npm run dev` | Starts the Next.js development server with hot-reloading at [http://localhost:3000](http://localhost:3000). |
| `npm run build` | Compiles and optimizes the application for production deployment. |
| `npm run start` | Runs the compiled production build on [http://localhost:3000](http://localhost:3000). |
| `npm run test` | Runs the unit test suite once using Vitest. |
| `npm run test:watch` | Starts Vitest in interactive watch mode for test-driven development. |
| `npm run lint` | Runs ESLint to verify code quality and coding standards. |
| `npx tsc --noEmit` | Executes TypeScript type checking across all components and libraries. |
| `npx playwright test` | Executes end-to-end browser tests using Playwright. |

---

## 🏃 Running in Development

1. **Start the backend first** (in a separate terminal):
   ```powershell
   cd backend
   .\venv\Scripts\Activate.ps1
   python run.py
   ```

2. **Start the frontend**:
   ```bash
   cd frontend
   npm run dev
   ```

3. Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## 📁 Directory Structure

```text
frontend/
├── public/                # Static assets, fonts, and icons
├── src/
│   ├── components/        # Reusable UI widgets (ExecutionTimeline, SafetyDialog, etc.)
│   │   └── ui/            # Radix UI / Shadcn base design system components
│   ├── hooks/             # Custom React hooks (useOrchestrator, use-toast, etc.)
│   ├── lib/               # Backend API and WebSocket clients (api.ts, agentApi.ts)
│   ├── pages/             # Route views (Chat, Files, Voice, Control, Tasks)
│   ├── test/              # Unit tests and test harness setup
│   └── types/             # TypeScript type declarations
├── package.json           # Dependencies and run scripts
├── playwright.config.ts   # Playwright end-to-end test configuration
├── tailwind.config.ts     # Tailwind CSS theme configuration
├── tsconfig.json          # TypeScript compiler options
└── vitest.config.ts       # Vitest test runner configuration
```
