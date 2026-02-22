@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul 2>&1

echo ═══════════════════════════════════════════════════════
echo   Audio-to-Visual Studio — Full Self-Contained Build
echo   Bundles ALL dependencies into one distributable folder
echo ═══════════════════════════════════════════════════════
echo.

:: ─── Check venv ─────────────────────────────────────────
set VENV_PYTHON=venv\Scripts\python.exe
if not exist "%VENV_PYTHON%" (
    echo ERROR: venv\Scripts\python.exe not found!
    echo Run: python -m venv venv && venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

:: ─── Ensure PyInstaller is installed ────────────────────
echo [1/4] Checking PyInstaller...
"%VENV_PYTHON%" -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    venv\Scripts\pip install pyinstaller
)

:: ─── Clean old build artifacts ──────────────────────────
echo [2/4] Cleaning old build artifacts...
if exist build\AudioVisualStudio rd /s /q build\AudioVisualStudio 2>nul
if exist dist\AudioVisualStudio rd /s /q dist\AudioVisualStudio 2>nul
if exist AudioVisualStudio.spec del /f AudioVisualStudio.spec 2>nul

:: ─── Build with PyInstaller (--onedir for self-contained folder) ─
echo [3/4] Building self-contained EXE (this may take 5-15 minutes)...
echo.

"%VENV_PYTHON%" -m PyInstaller ^
    --noconfirm ^
    --onedir ^
    --console ^
    --name "AudioVisualStudio" ^
    --clean ^
    --add-data "presets;presets" ^
    --add-data "utils;utils" ^
    --add-data "main.py;." ^
    --add-data "config.py;." ^
    --add-data "audio_reactor.py;." ^
    --add-data "audio_visualizer.py;." ^
    --add-data "beat_sync_engine.py;." ^
    --add-data "camera_effects.py;." ^
    --add-data "compositor.py;." ^
    --add-data "effects_layer.py;." ^
    --add-data "kinetic_text.py;." ^
    --add-data "llm_prompt_generator.py;." ^
    --add-data "lyrics_overlay.py;." ^
    --add-data "lyrics_parser.py;." ^
    --add-data "lyrics_sync.py;." ^
    --add-data "lyrics_templates.py;." ^
    --add-data "preset_manager.py;." ^
    --add-data "veo3_preprocessor.py;." ^
    --add-data "veo3_ray_api.py;." ^
    --add-data "veo3_ray_worker.py;." ^
    --add-data "visual_engine.py;." ^
    --add-data "whisper_sync.py;." ^
    --add-data "advanced_audio.py;." ^
    --add-data "app_gui_tabbed.py;." ^
    --hidden-import "main" ^
    --hidden-import "config" ^
    --hidden-import "audio_reactor" ^
    --hidden-import "audio_visualizer" ^
    --hidden-import "beat_sync_engine" ^
    --hidden-import "camera_effects" ^
    --hidden-import "compositor" ^
    --hidden-import "effects_layer" ^
    --hidden-import "kinetic_text" ^
    --hidden-import "llm_prompt_generator" ^
    --hidden-import "lyrics_overlay" ^
    --hidden-import "lyrics_parser" ^
    --hidden-import "lyrics_sync" ^
    --hidden-import "lyrics_templates" ^
    --hidden-import "preset_manager" ^
    --hidden-import "veo3_preprocessor" ^
    --hidden-import "veo3_ray_api" ^
    --hidden-import "veo3_ray_worker" ^
    --hidden-import "visual_engine" ^
    --hidden-import "whisper_sync" ^
    --hidden-import "advanced_audio" ^
    --hidden-import "app_gui_tabbed" ^
    --hidden-import "utils" ^
    --hidden-import "utils.helpers" ^
    --hidden-import "customtkinter" ^
    --hidden-import "librosa" ^
    --hidden-import "soundfile" ^
    --hidden-import "scipy" ^
    --hidden-import "numpy" ^
    --hidden-import "PIL" ^
    --hidden-import "PIL._tkinter_finder" ^
    --hidden-import "typer" ^
    --hidden-import "click" ^
    --hidden-import "rich" ^
    --hidden-import "pydantic" ^
    --hidden-import "fastapi" ^
    --hidden-import "uvicorn" ^
    --hidden-import "uvicorn.logging" ^
    --hidden-import "uvicorn.loops" ^
    --hidden-import "uvicorn.loops.auto" ^
    --hidden-import "uvicorn.protocols" ^
    --hidden-import "uvicorn.protocols.http" ^
    --hidden-import "uvicorn.protocols.http.auto" ^
    --hidden-import "uvicorn.protocols.websockets" ^
    --hidden-import "uvicorn.protocols.websockets.auto" ^
    --hidden-import "uvicorn.lifespan" ^
    --hidden-import "uvicorn.lifespan.on" ^
    --hidden-import "starlette" ^
    --hidden-import "starlette.routing" ^
    --hidden-import "starlette.responses" ^
    --hidden-import "anyio._backends._asyncio" ^
    --hidden-import "sklearn.utils._typedefs" ^
    --hidden-import "sklearn.utils._heap" ^
    --hidden-import "sklearn.utils._sorting" ^
    --hidden-import "sklearn.utils._vector_sentinel" ^
    --hidden-import "sklearn.neighbors._partition_nodes" ^
    --hidden-import "audioread" ^
    --hidden-import "resampy" ^
    --hidden-import "pooch" ^
    --hidden-import "decorator" ^
    --hidden-import "packaging" ^
    --hidden-import "packaging.version" ^
    --hidden-import "packaging.specifiers" ^
    --hidden-import "packaging.requirements" ^
    --hidden-import "whisper" ^
    --collect-all "whisper" ^
    --collect-all "customtkinter" ^
    --collect-all "librosa" ^
    --collect-submodules "typer" ^
    --collect-submodules "rich" ^
    --collect-submodules "pydantic" ^
    --collect-submodules "uvicorn" ^
    --collect-submodules "starlette" ^
    --collect-submodules "fastapi" ^
    entry_point.py

if errorlevel 1 (
    echo.
    echo ════════════════════════════════════
    echo   BUILD FAILED!
    echo ════════════════════════════════════
    pause
    exit /b 1
)

:: ─── Post-build: create outputs folder in dist ──────────
echo [4/4] Post-processing...
if not exist "dist\AudioVisualStudio\outputs" mkdir "dist\AudioVisualStudio\outputs"

:: ─── Report ─────────────────────────────────────────────
echo.
echo ═══════════════════════════════════════════════════════
echo   BUILD SUCCESSFUL!
echo ═══════════════════════════════════════════════════════
echo.
echo   Location: dist\AudioVisualStudio\
echo   Run:      dist\AudioVisualStudio\AudioVisualStudio.exe
echo.

:: Show folder size
for /f "tokens=3" %%a in ('dir /s "dist\AudioVisualStudio" ^| findstr "File(s)"') do (
    echo   Total size: %%a bytes
)
echo.
echo   You can zip the entire dist\AudioVisualStudio folder
echo   and distribute it — fully self-contained!
echo.

pause
