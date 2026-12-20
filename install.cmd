@echo off
rem Claude Pulse - installs into this folder, registers the Claude Code hooks and Windows autostart, then starts.
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul || (echo Python 3.10+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
if not exist .venv (
  echo Creating virtual environment...
  %PY% -m venv .venv || (pause & exit /b 1)
)
echo Installing dependencies...
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt || (pause & exit /b 1)
.venv\Scripts\python.exe einrichtung.py install || (pause & exit /b 1)
start "" .venv\Scripts\pythonw.exe claude_pulse.pyw
echo Claude Pulse is running at the right edge of your screen.
pause
