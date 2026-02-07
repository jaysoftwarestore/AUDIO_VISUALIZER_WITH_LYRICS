@echo off
echo ========================================
echo  Audio-to-Visual Studio - Build Script
echo ========================================
echo.

REM Activate virtual environment
call venv\Scripts\activate.bat

echo Installing/updating PyInstaller...
pip install pyinstaller --quiet

echo.
echo Building .exe file...
echo This may take several minutes...
echo.

REM Build with PyInstaller
pyinstaller --noconfirm --onedir --windowed ^
    --name "AudioVisualStudio" ^
    --add-data "config.py;." ^
    --add-data "audio_reactor.py;." ^
    --add-data "visual_engine.py;." ^
    --add-data "compositor.py;." ^
    --add-data "main.py;." ^
    --add-data "beat_sync_engine.py;." ^
    --add-data "effects_layer.py;." ^
    --add-data "utils;utils" ^
    --hidden-import=torch ^
    --hidden-import=diffusers ^
    --hidden-import=transformers ^
    --hidden-import=librosa ^
    --hidden-import=customtkinter ^
    --hidden-import=PIL ^
    --hidden-import=numpy ^
    --hidden-import=scipy ^
    --hidden-import=pydantic ^
    --hidden-import=loguru ^
    --collect-all customtkinter ^
    app_gui.py

echo.
echo ========================================
if exist "dist\AudioVisualStudio\AudioVisualStudio.exe" (
    echo BUILD SUCCESSFUL!
    echo.
    echo Your .exe is located at:
    echo   dist\AudioVisualStudio\AudioVisualStudio.exe
    echo.
    echo Copy the entire "dist\AudioVisualStudio" folder
    echo to use the application on other computers.
) else (
    echo BUILD FAILED!
    echo Check the output above for errors.
)
echo ========================================
echo.
pause
