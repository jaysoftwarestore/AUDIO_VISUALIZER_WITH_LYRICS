"""
Audio-to-Visual Studio v3.0 - Tabbed GUI
==========================================
Five-step workflow: Audio → Lyrics → Visualizer → AI Video → Veo3 Dataset
"""

import os
import sys
import threading
import time
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict
import customtkinter as ctk
from tkinter import filedialog, messagebox
import subprocess

# Ray import for distributed processing
try:
    import ray
    RAY_AVAILABLE = True
except ImportError:
    RAY_AVAILABLE = False
    print("Warning: Ray not installed. Veo3 distributed processing disabled.")

# Resolve app directory (handles PyInstaller frozen mode)
def _get_app_dir():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent.resolve()
    return Path(__file__).parent.resolve()

APP_DIR = _get_app_dir()

# Modern dark theme
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Color scheme
COLORS = {
    "bg": "#1a1a2e",
    "card": "#16213e",
    "accent": "#e94560",
    "accent2": "#0f3460",
    "success": "#4ade80",
    "warning": "#fbbf24",
    "text": "#ffffff",
    "text_dim": "#a0a0a0"
}


class TabbedApp(ctk.CTk):
    """Audio-to-Visual Studio with tabbed workflow."""
    
    def __init__(self):
        super().__init__()
        
        self.title("🎬 Audio-to-Visual Studio v3")
        self.geometry("950x800")
        self.minsize(900, 750)
        self.configure(fg_color=COLORS["bg"])
        
        # State
        self.audio_path: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.lyrics_synced = False
        self.is_generating = False
        
        # Track all child processes for cleanup on close
        self._child_processes: list = []
        
        # Veo3 state
        self.veo3_jobs: Dict[str, Dict] = {}
        self.veo3_processor = None
        self._init_ray()
        
        self._build_ui()
        
        # On close, shutdown Ray
        self.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _init_ray(self):
        """Initialize Ray for distributed processing."""
        if RAY_AVAILABLE:
            try:
                if not ray.is_initialized():
                    # Try to connect to existing cluster first
                    try:
                        ray.init(address="auto", ignore_reinit_error=True)
                        print("Connected to existing Ray cluster")
                    except:
                        # Start new cluster
                        ray.init(
                            include_dashboard=True,
                            dashboard_host="0.0.0.0",
                            dashboard_port=8265,
                            ignore_reinit_error=True
                        )
                        print("Ray initialized. Dashboard: http://localhost:8265")
            except Exception as e:
                print(f"Ray init warning: {e} (Veo3 will use direct processing)")
    
    def _on_close(self):
        """Clean shutdown — kill all child processes instantly."""
        # Kill all tracked child processes and their process trees
        for proc in self._child_processes:
            try:
                if proc.poll() is None:  # Still running
                    # Use taskkill /T /F to kill the entire process tree on Windows
                    if sys.platform == 'win32':
                        subprocess.run(
                            ['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                            capture_output=True, timeout=5
                        )
                    else:
                        import signal
                        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except Exception:
                try:
                    proc.kill()  # Fallback: force kill
                except Exception:
                    pass
        self._child_processes.clear()
        
        if RAY_AVAILABLE and ray.is_initialized():
            ray.shutdown()
        self.destroy()
        
    def _build_ui(self):
        """Build the tabbed interface."""
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS["card"], height=70, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        title = ctk.CTkLabel(
            header,
            text="🎬 Audio-to-Visual Studio",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title.pack(side="left", padx=25, pady=15)
        
        # Version badge
        badge = ctk.CTkLabel(
            header,
            text="v3.0 • Tabbed Workflow",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["accent"],
            fg_color=COLORS["accent2"],
            corner_radius=8,
            padx=10, pady=4
        )
        badge.pack(side="left", padx=10)
        
        # Tabview
        self.tabs = ctk.CTkTabview(self, fg_color=COLORS["card"])
        self.tabs.pack(fill="both", expand=True, padx=20, pady=15)
        
        # Create tabs - 6 steps
        self.tab_audio = self.tabs.add("1️⃣ Audio")
        self.tab_lyrics = self.tabs.add("2️⃣ Lyrics")
        self.tab_visualizer = self.tabs.add("3️⃣ Visualizer")
        self.tab_ai_video = self.tabs.add("4️⃣ AI Video")
        self.tab_veo3 = self.tabs.add("5️⃣ Veo3")
        self.tab_lyrics_sync = self.tabs.add("🎤 Lyrics Sync")
        
        self._build_audio_tab()
        self._build_lyrics_tab()
        self._build_visualizer_tab()
        self._build_ai_video_tab()
        self._build_veo3_tab()
        self._build_lyrics_sync_tab()
        
        # Bottom status bar
        self._build_status_bar()
        
    def _build_audio_tab(self):
        """Build Audio Selection tab."""
        content = ctk.CTkFrame(self.tab_audio, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Instructions
        inst = ctk.CTkLabel(
            content,
            text="Step 1: Select your audio file",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        inst.pack(anchor="w", pady=(0, 20))
        
        # Audio selection card
        card = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        card.pack(fill="x", pady=10)
        
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=20)
        
        self.audio_entry = ctk.CTkEntry(
            inner,
            placeholder_text="Select audio file (MP3, WAV, FLAC)...",
            height=50,
            font=ctk.CTkFont(size=14)
        )
        self.audio_entry.pack(side="left", fill="x", expand=True, padx=(0, 15))
        
        browse_btn = ctk.CTkButton(
            inner,
            text="📂 Browse",
            width=120,
            height=50,
            fg_color=COLORS["accent"],
            hover_color="#d13a52",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._browse_audio
        )
        browse_btn.pack(side="right")
        
        # Audio info
        self.audio_info = ctk.CTkLabel(
            content,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=COLORS["text_dim"]
        )
        self.audio_info.pack(anchor="w", pady=10)
        
        # Next step button
        self.next_to_lyrics_btn = ctk.CTkButton(
            content,
            text="Continue to Lyrics →",
            width=200,
            height=50,
            fg_color="gray40",
            state="disabled",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=lambda: self.tabs.set("2️⃣ Lyrics")
        )
        self.next_to_lyrics_btn.pack(pady=30)
        
    def _build_lyrics_tab(self):
        """Build Lyrics Generation tab."""
        content = ctk.CTkFrame(self.tab_lyrics, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Instructions
        inst = ctk.CTkLabel(
            content,
            text="Step 2: Generate & Edit Lyrics",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        inst.pack(anchor="w", pady=(0, 10))
        
        hint = ctk.CTkLabel(
            content,
            text="Auto-transcribe from audio OR paste your own lyrics",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        hint.pack(anchor="w", pady=(0, 15))
        
        # Action buttons row
        btn_row = ctk.CTkFrame(content, fg_color="transparent")
        btn_row.pack(fill="x", pady=10)
        
        self.generate_lyrics_btn = ctk.CTkButton(
            btn_row,
            text="🎤 Auto-Transcribe",
            width=160,
            height=45,
            fg_color=COLORS["accent"],
            hover_color="#d13a52",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._generate_lyrics
        )
        self.generate_lyrics_btn.pack(side="left", padx=(0, 10))
        
        load_lrc_btn = ctk.CTkButton(
            btn_row,
            text="📄 Load LRC/SRT",
            width=140,
            height=45,
            fg_color=COLORS["accent2"],
            command=self._load_lyrics_file
        )
        load_lrc_btn.pack(side="left", padx=(0, 10))
        
        clear_btn = ctk.CTkButton(
            btn_row,
            text="✖ Clear",
            width=80,
            height=45,
            fg_color="gray40",
            command=self._clear_lyrics
        )
        clear_btn.pack(side="left")
        
        # Lyrics text area
        self.lyrics_text = ctk.CTkTextbox(
            content,
            height=250,
            font=ctk.CTkFont(size=13),
            fg_color="#0d1b2a",
            border_color=COLORS["accent2"],
            border_width=2
        )
        self.lyrics_text.pack(fill="both", expand=True, pady=15)
        self.lyrics_text.insert("0.0", "Lyrics will appear here...\n\nYou can:\n• Click 'Auto-Transcribe' to generate from audio\n• Load an existing LRC/SRT file\n• Type or paste lyrics manually")
        
        # Lyrics status
        self.lyrics_status = ctk.CTkLabel(
            content,
            text="⚠️ No lyrics generated yet",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["warning"]
        )
        self.lyrics_status.pack(anchor="w")
        
        # Export and Next buttons
        bottom_row = ctk.CTkFrame(content, fg_color="transparent")
        bottom_row.pack(fill="x", pady=15)
        
        self.export_lrc_btn = ctk.CTkButton(
            bottom_row,
            text="💾 Export LRC",
            width=120,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._export_lrc
        )
        self.export_lrc_btn.pack(side="left", padx=(0, 10))
        
        self.export_srt_btn = ctk.CTkButton(
            bottom_row,
            text="💾 Export SRT",
            width=120,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._export_srt
        )
        self.export_srt_btn.pack(side="left")
        
        self.next_to_video_btn = ctk.CTkButton(
            bottom_row,
            text="Continue to Video →",
            width=200,
            height=45,
            fg_color=COLORS["success"],
            hover_color="#22c55e",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=lambda: self.tabs.set("3️⃣ Visualizer")
        )
        self.next_to_video_btn.pack(side="right")
        
    def _build_visualizer_tab(self):
        """Build Visualizer Generation tab."""
        content = ctk.CTkFrame(self.tab_visualizer, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Instructions
        inst = ctk.CTkLabel(
            content,
            text="Step 3: Generate Video",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        inst.pack(anchor="w", pady=(0, 15))
        
        # Settings row
        settings = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        settings.pack(fill="x", pady=10)
        
        settings_inner = ctk.CTkFrame(settings, fg_color="transparent")
        settings_inner.pack(fill="x", padx=20, pady=15)
        
        # Style
        ctk.CTkLabel(settings_inner, text="Style:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 5))
        self.style_var = ctk.StringVar(value="circular")
        style_menu = ctk.CTkOptionMenu(
            settings_inner,
            values=["circular", "bars", "wave", "particles", "spectrum"],
            variable=self.style_var,
            width=120
        )
        style_menu.pack(side="left", padx=(0, 20))
        
        # Palette
        ctk.CTkLabel(settings_inner, text="Colors:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 5))
        self.palette_var = ctk.StringVar(value="neon")
        palette_menu = ctk.CTkOptionMenu(
            settings_inner,
            values=["neon", "fire", "ocean", "purple", "rainbow", "spotify", "sunset"],
            variable=self.palette_var,
            width=120
        )
        palette_menu.pack(side="left", padx=(0, 20))
        
        # Text Style
        ctk.CTkLabel(settings_inner, text="Text:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 5))
        self.text_style_var = ctk.StringVar(value="neon")
        text_menu = ctk.CTkOptionMenu(
            settings_inner,
            values=["simple", "neon", "karaoke", "minimal_glow", "graffiti"],
            variable=self.text_style_var,
            width=120
        )
        text_menu.pack(side="left")
        
        # Format selection
        format_frame = ctk.CTkFrame(content, fg_color="transparent")
        format_frame.pack(fill="x", pady=15)
        
        self.format_var = ctk.StringVar(value="vertical")
        
        vertical_btn = ctk.CTkRadioButton(
            format_frame,
            text="📱 Vertical (Reels/TikTok)",
            variable=self.format_var,
            value="vertical",
            font=ctk.CTkFont(size=13)
        )
        vertical_btn.pack(side="left", padx=(0, 30))
        
        horizontal_btn = ctk.CTkRadioButton(
            format_frame,
            text="🖥️ Horizontal (YouTube)",
            variable=self.format_var,
            value="horizontal",
            font=ctk.CTkFont(size=13)
        )
        horizontal_btn.pack(side="left")
        
        # Progress area
        progress_frame = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        progress_frame.pack(fill="x", pady=15)
        
        progress_inner = ctk.CTkFrame(progress_frame, fg_color="transparent")
        progress_inner.pack(fill="x", padx=20, pady=15)
        
        self.video_progress = ctk.CTkProgressBar(progress_inner, height=12)
        self.video_progress.pack(fill="x", pady=(0, 10))
        self.video_progress.set(0)
        
        self.video_status = ctk.CTkLabel(
            progress_inner,
            text="Ready to generate",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        self.video_status.pack(anchor="w")
        
        # Generate button
        self.generate_video_btn = ctk.CTkButton(
            content,
            text="🚀 Generate Video",
            width=250,
            height=60,
            fg_color=COLORS["accent"],
            hover_color="#d13a52",
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self._generate_video
        )
        self.generate_video_btn.pack(pady=20)
        
        # Output buttons
        output_row = ctk.CTkFrame(content, fg_color="transparent")
        output_row.pack(fill="x")
        
        self.open_folder_btn = ctk.CTkButton(
            output_row,
            text="📂 Open Folder",
            width=130,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._open_folder
        )
        self.open_folder_btn.pack(side="left", padx=(0, 10))
        
        self.play_btn = ctk.CTkButton(
            output_row,
            text="▶️ Play Video",
            width=130,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._play_video
        )
        self.play_btn.pack(side="left")
    
    def _build_ai_video_tab(self):
        """Build AI Video Generation tab (V3 Beat-Sync Pipeline)."""
        content = ctk.CTkFrame(self.tab_ai_video, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        inst = ctk.CTkLabel(
            content,
            text="🤖 AI Video Generation (V3 Beat-Sync)",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        inst.pack(anchor="w", pady=(0, 10))
        
        hint = ctk.CTkLabel(
            content,
            text="Generate AI videos synced to music beats using advanced ML pipeline",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        hint.pack(anchor="w", pady=(0, 15))
        
        # Prompt
        prompt_frame = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        prompt_frame.pack(fill="x", pady=10)
        
        prompt_inner = ctk.CTkFrame(prompt_frame, fg_color="transparent")
        prompt_inner.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(prompt_inner, text="Video Prompt:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        
        self.ai_prompt = ctk.CTkTextbox(
            prompt_inner,
            height=80,
            font=ctk.CTkFont(size=12),
            fg_color="#0d1b2a"
        )
        self.ai_prompt.pack(fill="x", pady=10)
        self.ai_prompt.insert("0.0", "Cinematic music video, neon lights, abstract visuals, futuristic city")
        
        # Settings row
        settings_row = ctk.CTkFrame(content, fg_color="transparent")
        settings_row.pack(fill="x", pady=10)
        
        # Pipeline Mode
        mode_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        mode_frame.pack(side="left", padx=(0, 20))
        ctk.CTkLabel(mode_frame, text="Pipeline:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.ai_mode_var = ctk.StringVar(value="v3")
        ai_mode_menu = ctk.CTkOptionMenu(
            mode_frame,
            values=["v3", "v2"],
            variable=self.ai_mode_var,
            width=80
        )
        ai_mode_menu.pack(anchor="w", pady=5)
        
        # Duration
        dur_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        dur_frame.pack(side="left", padx=(0, 20))
        ctk.CTkLabel(dur_frame, text="Duration (s):", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.ai_duration_var = ctk.StringVar(value="30")
        ai_dur_entry = ctk.CTkEntry(dur_frame, textvariable=self.ai_duration_var, width=80)
        ai_dur_entry.pack(anchor="w", pady=5)
        
        # Effects
        fx_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        fx_frame.pack(side="left", padx=(0, 20))
        ctk.CTkLabel(fx_frame, text="Effects:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.ai_effects_var = ctk.StringVar(value="zoom_pulse,flash")
        ai_fx_entry = ctk.CTkEntry(fx_frame, textvariable=self.ai_effects_var, width=150)
        ai_fx_entry.pack(anchor="w", pady=5)
        
        # Palette
        pal_frame = ctk.CTkFrame(settings_row, fg_color="transparent")
        pal_frame.pack(side="left")
        ctk.CTkLabel(pal_frame, text="Palette:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.ai_palette_var = ctk.StringVar(value="neon")
        ai_pal_menu = ctk.CTkOptionMenu(
            pal_frame,
            values=["neon", "fire", "ocean", "purple", "rainbow", "sunset"],
            variable=self.ai_palette_var,
            width=100
        )
        ai_pal_menu.pack(anchor="w", pady=5)
        
        # Progress
        ai_progress_frame = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        ai_progress_frame.pack(fill="x", pady=15)
        
        ai_progress_inner = ctk.CTkFrame(ai_progress_frame, fg_color="transparent")
        ai_progress_inner.pack(fill="x", padx=20, pady=15)
        
        self.ai_progress = ctk.CTkProgressBar(ai_progress_inner, height=12)
        self.ai_progress.pack(fill="x", pady=(0, 10))
        self.ai_progress.set(0)
        
        self.ai_status = ctk.CTkLabel(
            ai_progress_inner,
            text="Ready for AI video generation",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        self.ai_status.pack(anchor="w")
        
        # Generate button
        self.generate_ai_btn = ctk.CTkButton(
            content,
            text="🤖 Generate AI Video",
            width=250,
            height=60,
            fg_color="#7c3aed",
            hover_color="#6d28d9",
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self._generate_ai_video
        )
        self.generate_ai_btn.pack(pady=20)
        
        # Output buttons
        ai_output_row = ctk.CTkFrame(content, fg_color="transparent")
        ai_output_row.pack(fill="x")
        
        self.ai_open_folder_btn = ctk.CTkButton(
            ai_output_row,
            text="📂 Open Folder",
            width=130,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._open_ai_folder
        )
        self.ai_open_folder_btn.pack(side="left", padx=(0, 10))
        
        self.ai_play_btn = ctk.CTkButton(
            ai_output_row,
            text="▶️ Play Video",
            width=130,
            height=45,
            fg_color="gray40",
            state="disabled",
            command=self._play_ai_video
        )
        self.ai_play_btn.pack(side="left")
        
    def _build_status_bar(self):
        """Build bottom status bar."""
        bar = ctk.CTkFrame(self, fg_color=COLORS["card"], height=40, corner_radius=0)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        
        self.global_status = ctk.CTkLabel(
            bar,
            text="👋 Welcome! Start by selecting an audio file.",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        self.global_status.pack(side="left", padx=20, pady=10)
        
    # ═══════════════════════════════════════════════════════════════════
    # Event Handlers
    # ═══════════════════════════════════════════════════════════════════
    
    def _browse_audio(self):
        """Select audio file."""
        filetypes = [
            ("Audio files", "*.mp3 *.wav *.flac *.m4a *.ogg"),
            ("All files", "*.*")
        ]
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            self.audio_path = Path(path)
            self.audio_entry.delete(0, "end")
            self.audio_entry.insert(0, str(self.audio_path))
            
            # Get duration
            try:
                import librosa
                duration = librosa.get_duration(path=path)
                self.audio_info.configure(
                    text=f"✓ {self.audio_path.name} • Duration: {duration:.1f}s",
                    text_color=COLORS["success"]
                )
            except:
                self.audio_info.configure(
                    text=f"✓ {self.audio_path.name}",
                    text_color=COLORS["success"]
                )
            
            # Enable next button
            self.next_to_lyrics_btn.configure(state="normal", fg_color=COLORS["success"])
            self.global_status.configure(text="✓ Audio loaded. Proceed to Lyrics tab.")
            
    def _generate_lyrics(self):
        """Auto-transcribe lyrics from audio."""
        if not self.audio_path:
            messagebox.showwarning("No Audio", "Please select an audio file first!")
            self.tabs.set("1️⃣ Audio")
            return
        
        self.generate_lyrics_btn.configure(state="disabled", text="⏳ Transcribing...")
        self.lyrics_status.configure(text="⏳ Transcribing with Whisper AI...", text_color=COLORS["warning"])
        
        thread = threading.Thread(target=self._run_transcription, daemon=True)
        thread.start()
        
    def _run_transcription(self):
        """Run Whisper transcription in background."""
        try:
            from lyrics_overlay import match_lyrics_to_audio
            
            # Transcribe
            overlay = match_lyrics_to_audio(
                lyrics_text=None,  # Auto-transcribe
                audio_path=str(self.audio_path),
                width=1080,
                height=1920
            )
            
            # Format lyrics for display
            lyrics_lines = []
            for lyric in overlay.lyrics:
                mins = int(lyric.start_time // 60)
                secs = lyric.start_time % 60
                lyrics_lines.append(f"[{mins:02d}:{secs:05.2f}] {lyric.text}")
            
            lyrics_text = "\n".join(lyrics_lines)
            
            # Store for later use
            self.synced_overlay = overlay
            self.lyrics_synced = True
            
            # Update UI
            def update():
                self.lyrics_text.delete("0.0", "end")
                self.lyrics_text.insert("0.0", lyrics_text)
                self.lyrics_status.configure(
                    text=f"✓ Transcribed {len(overlay.lyrics)} lines with word-level timing",
                    text_color=COLORS["success"]
                )
                self.generate_lyrics_btn.configure(state="normal", text="🎤 Auto-Transcribe")
                self.export_lrc_btn.configure(state="normal")
                self.export_srt_btn.configure(state="normal")
                self.global_status.configure(text="✓ Lyrics ready! You can edit them or proceed to Video.")
                
            self.after(0, update)
            
        except Exception as e:
            import traceback
            error_msg = str(e) if str(e) and str(e) != "None" else repr(e)
            traceback.print_exc()  # Print full trace to console for debugging
            def update():
                self.lyrics_status.configure(
                    text=f"❌ Error: {error_msg[:80]}",
                    text_color=COLORS["accent"]
                )
                self.generate_lyrics_btn.configure(state="normal", text="🎤 Auto-Transcribe")
            self.after(0, update)
            
    def _load_lyrics_file(self):
        """Load existing lyrics file."""
        filetypes = [
            ("Lyrics files", "*.lrc *.srt *.txt"),
            ("All files", "*.*")
        ]
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.lyrics_text.delete("0.0", "end")
                self.lyrics_text.insert("0.0", content)
                self.lyrics_status.configure(
                    text=f"✓ Loaded: {Path(path).name}",
                    text_color=COLORS["success"]
                )
                self.lyrics_synced = True
                self.export_lrc_btn.configure(state="normal")
                self.export_srt_btn.configure(state="normal")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load: {e}")
                
    def _clear_lyrics(self):
        """Clear lyrics text."""
        self.lyrics_text.delete("0.0", "end")
        self.lyrics_synced = False
        self.lyrics_status.configure(text="⚠️ No lyrics", text_color=COLORS["warning"])
        
    def _export_lrc(self):
        """Export lyrics to LRC file."""
        if hasattr(self, 'synced_overlay') and self.synced_overlay:
            path = filedialog.asksaveasfilename(
                defaultextension=".lrc",
                filetypes=[("LRC files", "*.lrc")]
            )
            if path:
                self.synced_overlay.export_lrc(path)
                messagebox.showinfo("Exported", f"LRC saved to:\n{path}")
        else:
            messagebox.showwarning("No Data", "Generate lyrics first!")
            
    def _export_srt(self):
        """Export lyrics to SRT file."""
        if hasattr(self, 'synced_overlay') and self.synced_overlay:
            path = filedialog.asksaveasfilename(
                defaultextension=".srt",
                filetypes=[("SRT files", "*.srt")]
            )
            if path:
                self.synced_overlay.export_srt(path)
                messagebox.showinfo("Exported", f"SRT saved to:\n{path}")
        else:
            messagebox.showwarning("No Data", "Generate lyrics first!")
            
    def _generate_video(self):
        """Start video generation."""
        if not self.audio_path:
            messagebox.showwarning("No Audio", "Please select an audio file first!")
            self.tabs.set("1️⃣ Audio")
            return
            
        if self.is_generating:
            return
            
        self.is_generating = True
        self.generate_video_btn.configure(state="disabled", text="⏳ Generating...")
        self.video_progress.set(0)
        
        thread = threading.Thread(target=self._run_video_generation, daemon=True)
        thread.start()
        
    def _run_video_generation(self):
        """Run video generation in background."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            output_dir = APP_DIR / "outputs"
            output_dir.mkdir(exist_ok=True)
            
            style = self.style_var.get()
            self.output_path = output_dir / f"viz_{self.audio_path.stem}_{style}_{timestamp}.mp4"
            
            # Build command (frozen .exe uses --run-module, normal uses main.py)
            if getattr(sys, 'frozen', False):
                cmd = [sys.executable, "--run-module", "main", "visualize"]
            else:
                cmd = [sys.executable, str(APP_DIR / "main.py"), "visualize"]
            cmd.extend([
                "--audio", str(self.audio_path.resolve()),
                "--style", style,
                "--palette", self.palette_var.get(),
                "--lyrics-style", self.text_style_var.get(),
                "--output", str(self.output_path)
            ])
            
            if self.format_var.get() == "vertical":
                cmd.append("--vertical")
            else:
                cmd.append("--no-vertical")
                
            # Add lyrics if available - write to temp file to avoid command line issues
            lyrics = self.lyrics_text.get("0.0", "end").strip()
            # Remove timestamp prefixes for CLI
            clean_lyrics = "\n".join([
                line.split("] ", 1)[-1] if "] " in line else line
                for line in lyrics.split("\n")
                if line.strip() and not line.startswith("Lyrics will appear")
            ])
            if clean_lyrics:
                lyrics_file = output_dir / f"temp_lyrics_{timestamp}.txt"
                with open(lyrics_file, 'w', encoding='utf-8') as f:
                    f.write(clean_lyrics)
                cmd.extend(["--lyrics-file", str(lyrics_file)])
                
            self._update_video_status("Starting generation...")
            
            # Force UTF-8 encoding in child process
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            # Run process with UTF-8 encoding to handle Rich console output
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding='utf-8',
                errors='replace',
                env=env
            )
            self._child_processes.append(process)
            
            last_lines = []
            for line in process.stdout:
                line = line.strip()
                if line:
                    last_lines.append(line)
                    if len(last_lines) > 20:
                        last_lines.pop(0)
                        
                if "Rendering" in line:
                    self._update_video_progress(0.3)
                    self._update_video_status("Rendering frames...")
                elif "Compositing" in line:
                    self._update_video_progress(0.7)
                    self._update_video_status("Compositing video...")
                elif "%" in line:
                    self._update_video_status(line[:50])
                    
            process.wait()
            
            if self.output_path.exists():
                self._update_video_progress(1.0)
                self._generation_complete()
            else:
                error_msg = "Video file not created"
                if last_lines:
                    error_msg += f"\nLast Output:\n" + "\n".join(last_lines[-8:])
                self._generation_failed(error_msg)
                
        except Exception as e:
            self._generation_failed(str(e))
            
    def _update_video_status(self, text):
        self.after(0, lambda: self.video_status.configure(text=text))
        
    def _update_video_progress(self, value):
        self.after(0, lambda: self.video_progress.set(value))
        
    def _generation_complete(self):
        def update():
            self.is_generating = False
            self.generate_video_btn.configure(state="normal", text="🚀 Generate Video")
            self.video_status.configure(text=f"✓ Complete: {self.output_path.name}")
            self.video_progress.set(1.0)
            self.open_folder_btn.configure(state="normal")
            self.play_btn.configure(state="normal")
            self.global_status.configure(text=f"🎉 Video ready: {self.output_path.name}")
            messagebox.showinfo("Success", f"Video generated!\n\n{self.output_path}")
        self.after(0, update)
        
    def _generation_failed(self, error):
        def update():
            self.is_generating = False
            self.generate_video_btn.configure(state="normal", text="🚀 Generate Video")
            self.video_status.configure(text=f"❌ Failed: {error[:40]}")
            messagebox.showerror("Error", f"Generation failed:\n{error}")
        self.after(0, update)
        
    def _open_folder(self):
        if self.output_path:
            os.startfile(str(self.output_path.parent))
            
    def _play_video(self):
        if self.output_path and self.output_path.exists():
            os.startfile(str(self.output_path))
    
    # ═══════════════════════════════════════════════════════════════════
    # AI Video Generation Handlers
    # ═══════════════════════════════════════════════════════════════════
    
    def _generate_ai_video(self):
        """Start AI video generation."""
        if not self.audio_path:
            messagebox.showwarning("No Audio", "Please select an audio file first!")
            self.tabs.set("1️⃣ Audio")
            return
            
        if self.is_generating:
            return
            
        self.is_generating = True
        self.generate_ai_btn.configure(state="disabled", text="⏳ Generating...")
        self.ai_progress.set(0)
        
        thread = threading.Thread(target=self._run_ai_generation, daemon=True)
        thread.start()
    
    def _run_ai_generation(self):
        """Run AI video generation in background."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            output_dir = APP_DIR / "outputs"
            output_dir.mkdir(exist_ok=True)
            
            mode = self.ai_mode_var.get()
            self.ai_output_path = output_dir / f"ai_{mode}_{self.audio_path.stem}_{timestamp}.mp4"
            
            # Build command for AI pipeline
            prompt = self.ai_prompt.get("0.0", "end").strip()
            duration = self.ai_duration_var.get()
            effects = self.ai_effects_var.get()
            palette = self.ai_palette_var.get()
            
            # Map mode to actual CLI command
            mode = self.ai_mode_var.get()
            cli_command = "generate-v3" if mode == "v3" else "generate"
            
            # Build command (frozen .exe uses --run-module, normal uses main.py)
            if getattr(sys, 'frozen', False):
                cmd = [sys.executable, "--run-module", "main", cli_command]
            else:
                cmd = [sys.executable, str(APP_DIR / "main.py"), cli_command]
            cmd.extend([
                "--audio", str(self.audio_path.resolve()),
                "--prompt", prompt,
                "--duration", duration,
                "--effects", effects,
                "--output", str(self.ai_output_path)
            ])
            
            # Note: generate-v3 doesn't support --lyrics-file, lyrics will be included in prompt
            
            self._update_ai_status("Starting AI generation...")
            
            # Force UTF-8 encoding in child process
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            
            # Run process with UTF-8 encoding to handle Rich console output
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding='utf-8',
                errors='replace',
                env=env
            )
            self._child_processes.append(process)
            
            last_lines = []
            for line in process.stdout:
                line = line.strip()
                if line:
                    last_lines.append(line)
                    if len(last_lines) > 20: 
                        last_lines.pop(0)

                if "Section" in line or "SECTION" in line:
                    self._update_ai_progress(0.2)
                    self._update_ai_status(f"Processing: {line[:40]}")
                elif "Generating" in line:
                    self._update_ai_progress(0.4)
                    self._update_ai_status("Generating AI frames...")
                elif "Compositing" in line:
                    self._update_ai_progress(0.8)
                    self._update_ai_status("Compositing video...")
                elif "%" in line:
                    self._update_ai_status(line[:50])
                    
            process.wait()
            
            if self.ai_output_path.exists():
                self._update_ai_progress(1.0)
                self._ai_generation_complete()
            else:
                error_msg = "AI video file not created"
                if last_lines:
                    error_msg += f"\nLast Output:\n" + "\n".join(last_lines[-8:]) 
                self._ai_generation_failed(error_msg)
                
        except Exception as e:
            self._ai_generation_failed(str(e))
    
    def _update_ai_status(self, text):
        self.after(0, lambda: self.ai_status.configure(text=text))
        
    def _update_ai_progress(self, value):
        self.after(0, lambda: self.ai_progress.set(value))
    
    def _ai_generation_complete(self):
        def update():
            self.is_generating = False
            self.generate_ai_btn.configure(state="normal", text="🤖 Generate AI Video")
            self.ai_status.configure(text=f"✓ Complete: {self.ai_output_path.name}")
            self.ai_progress.set(1.0)
            self.ai_open_folder_btn.configure(state="normal")
            self.ai_play_btn.configure(state="normal")
            self.global_status.configure(text=f"🎉 AI Video ready: {self.ai_output_path.name}")
            messagebox.showinfo("Success", f"AI Video generated!\n\n{self.ai_output_path}")
        self.after(0, update)
        
    def _ai_generation_failed(self, error):
        def update():
            self.is_generating = False
            self.generate_ai_btn.configure(state="normal", text="🤖 Generate AI Video")
            self.ai_status.configure(text=f"❌ Failed: {error[:40]}")
            messagebox.showerror("Error", f"AI Generation failed:\n{error}")
        self.after(0, update)
    
    def _open_ai_folder(self):
        if hasattr(self, 'ai_output_path') and self.ai_output_path:
            os.startfile(str(self.ai_output_path.parent))
            
    def _play_ai_video(self):
        if hasattr(self, 'ai_output_path') and self.ai_output_path and self.ai_output_path.exists():
            os.startfile(str(self.ai_output_path))
    
    # =========================================================================
    # VEO3 TAB
    # =========================================================================
    
    def _build_veo3_tab(self):
        """Build Veo3 Dataset Generation tab."""
        content = ctk.CTkScrollableFrame(self.tab_veo3, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        inst = ctk.CTkLabel(
            content,
            text="📊 Veo3 Dataset Generator",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        inst.pack(anchor="w", pady=(0, 5))
        
        # Info with dashboard link
        info_frame = ctk.CTkFrame(content, fg_color="transparent")
        info_frame.pack(fill="x", anchor="w")
        
        hint = ctk.CTkLabel(
            info_frame,
            text="Generate Veo3-ready JSON datasets with lyrics, visual prompts, and camera keyframes",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        hint.pack(side="left")
        
        if RAY_AVAILABLE:
            dash_btn = ctk.CTkButton(
                info_frame,
                text="📊 Ray Dashboard",
                width=120,
                height=28,
                fg_color="gray40",
                font=ctk.CTkFont(size=11),
                command=lambda: os.startfile("http://localhost:8265")
            )
            dash_btn.pack(side="right")
        
        # Settings card
        settings_card = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        settings_card.pack(fill="x", pady=15)
        
        settings_inner = ctk.CTkFrame(settings_card, fg_color="transparent")
        settings_inner.pack(fill="x", padx=15, pady=15)
        
        # Row 1: Segment length & FPS
        row1 = ctk.CTkFrame(settings_inner, fg_color="transparent")
        row1.pack(fill="x", pady=5)
        
        seg_frame = ctk.CTkFrame(row1, fg_color="transparent")
        seg_frame.pack(side="left", padx=(0, 30))
        ctk.CTkLabel(seg_frame, text="Segment Length (s):", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.veo3_segment_var = ctk.StringVar(value="8")
        ctk.CTkEntry(seg_frame, textvariable=self.veo3_segment_var, width=80).pack(anchor="w", pady=3)
        
        fps_frame = ctk.CTkFrame(row1, fg_color="transparent")
        fps_frame.pack(side="left", padx=(0, 30))
        ctk.CTkLabel(fps_frame, text="FPS:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.veo3_fps_var = ctk.StringVar(value="30")
        ctk.CTkEntry(fps_frame, textvariable=self.veo3_fps_var, width=60).pack(anchor="w", pady=3)
        
        whisper_frame = ctk.CTkFrame(row1, fg_color="transparent")
        whisper_frame.pack(side="left", padx=(0, 30))
        ctk.CTkLabel(whisper_frame, text="Whisper Model:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        self.veo3_whisper_var = ctk.StringVar(value="base")
        ctk.CTkOptionMenu(
            whisper_frame,
            values=["tiny", "base", "small", "medium"],
            variable=self.veo3_whisper_var,
            width=100
        ).pack(anchor="w", pady=3)
        
        # Row 2: Checkboxes
        row2 = ctk.CTkFrame(settings_inner, fg_color="transparent")
        row2.pack(fill="x", pady=10)
        
        self.veo3_lyrics_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            row2, text="Extract Lyrics (Whisper)", 
            variable=self.veo3_lyrics_var,
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(0, 20))
        
        self.veo3_mel_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            row2, text="Export Mel Spectrograms",
            variable=self.veo3_mel_var,
            font=ctk.CTkFont(size=12)
        ).pack(side="left")
        
        # Row 2.5: External Lyrics File (optional)
        row_lyrics = ctk.CTkFrame(settings_inner, fg_color="transparent")
        row_lyrics.pack(fill="x", pady=5)
        
        ctk.CTkLabel(
            row_lyrics, 
            text="📝 External Lyrics (optional):", 
            font=ctk.CTkFont(size=12)
        ).pack(side="left")
        
        self.veo3_lyrics_file_var = ctk.StringVar(value="")
        self.veo3_lyrics_entry = ctk.CTkEntry(
            row_lyrics,
            textvariable=self.veo3_lyrics_file_var,
            width=280,
            placeholder_text="TXT, SRT, LRC file...",
            font=ctk.CTkFont(size=11)
        )
        self.veo3_lyrics_entry.pack(side="left", padx=10)
        
        ctk.CTkButton(
            row_lyrics,
            text="Browse",
            width=70,
            height=28,
            fg_color="gray40",
            command=self._browse_lyrics_file
        ).pack(side="left")
        
        ctk.CTkButton(
            row_lyrics,
            text="✕",
            width=30,
            height=28,
            fg_color="gray30",
            hover_color="#ef4444",
            command=lambda: self.veo3_lyrics_file_var.set("")
        ).pack(side="left", padx=5)
        
        ctk.CTkLabel(
            row_lyrics,
            text="(overrides Whisper)",
            font=ctk.CTkFont(size=10),
            text_color=COLORS["text_dim"]
        ).pack(side="left")
        
        # Row 3: LLM Settings
        row3 = ctk.CTkFrame(settings_inner, fg_color="transparent")
        row3.pack(fill="x", pady=5)
        
        self.veo3_llm_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            row3, text="🧠 Use LLM for Prompts (Mistral-7B)",
            variable=self.veo3_llm_var,
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(0, 15))
        
        # LLM status indicator
        self.veo3_llm_status = ctk.CTkLabel(
            row3,
            text="Checking...",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        self.veo3_llm_status.pack(side="left")
        
        # Check LLM status after GUI loads
        self.after(500, self._check_llm_status)
        
        # Row 4: Output Directory
        row4 = ctk.CTkFrame(settings_inner, fg_color="transparent")
        row4.pack(fill="x", pady=10)
        
        ctk.CTkLabel(row4, text="📂 Output Directory:", font=ctk.CTkFont(size=12)).pack(side="left")
        
        self.veo3_output_path_var = ctk.StringVar(value="outputs/veo_dataset")
        self.veo3_output_entry = ctk.CTkEntry(
            row4,
            textvariable=self.veo3_output_path_var,
            width=350,
            font=ctk.CTkFont(size=11)
        )
        self.veo3_output_entry.pack(side="left", padx=10)
        
        ctk.CTkButton(
            row4,
            text="Browse",
            width=80,
            height=28,
            fg_color="gray40",
            command=self._browse_veo3_output
        ).pack(side="left")
        
        # Progress section
        progress_card = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        progress_card.pack(fill="x", pady=10)
        
        progress_inner = ctk.CTkFrame(progress_card, fg_color="transparent")
        progress_inner.pack(fill="x", padx=20, pady=15)
        
        self.veo3_progress = ctk.CTkProgressBar(progress_inner, height=12)
        self.veo3_progress.pack(fill="x", pady=(0, 10))
        self.veo3_progress.set(0)
        
        self.veo3_status = ctk.CTkLabel(
            progress_inner,
            text="Ready - Select audio above and generate Veo3 dataset",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        self.veo3_status.pack(anchor="w")
        
        # Generate button
        self.generate_veo3_btn = ctk.CTkButton(
            content,
            text="🚀 Generate Veo3 Dataset",
            width=250,
            height=60,
            fg_color="#10b981",
            hover_color="#059669",
            font=ctk.CTkFont(size=18, weight="bold"),
            command=self._generate_veo3_dataset
        )
        self.generate_veo3_btn.pack(pady=15)
        
        # =================================================================
        # OUTPUT BROWSER - appears after generation
        # =================================================================
        
        # Section Header
        ctk.CTkLabel(
            content,
            text="📁 Output Browser",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w", pady=(20, 5))
        
        ctk.CTkLabel(
            content,
            text="Browse, play, and inspect generated chunks",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        ).pack(anchor="w", pady=(0, 10))
        
        # Chunk list + preview side by side
        browser_frame = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        browser_frame.pack(fill="x", pady=5)
        
        browser_inner = ctk.CTkFrame(browser_frame, fg_color="transparent")
        browser_inner.pack(fill="x", padx=15, pady=15)
        
        # === LEFT SIDE: Chunk List ===
        left_panel = ctk.CTkFrame(browser_inner, fg_color="transparent", width=280)
        left_panel.pack(side="left", fill="y", padx=(0, 15))
        left_panel.pack_propagate(False)
        
        ctk.CTkLabel(
            left_panel, 
            text="🎵 Chunks", 
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w")
        
        # Chunk listbox (using textbox as clickable list)
        self.veo3_chunk_listbox = ctk.CTkTextbox(
            left_panel,
            height=220,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#0d1b2a",
            activate_scrollbars=True
        )
        self.veo3_chunk_listbox.pack(fill="x", pady=5)
        self.veo3_chunk_listbox.insert("0.0", "Generate a dataset to see chunks here...")
        self.veo3_chunk_listbox.configure(state="disabled")
        
        # Chunk navigation
        nav_row = ctk.CTkFrame(left_panel, fg_color="transparent")
        nav_row.pack(fill="x", pady=5)
        
        self.veo3_prev_btn = ctk.CTkButton(
            nav_row, text="⏮ Prev", width=80, height=30,
            fg_color="gray40", state="disabled",
            command=lambda: self._navigate_chunk(-1)
        )
        self.veo3_prev_btn.pack(side="left")
        
        self.veo3_chunk_label = ctk.CTkLabel(
            nav_row, text="0 / 0",
            font=ctk.CTkFont(size=12, weight="bold")
        )
        self.veo3_chunk_label.pack(side="left", expand=True)
        
        self.veo3_next_btn = ctk.CTkButton(
            nav_row, text="Next ⏭", width=80, height=30,
            fg_color="gray40", state="disabled",
            command=lambda: self._navigate_chunk(1)
        )
        self.veo3_next_btn.pack(side="right")
        
        # Chunk dropdown (for direct selection)
        self.veo3_chunk_var = ctk.StringVar(value="-- Generate first --")
        self.veo3_chunk_dropdown = ctk.CTkOptionMenu(
            left_panel,
            variable=self.veo3_chunk_var,
            values=["-- Generate first --"],
            width=260,
            command=self._on_chunk_selected
        )
        self.veo3_chunk_dropdown.pack(fill="x", pady=5)
        
        # === RIGHT SIDE: Player + Preview ===
        right_panel = ctk.CTkFrame(browser_inner, fg_color="transparent")
        right_panel.pack(side="left", fill="both", expand=True)
        
        # Audio Player Card
        player_card = ctk.CTkFrame(right_panel, fg_color=COLORS["card"], corner_radius=10)
        player_card.pack(fill="x", pady=(0, 10))
        
        player_inner = ctk.CTkFrame(player_card, fg_color="transparent")
        player_inner.pack(fill="x", padx=12, pady=12)
        
        player_top = ctk.CTkFrame(player_inner, fg_color="transparent")
        player_top.pack(fill="x")
        
        ctk.CTkLabel(
            player_top, text="🔊 Audio Player",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left")
        
        self.veo3_chunk_info = ctk.CTkLabel(
            player_top, text="",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        self.veo3_chunk_info.pack(side="right")
        
        # Player buttons
        player_btns = ctk.CTkFrame(player_inner, fg_color="transparent")
        player_btns.pack(fill="x", pady=8)
        
        self.veo3_play_btn = ctk.CTkButton(
            player_btns,
            text="▶️ Play",
            width=90,
            height=38,
            fg_color="#3b82f6",
            hover_color="#2563eb",
            font=ctk.CTkFont(size=13, weight="bold"),
            state="disabled",
            command=self._play_veo3_chunk
        )
        self.veo3_play_btn.pack(side="left", padx=(0, 8))
        
        self.veo3_stop_btn = ctk.CTkButton(
            player_btns,
            text="⏹️ Stop",
            width=70,
            height=38,
            fg_color="gray40",
            state="disabled",
            command=self._stop_veo3_audio
        )
        self.veo3_stop_btn.pack(side="left", padx=(0, 8))
        
        self.veo3_open_file_btn = ctk.CTkButton(
            player_btns,
            text="📂 Open Folder",
            width=110,
            height=38,
            fg_color="gray40",
            state="disabled",
            command=self._open_veo3_folder
        )
        self.veo3_open_folder_btn = self.veo3_open_file_btn
        self.veo3_open_file_btn.pack(side="left", padx=(0, 8))
        
        self.veo3_view_json_btn = ctk.CTkButton(
            player_btns,
            text="📄 Open JSON",
            width=100,
            height=38,
            fg_color="gray40",
            state="disabled",
            command=self._view_veo3_json
        )
        self.veo3_view_json_btn.pack(side="left")
        
        # JSON Preview
        preview_card = ctk.CTkFrame(right_panel, fg_color=COLORS["card"], corner_radius=10)
        preview_card.pack(fill="x")
        
        preview_inner = ctk.CTkFrame(preview_card, fg_color="transparent")
        preview_inner.pack(fill="x", padx=12, pady=12)
        
        ctk.CTkLabel(
            preview_inner, text="📋 Chunk Details",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w")
        
        self.veo3_json_preview = ctk.CTkTextbox(
            preview_inner,
            height=150,
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color="#0d1b2a"
        )
        self.veo3_json_preview.pack(fill="x", pady=5)
        self.veo3_json_preview.insert("0.0", "Select a chunk to preview details...")
        
        # Generation log (keep small)
        log_frame = ctk.CTkFrame(content, fg_color="transparent")
        log_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(
            log_frame, text="Generated Files:", 
            font=ctk.CTkFont(size=12, weight="bold")
        ).pack(anchor="w")
        
        self.veo3_output_text = ctk.CTkTextbox(
            log_frame,
            height=60,
            font=ctk.CTkFont(size=10),
            fg_color="#0d1b2a"
        )
        self.veo3_output_text.pack(fill="x", pady=3)
        self.veo3_output_text.insert("0.0", "Generated files will appear here...")
    
    def _build_lyrics_sync_tab(self):
        """Build Lyrics Sync tab for generating synced LRC/SRT."""
        content = ctk.CTkScrollableFrame(self.tab_lyrics_sync, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Header
        ctk.CTkLabel(
            content,
            text="🎤 Lyrics Synchronization Tool",
            font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w", pady=(0, 5))
        
        ctk.CTkLabel(
            content,
            text="Generate accurately synced LRC or SRT files from audio + plain text lyrics",
            font=ctk.CTkFont(size=13),
            text_color=COLORS["text_dim"]
        ).pack(anchor="w", pady=(0, 20))
        
        # How it works card
        info_card = ctk.CTkFrame(content, fg_color=COLORS["card"], corner_radius=12)
        info_card.pack(fill="x", pady=10)
        
        info_inner = ctk.CTkFrame(info_card, fg_color="transparent")
        info_inner.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(
            info_inner,
            text="ℹ️ How it works:",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w")
        
        steps_text = """1. Provide an audio file (MP3, WAV, FLAC)
2. Provide plain text lyrics (.txt) - one line per phrase
3. Whisper AI transcribes the audio with timestamps
4. Fuzzy matching aligns your lyrics with detected timing
5. Export as LRC (for music players) or SRT (for video)"""
        
        ctk.CTkLabel(
            info_inner,
            text=steps_text,
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"],
            justify="left"
        ).pack(anchor="w", pady=5)
        
        # Input card
        sync_card = ctk.CTkFrame(content, fg_color=COLORS["accent2"], corner_radius=12)
        sync_card.pack(fill="x", pady=10)
        
        sync_inner = ctk.CTkFrame(sync_card, fg_color="transparent")
        sync_inner.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(
            sync_inner,
            text="Input Files",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(0, 10))
        
        # Audio Input
        sync_row1 = ctk.CTkFrame(sync_inner, fg_color="transparent")
        sync_row1.pack(fill="x", pady=8)
        
        ctk.CTkLabel(sync_row1, text="🎵 Audio File:", font=ctk.CTkFont(size=13), width=100).pack(side="left")
        self.sync_audio_var = ctk.StringVar(value="")
        ctk.CTkEntry(
            sync_row1,
            textvariable=self.sync_audio_var,
            width=400,
            height=35,
            placeholder_text="Select audio file (MP3, WAV, FLAC)..."
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            sync_row1, text="📂 Browse", width=90, height=35, fg_color="gray40",
            command=self._browse_sync_audio
        ).pack(side="left")
        ctk.CTkButton(
            sync_row1, text="Use Current Audio", width=130, height=35, fg_color="#3b82f6",
            command=lambda: self.sync_audio_var.set(str(self.audio_path) if self.audio_path else "")
        ).pack(side="left", padx=10)
        
        # Lyrics Input
        sync_row2 = ctk.CTkFrame(sync_inner, fg_color="transparent")
        sync_row2.pack(fill="x", pady=8)
        
        ctk.CTkLabel(sync_row2, text="📝 Lyrics File:", font=ctk.CTkFont(size=13), width=100).pack(side="left")
        self.sync_lyrics_var = ctk.StringVar(value="")
        ctk.CTkEntry(
            sync_row2,
            textvariable=self.sync_lyrics_var,
            width=400,
            height=35,
            placeholder_text="Select plain text lyrics (.txt)..."
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            sync_row2, text="📂 Browse", width=90, height=35, fg_color="gray40",
            command=self._browse_sync_lyrics
        ).pack(side="left")
        
        # Output Settings
        output_card = ctk.CTkFrame(content, fg_color=COLORS["card"], corner_radius=12)
        output_card.pack(fill="x", pady=10)
        
        output_inner = ctk.CTkFrame(output_card, fg_color="transparent")
        output_inner.pack(fill="x", padx=15, pady=15)
        
        ctk.CTkLabel(
            output_inner,
            text="Output Settings",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="w", pady=(0, 10))
        
        settings_row = ctk.CTkFrame(output_inner, fg_color="transparent")
        settings_row.pack(fill="x")
        
        ctk.CTkLabel(settings_row, text="Output Format:", font=ctk.CTkFont(size=13)).pack(side="left")
        self.sync_format_var = ctk.StringVar(value="LRC")
        ctk.CTkOptionMenu(
            settings_row,
            variable=self.sync_format_var,
            values=["LRC", "SRT"],
            width=100
        ).pack(side="left", padx=10)
        
        format_hint = ctk.CTkLabel(
            settings_row,
            text="LRC = Music players  |  SRT = Video subtitles",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        format_hint.pack(side="left", padx=20)
        
        # Generate Button
        btn_row = ctk.CTkFrame(content, fg_color="transparent")
        btn_row.pack(fill="x", pady=20)
        
        self.sync_generate_btn = ctk.CTkButton(
            btn_row,
            text="🔄 Generate Synced Lyrics",
            width=250,
            height=50,
            fg_color="#8b5cf6",
            hover_color="#7c3aed",
            font=ctk.CTkFont(size=16, weight="bold"),
            command=self._generate_synced_lyrics
        )
        self.sync_generate_btn.pack(side="left")
        
        self.sync_status = ctk.CTkLabel(
            btn_row,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=COLORS["text_dim"]
        )
        self.sync_status.pack(side="left", padx=20)
    
    def _generate_veo3_dataset(self):
        """Start Veo3 dataset generation."""
        if not self.audio_path:
            messagebox.showwarning("No Audio", "Please select an audio file first in the Audio tab.")
            self.tabs.set("1️⃣ Audio")
            return
        
        self.generate_veo3_btn.configure(state="disabled", text="⏳ Processing...")
        self.veo3_status.configure(text="Starting Veo3 pipeline...")
        self.veo3_progress.set(0)
        
        thread = threading.Thread(target=self._run_veo3_generation, daemon=True)
        thread.start()
    
    def _run_veo3_generation(self):
        """Run Veo3 generation in background thread."""
        try:
            from veo3_preprocessor import Veo3Preprocessor
            
            segment_len = float(self.veo3_segment_var.get())
            fps = int(self.veo3_fps_var.get())
            extract_lyrics = self.veo3_lyrics_var.get()
            export_mel = self.veo3_mel_var.get()
            whisper_model = self.veo3_whisper_var.get()
            use_llm = self.veo3_llm_var.get()
            external_lyrics = self.veo3_lyrics_file_var.get().strip() or None
            
            self.after(0, lambda: self.veo3_status.configure(text="Initializing processor..."))
            self.after(0, lambda: self.veo3_progress.set(0.1))
            
            preprocessor = Veo3Preprocessor(
                target_duration=segment_len,
                min_duration=7.0,  # Section-aware: 7-9s range
                max_duration=9.0,
                fps=fps,
                extract_lyrics=extract_lyrics,
                export_mel=export_mel,
                whisper_model=whisper_model,
                use_llm=use_llm,
                external_lyrics_path=external_lyrics
            )
            
            status_msg = "Analyzing audio..."
            if external_lyrics:
                status_msg += f" (using external lyrics: {Path(external_lyrics).name})"
            self.after(0, lambda: self.veo3_status.configure(text=status_msg))
            self.after(0, lambda: self.veo3_progress.set(0.3))
            
            # Get custom output path
            output_path = self.veo3_output_path_var.get().strip() or "outputs/veo_dataset"
            
            # Process
            json_files = preprocessor.process(str(self.audio_path), output_path)
            
            self.after(0, lambda: self.veo3_progress.set(0.9))
            
            # Store output path
            if json_files:
                self.veo3_output_dir = json_files[0].parent
                
                # Update output text
                output_list = "\n".join([f"✓ {f.name}" for f in json_files])
                self.after(0, lambda: self._update_veo3_output(output_list, len(json_files)))
            
            self._veo3_generation_complete(len(json_files))
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._veo3_generation_failed(str(e))
    
    def _update_veo3_output(self, output_list: str, count: int):
        """Update output text area and populate chunk dropdown."""
        self.veo3_output_text.delete("0.0", "end")
        self.veo3_output_text.insert("0.0", f"Generated {count} chunks:\n\n{output_list}")
        
        # Populate chunk dropdown and listbox
        if hasattr(self, 'veo3_output_dir') and self.veo3_output_dir:
            json_files = sorted(self.veo3_output_dir.glob("*.json"))
            if json_files:
                chunk_names = [f.stem for f in json_files]
                self._veo3_chunk_names = chunk_names
                self._veo3_current_idx = 0
                
                # Populate dropdown
                self.veo3_chunk_dropdown.configure(values=chunk_names)
                self.veo3_chunk_var.set(chunk_names[0])
                
                # Populate chunk listbox
                self.veo3_chunk_listbox.configure(state="normal")
                self.veo3_chunk_listbox.delete("0.0", "end")
                for i, name in enumerate(chunk_names):
                    # Load duration from JSON 
                    try:
                        import json as _json
                        jf = self.veo3_output_dir / f"{name}.json"
                        with open(jf, 'r', encoding='utf-8') as f:
                            d = _json.load(f)
                        dur = d.get('metadata', {}).get('duration', 0)
                        sec = d.get('metadata', {}).get('section_type', '?')
                        self.veo3_chunk_listbox.insert("end", f"  {i+1:2d}. {sec:<10s} {dur:.1f}s\n")
                    except:
                        self.veo3_chunk_listbox.insert("end", f"  {i+1:2d}. {name}\n")
                
                # Enable buttons
                self.veo3_play_btn.configure(state="normal")
                self.veo3_prev_btn.configure(state="normal")
                self.veo3_next_btn.configure(state="normal")
                self.veo3_chunk_label.configure(text=f"1 / {len(chunk_names)}")
                
                self._on_chunk_selected(chunk_names[0])
    
    def _veo3_generation_complete(self, count: int):
        """Handle successful Veo3 generation."""
        def update():
            self.generate_veo3_btn.configure(state="normal", text="🚀 Generate Veo3 Dataset")
            self.veo3_status.configure(text=f"✅ Complete! Generated {count} Veo3 chunks")
            self.veo3_progress.set(1.0)
            self.veo3_open_folder_btn.configure(state="normal", fg_color=COLORS["success"])
            self.veo3_view_json_btn.configure(state="normal", fg_color=COLORS["accent"])
        self.after(0, update)
    
    def _veo3_generation_failed(self, error: str):
        """Handle failed Veo3 generation."""
        def update():
            self.generate_veo3_btn.configure(state="normal", text="🚀 Generate Veo3 Dataset")
            self.veo3_status.configure(text=f"❌ Failed: {error[:50]}")
            self.veo3_progress.set(0)
            messagebox.showerror("Error", f"Veo3 generation failed:\n{error}")
        self.after(0, update)
    
    def _open_veo3_folder(self):
        """Open Veo3 output folder."""
        if hasattr(self, 'veo3_output_dir') and self.veo3_output_dir:
            os.startfile(str(self.veo3_output_dir))
    
    def _view_veo3_json(self):
        """Open selected JSON file in default editor."""
        if hasattr(self, 'veo3_output_dir') and self.veo3_output_dir:
            selected = self.veo3_chunk_var.get()
            json_file = self.veo3_output_dir / f"{selected}.json"
            if json_file.exists():
                os.startfile(str(json_file))
            else:
                # Fallback to first file
                json_files = list(self.veo3_output_dir.glob("*.json"))
                if json_files:
                    os.startfile(str(json_files[0]))
    
    def _on_chunk_selected(self, chunk_name: str):
        """Handle chunk selection - load JSON preview."""
        if not hasattr(self, 'veo3_output_dir') or not self.veo3_output_dir:
            return
        
        # Update current index
        if hasattr(self, '_veo3_chunk_names') and chunk_name in self._veo3_chunk_names:
            self._veo3_current_idx = self._veo3_chunk_names.index(chunk_name)
            total = len(self._veo3_chunk_names)
            self.veo3_chunk_label.configure(text=f"{self._veo3_current_idx + 1} / {total}")
        
        json_file = self.veo3_output_dir / f"{chunk_name}.json"
        if json_file.exists():
            try:
                import json
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                meta = data.get("metadata", {})
                vis = data.get("visual_prompt", {})
                lyr = data.get("lyrics", {})
                
                # Update chunk info line
                dur = meta.get('duration', 0)
                start = meta.get('start_time', 0)
                end = meta.get('end_time', 0)
                sec = meta.get('section_type', 'unknown')
                self.veo3_chunk_info.configure(
                    text=f"{sec.upper()} | {start:.1f}s → {end:.1f}s ({dur:.1f}s)"
                )
                
                # Build preview text
                preview_lines = []
                preview_lines.append(f"━━ Chunk #{meta.get('chunk_index', '?')} ━━")
                preview_lines.append(f"Section:    {sec}")
                preview_lines.append(f"Time:       {start:.1f}s → {end:.1f}s ({dur:.1f}s)")
                preview_lines.append(f"")
                preview_lines.append(f"━━ Visual Prompt ━━")
                prompt_text = vis.get('auto_prompt', 'N/A')
                preview_lines.append(f"{prompt_text}")
                preview_lines.append(f"Generated by: {vis.get('generated_by', 'unknown')}")
                preview_lines.append(f"")
                preview_lines.append(f"━━ Lyrics ━━")
                preview_lines.append(f"{lyr.get('text', '(no lyrics)')}")
                
                self.veo3_json_preview.delete("0.0", "end")
                self.veo3_json_preview.insert("0.0", "\n".join(preview_lines))
                
                self.veo3_play_btn.configure(state="normal")
                self.veo3_view_json_btn.configure(state="normal")
            except Exception as e:
                self.veo3_json_preview.delete("0.0", "end")
                self.veo3_json_preview.insert("0.0", f"Error loading: {e}")
    
    def _navigate_chunk(self, direction: int):
        """Navigate prev/next chunk."""
        if not hasattr(self, '_veo3_chunk_names') or not self._veo3_chunk_names:
            return
        
        new_idx = self._veo3_current_idx + direction
        if 0 <= new_idx < len(self._veo3_chunk_names):
            self._veo3_current_idx = new_idx
            chunk_name = self._veo3_chunk_names[new_idx]
            self.veo3_chunk_var.set(chunk_name)
            self._on_chunk_selected(chunk_name)
    
    def _play_veo3_chunk(self):
        """Play audio for selected chunk."""
        if not hasattr(self, 'veo3_output_dir') or not self.veo3_output_dir:
            return
        
        selected = self.veo3_chunk_var.get()
        # Try wav first, then mp3
        wav_file = self.veo3_output_dir / f"{selected}.wav"
        mp3_file = self.veo3_output_dir / f"{selected}.mp3"
        audio_file = wav_file if wav_file.exists() else mp3_file
        
        if audio_file.exists():
            try:
                import pygame
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                pygame.mixer.music.load(str(audio_file))
                pygame.mixer.music.play()
                self.veo3_stop_btn.configure(state="normal")
                self.veo3_play_btn.configure(text="🔊 Playing...")
            except ImportError:
                # Fallback: use system player
                os.startfile(str(audio_file))
            except Exception as e:
                messagebox.showerror("Error", f"Cannot play audio: {e}")
        else:
            messagebox.showinfo("No Audio", f"Audio file not found: {wav_file.name}\nTry checking the output folder.")
    
    def _stop_veo3_audio(self):
        """Stop audio playback."""
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
            self.veo3_play_btn.configure(text="▶️ Play")
            self.veo3_stop_btn.configure(state="disabled")
        except:
            pass
    
    def _browse_veo3_output(self):
        """Browse for Veo3 output directory."""
        from tkinter import filedialog
        folder = filedialog.askdirectory(
            title="Select Veo3 Output Directory",
            initialdir=self.veo3_output_path_var.get() or "outputs"
        )
        if folder:
            self.veo3_output_path_var.set(folder)
    
    def _browse_lyrics_file(self):
        """Browse for external lyrics file."""
        from tkinter import filedialog
        file = filedialog.askopenfilename(
            title="Select Lyrics File",
            filetypes=[
                ("All Lyrics", "*.txt;*.srt;*.lrc"),
                ("Text Files", "*.txt"),
                ("SRT Subtitles", "*.srt"),
                ("LRC Lyrics", "*.lrc"),
                ("All Files", "*.*")
            ]
        )
        if file:
            self.veo3_lyrics_file_var.set(file)
    
    def _check_llm_status(self):
        """Check if LLM model is available and update status."""
        def check():
            try:
                from llm_prompt_generator import LLMPromptGenerator
                gen = LLMPromptGenerator()
                if gen.available:
                    self.after(0, lambda: self.veo3_llm_status.configure(
                        text="✅ Model ready",
                        text_color="#10b981"
                    ))
                else:
                    self.after(0, lambda: self.veo3_llm_status.configure(
                        text="⚠️ Model not found (using templates)",
                        text_color="#f59e0b"
                    ))
            except Exception as e:
                self.after(0, lambda: self.veo3_llm_status.configure(
                    text=f"❌ {str(e)[:30]}",
                    text_color="#ef4444"
                ))
        
        thread = threading.Thread(target=check, daemon=True)
        thread.start()
    
    def _download_llm_model(self):
        """Download the LLM model in background."""
        def download():
            try:
                self.after(0, lambda: self.veo3_llm_status.configure(
                    text="⏳ Downloading Mistral-7B (~4GB)...",
                    text_color=COLORS["text_dim"]
                ))
                
                from llm_prompt_generator import download_mistral_model
                path = download_mistral_model()
                
                if path:
                    self.after(0, lambda: self.veo3_llm_status.configure(
                        text="✅ Model ready",
                        text_color="#10b981"
                    ))
                else:
                    self.after(0, lambda: self.veo3_llm_status.configure(
                        text="❌ Download failed",
                        text_color="#ef4444"
                    ))
            except Exception as e:
                self.after(0, lambda: self.veo3_llm_status.configure(
                    text=f"❌ {str(e)[:30]}",
                    text_color="#ef4444"
                ))
        
        thread = threading.Thread(target=download, daemon=True)
        thread.start()
    
    # =========================================================================
    # LYRICS SYNC HANDLERS
    # =========================================================================
    
    def _browse_sync_audio(self):
        """Browse for audio file for lyrics sync."""
        from tkinter import filedialog
        file = filedialog.askopenfilename(
            title="Select Audio File",
            filetypes=[
                ("Audio Files", "*.mp3;*.wav;*.flac;*.m4a;*.ogg"),
                ("MP3", "*.mp3"),
                ("WAV", "*.wav"),
                ("All Files", "*.*")
            ]
        )
        if file:
            self.sync_audio_var.set(file)
    
    def _browse_sync_lyrics(self):
        """Browse for plain text lyrics file."""
        from tkinter import filedialog
        file = filedialog.askopenfilename(
            title="Select Lyrics File (Plain Text)",
            filetypes=[
                ("Text Files", "*.txt"),
                ("All Files", "*.*")
            ]
        )
        if file:
            self.sync_lyrics_var.set(file)
    
    def _generate_synced_lyrics(self):
        """Start lyrics synchronization."""
        audio_path = self.sync_audio_var.get().strip()
        lyrics_path = self.sync_lyrics_var.get().strip()
        
        if not audio_path:
            messagebox.showwarning("Missing Audio", "Please select an audio file.")
            return
        if not lyrics_path:
            messagebox.showwarning("Missing Lyrics", "Please select a lyrics text file.")
            return
        
        if not Path(audio_path).exists():
            messagebox.showerror("Error", f"Audio file not found: {audio_path}")
            return
        if not Path(lyrics_path).exists():
            messagebox.showerror("Error", f"Lyrics file not found: {lyrics_path}")
            return
        
        self.sync_generate_btn.configure(state="disabled", text="⏳ Syncing...")
        self.sync_status.configure(text="Starting transcription...")
        
        thread = threading.Thread(
            target=self._run_lyrics_sync,
            args=(audio_path, lyrics_path),
            daemon=True
        )
        thread.start()
    
    def _run_lyrics_sync(self, audio_path: str, lyrics_path: str):
        """Run lyrics sync in background thread."""
        try:
            from lyrics_sync import LyricsSynchronizer
            
            output_format = self.sync_format_var.get().lower()
            
            self.after(0, lambda: self.sync_status.configure(text="Loading Whisper model..."))
            
            syncer = LyricsSynchronizer(whisper_model="base")
            
            self.after(0, lambda: self.sync_status.configure(text="Transcribing audio..."))
            
            output_path = syncer.sync_to_file(
                audio_path, 
                lyrics_path,
                output_format=output_format
            )
            
            self.after(0, lambda: self._sync_complete(output_path))
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.after(0, lambda: self._sync_failed(str(e)))
    
    def _sync_complete(self, output_path: Path):
        """Handle successful sync."""
        self.sync_generate_btn.configure(state="normal", text="🔄 Generate Synced Lyrics")
        self.sync_status.configure(
            text=f"✅ Saved: {output_path.name}",
            text_color="#10b981"
        )
        
        # Ask to open file
        if messagebox.askyesno(
            "Sync Complete",
            f"Synced lyrics saved to:\n{output_path}\n\nOpen file?"
        ):
            os.startfile(str(output_path))
    
    def _sync_failed(self, error: str):
        """Handle sync failure."""
        self.sync_generate_btn.configure(state="normal", text="🔄 Generate Synced Lyrics")
        self.sync_status.configure(
            text=f"❌ Failed",
            text_color="#ef4444"
        )
        messagebox.showerror("Sync Failed", f"Error: {error}")


def main():
    app = TabbedApp()
    app.mainloop()


if __name__ == "__main__":
    main()

