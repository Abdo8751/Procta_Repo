@echo off
rem PROCTA: point-and-click exam scenario editor + live Webots run
cd /d "%~dp0"
".venv\Scripts\python.exe" sim\editor.py
if errorlevel 1 pause
