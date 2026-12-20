@echo off
REM Usage: run_session.bat 192.168.1.23 static1 static
REM        run_session.bat 192.168.1.23 sweep1 sweep
cd /d "%~dp0"
if "%~3"=="" (
  echo Usage: run_session.bat ROBOT-IP NAME SCAN    for example: run_session.bat 192.168.1.23 static1 static
  echo SCAN is static, sweep or adaptive
  pause
  exit /b 1
)
if not exist venv\Scripts\activate.bat (
  echo No venv found in %~dp0  - create it first:  py -m venv venv
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
python launch.py --ip %1 --name %2 --scan %3 --config B3 --minutes 15
pause
