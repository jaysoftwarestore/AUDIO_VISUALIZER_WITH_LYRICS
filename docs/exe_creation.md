# 📦 EXE Creation Process — Complete Guide

> How Audio-to-Visual Studio goes from Python source to a self-contained `.exe` distributable.

---

## Table of Contents

1. [High-Level Overview](#high-level-overview)
2. [Project File Map](#project-file-map)
3. [Build Script Walkthrough](#build-script-walkthrough)
4. [Entry Point Architecture](#entry-point-architecture)
5. [PyInstaller Internals](#pyinstaller-internals)
6. [Dependency Bundling Strategy](#dependency-bundling-strategy)
7. [Runtime Flow: GUI Mode](#runtime-flow-gui-mode)
8. [Runtime Flow: Subprocess Mode](#runtime-flow-subprocess-mode)
9. [Process Lifecycle & Cleanup](#process-lifecycle--cleanup)
10. [Critical Fixes in the Build](#critical-fixes-in-the-build)
11. [Dist Folder Structure](#dist-folder-structure)
12. [How to Rebuild](#how-to-rebuild)

---

## High-Level Overview

```mermaid
flowchart LR
    A["🐍 Python Source\n20+ .py files"] -->|"build_full_exe.bat"| B["⚙️ PyInstaller\nAnalysis + Bundling"]
    B -->|"~10-15 min"| C["📦 dist/AudioVisualStudio/\n~4 GB self-contained"]
    C --> D["AudioVisualStudio.exe\n(84 MB bootloader)"]
    C --> E["_internal/\n(Python + all deps)"]
    C --> F["outputs/\n(generated videos)"]
    
    style A fill:#3b82f6,color:#fff
    style B fill:#f59e0b,color:#fff
    style C fill:#10b981,color:#fff
```

**The entire process in one sentence:**  
PyInstaller analyzes `entry_point.py`, traces every `import`, bundles the Python interpreter + all dependencies + all project files into a single folder, then creates a bootloader `.exe` that launches everything.

---

## Project File Map

These are the key files involved in the build:

| File | Role |
|------|------|
| `entry_point.py` | **Main script** — compiled into the exe bootloader. Dual-mode: GUI or subprocess |
| `build_full_exe.bat` | **Build script** — orchestrates PyInstaller with all flags |
| `app_gui_tabbed.py` | Desktop GUI (CustomTkinter) — launched in GUI mode |
| `main.py` | CLI entry (Typer) — invoked in subprocess mode for video generation |
| `visual_engine.py` | AI frame generation (Stable Diffusion + LCM-LoRA) |
| `audio_reactor.py` | Beat detection + audio analysis |
| `compositor.py` | Video compositing engine |
| `lyrics_overlay.py` | Lyrics rendering on frames |
| `lyrics_sync.py` | Whisper-based lyrics synchronization |
| `veo3_preprocessor.py` | Veo3 dataset generation |
| `presets/` | JSON visual style presets |
| `utils/` | Helper utilities |

---

## Build Script Walkthrough

The build is driven by [`build_full_exe.bat`](file:///e:/Project_explore/audio_to_visual/build_full_exe.bat). Here's what each phase does:

```mermaid
flowchart TD
    A["build_full_exe.bat"] --> B["Step 1: Check venv"]
    B --> C["Step 2: Clean old build/dist"]
    C --> D["Step 3: PyInstaller build"]
    D --> E["Step 4: Post-processing"]
    E --> F["✅ dist/AudioVisualStudio/"]
    
    D --> D1["Analysis: trace imports"]
    D --> D2["--add-data: bundle files"]
    D --> D3["--hidden-import: force include"]
    D --> D4["--collect-all: full packages"]
    D --> D5["PYZ: compile .pyc archive"]
    D --> D6["EXE: create bootloader"]
    D --> D7["COLLECT: copy to dist/"]
    
    style A fill:#2d5aa0,color:#fff
    style F fill:#28a745,color:#fff
```

### Step 1: Check Virtual Environment
```batch
set VENV_PYTHON=venv\Scripts\python.exe
if not exist "%VENV_PYTHON%" (
    echo ERROR: venv not found!
    exit /b 1
)
```
Ensures the virtual environment exists with all dependencies installed.

### Step 2: Clean Old Artifacts
```batch
if exist build\AudioVisualStudio rd /s /q build\AudioVisualStudio
if exist dist\AudioVisualStudio rd /s /q dist\AudioVisualStudio
if exist AudioVisualStudio.spec del /f AudioVisualStudio.spec
```
Removes previous `build/`, `dist/`, and `.spec` files for a fresh build.

### Step 3: PyInstaller Build (The Main Event)

The core command is a massive `pyinstaller` invocation with ~100 flags:

```batch
"%VENV_PYTHON%" -m PyInstaller ^
    --noconfirm ^          # Don't ask before overwriting
    --onedir ^             # Bundle into a folder (not a single file)
    --console ^            # Show console window (for debug output)
    --name "AudioVisualStudio" ^  # Output name
    --clean ^              # Clean PyInstaller cache
    --add-data "..." ^     # Bundle project files
    --hidden-import "..." ^ # Force-include modules
    --collect-all "..." ^  # Bundle entire packages
    --collect-submodules "..." ^  # Bundle all submodules
    entry_point.py         # 👈 THE ENTRY SCRIPT
```

This is broken into 4 categories of flags explained below.

### Step 4: Post-Processing
```batch
if not exist "dist\AudioVisualStudio\outputs" mkdir "dist\AudioVisualStudio\outputs"
```
Creates the `outputs/` directory for generated videos. Additionally, `llama_cpp/lib/` is created manually to prevent a runtime warning.

---

## Entry Point Architecture

[`entry_point.py`](file:///e:/Project_explore/audio_to_visual/entry_point.py) is the heart of the exe. PyInstaller compiles this into the bootloader binary.

```mermaid
flowchart TD
    A["AudioVisualStudio.exe starts"] --> B["multiprocessing.freeze_support()\n<i>FIRST LINE — prevents silent death</i>"]
    B --> C["Setup paths:\nBASE_DIR, _internal → sys.path"]
    C --> D{"sys.argv contains\n'--run-module'?"}
    
    D -->|"No"| E["🖥️ gui_mode()"]
    E --> F["from app_gui_tabbed import TabbedApp"]
    F --> G["app = TabbedApp()"]
    G --> H["app.mainloop()"]
    
    D -->|"Yes"| I["⚙️ run_module_mode()"]
    I --> J["Reconfigure stdout/stderr → UTF-8"]
    J --> K["Parse module name from argv"]
    K --> L["importlib.import_module(name)"]
    L --> M{"Has 'app' attr?\n(Typer/Click)"}
    M -->|"Yes"| N["mod.app()"]
    M -->|"No"| O["mod.main()"]
    
    style B fill:#fd7e14,color:#fff
    style J fill:#fd7e14,color:#fff
    style E fill:#2d5aa0,color:#fff
    style I fill:#6f42c1,color:#fff
```

### Why Dual-Mode?

In a frozen `.exe`, there's **no `python.exe`** — everything is baked into the bootloader. When the GUI needs to run `main.py visualize` as a subprocess, it can't do `python main.py`. Instead, it re-launches **itself**:

```
AudioVisualStudio.exe --run-module main visualize --audio song.mp3
```

The entry point detects `--run-module`, switches to module execution mode, and runs the `main.py` Typer CLI directly.

### Critical First Lines

```python
# MUST be the absolute first code — before any imports
import multiprocessing
multiprocessing.freeze_support()
```

Without this, any subprocess that imports `diffusers` (which uses `multiprocessing` internally) will silently call `sys.exit(0)` on Windows, killing the process with no error.

### Path Setup for Frozen Mode

```python
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
    os.chdir(BASE_DIR)
    
    # PyInstaller puts bundled files in _internal/
    internal_dir = os.path.join(BASE_DIR, '_internal')
    if os.path.isdir(internal_dir):
        sys.path.insert(0, internal_dir)
    sys.path.insert(0, BASE_DIR)
```

This ensures that `import main`, `import config`, etc. resolve correctly from the `_internal/` directory.

---

## PyInstaller Internals

Here's what PyInstaller does under the hood during the build:

```mermaid
flowchart TD
    A["PyInstaller receives\nentry_point.py"] --> B["1. ANALYSIS\nTrace all imports recursively"]
    B --> C["Discovers 5000+ modules\ntorch, diffusers, whisper..."]
    C --> D["2. Resolve hidden imports\n--hidden-import flags"]
    D --> E["3. Collect data files\n--add-data, --collect-all"]
    E --> F["4. Scan DLLs\n.pyd, .dll, .so files"]
    F --> G["5. Build PYZ\nCompile .py → .pyc archive"]
    G --> H["6. Build EXE\nBootloader + PKG archive"]
    H --> I["7. COLLECT\nCopy everything to dist/"]
    
    B -.->|"~2 min"| C
    C -.->|"~5 min"| F
    F -.->|"~2 min"| G
    G -.->|"~1 min"| H
    H -.->|"~3 min"| I
    
    style A fill:#3b82f6,color:#fff
    style I fill:#10b981,color:#fff
```

### Phase 1: Analysis (~2 min)
PyInstaller starts at `entry_point.py` and recursively follows every `import` statement. It builds a dependency graph of thousands of modules.

### Phase 2: Hidden Import Resolution (~5 min)
Some imports are **dynamic** (e.g., `importlib.import_module("main")`) and PyInstaller can't detect them. The `--hidden-import` flags force them to be included:

```batch
--hidden-import "main"           # Our CLI module (loaded dynamically)
--hidden-import "config"          # Config module
--hidden-import "audio_reactor"   # Audio analysis
--hidden-import "compositor"      # Video compositing
... (20+ project modules)
```

### Phase 3: Data File Collection
Two mechanisms bundle non-Python files:

**`--add-data "source;dest"`** — Copy specific files:
```batch
--add-data "presets;presets"       # JSON style presets
--add-data "utils;utils"          # Helper utilities
--add-data "main.py;."            # Project python files as data
```

**`--collect-all "package"`** — Bundle an entire package + its data:
```batch
--collect-all "whisper"           # Whisper model assets (mel_filters.npz, tokenizers)
--collect-all "customtkinter"     # CTk themes + assets
--collect-all "librosa"           # Audio analysis data files
```

### Phase 4: DLL Scanning (~2 min)
PyInstaller identifies all native libraries (`.pyd`, `.dll`):
- `torch` CUDA libraries (~2 GB)
- `numpy` BLAS libraries
- `PIL` image codecs
- `soundfile` / `libsndfile`
- `llama_cpp` bindings

### Phase 5-7: Archive Creation and Packaging
- **PYZ**: All `.py` files compiled to `.pyc` and archived
- **EXE**: Bootloader binary created with icon, manifest, PKG archive
- **COLLECT**: Everything copied to `dist/AudioVisualStudio/`

---

## Dependency Bundling Strategy

The build uses three strategies to ensure all dependencies are included:

```mermaid
flowchart LR
    subgraph "Strategy 1: --hidden-import"
        direction TB
        H1["Force-include modules\nPyInstaller can't auto-detect"]
        H2["main, config, compositor\nuvicorn.*, sklearn.*"]
    end
    
    subgraph "Strategy 2: --add-data"
        direction TB
        D1["Copy project files\nas data into _internal/"]
        D2["presets/, utils/\nmain.py, config.py, etc."]
    end
    
    subgraph "Strategy 3: --collect-all"
        direction TB
        C1["Bundle entire packages\nincluding non-Python assets"]
        C2["whisper (model weights)\ncustomtkinter (themes)\nlibrosa (data files)"]
    end
    
    style H1 fill:#ef4444,color:#fff
    style D1 fill:#3b82f6,color:#fff
    style C1 fill:#10b981,color:#fff
```

### Why All Three?

| Strategy | Finds `.py` | Finds `.pyd`/`.dll` | Finds data files | Use when |
|----------|:-----------:|:-------------------:|:----------------:|----------|
| Auto-detection | ✅ | ✅ | ❌ | Default — works for most imports |
| `--hidden-import` | ✅ | ✅ | ❌ | Dynamic imports (`importlib`) |
| `--add-data` | ✅ (as data) | ❌ | ✅ | Project files, configs, presets |
| `--collect-all` | ✅ | ✅ | ✅ | Packages with non-Python assets |

---

## Runtime Flow: GUI Mode

When a user double-clicks `AudioVisualStudio.exe`:

```mermaid
sequenceDiagram
    participant User
    participant EXE as AudioVisualStudio.exe
    participant Boot as PyInstaller Bootloader
    participant EP as entry_point.py
    participant GUI as TabbedApp (CTk)
    
    User->>EXE: Double-click
    EXE->>Boot: Start bootloader
    Boot->>Boot: Extract Python runtime
    Boot->>Boot: Setup sys.path → _internal/
    Boot->>EP: Execute entry_point.py
    EP->>EP: multiprocessing.freeze_support()
    EP->>EP: Setup BASE_DIR, _internal paths
    EP->>EP: Check sys.argv → no --run-module
    EP->>GUI: gui_mode() → TabbedApp()
    GUI->>User: Window appears
    
    Note over GUI: User interacts with tabs:<br/>Audio → Lyrics → Visualizer → AI Video → Veo3
```

---

## Runtime Flow: Subprocess Mode

When the user clicks "Generate Video" in the GUI:

```mermaid
sequenceDiagram
    participant GUI as TabbedApp (GUI)
    participant Sub as AudioVisualStudio.exe<br/>(subprocess)
    participant EP as entry_point.py<br/>(module mode)
    participant Main as main.py<br/>(Typer CLI)
    participant VE as visual_engine.py
    
    GUI->>GUI: _run_video_generation()
    GUI->>Sub: subprocess.Popen(<br/>exe --run-module main visualize<br/>--audio song.mp3 --style neon)
    
    Sub->>EP: entry_point.py starts
    EP->>EP: freeze_support()
    EP->>EP: Detect --run-module
    EP->>EP: Reconfigure stdout → UTF-8
    EP->>EP: importlib.import_module("main")
    EP->>Main: main.app() → Typer CLI
    Main->>Main: Parse args: visualize command
    Main->>VE: Initialize VisualEngineV2
    VE->>VE: Load Stable Diffusion + LCM-LoRA
    
    loop Each frame
        VE->>VE: Generate AI frame
        VE-->>GUI: stdout: "Rendering..."
        GUI->>GUI: Update progress bar
    end
    
    VE->>Main: Return video path
    Main-->>GUI: stdout: done
    GUI->>GUI: _generation_complete()
    GUI->>GUI: Show "Play Video" button
```

### Key Details:
1. **GUI spawns itself as a subprocess** with `--run-module main visualize`
2. **Entry point detects** `--run-module` and switches to module execution mode
3. **UTF-8 encoding** is forced on stdout/stderr before importing Rich
4. **Progress streaming** — GUI reads subprocess stdout line-by-line in real-time
5. **Process tracking** — subprocess handle stored in `self._child_processes`

---

## Process Lifecycle & Cleanup

When the user closes the app, all child processes are killed instantly:

```mermaid
flowchart TD
    A["User clicks ✕\n(close button)"] --> B["_on_close() triggered\nvia WM_DELETE_WINDOW protocol"]
    B --> C{"Any child\nprocesses?"}
    C -->|"Yes"| D["For each process in\nself._child_processes"]
    D --> E{"proc.poll()\n== None?"}
    E -->|"Still running"| F["taskkill /F /T /PID pid"]
    E -->|"Already done"| G["Skip"]
    F --> H{"taskkill\nsucceeded?"}
    H -->|"Yes"| I["Process tree killed ✓"]
    H -->|"No"| J["Fallback: proc.kill()"]
    
    C -->|"No"| K["Continue"]
    I --> K
    J --> K
    G --> K
    
    K --> L["Clear _child_processes list"]
    L --> M{"Ray\ninitialized?"}
    M -->|"Yes"| N["ray.shutdown()"]
    M -->|"No"| O["Skip"]
    N --> P["self.destroy()\nGUI closes"]
    O --> P
    
    style A fill:#dc3545,color:#fff
    style F fill:#fd7e14,color:#fff
    style P fill:#28a745,color:#fff
```

### Why `taskkill /F /T /PID`?

| Flag | Meaning | Why |
|------|---------|-----|
| `/F` | Force kill | No graceful shutdown delay — instant kill |
| `/T` | Kill tree | Kills child-of-child processes (e.g., ffmpeg spawned by compositor) |
| `/PID` | By process ID | Targets the exact subprocess, not by name |

---

## Critical Fixes in the Build

These are safeguards compiled into every build that prevent common failures:

### Fix 1: `multiprocessing.freeze_support()`
```python
# entry_point.py — LINE 1
import multiprocessing
multiprocessing.freeze_support()
```
**Without this:** `diffusers` import triggers `sys.exit(0)` in subprocesses on Windows.

### Fix 2: UTF-8 stdout/stderr
```python
# entry_point.py — run_module_mode()
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')
```
**Without this:** Rich Console crashes with `UnicodeEncodeError: 'charmap'` when printing emojis to piped stdout.

### Fix 3: `_internal` in sys.path
```python
# entry_point.py — frozen mode setup
internal_dir = os.path.join(BASE_DIR, '_internal')
sys.path.insert(0, internal_dir)
```
**Without this:** `import main`, `import config`, etc. fail with `ModuleNotFoundError`.

### Fix 4: `--collect-all whisper`
```batch
# build_full_exe.bat
--collect-all "whisper"
```
**Without this:** Whisper fails to load — missing `mel_filters.npz` and tokenizer files.

### Fix 5: Process cleanup on close
```python
# app_gui_tabbed.py — _on_close()
subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)])
```
**Without this:** Orphaned subprocesses keep running after the GUI closes.

---

## Dist Folder Structure

After a successful build, the distributable folder looks like:

```
dist/AudioVisualStudio/                    (~4 GB total)
├── AudioVisualStudio.exe                  (84 MB — bootloader + entry_point)
├── outputs/                               (empty — for generated videos)
└── _internal/                             (~3.9 GB — everything else)
    ├── python312.dll                      (Python interpreter)
    ├── base_library.zip                   (stdlib .pyc archive)
    ├── PYZ-00.pyz                         (compiled project modules)
    │
    ├── main.py                            (CLI entry — bundled as data)
    ├── config.py                          (configuration)
    ├── audio_reactor.py                   (beat detection)
    ├── visual_engine.py                   (AI frame generation)
    ├── compositor.py                      (video compositing)
    ├── app_gui_tabbed.py                  (GUI)
    ├── ... (15+ more project .py files)
    │
    ├── presets/                            (JSON style presets)
    │   ├── default.json
    │   ├── spotify_style.json
    │   └── ...
    │
    ├── utils/                             (helper modules)
    │   └── helpers.py
    │
    ├── torch/                             (~2 GB — PyTorch + CUDA)
    │   ├── lib/
    │   │   ├── cudnn*.dll
    │   │   ├── cublas*.dll
    │   │   └── ...
    │   └── ...
    │
    ├── diffusers/                          (Stable Diffusion pipeline)
    ├── transformers/                       (HuggingFace transformers)
    ├── whisper/                            (OpenAI Whisper)
    │   └── assets/
    │       ├── mel_filters.npz
    │       ├── gpt2.tiktoken
    │       └── multilingual.tiktoken
    │
    ├── customtkinter/                      (GUI framework + themes)
    ├── librosa/                            (audio analysis)
    ├── numpy/, scipy/, PIL/                (scientific + imaging)
    ├── llama_cpp/                          (LLM inference)
    │   └── lib/                            (created post-build)
    │
    └── ... (hundreds more packages)
```

---

## How to Rebuild

### Prerequisites
```batch
:: 1. Ensure venv exists with all deps
python -m venv venv
venv\Scripts\pip install -r requirements.txt
venv\Scripts\pip install pyinstaller
```

### Build
```batch
:: 2. Run the build script
build_full_exe.bat
```

### Post-Build (Manual)
```batch
:: 3. Create missing directories
mkdir dist\AudioVisualStudio\_internal\llama_cpp\lib
```

### Test
```batch
:: 4. Test subprocess mode
dist\AudioVisualStudio\AudioVisualStudio.exe --run-module main visualize --help

:: 5. Launch GUI
dist\AudioVisualStudio\AudioVisualStudio.exe
```

### Distribute
```batch
:: 6. Zip the entire folder
powershell Compress-Archive -Path dist\AudioVisualStudio -DestinationPath AudioVisualStudio.zip
```

> [!TIP]
> The `dist/AudioVisualStudio/` folder is **fully self-contained**. It includes Python itself, all libraries, CUDA DLLs, model assets — the target machine doesn't need Python or any dependencies installed.

---

## Build Time & Size Reference

| Metric | Value |
|--------|-------|
| Build time | ~10-17 minutes |
| Dist folder size | ~4 GB |
| EXE size (bootloader) | ~84 MB |
| Largest dependency | torch + CUDA (~2 GB) |
| Total bundled packages | ~300+ |
| Total bundled files | ~15,000+ |
| Python version | 3.12.2 |
| PyInstaller version | 6.18.0 |
