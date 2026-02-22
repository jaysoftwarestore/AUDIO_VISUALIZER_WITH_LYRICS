@echo off
echo ========================================
echo  AVS Studio v2 - Build Script
echo ========================================
echo.

REM Build Frontend
echo Building React Frontend...
cd web_ui
call npm run build
if %errorlevel% neq 0 (
    echo Frontend build failed!
    pause
    exit /b %errorlevel%
)
cd ..
echo Frontend build complete.

REM Build Backend
echo.
echo Building Backend EXE...
pyinstaller --noconfirm --onedir --windowed --clean ^
    --name "AVS_Studio_v2" ^
    --add-data "web_ui/dist;web_ui/dist" ^
    --add-data "veo3_preprocessor.py;." ^
    --add-data "lyrics_parser.py;." ^
    --add-data "llm_prompt_generator.py;." ^
    --hidden-import=uvicorn ^
    --hidden-import=fastapi ^
    --hidden-import=python-multipart ^
    --hidden-import=torch ^
    --hidden-import=diffusers ^
    --hidden-import=transformers ^
    --hidden-import=librosa ^
    --hidden-import=PIL ^
    --hidden-import=numpy ^
    --hidden-import=scipy ^
    backend/server.py

echo.
echo ========================================
if exist "dist\AVS_Studio_v2\AVS_Studio_v2.exe" (
    echo BUILD SUCCESSFUL!
    echo Location: dist\AVS_Studio_v2\AVS_Studio_v2.exe
) else (
    echo BUILD FAILED!
)
echo ========================================
pause
