"""
Audio-to-Visual Studio — One-Click Launcher
============================================
Launches the desktop GUI application.
Handles venv setup, dependency checks, and clean shutdown.
"""

import os
import sys
import subprocess
import signal
import atexit
from pathlib import Path

# ─── Configuration ───────────────────────────────────────────────────────────
APP_NAME = "Audio-to-Visual Studio"

# When frozen (PyInstaller .exe), __file__ points to temp dir.
# Use the .exe's actual location instead.
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent.resolve()
else:
    BASE_DIR = Path(__file__).parent.resolve()

VENV_DIR = BASE_DIR / "venv"
GUI_SCRIPT = BASE_DIR / "app_gui_tabbed.py"

# Colors for console output
class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"

# ─── Globals ─────────────────────────────────────────────────────────────────
gui_process = None
shutting_down = False


def banner():
    print(f"""
{C.CYAN}{C.BOLD}╔══════════════════════════════════════════════════╗
║        🎬  Audio-to-Visual Studio  🎵            ║
║           One-Click Launcher v1.0                ║
╚══════════════════════════════════════════════════╝{C.RESET}
""")


def log(msg, level="INFO"):
    colors = {"INFO": C.GREEN, "WARN": C.YELLOW, "ERROR": C.RED, "STEP": C.CYAN}
    color = colors.get(level, C.RESET)
    symbol = {"INFO": "✓", "WARN": "⚠", "ERROR": "✗", "STEP": "→"}.get(level, "•")
    print(f"  {color}{symbol}{C.RESET} {msg}")


def get_python_exe():
    """Get the venv Python executable path."""
    if sys.platform == "win32":
        return str(VENV_DIR / "Scripts" / "python.exe")
    return str(VENV_DIR / "bin" / "python")


def check_prerequisites():
    """Check that required tools are available."""
    print(f"\n{C.BOLD}[1/2] Checking Prerequisites{C.RESET}")

    python_exe = get_python_exe()
    if not os.path.exists(python_exe):
        log(f"Python venv not found at {VENV_DIR}", "ERROR")
        log("Creating virtual environment...", "STEP")
        subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=True)
        log("Installing Python dependencies (this may take a while)...", "STEP")
        req_file = BASE_DIR / "requirements.txt"
        if req_file.exists():
            subprocess.run(
                [get_python_exe(), "-m", "pip", "install", "-r", str(req_file)],
                check=True
            )
        log("Python dependencies installed", "INFO")
    else:
        log(f"Python venv: {python_exe}", "INFO")

    if not GUI_SCRIPT.exists():
        log(f"GUI script not found: {GUI_SCRIPT}", "ERROR")
        sys.exit(1)
    log(f"GUI script: {GUI_SCRIPT.name}", "INFO")

    # Check FFmpeg
    try:
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
        log("FFmpeg: available", "INFO")
    except FileNotFoundError:
        log("FFmpeg not found (video export won't work)", "WARN")


def launch_gui():
    """Launch the desktop GUI application."""
    global gui_process

    print(f"\n{C.BOLD}[2/2] Launching Application{C.RESET}")

    python_exe = get_python_exe()
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    gui_process = subprocess.Popen(
        [python_exe, str(GUI_SCRIPT)],
        cwd=str(BASE_DIR),
        env=env
    )

    log(f"Application started (PID: {gui_process.pid})", "INFO")

    print(f"\n{C.BOLD}{C.GREEN}{'═' * 50}")
    print(f"  {APP_NAME} is running!")
    print(f"  Close the application window to exit.")
    print(f"{'═' * 50}{C.RESET}\n")

    # Wait for GUI to close
    gui_process.wait()
    log("Application closed.", "INFO")


def shutdown():
    """Gracefully shut down all processes."""
    global gui_process, shutting_down

    if shutting_down:
        return
    shutting_down = True

    if gui_process and gui_process.poll() is None:
        log("Stopping application...", "STEP")
        try:
            gui_process.terminate()
            gui_process.wait(timeout=5)
        except Exception:
            try:
                gui_process.kill()
            except Exception:
                pass

    print(f"\n{C.GREEN}Goodbye! 👋{C.RESET}\n")


def signal_handler(signum, frame):
    shutdown()
    sys.exit(0)


def main():
    banner()

    atexit.register(shutdown)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    if sys.platform == "win32":
        signal.signal(signal.SIGBREAK, signal_handler)

    try:
        check_prerequisites()
        launch_gui()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        log(f"Unexpected error: {e}", "ERROR")
        import traceback
        traceback.print_exc()
        input("\nPress Enter to exit...")
    finally:
        shutdown()


if __name__ == "__main__":
    main()
