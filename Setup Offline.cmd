@echo off
cd /d "%~dp0"
python -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install -r requirements-offline.txt || goto failed
ollama show qwen3:1.7b >nul 2>&1 || ollama pull qwen3:1.7b || goto failed
echo Ready. Open Start Offline.cmd.
pause
exit /b 0
:failed
echo Setup failed. Check Python, Ollama and network availability.
pause
exit /b 1
