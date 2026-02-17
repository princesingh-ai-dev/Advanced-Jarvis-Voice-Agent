@echo off
title J.A.R.V.I.S - AI Voice Assistant
cls
echo ========================================================
echo        J.A.R.V.I.S  -  ADVANCED AI ASSISTANT
echo ========================================================
echo.
echo [*] Checking environment...

if not exist .venv (
    echo [!] Virtual environment not found!
    echo [*] Please run 'install_requirements.bat' first.
    pause
    exit
)

echo [*] Activating virtual environment...
call .venv\Scripts\activate

echo [*] Launching Jarvis...
python jarvis.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [!] Jarvis crashed or closed with an error.
    pause
)
echo.
echo [*] Goodbye, Sir.
pause
