@echo off
title IndiaBIM-AI Studio Interface
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running install.bat first...
    call install.bat
)
call .venv\Scripts\activate.bat
echo Starting IndiaBIM-AI Browser Interface...
python src\app.py
pause
