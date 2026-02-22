@echo off
title Audio-to-Visual Studio
color 0A

REM ═══════════════════════════════════════════════
REM  Audio-to-Visual Studio — Quick Start
REM  Double-click this to run the launcher
REM ═══════════════════════════════════════════════

cd /d "%~dp0"

REM Try using the .exe first
if exist "AudioVisualStudio.exe" (
    echo Starting Audio-to-Visual Studio...
    AudioVisualStudio.exe
    goto :end
)

REM Fallback: use Python launcher
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo [!] No venv found. Creating one...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
)

python launcher.py %*

:end
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Something went wrong. Check the output above.
    pause
)
