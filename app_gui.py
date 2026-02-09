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
        self.geometry("700x950")
        self.minsize(600, 850)
        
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
        # Section 2.5: Lyrics (Optional)
        # ═══════════════════════════════════════════════════════════════
        lyrics_frame = ctk.CTkFrame(self.main_frame)
        lyrics_frame.pack(fill="x", pady=10)
        
        lyrics_header = ctk.CTkFrame(lyrics_frame, fg_color="transparent")
        lyrics_header.pack(fill="x", padx=15, pady=(15, 5))
        
        lyrics_label = ctk.CTkLabel(
            lyrics_header,
            text="📝 Lyrics (Optional)",
            font=ctk.CTkFont(size=16, weight="bold")
        )
        lyrics_label.pack(side="left")
        
        self.lyrics_file_btn = ctk.CTkButton(
            lyrics_header,
            text="Load LRC/SRT",
            width=100,
            height=28,
            fg_color="gray30",
            command=self._browse_lyrics
        )
        self.lyrics_file_btn.pack(side="right")
        
        self.lyrics_entry = ctk.CTkTextbox(
            lyrics_frame,
            height=70,
            font=ctk.CTkFont(size=12)
        )
        self.lyrics_entry.pack(fill="x", padx=15, pady=(5, 10))
        self.lyrics_entry.insert("0.0", "Enter lyrics here (one line per row)\nor load an LRC/SRT file...")
        
        # Lyrics options row
        lyrics_options = ctk.CTkFrame(lyrics_frame, fg_color="transparent")
        lyrics_options.pack(fill="x", padx=15, pady=(0, 10))
        
        # Auto-sync checkbox
        self.auto_sync_var = ctk.BooleanVar(value=True)
        self.auto_sync_check = ctk.CTkCheckBox(
            lyrics_options,
            text="🔄 Auto-sync",
            variable=self.auto_sync_var,
            font=ctk.CTkFont(size=11),
            width=100
        )
        self.auto_sync_check.pack(side="left", padx=(0, 15))
        
        # Lyrics Style dropdown
        style_label = ctk.CTkLabel(lyrics_options, text="Style:", font=ctk.CTkFont(size=11))
        style_label.pack(side="left", padx=(0, 5))
        
        self.lyrics_style_var = ctk.StringVar(value="Neon")
        self.lyrics_style_menu = ctk.CTkOptionMenu(
            lyrics_options,
            values=["Simple", "Glow", "Neon", "Neon Pink", "Graffiti", "3D Shadow", "Karaoke"],
            variable=self.lyrics_style_var,
            width=100,
            height=25
        )
        self.lyrics_style_menu.pack(side="left", padx=(0, 15))
        
        # Background Theme dropdown
        theme_label = ctk.CTkLabel(lyrics_options, text="Background:", font=ctk.CTkFont(size=11))
        theme_label.pack(side="left", padx=(0, 5))
        
        self.lyrics_theme_var = ctk.StringVar(value="None")
        self.lyrics_theme_menu = ctk.CTkOptionMenu(
            lyrics_options,
            values=["None", "Gradient", "Particles", "Noir", "Clouds"],
            variable=self.lyrics_theme_var,
            width=100,
            height=25
        )
        self.lyrics_theme_menu.pack(side="left")
        
        # Store lyrics file path
        self.lyrics_file_path: Optional[Path] = None
        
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
        
        # Preset selector
        preset_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        preset_frame.pack(side="left", expand=True, fill="x")
        
        preset_label = ctk.CTkLabel(preset_frame, text="🎨 Preset:")
        preset_label.pack(anchor="w")
        
        self.preset_var = ctk.StringVar(value="Custom")
        self.preset_menu = ctk.CTkOptionMenu(
            preset_frame,
            values=["Custom", "Neon Beats", "Cinematic Noir", "EDM Energy", "Karaoke Classic", "Spotify Style"],
            variable=self.preset_var,
            width=150,
            command=self._on_preset_change
        )
        self.preset_menu.pack(anchor="w", pady=5)
        
        # Second settings row for more options
        settings_row2 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        settings_row2.pack(fill="x", padx=15, pady=(0, 15))
        
        # Generation Mode
        mode_frame = ctk.CTkFrame(settings_row2, fg_color="transparent")
        mode_frame.pack(side="left", expand=True, fill="x")
        
        mode_label = ctk.CTkLabel(mode_frame, text="Mode:")
        mode_label.pack(anchor="w")
        
        self.mode_var = ctk.StringVar(value="Visualizer (Circular)")
        self.mode_menu = ctk.CTkOptionMenu(
            mode_frame,
            values=[
                "Visualizer (Circular)",
                "Visualizer (Bars)", 
                "Visualizer (Wave)",
                "Visualizer (Particles)",
                "Visualizer (Spectrum)",
                "AI v3 (Beat-Sync)",
                "AI v2 (Fast)"
            ],
            variable=self.mode_var,
            width=175
        )
        self.mode_menu.pack(anchor="w", pady=5)
        
        # Color Palette
        palette_frame = ctk.CTkFrame(settings_row2, fg_color="transparent")
        palette_frame.pack(side="left", expand=True, fill="x")
        
        palette_label = ctk.CTkLabel(palette_frame, text="Color Palette:")
        palette_label.pack(anchor="w")
        
        self.palette_var = ctk.StringVar(value="neon")
        self.palette_menu = ctk.CTkOptionMenu(
            palette_frame,
            values=["neon", "fire", "ocean", "purple", "rainbow", "spotify", "sunset"],
            variable=self.palette_var,
            width=150
        )
        self.palette_menu.pack(anchor="w", pady=5)
        
        # Format
        format_frame = ctk.CTkFrame(settings_row2, fg_color="transparent")
        format_frame.pack(side="left", expand=True, fill="x")
        
        format_label = ctk.CTkLabel(format_frame, text="Format:")
        format_label.pack(anchor="w")
        
        self.format_var = ctk.StringVar(value="Vertical (Reels)")
        self.format_menu = ctk.CTkOptionMenu(
            format_frame,
            values=["Vertical (Reels)", "Horizontal"],
            variable=self.format_var,
            width=150
        )
        self.format_menu.pack(anchor="w", pady=5)
        
        # Text Animation
        anim_frame = ctk.CTkFrame(settings_row2, fg_color="transparent")
        anim_frame.pack(side="left", expand=True, fill="x")
        
        anim_label = ctk.CTkLabel(anim_frame, text="Text Animation:")
        anim_label.pack(anchor="w")
        
        self.text_anim_var = ctk.StringVar(value="word_by_word")
        self.text_anim_menu = ctk.CTkOptionMenu(
            anim_frame,
            values=["word_by_word", "letter_by_letter", "pop_in", "slide_up", "fade_in", "wave", "shake"],
            variable=self.text_anim_var,
            width=140
        )
        self.text_anim_menu.pack(anchor="w", pady=5)
        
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
            width=140,
            height=40,
            fg_color="gray30",
            state="disabled",
            command=self._play_video
        )
        self.play_video_btn.pack(side="left", padx=(0, 10))
        
        self.export_lyrics_btn = ctk.CTkButton(
            output_row,
            text="📝 Export Lyrics",
            width=140,
            height=40,
            fg_color="gray30",
            state="disabled",
            command=self._export_lyrics
        )
        self.export_lyrics_btn.pack(side="left")
        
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
    
    def _on_preset_change(self, preset_name: str):
        """Apply preset settings when changed."""
        preset_map = {
            "Neon Beats": {"style": "neon", "palette": "neon", "mode": "Visualizer (Circular)", "anim": "word_by_word"},
            "Cinematic Noir": {"style": "minimal_glow", "palette": "purple", "mode": "Visualizer (Spectrum)", "anim": "fade_in"},
            "EDM Energy": {"style": "graffiti", "palette": "fire", "mode": "Visualizer (Particles)", "anim": "shake"},
            "Karaoke Classic": {"style": "karaoke", "palette": "ocean", "mode": "Visualizer (Wave)", "anim": "word_by_word"},
            "Spotify Style": {"style": "minimal_glow", "palette": "spotify", "mode": "Visualizer (Circular)", "anim": "slide_up"},
        }
        
        if preset_name in preset_map:
            settings = preset_map[preset_name]
            self.lyrics_style_var.set(settings["style"].replace("_", " ").title().replace("Minimal Glow", "Glow"))
            self.palette_var.set(settings["palette"])
            self.mode_var.set(settings["mode"])
            self.text_anim_var.set(settings["anim"])
        
    def _browse_lyrics(self):
        """Open file dialog to select lyrics file."""
        filetypes = [
            ("Lyrics files", "*.lrc *.srt *.txt"),
            ("LRC files", "*.lrc"),
            ("SRT files", "*.srt"),
            ("Text files", "*.txt"),
            ("All files", "*.*")
        ]
        filepath = filedialog.askopenfilename(filetypes=filetypes)
        if filepath:
            self.lyrics_file_path = Path(filepath)
            # Load and display the lyrics
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.lyrics_entry.delete("0.0", "end")
                self.lyrics_entry.insert("0.0", content[:500])  # Show first 500 chars
                self.lyrics_file_btn.configure(text=f"✓ {self.lyrics_file_path.name[:15]}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load lyrics: {e}")
        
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
        mode = self.mode_var.get()
        palette = self.palette_var.get()
        video_format = self.format_var.get()
        
        # Start generation thread
        self.is_generating = True
        self.generate_btn.configure(state="disabled", text="⏳ Generating...")
        self.progress_bar.set(0)
        self.progress_label.configure(text="Starting...")
        
        thread = threading.Thread(
            target=self._run_generation,
            args=(prompt, duration, effects, mode, palette, video_format),
            daemon=True
        )
        thread.start()
        
    def _run_generation(self, prompt: str, duration: str, effects: str, mode: str, palette: str, video_format: str):
        """Run generation in background."""
        try:
            # Get absolute paths
            app_dir = Path(__file__).parent.resolve()
            
            # Build output path
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_dir = app_dir / "outputs"
            output_dir.mkdir(exist_ok=True)
            
            # Determine command based on mode
            main_py = app_dir / "main.py"
            
            if "Visualizer" in mode:
                # Extract style from mode: "Visualizer (Circular)" -> "circular"
                style = mode.split("(")[1].rstrip(")").lower()
                output_name = f"viz_{self.audio_path.stem}_{style}_{timestamp}.mp4"
                self.output_path = output_dir / output_name
                
                # Build visualize command
                cmd = [
                    sys.executable, str(main_py), "visualize",
                    "--audio", str(self.audio_path.resolve()),
                    "--style", style,
                    "--palette", palette,
                    "--output", str(self.output_path),
                ]
                
                # Add lyrics if provided
                if hasattr(self, 'lyrics_file_path') and self.lyrics_file_path and self.lyrics_file_path.exists():
                    cmd.extend(["--lyrics-file", str(self.lyrics_file_path)])
                else:
                    # Check if user entered lyrics manually
                    lyrics_text = self.lyrics_entry.get("0.0", "end").strip()
                    if lyrics_text and not lyrics_text.startswith("Enter lyrics"):
                        cmd.extend(["--lyrics", lyrics_text])
                        # Add auto-sync flag if enabled
                        if hasattr(self, 'auto_sync_var') and self.auto_sync_var.get():
                            cmd.append("--auto-sync")
                
                # Add lyrics style option
                if hasattr(self, 'lyrics_style_var'):
                    style_map = {
                        "Simple": "simple", "Glow": "minimal_glow", "Neon": "neon",
                        "Neon Pink": "neon_pink", "Graffiti": "graffiti", 
                        "3D Shadow": "shadow_3d", "Karaoke": "karaoke"
                    }
                    style = style_map.get(self.lyrics_style_var.get(), "neon")
                    cmd.extend(["--lyrics-style", style])
                
                # Add format flag (only pass --vertical when enabled)
                if "Vertical" in video_format:
                    cmd.append("--vertical")
                    
            else:
                # AI generation modes
                output_name = f"video_{self.audio_path.stem}_{timestamp}.mp4"
                self.output_path = output_dir / output_name
                
                if "v3" in mode:
                    cmd_name = "generate-v3"
                else:
                    cmd_name = "generate"
                
                cmd = [
                    sys.executable, str(main_py), cmd_name,
                    "--audio", str(self.audio_path.resolve()),
                    "--prompt", prompt,
                    "--output", str(self.output_path),
                    "--effects", effects
                ]
            
            # Add duration if specified
            if duration != "Full Audio":
                cmd.extend(["--duration", duration])
            
            print(f"Running command: {' '.join(cmd)}")
            self._update_status("Initializing...")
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
            
            # Monitor output - phases for different modes
            phases = {
                "Loading audio": 0.1,
                "Analyzing": 0.15,
                "Rendering": 0.3,
                "circular": 0.5,
                "bars": 0.5,
                "wave": 0.5,
                "Generated": 0.7,
                "Compositing": 0.85,
                "COMPLETE": 1.0,
                "VIDEO COMPLETE": 1.0,
                "VISUALIZER COMPLETE": 1.0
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
            self.export_lyrics_btn.configure(state="normal")
            messagebox.showinfo("Success", f"Video generated!\n\n{self.output_path}\n\nLyrics exported as LRC, SRT, and JSON files.")
            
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
    
    def _export_lyrics(self):
        """Export lyrics to LRC/SRT/JSON format."""
        if not self.output_path:
            messagebox.showwarning("No Output", "Generate a video first!")
            return
        
        # Find existing lyrics files
        output_stem = self.output_path.stem
        output_dir = self.output_path.parent
        
        lrc_path = output_dir / f"{output_stem}.lrc"
        srt_path = output_dir / f"{output_stem}.srt"
        json_path = output_dir / f"{output_stem}_lyrics.json"
        
        # Check if files exist
        existing_files = []
        if lrc_path.exists():
            existing_files.append(f"LRC: {lrc_path.name}")
        if srt_path.exists():
            existing_files.append(f"SRT: {srt_path.name}")
        if json_path.exists():
            existing_files.append(f"JSON: {json_path.name}")
        
        if existing_files:
            # Open folder and show what's available
            files_list = "\n".join(existing_files)
            result = messagebox.askyesno(
                "Lyrics Files Found",
                f"Lyrics files found:\n\n{files_list}\n\nOpen the output folder to edit them?"
            )
            if result:
                os.startfile(str(output_dir))
        else:
            messagebox.showinfo(
                "No Lyrics Found",
                "No lyrics files found. Run generation again to create lyrics."
            )


def main():
    app = AudioVisualApp()
    app.mainloop()


if __name__ == "__main__":
    main()
