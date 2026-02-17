@echo off
title Jarvis Installer
cls
echo ========================================================
echo        J.A.R.V.I.S  -  INSTALLATION WIZARD
echo ========================================================
echo.
echo [*] This script will set up the environment for Jarvis.
echo.

if not exist .venv (
    echo [*] Creating virtual environment (.venv)...
    python -m venv .venv
) else (
    echo [*] Virtual environment found.
)

echo [*] Activating virtual environment...
call .venv\Scripts\activate

echo [*] Upgrading pip...
python -m pip install --upgrade pip

echo [*] Installing dependencies directly (skipping requirements.txt for robustness)...
pip install PyQt6 sounddevice numpy scipy faster-whisper edge-tts pygame google-generativeai groq requests beautifulsoup4 python-dotenv pillow opencv-python youtube-search-python pycaw comtypes psutil geopy screen-brightness-control nodejs-bin

echo.
echo ========================================================
echo [OK] Installation Complete!
echo [!] You can now run 'run_jarvis.bat' to start the assistant.
echo ========================================================
pause
