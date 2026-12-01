@echo off
title Update CadCraft MCP Token (Local Windows User Env)
set /p NEW_TOK="Paste active CadCraft Bearer token and press Enter: "
if "%NEW_TOK%"=="" (
    echo No token entered. Nothing changed.
    pause
    exit /b 1
)
powershell -NoProfile -Command "$t = '%NEW_TOK%' -replace '^Bearer\s+', ''; [Environment]::SetEnvironmentVariable('CADCRAFT_MCP_TOKEN', $t.Trim(), 'User')"
echo.
echo [OK] Token saved to Windows User Environment (never saved inside GitHub files).
pause
