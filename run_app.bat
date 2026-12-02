@echo off
title IndiaBIM-AI Studio Interface
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running install.bat first...
    call install.bat
)

call .venv\Scripts\activate.bat

echo Starting IndiaBIM-AI Browser Interface...

:check_ollama
tasklist /FI "IMAGENAME eq ollama.exe" 2>nul | find /I "ollama.exe" >nul
if %errorlevel% neq 0 (
    echo Ollama not running, starting ollama serve...
    start "" /min /b ollama serve
    timeout /t 3 /nobreak >nul
)

python src\app.py

pause
