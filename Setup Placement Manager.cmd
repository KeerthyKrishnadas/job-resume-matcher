@echo off
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=..\django-env\Scripts\python.exe"
if not exist "%PY%" (
 echo Run Setup Offline.cmd once while connected to the internet.
 pause
 exit /b 1
)
"%PY%" offline.py --setup-manager
pause
pause
