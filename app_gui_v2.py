"""
Audio-to-Visual Studio v2.0 - Modern GUI
=========================================
Clean, user-friendly interface with tabbed navigation.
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

# Modern dark theme
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Color scheme
COLORS = {
    "bg": "#1a1a2e",
    "card": "#16213e",
    "accent": "#e94560",
    "accent2": "#0f3460",
    "text": "#ffffff",
    "text_dim": "#a0a0a0",
    "success": "#4ade80",
    "warning": "#fbbf24"
}


class ModernApp(ctk.CTk):
    """Modern Audio-to-Visual Studio with tabbed interface."""
    
    def __init__(self):
        super().__init__()
        
        # Window setup
        self.title("🎬 Audio-to-Visual Studio v2")
        self.geometry("800x700")
        self.minsize(750, 650)
        self.configure(fg_color=COLORS["bg"])
        
        # State
        self.audio_path: Optional[Path] = None
        self.is_generating = False
        
        self._build_ui()
        
    def _build_ui(self):
        """Build the modern UI."""
        # Header with gradient-like effect
        header = ctk.CTkFrame(self, fg_color=COLORS["card"], height=80, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        title = ctk.CTkLabel(
            header,
            text="🎬 Audio-to-Visual Studio",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
            text_color=COLORS["text"]
        )
        title.pack(side="left", padx=25, pady=20)
        
        version_badge = ctk.CTkLabel(
            header,
            text="v2.0",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["accent"],
            fg_color=COLORS["accent2"],
            corner_radius=8,
            padx=10, pady=4
        )
        version_badge.pack(side="left", padx=5)
        
        # Main content area
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=25, pady=20)
        
        # Left column - Input
        left = ctk.CTkFrame(content, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        # Right column - Settings
        right = ctk.CTkFrame(content, fg_color="transparent", width=280)
        right.pack(side="right", fill="y", padx=(10, 0))
        right.pack_propagate(False)
        
        self._build_input_section(left)
        self._build_settings_section(right)
        
        # Bottom - Generate button and progress
        self._build_bottom_section()
        
    def _build_input_section(self, parent):
        """Build the main input section."""
        # Audio Input Card
        audio_card = self._create_card(parent, "🎵 Audio File")
        
        audio_row = ctk.CTkFrame(audio_card, fg_color="transparent")
        audio_row.pack(fill="x", pady=(0, 5))
        
        self.audio_entry = ctk.CTkEntry(
            audio_row,
            placeholder_text="Drop audio file or click Browse...",
            height=45,
            font=ctk.CTkFont(size=13),
            border_color=COLORS["accent2"]
        )
        self.audio_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        
        browse_btn = ctk.CTkButton(
            audio_row,
            text="📂 Browse",
            width=100,
            height=45,
            fg_color=COLORS["accent"],
            hover_color="#d13a52",
            command=self._browse_audio
        )
        browse_btn.pack(side="right")
        
        # Audio info label
        self.audio_info = ctk.CTkLabel(
            audio_card,
            text="No audio selected",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        self.audio_info.pack(anchor="w")
        
        # Lyrics Card
        lyrics_card = self._create_card(parent, "📝 Lyrics")
        
        lyrics_hint = ctk.CTkLabel(
            lyrics_card,
            text="Auto-transcribed if left empty • Synced word-by-word",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_dim"]
        )
        lyrics_hint.pack(anchor="w", pady=(0, 8))
        
        self.lyrics_text = ctk.CTkTextbox(
            lyrics_card,
            height=120,
            font=ctk.CTkFont(size=12),
            border_color=COLORS["accent2"],
            border_width=1,
            fg_color="#0d1b2a"
        )
        self.lyrics_text.pack(fill="x")
        self.lyrics_text.insert("0.0", "")
        
        lyrics_btns = ctk.CTkFrame(lyrics_card, fg_color="transparent")
        lyrics_btns.pack(fill="x", pady=(10, 0))
        
        load_btn = ctk.CTkButton(
            lyrics_btns,
            text="📄 Load LRC/SRT",
            width=120,
            height=32,
            fg_color=COLORS["accent2"],
            hover_color="#1a4a7a",
            command=self._browse_lyrics
        )
        load_btn.pack(side="left", padx=(0, 10))
        
        clear_btn = ctk.CTkButton(
            lyrics_btns,
            text="✖ Clear",
            width=80,
            height=32,
            fg_color="gray30",
            hover_color="gray40",
            command=lambda: self.lyrics_text.delete("0.0", "end")
        )
        clear_btn.pack(side="left")
        
    def _build_settings_section(self, parent):
        """Build the settings panel."""
        # Quick Presets
        preset_card = self._create_card(parent, "⚡ Quick Presets")
        
        presets = [
            ("🎤 Karaoke", "karaoke", "wave", "ocean"),
            ("🌟 Neon Beat", "neon", "circular", "neon"),
            ("🔥 EDM Energy", "graffiti", "particles", "fire"),
            ("🎬 Cinematic", "minimal_glow", "spectrum", "purple"),
            ("🎵 Spotify", "minimal_glow", "circular", "spotify")
        ]
        
        self.preset_var = ctk.StringVar(value="neon")
        for name, style, vis, palette in presets:
            btn = ctk.CTkButton(
                preset_card,
                text=name,
                height=36,
                fg_color=COLORS["accent2"],
                hover_color=COLORS["accent"],
                anchor="w",
                command=lambda s=style, v=vis, p=palette: self._apply_preset(s, v, p)
            )
            btn.pack(fill="x", pady=3)
        
        # Visualizer Style
        style_card = self._create_card(parent, "🎨 Style")
        
        style_row = ctk.CTkFrame(style_card, fg_color="transparent")
        style_row.pack(fill="x", pady=5)
        
        ctk.CTkLabel(style_row, text="Visualizer:", width=80, anchor="w").pack(side="left")
        self.style_var = ctk.StringVar(value="circular")
        style_menu = ctk.CTkOptionMenu(
            style_row,
            values=["circular", "bars", "wave", "particles", "spectrum"],
            variable=self.style_var,
            width=140,
            fg_color=COLORS["accent2"]
        )
        style_menu.pack(side="right")
        
        palette_row = ctk.CTkFrame(style_card, fg_color="transparent")
        palette_row.pack(fill="x", pady=5)
        
        ctk.CTkLabel(palette_row, text="Colors:", width=80, anchor="w").pack(side="left")
        self.palette_var = ctk.StringVar(value="neon")
        palette_menu = ctk.CTkOptionMenu(
            palette_row,
            values=["neon", "fire", "ocean", "purple", "rainbow", "spotify", "sunset"],
            variable=self.palette_var,
            width=140,
            fg_color=COLORS["accent2"]
        )
        palette_menu.pack(side="right")
        
        # Text Style
        text_row = ctk.CTkFrame(style_card, fg_color="transparent")
        text_row.pack(fill="x", pady=5)
        
        ctk.CTkLabel(text_row, text="Text Style:", width=80, anchor="w").pack(side="left")
        self.text_style_var = ctk.StringVar(value="neon")
        text_menu = ctk.CTkOptionMenu(
            text_row,
            values=["simple", "neon", "karaoke", "minimal_glow", "graffiti"],
            variable=self.text_style_var,
            width=140,
            fg_color=COLORS["accent2"]
        )
        text_menu.pack(side="right")
        
        # Format
        format_card = self._create_card(parent, "📐 Format")
        
        self.format_var = ctk.StringVar(value="vertical")
        
        formats_row = ctk.CTkFrame(format_card, fg_color="transparent")
        formats_row.pack(fill="x")
        
        vertical_btn = ctk.CTkRadioButton(
            formats_row,
            text="📱 Vertical (Reels)",
            variable=self.format_var,
            value="vertical"
        )
        vertical_btn.pack(side="left", padx=(0, 15))
        
        horizontal_btn = ctk.CTkRadioButton(
            formats_row,
            text="🖥️ Horizontal",
            variable=self.format_var,
            value="horizontal"
        )
        horizontal_btn.pack(side="left")
        
    def _build_bottom_section(self):
        """Build the bottom action area."""
        bottom = ctk.CTkFrame(self, fg_color=COLORS["card"], height=130, corner_radius=0)
        bottom.pack(fill="x", side="bottom")
        bottom.pack_propagate(False)
        
        inner = ctk.CTkFrame(bottom, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=25, pady=15)
        
        # Progress bar
        self.progress = ctk.CTkProgressBar(inner, height=8)
        self.progress.pack(fill="x", pady=(0, 10))
        self.progress.set(0)
        
        # Status label
        self.status_label = ctk.CTkLabel(
            inner,
            text="Ready to generate",
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_dim"]
        )
        self.status_label.pack(anchor="w", pady=(0, 10))
        
        # Buttons row
        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(fill="x")
        
        self.generate_btn = ctk.CTkButton(
            btn_row,
            text="🚀 Generate Video",
            width=200,
            height=50,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color=COLORS["accent"],
            hover_color="#d13a52",
            command=self._start_generation
        )
        self.generate_btn.pack(side="left")
        
        self.open_btn = ctk.CTkButton(
            btn_row,
            text="📂 Open Output",
            width=130,
            height=50,
            fg_color="gray30",
            hover_color="gray40",
            state="disabled",
            command=self._open_output
        )
        self.open_btn.pack(side="left", padx=10)
        
        self.play_btn = ctk.CTkButton(
            btn_row,
            text="▶️ Play",
            width=80,
            height=50,
            fg_color="gray30",
            hover_color="gray40",
            state="disabled",
            command=self._play_video
        )
        self.play_btn.pack(side="left")
        
    def _create_card(self, parent, title: str) -> ctk.CTkFrame:
        """Create a styled card with title."""
        card = ctk.CTkFrame(parent, fg_color=COLORS["card"], corner_radius=12)
        card.pack(fill="x", pady=8)
        
        title_label = ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLORS["text"]
        )
        title_label.pack(anchor="w", padx=15, pady=(12, 8))
        
        content = ctk.CTkFrame(card, fg_color="transparent")
        content.pack(fill="x", padx=15, pady=(0, 15))
        
        return content
        
    def _apply_preset(self, style: str, visualizer: str, palette: str):
        """Apply a preset configuration."""
        self.text_style_var.set(style)
        self.style_var.set(visualizer)
        self.palette_var.set(palette)
        self.status_label.configure(text=f"Preset applied: {style.title()}")
        
    def _browse_audio(self):
        """Open file dialog for audio."""
        filetypes = [
            ("Audio files", "*.mp3 *.wav *.flac *.m4a *.ogg"),
            ("All files", "*.*")
        ]
        path = filedialog.askopenfilename(filetypes=filetypes)
        if path:
            self.audio_path = Path(path)
            self.audio_entry.delete(0, "end")
            self.audio_entry.insert(0, self.audio_path.name)
            
            # Get duration
            try:
                import librosa
                duration = librosa.get_duration(path=path)
                self.audio_info.configure(
                    text=f"✓ {self.audio_path.name} ({duration:.1f}s)",
                    text_color=COLORS["success"]
                )
            except:
                self.audio_info.configure(
                    text=f"✓ {self.audio_path.name}",
                    text_color=COLORS["success"]
                )
                
    def _browse_lyrics(self):
        """Open file dialog for lyrics."""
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
                self.status_label.configure(text=f"Loaded: {Path(path).name}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load lyrics: {e}")
                
    def _start_generation(self):
        """Start video generation."""
        if not self.audio_path or not self.audio_path.exists():
            messagebox.showwarning("Missing Audio", "Please select an audio file first!")
            return
            
        if self.is_generating:
            return
            
        self.is_generating = True
        self.generate_btn.configure(state="disabled", text="⏳ Generating...")
        self.progress.set(0)
        
        # Run in background thread
        thread = threading.Thread(target=self._run_generation, daemon=True)
        thread.start()
        
    def _run_generation(self):
        """Run the actual generation process."""
        try:
            # Build command
            main_py = Path(__file__).parent / "main.py"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(f"output/video_{timestamp}.mp4")
            output_path.parent.mkdir(exist_ok=True)
            
            self.output_path = output_path
            
            vertical = self.format_var.get() == "vertical"
            
            cmd = [
                sys.executable, str(main_py), "visualize",
                "--audio", str(self.audio_path.resolve()),
                "--style", self.style_var.get(),
                "--palette", self.palette_var.get(),
                "--lyrics-style", self.text_style_var.get(),
                "--output", str(output_path)
            ]
            
            if vertical:
                cmd.append("--vertical")
                
            # Add lyrics if provided
            lyrics = self.lyrics_text.get("0.0", "end").strip()
            if lyrics:
                cmd.extend(["--lyrics", lyrics])
                
            self._update_status("Starting generation...")
            
            # Run process
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            for line in process.stdout:
                line = line.strip()
                if "%" in line or "frame" in line.lower():
                    self._update_status(line[:60])
                if "Rendering" in line:
                    self._update_progress(0.3)
                elif "Compositing" in line:
                    self._update_progress(0.7)
                    
            process.wait()
            
            if process.returncode == 0:
                self._update_progress(1.0)
                self._update_status(f"✓ Done! Saved to {output_path.name}")
                self._enable_output_buttons()
            else:
                self._update_status("❌ Generation failed")
                
        except Exception as e:
            self._update_status(f"❌ Error: {str(e)[:50]}")
        finally:
            self.is_generating = False
            self.after(0, lambda: self.generate_btn.configure(
                state="normal", text="🚀 Generate Video"
            ))
            
    def _update_status(self, text: str):
        """Update status label (thread-safe)."""
        self.after(0, lambda: self.status_label.configure(text=text))
        
    def _update_progress(self, value: float):
        """Update progress bar (thread-safe)."""
        self.after(0, lambda: self.progress.set(value))
        
    def _enable_output_buttons(self):
        """Enable output buttons after generation."""
        def enable():
            self.open_btn.configure(state="normal")
            self.play_btn.configure(state="normal")
        self.after(0, enable)
        
    def _open_output(self):
        """Open output folder."""
        if self.output_path and self.output_path.parent.exists():
            os.startfile(str(self.output_path.parent))
            
    def _play_video(self):
        """Play the generated video."""
        if self.output_path and self.output_path.exists():
            os.startfile(str(self.output_path))


def main():
    app = ModernApp()
    app.mainloop()


if __name__ == "__main__":
    main()
