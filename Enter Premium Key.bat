@echo off
cd /d "%~dp0"
title RustBot - Premium key
if not exist ".venv\Scripts\python.exe" (
  echo The bot is not installed yet - double-click install.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" set_premium.py
echo.
pause
