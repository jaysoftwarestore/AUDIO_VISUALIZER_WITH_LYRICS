# 🔧 EXE Module Runner — Problems & Solutions

> A detailed breakdown of every issue encountered while making the self-contained `.exe` run backend modules via subprocess, and how each was resolved.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Problem 1: Silent Subprocess Death (diffusers + multiprocessing)](#problem-1-silent-subprocess-death)
3. [Problem 2: UnicodeEncodeError (Rich Console + cp1252)](#problem-2-unicodeencodeerror)
4. [Problem 3: Missing Whisper Assets](#problem-3-missing-whisper-assets)
5. [Problem 4: Missing llama_cpp\lib Directory](#problem-4-missing-llama_cpplib-directory)
6. [Problem 5: Silent Error Messages in GUI](#problem-5-silent-error-messages-in-gui)
7. [Final Fixed Architecture](#final-fixed-architecture)

---

## Architecture Overview

The application uses a **dual-mode entry point** architecture to work as both a GUI and a CLI tool inside a single PyInstaller `.exe`:

```mermaid
flowchart TD
    A["User double-clicks<br/>AudioVisualStudio.exe"] --> B{"Check sys.argv"}
    B -->|"No --run-module"| C["GUI Mode<br/>Launch TabbedApp"]
    B -->|"--run-module present"| D["Module Mode<br/>Execute bundled module"]
    
    C --> E["User clicks<br/>Generate Video"]
    E --> F["GUI spawns subprocess:<br/>AudioVisualStudio.exe<br/>--run-module main visualize<br/>--audio song.mp3"]
    F --> D
    
    D --> G["importlib.import_module('main')"]
    G --> H["main.app() → Typer CLI"]
    H --> I["Video generation pipeline runs"]
    I --> J["Output: video.mp4"]
    
    style A fill:#2d5aa0,color:#fff
    style C fill:#28a745,color:#fff
    style D fill:#fd7e14,color:#fff
    style J fill:#28a745,color:#fff
```

**Why this architecture?**  
PyInstaller bundles everything into a frozen executable. The GUI needs to call backend CLI commands (like `main.py visualize`) as **subprocesses** for isolation and progress streaming. But in a frozen `.exe`, there's no `python` interpreter — so the exe must re-invoke **itself** with `--run-module` to simulate `python main.py visualize`.

---

## Problem 1: Silent Subprocess Death

### Symptom
When the GUI spawned the subprocess:
```
AudioVisualStudio.exe --run-module main visualize --audio song.mp3
```
The subprocess **exited immediately with code 0** and produced **zero output** — no errors, no logs, nothing.

### Root Cause

The `diffusers` library (used for Stable Diffusion AI image generation) internally uses Python's `multiprocessing` module. On Windows, when a subprocess is spawned, Python's multiprocessing spawn mechanism **re-imports the entry point script**. Without `multiprocessing.freeze_support()`, this re-import triggers an internal `sys.exit(0)` — killing the process silently.

```mermaid
flowchart TD
    A["Subprocess starts<br/>entry_point.py"] --> B["import sys, os"]
    B --> C["run_module_mode()"]
    C --> D["importlib.import_module('main')"]
    D --> E["main.py top-level:<br/>from visual_engine import ..."]
    E --> F["visual_engine.py:<br/>import torch ✅"]
    F --> G["visual_engine.py:<br/>from diffusers import ... ❌"]
    
    G --> H{"multiprocessing<br/>spawn check"}
    H -->|"freeze_support()<br/>NOT called"| I["🔴 sys.exit(0)<br/>SILENT DEATH"]
    H -->|"freeze_support()<br/>IS called"| J["✅ Continue normally"]
    
    style I fill:#dc3545,color:#fff
    style J fill:#28a745,color:#fff
    style G fill:#fd7e14,color:#fff
```

### Debugging Journey

We traced the failure step-by-step by importing modules one at a time:

| Step | Import | Result |
|------|--------|--------|
| 1 | `import typer` | ✅ OK |
| 2 | `from rich.console import Console` | ✅ OK |
| 3 | `from config import PipelineConfig` | ✅ OK |
| 4 | `from audio_reactor import AudioReactor` | ✅ OK |
| 5 | `from compositor import Compositor` | ✅ OK |
| 6 | `import torch` | ✅ OK |
| 7 | `from diffusers import StableDiffusionImg2ImgPipeline` | 🔴 **Silent exit(0)** |

This confirmed `diffusers` was the killer — not torch, not any local module.

### Solution

Added `multiprocessing.freeze_support()` as the **very first statement** in `entry_point.py`, before any other imports:

```python
# entry_point.py — FIRST LINE after docstring

# CRITICAL: Must be the very first thing for Windows multiprocessing support.
import multiprocessing
multiprocessing.freeze_support()

import sys
import os
# ... rest of the code
```

> [!IMPORTANT]
> `freeze_support()` MUST be called before ANY import that touches `multiprocessing` — even indirectly through `diffusers → accelerate → multiprocessing`.

---

## Problem 2: UnicodeEncodeError

### Symptom
After fixing Problem 1, the subprocess ran much further — it successfully imported all modules, loaded Whisper, performed lyrics matching — but then crashed with:

```
UnicodeEncodeError: 'charmap' codec can't encode characters
in position 4-68: character maps to <undefined>
[PYI-25436:ERROR] Failed to execute script 'entry_point'
due to unhandled exception!
```

### Root Cause

The video generation pipeline uses **Rich Console** for beautiful terminal output with emojis (✓, ═, 🎵, etc.) and box-drawing characters. When the GUI spawns the subprocess, it **pipes stdout** to read progress:

```python
# In app_gui_tabbed.py
process = subprocess.Popen(cmd, stdout=subprocess.PIPE, ...)
```

On Windows, piped stdout defaults to the system locale encoding (`cp1252` / `charmap`), which **cannot encode Unicode characters** like emojis and special symbols.

```mermaid
flowchart TD
    A["Subprocess runs<br/>main.py visualize"] --> B["Rich Console initialized"]
    B --> C["console.print('✓ Audio analyzed')"]
    C --> D{"stdout encoding?"}
    
    D -->|"Terminal (direct)"| E["UTF-8 or Unicode console<br/>✅ Works fine"]
    D -->|"Piped (subprocess)"| F["cp1252 / charmap encoding"]
    F --> G["encode('✓') → ???"]
    G --> H["🔴 UnicodeEncodeError:<br/>'charmap' codec can't encode<br/>character '✓'"]
    
    style H fill:#dc3545,color:#fff
    style E fill:#28a745,color:#fff
    style F fill:#fd7e14,color:#fff
```

### Solution

Added `sys.stdout.reconfigure(encoding='utf-8', errors='replace')` in `run_module_mode()` **before** importing any modules that use Rich:

```python
def run_module_mode():
    # Force UTF-8 on stdout/stderr
    import io
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    else:
        sys.stdout = io.TextIOWrapper(
            sys.stdout.buffer, encoding='utf-8', errors='replace'
        )
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    else:
        sys.stderr = io.TextIOWrapper(
            sys.stderr.buffer, encoding='utf-8', errors='replace'
        )
    # ... now safe to import modules that use Rich
```

The GUI also sets `PYTHONIOENCODING=utf-8` in the subprocess environment as a belt-and-suspenders approach:

```python
env = os.environ.copy()
env['PYTHONIOENCODING'] = 'utf-8'
process = subprocess.Popen(cmd, ..., encoding='utf-8', errors='replace', env=env)
```

---

## Problem 3: Missing Whisper Assets

### Symptom
Auto-Transcribe failed with a vague "Error: None" in the GUI, masking the real error.

### Root Cause
PyInstaller did not automatically bundle the `whisper` package's data files:
- `mel_filters.npz` (audio preprocessing)
- `gpt2.tiktoken` (tokenizer)
- `multilingual.tiktoken` (tokenizer)

These files are loaded at runtime by whisper and are essential for the transcription model.

```mermaid
flowchart LR
    A["whisper.load_model('base')"] --> B["Load mel_filters.npz"]
    B --> C{"File exists in<br/>_internal/whisper/assets/?"}
    C -->|"❌ Not bundled"| D["FileNotFoundError<br/>(masked as 'Error: None')"]
    C -->|"✅ Bundled"| E["Model loads successfully"]
    
    style D fill:#dc3545,color:#fff
    style E fill:#28a745,color:#fff
```

### Solution

Added `--collect-all whisper` to the PyInstaller build script (`build_full_exe.bat`):

```batch
--hidden-import "whisper" ^
--collect-all "whisper" ^
```

This tells PyInstaller to bundle **all** of whisper's submodules, data files, and assets into the distributable.

---

## Problem 4: Missing llama_cpp\lib Directory

### Symptom
Console warning on startup:
```
[WinError 3] The system cannot find the path specified: '...\llama_cpp\lib'
```

### Root Cause
The `llama_cpp` package expects a `lib/` subdirectory to exist at runtime, but PyInstaller didn't create empty directories.

### Solution
Created the missing directory in the dist folder:

```powershell
New-Item -ItemType Directory -Path "dist\AudioVisualStudio\_internal\llama_cpp\lib" -Force
```

This was also added as a post-build step.

---

## Problem 5: Silent Error Messages in GUI

### Symptom
When Auto-Transcribe failed, the GUI showed `"Error: None"` — completely unhelpful.

### Root Cause
The exception handler used `str(e)`, which returns `"None"` for some exception types (e.g., `FileNotFoundError` with no message argument):

```python
# BEFORE (bad)
except Exception as e:
    error_msg = str(e)  # Returns "None" for some exceptions!
```

### Solution
Changed to `repr(e)` with a fallback, plus `traceback.print_exc()` for console debugging:

```python
# AFTER (good)
except Exception as e:
    import traceback
    error_msg = str(e) if str(e) and str(e) != "None" else repr(e)
    traceback.print_exc()  # Full trace to console
```

---

## Final Fixed Architecture

Here is the complete flow after all fixes were applied:

```mermaid
flowchart TD
    A["AudioVisualStudio.exe starts"] --> B["🛡️ multiprocessing.freeze_support()<br/><i>Prevents silent death from diffusers</i>"]
    B --> C["Setup paths:<br/>BASE_DIR, _internal, sys.path"]
    C --> D{"--run-module<br/>in sys.argv?"}
    
    D -->|"No"| E["🖥️ GUI Mode"]
    E --> F["Launch TabbedApp"]
    F --> G["User interacts with GUI"]
    
    D -->|"Yes"| H["⚙️ Module Mode"]
    H --> I["🔤 Reconfigure stdout/stderr → UTF-8<br/><i>Prevents UnicodeEncodeError</i>"]
    I --> J["Parse module name & args from argv"]
    J --> K["importlib.import_module(name)"]
    K --> L{"Module has<br/>'app' attr?"}
    L -->|"Yes (Typer)"| M["mod.app()"]
    L -->|"No, has 'main'"| N["mod.main()"]
    
    M --> O["Pipeline runs to completion"]
    N --> O
    O --> P["✅ Output file created"]
    
    G --> Q["User clicks Generate Video"]
    Q --> R["Spawn subprocess:<br/>exe --run-module main visualize<br/>env: PYTHONIOENCODING=utf-8"]
    R --> H
    
    style B fill:#fd7e14,color:#fff
    style I fill:#fd7e14,color:#fff
    style P fill:#28a745,color:#fff
    style E fill:#2d5aa0,color:#fff
    style H fill:#6f42c1,color:#fff
```

### Summary of All Fixes

| # | Problem | Root Cause | Fix | File |
|---|---------|-----------|-----|------|
| 1 | Silent subprocess death (exit 0, no output) | `diffusers` triggers `multiprocessing` spawn → `sys.exit(0)` without `freeze_support()` | Added `multiprocessing.freeze_support()` as first statement | `entry_point.py` |
| 2 | `UnicodeEncodeError: 'charmap'` crash | Rich Console prints emojis to piped stdout (cp1252 encoding) | `sys.stdout.reconfigure(encoding='utf-8', errors='replace')` | `entry_point.py` |
| 3 | Whisper model fails to load | `mel_filters.npz` and tokenizer files not bundled | `--collect-all whisper` in build script | `build_full_exe.bat` |
| 4 | `[WinError 3]` warning | Empty `llama_cpp/lib/` directory not created by PyInstaller | Created directory manually / post-build | Post-build step |
| 5 | "Error: None" in GUI | `str(e)` returns `"None"` for some exceptions | Used `repr(e)` fallback + `traceback.print_exc()` | `app_gui_tabbed.py` |

### Key Takeaway

> [!TIP]
> When bundling Python apps with PyInstaller on Windows, **always** add `multiprocessing.freeze_support()` as the very first line and force UTF-8 encoding on piped stdout/stderr. These two issues are the most common causes of silent subprocess failures.
