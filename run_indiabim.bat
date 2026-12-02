@echo off
cd /d "C:\Users\lipto\IndiaBIM-AI"
if "%~1"=="" (
  .\.venv\Scripts\python.exe src\app.py
) else (
  .\rust_cli\target\release\indiabim.exe %*
)

