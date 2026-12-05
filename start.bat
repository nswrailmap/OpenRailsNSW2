@echo off
title OpenRailsNSW
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run install.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
echo Starting OpenRailsNSW...
start "" http://127.0.0.1:5000
python app.py
pause
