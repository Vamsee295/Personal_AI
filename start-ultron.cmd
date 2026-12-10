@echo off
rem Starts Ultron in the background (no console window) at http://localhost:8000
rem Auto-start on login (run once):
rem   schtasks /Create /TN "Ultron" /SC ONLOGON /RL LIMITED /TR "\"%~f0\""
rem Stop it: end the "pythonw.exe" process running uvicorn in Task Manager (Details tab).

cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo Building the UI once...
  call npm --prefix frontend run build || exit /b 1
)
cd backend
start "Ultron" /b pythonw -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo Ultron is starting at http://localhost:8000
