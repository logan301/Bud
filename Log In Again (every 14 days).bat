@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\botctl.ps1" login
echo.
pause
