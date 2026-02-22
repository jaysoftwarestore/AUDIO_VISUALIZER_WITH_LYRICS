"""
Audio-to-Visual Studio — Entry Point
=====================================
Dual-mode entry point for PyInstaller .exe:
  1. Default:        Launch the desktop GUI
  2. --run-module:   Execute a bundled Python module (for subprocess calls from GUI)
"""

# CRITICAL: Must be the very first thing for Windows multiprocessing support.
# Without this, any module that uses multiprocessing (e.g. diffusers, torch)
# will silently call sys.exit(0) when imported in a subprocess on Windows.
import multiprocessing
multiprocessing.freeze_support()

import sys
import os

# Fix for PyInstaller: ensure the exe's directory is the working directory
if getattr(sys, 'frozen', False):
    # When frozen, set BASE_DIR to where the exe lives (onedir mode)
    BASE_DIR = os.path.dirname(sys.executable)
    os.chdir(BASE_DIR)
    # Add _internal to sys.path so local modules resolve
    internal_dir = os.path.join(BASE_DIR, '_internal')
    if os.path.isdir(internal_dir) and internal_dir not in sys.path:
        sys.path.insert(0, internal_dir)
    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)


def run_module_mode():
    """
    Execute a bundled module as if running 'python module.py <args>'.
    Usage: AudioVisualStudio.exe --run-module main visualize --audio song.mp3 ...
    """
    # Force UTF-8 on stdout/stderr to prevent UnicodeEncodeError
    # when Rich Console prints emojis/box-drawing chars to piped output.
    import io
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    else:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    else:
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

    # Remove '--run-module' from argv, keep module name and its args
    idx = sys.argv.index("--run-module")
    module_name = sys.argv[idx + 1]
    # Rebuild sys.argv as the module would see it
    sys.argv = [module_name + ".py"] + sys.argv[idx + 2:]

    print(f"[entry_point] Running module: {module_name} with args: {sys.argv[1:]}", flush=True)

    import importlib
    mod = importlib.import_module(module_name)

    # Typer/Click apps have an 'app' callable
    if hasattr(mod, 'app'):
        mod.app()
    elif hasattr(mod, 'main'):
        mod.main()
    else:
        raise RuntimeError(f"Module '{module_name}' has no 'app' or 'main' function")


def gui_mode():
    """Launch the desktop GUI application."""
    from app_gui_tabbed import TabbedApp
    app = TabbedApp()
    app.mainloop()


if __name__ == "__main__":
    if "--run-module" in sys.argv:
        run_module_mode()
    else:
        gui_mode()

