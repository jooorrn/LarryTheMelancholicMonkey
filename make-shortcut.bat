@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make-shortcut.ps1"
echo.
echo Agent.lnk was created in this folder. Right-click it and choose Pin to taskbar.
pause
