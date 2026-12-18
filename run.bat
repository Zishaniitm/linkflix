@echo off
title LinkFlix
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [LinkFlix] First run: creating Python environment...
  python -m venv .venv || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Install failed. & pause & exit /b 1)
)

where node >nul 2>nul || echo [LinkFlix] Note: Node.js not found. YouTube needs it - install from https://nodejs.org

echo.
echo   LinkFlix is starting at  http://127.0.0.1:8000
echo   Keep this window open. Press Ctrl+C to stop.
echo.
start "" http://127.0.0.1:8000
".venv\Scripts\python.exe" -m server
pause
