"""
Audio-to-Visual Studio - Desktop GUI Application
=================================================
Modern GUI for generating beat-synced AI videos from audio.
"""

import os
import sys
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional
import customtkinter as ctk
from tkinter import filedialog, messagebox
import subprocess

# Set appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class AudioVisualApp(ctk.CTk):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        
        # Window setup
        self.title("🎬 Audio-to-Visual Studio")
        self.geometry("700x800")
        self.minsize(600, 700)
        
        # State
        self.audio_path: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.is_generating = False
        
        # Build UI
        self._create_ui()
        
    def _create_ui(self):
        """Build the user interface."""
        # Main container with padding
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        title = ctk.CTkLabel(
            self.main_frame,
            text="🎬 Audio-to-Visual Studio",
            font=ctk.CTkFont(size=28, weight="bold")
        )
        title.pack(pady=(0, 5))
        
        subtitle = ctk.CTkLabel(
            self.main_frame,
            text="Generate AI videos synced to your music",
            font=ctk.CTkFont(size=14),
            text_color="gray"
        )
        subtitle.pack(pady=(0, 20))
        
        # ═══════════════════════════════════════════════════════════════
        # Section 1: Audio Input
        # ═══════════════════════════════════════════════════════════════
        audio_frame = ctk.CTkFrame(self.main_frame)
        audio_frame.pack(fill="x", pady=10)
        
        audio_label = ctk.CTkLabel(
            audio_frame,
            text="📁 Audio File",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        audio_label.pack(anchor="w", padx=15, pady=(15, 5))
        
        # Audio file display + browse button
        audio_row = ctk.CTkFrame(audio_frame, fg_color="transparent")
        audio_row.pack(fill="x", padx=15, pady=(0, 15))
        
        self.audio_entry = ctk.CTkEntry(
            audio_row,
            placeholder_text="Select an audio file (MP3, WAV, FLAC)...",
            height=40,
            font=ctk.CTkFont(size=13)
        )
        self.audio_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        browse_btn = ctk.CTkButton(
            audio_row,
            text="Browse",
            width=100,
            height=40,
            command=self._browse_audio
        )
        browse_btn.pack(side="right")
        
        # ═══════════════════════════════════════════════════════════════
        # Section 2: Visual Style
        # ═══════════════════════════════════════════════════════════════
        style_frame = ctk.CTkFrame(self.main_frame)
        style_frame.pack(fill="x", pady=10)
        
        style_label = ctk.CTkLabel(
            style_frame,
            text="🎨 Visual Style",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        style_label.pack(anchor="w", padx=15, pady=(15, 5))
        
        self.prompt_entry = ctk.CTkTextbox(
            style_frame,
            height=80,
            font=ctk.CTkFont(size=13)
        )
        self.prompt_entry.pack(fill="x", padx=15, pady=(0, 10))
        self.prompt_entry.insert("0.0", "cosmic nebula, vibrant neon colors, cinematic lighting, dynamic energy")
        
        # Style presets
        presets_row = ctk.CTkFrame(style_frame, fg_color="transparent")
        presets_row.pack(fill="x", padx=15, pady=(0, 15))
        
        preset_label = ctk.CTkLabel(presets_row, text="Presets:", font=ctk.CTkFont(size=12))
        preset_label.pack(side="left", padx=(0, 10))
        
        presets = [
            ("Cosmic", "cosmic nebula, vibrant neon colors, cinematic lighting"),
            ("Nature", "flowing water, lush forest, ethereal mist, natural beauty"),
            ("Abstract", "abstract geometric shapes, fluid motion, colorful gradients"),
            ("Cyberpunk", "cyberpunk city, neon lights, futuristic, rain reflections")
        ]
        
        for name, prompt in presets:
            btn = ctk.CTkButton(
                presets_row,
                text=name,
                width=80,
                height=28,
                fg_color="gray30",
                hover_color="gray40",
                command=lambda p=prompt: self._set_prompt(p)
            )
            btn.pack(side="left", padx=2)
        
        # ═══════════════════════════════════════════════════════════════
        # Section 3: Settings
        # ═══════════════════════════════════════════════════════════════
        settings_frame = ctk.CTkFrame(self.main_frame)
        settings_frame.pack(fill="x", pady=10)
        
        settings_label = ctk.CTkLabel(
            settings_frame,
            text="⚙️ Settings",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        settings_label.pack(anchor="w", padx=15, pady=(15, 10))
        
        settings_row = ctk.CTkFrame(settings_frame, fg_color="transparent")
        settings_row.pack(fill="x", padx=15, pady=(0, 15))
        
        # Duration
        dur_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        dur_frame.pack(side="left", expand=True, fill="x")
        
        dur_label = ctk.CTkLabel(dur_frame, text="Duration (seconds):")
        dur_label.pack(anchor="w")
        
        self.duration_var = ctk.StringVar(value="30")
        self.duration_menu = ctk.CTkOptionMenu(
            dur_frame,
            values=["15", "30", "60", "Full Audio"],
            variable=self.duration_var,
            width=150
        )
        self.duration_menu.pack(anchor="w", pady=5)
        
        # Effects
        fx_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        fx_frame.pack(side="left", expand=True, fill="x")
        
        fx_label = ctk.CTkLabel(fx_frame, text="Effects Intensity:")
        fx_label.pack(anchor="w")
        
        self.effects_var = ctk.StringVar(value="heavy")
        self.effects_menu = ctk.CTkOptionMenu(
            fx_frame,
            values=["subtle", "heavy"],
            variable=self.effects_var,
            width=150
        )
        self.effects_menu.pack(anchor="w", pady=5)
        
        # Version
        ver_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        ver_frame.pack(side="left", expand=True, fill="x")
        
        ver_label = ctk.CTkLabel(ver_frame, text="Generation Mode:")
        ver_label.pack(anchor="w")
        
        self.version_var = ctk.StringVar(value="v3 (Beat-Sync)")
        self.version_menu = ctk.CTkOptionMenu(
            ver_frame,
            values=["v2 (Fast)", "v3 (Beat-Sync)"],
            variable=self.version_var,
            width=150
        )
        self.version_menu.pack(anchor="w", pady=5)
        
        # ═══════════════════════════════════════════════════════════════
        # Section 4: Generate Button
        # ═══════════════════════════════════════════════════════════════
        self.generate_btn = ctk.CTkButton(
            self.main_frame,
            text="🚀  GENERATE VIDEO",
            font=ctk.CTkFont(size=18, weight="bold"),
            height=55,
            command=self._start_generation
        )
        self.generate_btn.pack(fill="x", pady=20)
        
        # ═══════════════════════════════════════════════════════════════
        # Section 5: Progress
        # ═══════════════════════════════════════════════════════════════
        progress_frame = ctk.CTkFrame(self.main_frame)
        progress_frame.pack(fill="x", pady=10)
        
        self.progress_label = ctk.CTkLabel(
            progress_frame,
            text="Ready to generate",
            font=ctk.CTkFont(size=14)
        )
        self.progress_label.pack(anchor="w", padx=15, pady=(15, 10))
        
        self.progress_bar = ctk.CTkProgressBar(progress_frame, height=20)
        self.progress_bar.pack(fill="x", padx=15, pady=(0, 10))
        self.progress_bar.set(0)
        
        self.status_label = ctk.CTkLabel(
            progress_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.status_label.pack(anchor="w", padx=15, pady=(0, 15))
        
        # ═══════════════════════════════════════════════════════════════
        # Section 6: Output Actions
        # ═══════════════════════════════════════════════════════════════
        output_frame = ctk.CTkFrame(self.main_frame)
        output_frame.pack(fill="x", pady=10)
        
        output_row = ctk.CTkFrame(output_frame, fg_color="transparent")
        output_row.pack(fill="x", padx=15, pady=15)
        
        self.open_folder_btn = ctk.CTkButton(
            output_row,
            text="📂 Open Output Folder",
            width=180,
            height=40,
            fg_color="gray30",
            state="disabled",
            command=self._open_output_folder
        )
        self.open_folder_btn.pack(side="left", padx=(0, 10))
        
        self.play_video_btn = ctk.CTkButton(
            output_row,
            text="▶️ Play Video",
            width=180,
            height=40,
            fg_color="gray30",
            state="disabled",
            command=self._play_video
        )
        self.play_video_btn.pack(side="left")
        
    def _browse_audio(self):
        """Open file dialog to select audio."""
        filetypes = [
            ("Audio files", "*.mp3 *.wav *.flac *.m4a *.ogg"),
            ("MP3 files", "*.mp3"),
            ("WAV files", "*.wav"),
            ("All files", "*.*")
        ]
        filepath = filedialog.askopenfilename(filetypes=filetypes)
        if filepath:
            self.audio_path = Path(filepath)
            self.audio_entry.delete(0, "end")
            self.audio_entry.insert(0, str(self.audio_path))
            
    def _set_prompt(self, prompt: str):
        """Set prompt from preset."""
        self.prompt_entry.delete("0.0", "end")
        self.prompt_entry.insert("0.0", prompt)
        
    def _start_generation(self):
        """Start video generation in background thread."""
        if self.is_generating:
            messagebox.showwarning("Busy", "Generation already in progress!")
            return
            
        # Validate audio
        audio_text = self.audio_entry.get().strip()
        if not audio_text:
            messagebox.showerror("Error", "Please select an audio file!")
            return
            
        self.audio_path = Path(audio_text)
        if not self.audio_path.exists():
            messagebox.showerror("Error", f"Audio file not found: {self.audio_path}")
            return
            
        # Get settings
        prompt = self.prompt_entry.get("0.0", "end").strip()
        duration = self.duration_var.get()
        effects = self.effects_var.get()
        version = self.version_var.get()
        
        # Start generation thread
        self.is_generating = True
        self.generate_btn.configure(state="disabled", text="⏳ Generating...")
        self.progress_bar.set(0)
        self.progress_label.configure(text="Starting...")
        
        thread = threading.Thread(
            target=self._run_generation,
            args=(prompt, duration, effects, version),
            daemon=True
        )
        thread.start()
        
    def _run_generation(self, prompt: str, duration: str, effects: str, version: str):
        """Run generation in background."""
        try:
            # Get absolute paths
            app_dir = Path(__file__).parent.resolve()
            
            # Build output path
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_name = f"video_{self.audio_path.stem}_{timestamp}.mp4"
            output_dir = app_dir / "outputs"
            output_dir.mkdir(exist_ok=True)
            self.output_path = output_dir / output_name
            
            # Determine command
            if "v3" in version:
                cmd_name = "generate-v3"
            else:
                cmd_name = "generate"
            
            # Build command with absolute paths
            main_py = app_dir / "main.py"
            cmd = [
                sys.executable, str(main_py), cmd_name,
                "--audio", str(self.audio_path.resolve()),
                "--prompt", prompt,
                "--output", str(self.output_path),
                "--effects", effects
            ]
            
            if duration != "Full Audio":
                cmd.extend(["--duration", duration])
            
            print(f"Running command: {' '.join(cmd)}")
            self._update_status("Initializing pipeline...")
            self._update_progress(0.05)
            
            # Force UTF-8 encoding for subprocess
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            # Run process
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                cwd=str(app_dir),
                encoding='utf-8',
                errors='replace',
                env=env
            )
            
            # Monitor output
            phases = {
                "Beat-Sync Analysis": 0.1,
                "Generating keyframes": 0.15,
                "Loading model": 0.2,
                "Model loaded": 0.25,
                "Dynamic generation": 0.3,
                "generation": 0.5,
                "Beat-Sync Effects": 0.7,
                "Applying effects": 0.8,
                "Compositing": 0.9,
                "VIDEO COMPLETE": 1.0
            }
            
            error_output = []
            for line in process.stdout:
                line = line.strip()
                print(line)  # Log to console
                if line:
                    # Capture potential errors
                    if "error" in line.lower() or "exception" in line.lower() or "traceback" in line.lower():
                        error_output.append(line)
                    
                    # Update status with relevant info
                    for phase, progress in phases.items():
                        if phase.lower() in line.lower():
                            self._update_status(phase)
                            self._update_progress(progress)
                            break
                    
                    # Check for section info
                    if "section:" in line.lower() or "VERSE" in line or "CHORUS" in line or "DROP" in line:
                        self._update_status(line[:60])
            
            process.wait()
            
            # Check if output file exists (success indicator)
            if self.output_path.exists():
                self._generation_complete()
            elif process.returncode == 0:
                self._generation_complete()
            else:
                error_msg = "\n".join(error_output[-5:]) if error_output else "Generation failed. Check console for details."
                self._generation_failed(error_msg)
                
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            self._generation_failed(str(e))
            
    def _update_status(self, text: str):
        """Update status label (thread-safe)."""
        self.after(0, lambda: self.status_label.configure(text=text))
        
    def _update_progress(self, value: float):
        """Update progress bar (thread-safe)."""
        self.after(0, lambda: self.progress_bar.set(min(value, 1.0)))
        self.after(0, lambda: self.progress_label.configure(text=f"Progress: {int(value*100)}%"))
        
    def _generation_complete(self):
        """Handle successful generation."""
        def update():
            self.is_generating = False
            self.generate_btn.configure(state="normal", text="🚀  GENERATE VIDEO")
            self.progress_bar.set(1.0)
            self.progress_label.configure(text="✅ Complete!")
            self.status_label.configure(text=f"Output: {self.output_path}")
            self.open_folder_btn.configure(state="normal")
            self.play_video_btn.configure(state="normal")
            messagebox.showinfo("Success", f"Video generated!\n\n{self.output_path}")
            
        self.after(0, update)
        
    def _generation_failed(self, error: str):
        """Handle failed generation."""
        def update():
            self.is_generating = False
            self.generate_btn.configure(state="normal", text="🚀  GENERATE VIDEO")
            self.progress_label.configure(text="❌ Failed")
            self.status_label.configure(text=error[:100])
            messagebox.showerror("Error", f"Generation failed:\n{error}")
            
        self.after(0, update)
        
    def _open_output_folder(self):
        """Open output folder in explorer."""
        if self.output_path and self.output_path.parent.exists():
            os.startfile(str(self.output_path.parent))
            
    def _play_video(self):
        """Play the generated video."""
        if self.output_path and self.output_path.exists():
            os.startfile(str(self.output_path))


def main():
    app = AudioVisualApp()
    app.mainloop()


if __name__ == "__main__":
    main()
