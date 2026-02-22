@echo off
title Building Audio-to-Visual Studio .exe
color 0B

REM ═══════════════════════════════════════════════
REM  Build AudioVisualStudio.exe from launcher.py
REM  This creates a lightweight .exe (~15MB) that
REM  orchestrates the venv-based backend server.
REM ═══════════════════════════════════════════════

cd /d "%~dp0"

echo.
echo ========================================
echo  Building AudioVisualStudio.exe
echo ========================================
echo.

REM Activate venv
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
) else (
    echo [ERROR] venv not found. Run start.bat first to create it.
    pause
    exit /b 1
)

REM Make sure PyInstaller is installed
pip show pyinstaller >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo Installing PyInstaller...
    pip install pyinstaller --quiet
)

echo.
echo Building .exe (this takes ~30 seconds)...
echo.

REM Build lightweight launcher exe
REM  --onefile = single .exe file
REM  --console = keeps console window (needed to show status + Ctrl+C)
REM  --name    = output filename
REM  --icon    = app icon (optional)
REM  --clean   = clean build cache
pyinstaller --noconfirm --onefile --console ^
    --name "AudioVisualStudio" ^
    --clean ^
    --exclude-module torch ^
    --exclude-module diffusers ^
    --exclude-module transformers ^
    --exclude-module librosa ^
    --exclude-module numpy ^
    --exclude-module scipy ^
    --exclude-module whisper ^
    --exclude-module ray ^
    --exclude-module PIL ^
    --exclude-module customtkinter ^
    --exclude-module llama_cpp ^
    --exclude-module accelerate ^
    --exclude-module pydantic ^
    --exclude-module fastapi ^
    --exclude-module uvicorn ^
    launcher.py

echo.

if exist "dist\AudioVisualStudio.exe" (
    echo ========================================
    echo  BUILD SUCCESSFUL!
    echo ========================================
    echo.

    REM Copy .exe to project root for easy access
    copy /Y "dist\AudioVisualStudio.exe" "AudioVisualStudio.exe" >nul
    
    echo  Your .exe is ready:
    echo    %cd%\AudioVisualStudio.exe
    echo.
    echo  Double-click it to start the app!
    echo  (Make sure this folder has venv/ and web_ui/)
    echo.
    
    REM Cleanup build artifacts
    if exist "build\AudioVisualStudio" rmdir /S /Q "build\AudioVisualStudio"
    if exist "dist\AudioVisualStudio.exe" del /Q "dist\AudioVisualStudio.exe"
    if exist "AudioVisualStudio.spec" del /Q "AudioVisualStudio.spec"
    
    echo  Build artifacts cleaned up.
) else (
    echo ========================================
    echo  BUILD FAILED!
    echo ========================================
    echo  Check the output above for errors.
)

echo.
pause
