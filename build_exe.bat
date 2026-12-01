@echo off
title IndiaBIM-AI Windows EXE Builder
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running install.bat first...
    call install.bat
)
call .venv\Scripts\activate.bat
echo Building IndiaBIM-AI.exe (this takes 1 to 2 minutes)...
pyinstaller --noconfirm --onefile --console ^
  --name "IndiaBIM-AI" ^
  --paths "src" ^
  --collect-all gradio ^
  --collect-all gradio_client ^
  --collect-data safehttpx ^
  --collect-data groovy ^
  --hidden-import bim_core ^
  --hidden-import cadcraft_adapter ^
  src\app.py
echo.
if exist "dist\IndiaBIM-AI.exe" (
    echo [SUCCESS] Built dist\IndiaBIM-AI.exe
) else (
    echo [ERROR] Build failed. Check output above.
)
pause
