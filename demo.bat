@echo off
REM PROCTA live demo: double-click this file. The control panel opens in the browser.
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
  echo No venv found in %~dp0
  pause
  exit /b 1
)
venv\Scripts\python.exe demo_control.py %*
pause
