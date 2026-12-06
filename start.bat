@echo off
title Job & Learning Agent Dashboard
color 0A

echo.
echo ============================================================
echo   🤖 JOB & LEARNING AGENT - LOCAL DASHBOARD
echo ============================================================
echo.
echo Starting background scheduler + Textual TUI dashboard...
echo Press Ctrl+C to stop everything cleanly.
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    echo.
)

REM Activate venv and install/update dependencies
call venv\Scripts\activate.bat

echo Installing/updating dependencies...
pip install -q -r requirements.txt
echo.

echo Initializing database on first run...
python -c "from src.models import init_db; init_db(); print('Database ready!')"
echo.

echo.
echo ============================================================
echo   LAUNCHING DASHBOARD...
echo ============================================================
echo.
echo Controls:
echo   1-4 or Arrow Keys  = Switch tabs (Jobs | DGT | Spanish | Apps)
echo   R                  = Refresh current tab
echo   F                  = Force fetch jobs now (all workflows)
echo   Q or Ctrl+C        = Quit
echo ============================================================
echo.

python main.py

echo.
echo Dashboard closed. Scheduler stopped.
echo Press any key to exit...
pause >nul