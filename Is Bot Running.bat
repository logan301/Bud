@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\botctl.ps1" status
echo.
pause
