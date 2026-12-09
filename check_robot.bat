@echo off
REM Usage: check_robot.bat 192.168.1.23
cd /d "%~dp0"
if "%~1"=="" (
  echo Usage: check_robot.bat ROBOT-IP    for example: check_robot.bat 192.168.1.23
  pause
  exit /b 1
)
if not exist venv\Scripts\activate.bat (
  echo No venv found in %~dp0  - create it first:  py -m venv venv
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
python launch.py --ip %1 --check
pause
