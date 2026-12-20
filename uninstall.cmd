@echo off
rem Claude Pulse - removes the Claude Code hooks and Windows autostart. Delete this folder afterwards.
cd /d "%~dp0"
.venv\Scripts\python.exe einrichtung.py uninstall
echo Close Claude Pulse via right-click - Quit, then delete this folder and %USERPROFILE%\.claude-pulse
pause
