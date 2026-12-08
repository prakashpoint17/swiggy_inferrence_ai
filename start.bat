@echo off
setlocal

title Swiggy Insights AI - Telegram Agent
cd /d "%~dp0"

echo ==================================================
echo  Swiggy Insights AI Telegram Agent
echo ==================================================
echo.

where uv >nul 2>nul
if errorlevel 1 (
    echo ERROR: uv is not installed or not available in PATH.
    echo Install uv, then run this batch file again.
    echo.
    pause
    exit /b 1
)

if not exist ".env" (
    echo ERROR: .env file was not found in %CD%
    echo Create a .env file containing TELEGRAM_BOT_TOKEN.
    echo.
    pause
    exit /b 1
)

echo Starting Telegram bot...
echo.

uv run python -m app.tools.telegram_bot

if errorlevel 1 (
    echo.
    echo ERROR: The Telegram bot stopped because of an error.
    echo Check the message above for details.
    pause
)

endlocal
