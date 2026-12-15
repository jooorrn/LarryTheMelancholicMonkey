@echo off
title Agent server
cd /d "%~dp0"
py -3 agent-server.py
if errorlevel 9009 python agent-server.py
if errorlevel 1 (
  echo.
  echo Something went wrong. If Python was not found, install it from python.org and tick Add Python to PATH.
  pause
)
