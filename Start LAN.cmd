@echo off
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=..\django-env\Scripts\python.exe"
for /f "delims=" %%i in ('powershell.exe -NoProfile -Command "Get-NetIPAddress -InterfaceAlias Wi-Fi -AddressFamily IPv4 -AddressState Preferred | ForEach-Object { $_.IPAddress + '/' + $_.PrefixLength }"') do set "PORTAL_ADDRESS=%%i"
if not defined PORTAL_ADDRESS goto failed
echo Only share on trusted Wi-Fi. Address %PORTAL_ADDRESS%
"%PY%" offline.py --lan "%PORTAL_ADDRESS%"
if not errorlevel 1 exit /b
:failed
echo Check Wi-Fi, Setup Offline.cmd and the firewall rule in README.md.
pause
