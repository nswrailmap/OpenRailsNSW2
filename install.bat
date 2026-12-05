@echo off
title OpenRailsNSW - Setup
cd /d "%~dp0"
echo ==========================================
echo       OpenRailsNSW - First-time setup
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
  echo IMPORTANT: tick "Add Python to PATH" during installation.
  pause
  exit /b 1
)
if not exist ".venv" (
  py -3 -m venv .venv
  if errorlevel 1 (
    echo Could not create the Python environment.
    pause
    exit /b 1
  )
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Installation failed. Check your internet connection and Python installation.
  pause
  exit /b 1
)
if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo Setup complete. Double-click start.bat to run OpenRailsNSW.
pause
