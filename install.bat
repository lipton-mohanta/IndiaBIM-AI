@echo off
title IndiaBIM-AI Installer
cd /d "%~dp0"
echo ========================================================
echo   Installing IndiaBIM-AI Local Environment
echo ========================================================
python -m venv .venv
if errorlevel 1 (
    echo [ERROR] Python not found in PATH.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo [SUCCESS] Installation complete!
pause
