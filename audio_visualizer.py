"""
Audio Visualizer Engine - Professional Quality v2
==================================================
Creates smooth, professional music visualizations for reels.
Features: Circular spectrum, Particles, Bars with glow, Dynamic gradients
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pathlib import Path
from typing import List, Optional, Tuple, Callable
import colorsys
import librosa
import random
from loguru import logger
from tqdm import tqdm
from dataclasses import dataclass


@dataclass
class Particle:
    """A single particle for the particle system."""
    x: float
    y: float
    vx: float
    vy: float
    size: float
    life: float
    max_life: float
    color: Tuple[int, int, int]


class AudioVisualizer:
    """
    Professional audio visualizer for music videos.
    
    Styles:
    - circular: Circular spectrum analyzer (Spotify-style)
    - bars: Classic vertical bars with glow
    - wave: Flowing waveform
    - particles: Beat-reactive particle explosion
    - spectrum: Full frequency spectrum display
    """
    
    # Color palettes for different moods
    PALETTES = {
        "neon": [(255, 0, 128), (0, 255, 255), (255, 0, 255), (0, 255, 128)],
        "fire": [(255, 100, 0), (255, 200, 0), (255, 50, 0), (255, 150, 50)],
        "ocean": [(0, 100, 255), (0, 200, 255), (50, 150, 255), (100, 200, 255)],
        "purple": [(128, 0, 255), (200, 50, 255), (100, 0, 200), (180, 100, 255)],
        "rainbow": [(255, 0, 0), (255, 165, 0), (0, 255, 0), (0, 0, 255)],
        "spotify": [(30, 215, 96), (25, 185, 84), (20, 155, 72), (15, 125, 60)],
        "sunset": [(255, 94, 77), (255, 154, 0), (255, 206, 86), (255, 99, 132)],
    }
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,  # Vertical for reels
        fps: int = 30,
        style: str = "circular",
        palette: str = "neon"
    ):
        self.width = width
        self.height = height
        self.fps = fps
        self.style = style
        self.palette_name = palette
        self.palette = self.PALETTES.get(palette, self.PALETTES["neon"])
        
        # Audio data
        self.audio_path: Optional[str] = None
        self.y: Optional[np.ndarray] = None
        self.sr: int = 22050
        self.duration: float = 0
        
        # Analysis data
        self.spectrum: Optional[np.ndarray] = None
        self.beats: Optional[np.ndarray] = None
        self.rms: Optional[np.ndarray] = None
        self.onset_env: Optional[np.ndarray] = None
        
        # Particle system
        self.particles: List[Particle] = []
        self.max_particles = 200
        
        # Glow cache
        self._glow_cache = {}
        
    def load_audio(self, audio_path: str) -> None:
        """Load and analyze audio file."""
        logger.info(f"Loading audio: {audio_path}")
        self.audio_path = audio_path
        self.y, self.sr = librosa.load(audio_path, sr=self.sr)
        self.duration = len(self.y) / self.sr
        logger.info(f"Audio loaded: {self.duration:.1f}s")
        
    def analyze(self) -> None:
        """Perform audio analysis."""
        if self.y is None:
            raise RuntimeError("Audio not loaded")
            
        logger.info("Analyzing audio...")
        
        # Compute spectrogram
        hop_length = int(self.sr / self.fps)
        n_fft = 2048
        
        # Get mel spectrogram (better for visualization)
        mel = librosa.feature.melspectrogram(
            y=self.y, sr=self.sr, 
            n_fft=n_fft, hop_length=hop_length,
            n_mels=64
        )
        self.spectrum = librosa.power_to_db(mel, ref=np.max)
        
        # Normalize to 0-1
        self.spectrum = (self.spectrum - self.spectrum.min()) / (self.spectrum.max() - self.spectrum.min() + 1e-6)
        
        # Get beats
        tempo, beat_frames = librosa.beat.beat_track(y=self.y, sr=self.sr, hop_length=hop_length)
        self.beats = set(beat_frames)  # Convert to set for fast lookup
        
        # Get RMS energy
        self.rms = librosa.feature.rms(y=self.y, hop_length=hop_length)[0]
        self.rms = (self.rms - self.rms.min()) / (self.rms.max() - self.rms.min() + 1e-6)
        
        # Get onset strength for particles
        self.onset_env = librosa.onset.onset_strength(y=self.y, sr=self.sr, hop_length=hop_length)
        self.onset_env = (self.onset_env - self.onset_env.min()) / (self.onset_env.max() - self.onset_env.min() + 1e-6)
        
        logger.info(f"Analysis complete: {self.spectrum.shape[1]} frames, {len(self.beats)} beats")
        
    def _get_gradient_color(self, position: float, energy: float = 1.0) -> Tuple[int, int, int]:
        """Get color from palette based on position and energy."""
        # Cycle through palette
        idx = position * (len(self.palette) - 1)
        idx1 = int(idx) % len(self.palette)
        idx2 = (idx1 + 1) % len(self.palette)
        t = idx - int(idx)
        
        c1 = self.palette[idx1]
        c2 = self.palette[idx2]
        
        # Interpolate
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        
        # Apply energy boost
        brightness = 0.4 + 0.6 * energy
        r = min(255, int(r * brightness))
        g = min(255, int(g * brightness))
        b = min(255, int(b * brightness))
        
        return (r, g, b)
        
    def _is_beat_frame(self, frame_idx: int) -> bool:
        """Check if frame is on a beat."""
        if self.beats is None:
            return False
        return frame_idx in self.beats
    
    def _create_glow(self, img: Image.Image, intensity: float = 1.5) -> Image.Image:
        """Create glow effect by blurring and blending."""
        # Blur for glow
        glow = img.filter(ImageFilter.GaussianBlur(15))
        
        # Enhance brightness of glow
        from PIL import ImageEnhance
        enhancer = ImageEnhance.Brightness(glow)
        glow = enhancer.enhance(intensity)
        
        # Blend original over glow
        result = Image.blend(glow, img, 0.7)
        return result
        
    def _render_circular(self, frame_idx: int) -> Image.Image:
        """Render circular spectrum visualizer (Spotify-style)."""
        img = Image.new('RGB', (self.width, self.height), (8, 8, 15))
        draw = ImageDraw.Draw(img)
        
        # Get spectrum for this frame
        if frame_idx >= self.spectrum.shape[1]:
            frame_idx = self.spectrum.shape[1] - 1
        spec = self.spectrum[:, frame_idx]
        energy = self.rms[min(frame_idx, len(self.rms) - 1)]
        is_beat = self._is_beat_frame(frame_idx)
        
        # Center of screen
        cx, cy = self.width // 2, self.height // 2
        
        # Base radius with beat pulse
        base_radius = min(self.width, self.height) // 4
        if is_beat:
            base_radius = int(base_radius * 1.15)
        
        # Draw multiple rings for depth effect
        for ring in range(3):
            ring_radius = base_radius - ring * 30
            ring_alpha = 1.0 - ring * 0.3
            
            # Draw spectrum bars in circle
            n_bars = len(spec)
            for i, value in enumerate(spec):
                angle = (2 * np.pi * i / n_bars) - np.pi / 2
                
                # Bar length based on spectrum value
                bar_length = int(value * ring_radius * 0.9 * ring_alpha)
                
                # Inner and outer points
                inner_r = ring_radius
                outer_r = ring_radius + bar_length
                
                x1 = cx + int(inner_r * np.cos(angle))
                y1 = cy + int(inner_r * np.sin(angle))
                x2 = cx + int(outer_r * np.cos(angle))
                y2 = cy + int(outer_r * np.sin(angle))
                
                # Color with gradient
                color = self._get_gradient_color(i / n_bars, value * ring_alpha)
                
                # Draw bar
                line_width = max(4, self.width // 120)
                draw.line([(x1, y1), (x2, y2)], fill=color, width=line_width)
        
        # Draw glowing center circle
        center_r = base_radius - 15
        for r_offset in range(10, 0, -2):
            alpha = (10 - r_offset) / 10
            center_color = self._get_gradient_color(0.5, energy * alpha)
            draw.ellipse(
                [cx - center_r - r_offset, cy - center_r - r_offset, 
                 cx + center_r + r_offset, cy + center_r + r_offset],
                outline=center_color,
                width=2
            )
        
        # Inner filled circle
        inner_circle_r = center_r - 20
        draw.ellipse(
            [cx - inner_circle_r, cy - inner_circle_r,
             cx + inner_circle_r, cy + inner_circle_r],
            fill=(15, 15, 25)
        )
        
        # Apply glow on beats
        if is_beat:
            img = self._create_glow(img, 1.3)
        else:
            img = img.filter(ImageFilter.GaussianBlur(1))
        
        return img
        
    def _render_bars(self, frame_idx: int) -> Image.Image:
        """Render classic bar visualizer with glow effect."""
        img = Image.new('RGB', (self.width, self.height), (8, 8, 15))
        draw = ImageDraw.Draw(img)
        
        # Get spectrum for this frame
        if frame_idx >= self.spectrum.shape[1]:
            frame_idx = self.spectrum.shape[1] - 1
        spec = self.spectrum[:, frame_idx]
        energy = self.rms[min(frame_idx, len(self.rms) - 1)]
        is_beat = self._is_beat_frame(frame_idx)
        
        # Bar settings
        n_bars = min(48, len(spec))
        bar_width = (self.width - 60) // n_bars
        gap = 4
        max_height = self.height // 2.5
        
        # Resample spectrum to n_bars
        indices = np.linspace(0, len(spec) - 1, n_bars).astype(int)
        bars = spec[indices]
        
        # Smooth bars
        from scipy.ndimage import gaussian_filter1d
        bars = gaussian_filter1d(bars, sigma=1.5)
        
        # Center y position
        center_y = self.height // 2
        
        for i, value in enumerate(bars):
            bar_height = int(value * max_height)
            if is_beat:
                bar_height = int(bar_height * 1.2)
            
            # Ensure minimum bar height to avoid invalid rectangle
            bar_height = max(2, bar_height)
            
            x = 30 + i * bar_width
            
            # Gradient color for bar
            color = self._get_gradient_color(i / n_bars, value)
            
            # Draw bar with rounded ends (mirrored top and bottom)
            # Top half
            draw.rectangle(
                [x, center_y - bar_height, x + bar_width - gap, center_y - 2],
                fill=color
            )
            # Bottom half (mirrored)
            draw.rectangle(
                [x, center_y + 2, x + bar_width - gap, center_y + bar_height],
                fill=color
            )
            
            # Peak dot on top
            if value > 0.5:
                peak_color = (255, 255, 255)
                draw.ellipse(
                    [x + 2, center_y - bar_height - 8, 
                     x + bar_width - gap - 2, center_y - bar_height],
                    fill=peak_color
                )
        
        # Apply glow effect
        img = self._create_glow(img, 1.2 if is_beat else 1.0)
        
        return img
        
    def _render_wave(self, frame_idx: int) -> Image.Image:
        """Render flowing waveform with dynamic gradients."""
        img = Image.new('RGB', (self.width, self.height), (8, 8, 15))
        draw = ImageDraw.Draw(img)
        
        # Get spectrum for this frame
        if frame_idx >= self.spectrum.shape[1]:
            frame_idx = self.spectrum.shape[1] - 1
        spec = self.spectrum[:, frame_idx]
        energy = self.rms[min(frame_idx, len(self.rms) - 1)]
        is_beat = self._is_beat_frame(frame_idx)
        
        # Create wave points
        n_points = self.width // 3
        center_y = self.height // 2
        
        # Resample spectrum
        indices = np.linspace(0, len(spec) - 1, n_points).astype(int)
        values = spec[indices]
        
        # Smooth the values
        from scipy.ndimage import gaussian_filter1d
        values = gaussian_filter1d(values, sigma=3)
        
        # Create multiple wave layers
        for layer in range(4):
            layer_offset = (layer - 1.5) * 40
            amplitude = (self.height // 3.5) * (1 - layer * 0.2)
            phase = frame_idx * 0.08 + layer * 0.5
            
            points_top = []
            points_bottom = []
            
            for i, v in enumerate(values):
                x = int(i * (self.width / n_points))
                wave_offset = np.sin(i * 0.05 + phase) * 30
                y_offset = int(v * amplitude + wave_offset)
                
                points_top.append((x, center_y - y_offset + layer_offset))
                points_bottom.append((x, center_y + y_offset + layer_offset))
            
            # Draw waves
            color = self._get_gradient_color(layer / 4, energy)
            line_width = 4 - layer
            
            if len(points_top) > 1:
                draw.line(points_top, fill=color, width=max(1, line_width))
                draw.line(points_bottom, fill=color, width=max(1, line_width))
        
        # Apply glow
        img = self._create_glow(img, 1.4 if is_beat else 1.1)
        
        return img
    
    def _update_particles(self, frame_idx: int, energy: float, is_beat: bool):
        """Update particle system."""
        # Spawn new particles on beats or high energy
        if is_beat or energy > 0.7:
            spawn_count = int(20 * energy) if is_beat else int(5 * energy)
            cx, cy = self.width // 2, self.height // 2
            
            for _ in range(min(spawn_count, self.max_particles - len(self.particles))):
                angle = random.uniform(0, 2 * np.pi)
                speed = random.uniform(5, 15) * energy
                
                self.particles.append(Particle(
                    x=cx + random.uniform(-50, 50),
                    y=cy + random.uniform(-50, 50),
                    vx=np.cos(angle) * speed,
                    vy=np.sin(angle) * speed,
                    size=random.uniform(3, 8),
                    life=1.0,
                    max_life=random.uniform(30, 60),
                    color=self._get_gradient_color(random.random(), energy)
                ))
        
        # Update existing particles
        alive_particles = []
        for p in self.particles:
            p.x += p.vx
            p.y += p.vy
            p.vy += 0.2  # Gravity
            p.vx *= 0.98  # Friction
            p.vy *= 0.98
            p.life -= 1 / p.max_life
            
            if p.life > 0 and 0 < p.x < self.width and 0 < p.y < self.height:
                alive_particles.append(p)
                
        self.particles = alive_particles
        
    def _render_particles(self, frame_idx: int) -> Image.Image:
        """Render beat-reactive particle explosion."""
        img = Image.new('RGB', (self.width, self.height), (8, 8, 15))
        draw = ImageDraw.Draw(img)
        
        # Get data for this frame
        if frame_idx >= self.spectrum.shape[1]:
            frame_idx = self.spectrum.shape[1] - 1
        spec = self.spectrum[:, frame_idx]
        energy = self.rms[min(frame_idx, len(self.rms) - 1)]
        onset = self.onset_env[min(frame_idx, len(self.onset_env) - 1)]
        is_beat = self._is_beat_frame(frame_idx)
        
        # Update particles
        self._update_particles(frame_idx, max(energy, onset), is_beat)
        
        # Draw background circular spectrum (subtle)
        cx, cy = self.width // 2, self.height // 2
        base_radius = min(self.width, self.height) // 5
        
        n_bars = len(spec)
        for i, value in enumerate(spec):
            if value > 0.3:  # Only draw significant values
                angle = (2 * np.pi * i / n_bars) - np.pi / 2
                bar_length = int(value * base_radius * 0.5)
                
                x1 = cx + int(base_radius * np.cos(angle))
                y1 = cy + int(base_radius * np.sin(angle))
                x2 = cx + int((base_radius + bar_length) * np.cos(angle))
                y2 = cy + int((base_radius + bar_length) * np.sin(angle))
                
                color = self._get_gradient_color(i / n_bars, value * 0.5)
                draw.line([(x1, y1), (x2, y2)], fill=color, width=2)
        
        # Draw particles
        for p in self.particles:
            alpha = p.life
            size = int(p.size * (0.5 + 0.5 * alpha))
            
            # Color with fade
            r, g, b = p.color
            r = int(r * alpha)
            g = int(g * alpha)
            b = int(b * alpha)
            
            draw.ellipse(
                [p.x - size, p.y - size, p.x + size, p.y + size],
                fill=(r, g, b)
            )
            
            # Glow around particle
            if alpha > 0.5:
                glow_size = size * 2
                glow_color = (r // 3, g // 3, b // 3)
                draw.ellipse(
                    [p.x - glow_size, p.y - glow_size, p.x + glow_size, p.y + glow_size],
                    fill=glow_color
                )
        
        # Apply overall glow
        img = self._create_glow(img, 1.5 if is_beat else 1.2)
        
        return img
    
    def _render_spectrum(self, frame_idx: int) -> Image.Image:
        """Render full frequency spectrum display."""
        img = Image.new('RGB', (self.width, self.height), (8, 8, 15))
        draw = ImageDraw.Draw(img)
        
        # Get spectrum for this frame
        if frame_idx >= self.spectrum.shape[1]:
            frame_idx = self.spectrum.shape[1] - 1
        spec = self.spectrum[:, frame_idx]
        energy = self.rms[min(frame_idx, len(self.rms) - 1)]
        is_beat = self._is_beat_frame(frame_idx)
        
        # Draw full spectrum as vertical gradient bars
        n_bars = self.width // 8
        indices = np.linspace(0, len(spec) - 1, n_bars).astype(int)
        bars = spec[indices]
        
        bar_width = self.width // n_bars
        center_y = self.height // 2
        max_height = self.height // 2.2
        
        for i, value in enumerate(bars):
            x = i * bar_width
            bar_height = int(value * max_height)
            
            if is_beat:
                bar_height = int(bar_height * 1.15)
            
            # Draw gradient bar
            for h in range(bar_height):
                progress = h / max(1, bar_height)
                color = self._get_gradient_color(progress, value)
                
                # Top half
                draw.line([(x, center_y - h), (x + bar_width - 2, center_y - h)], fill=color)
                # Bottom half
                draw.line([(x, center_y + h), (x + bar_width - 2, center_y + h)], fill=color)
        
        # Apply glow
        img = self._create_glow(img, 1.3 if is_beat else 1.0)
        
        return img
        
    def render_frame(self, frame_idx: int) -> Image.Image:
        """Render a single frame."""
        if self.style == "circular":
            return self._render_circular(frame_idx)
        elif self.style == "bars":
            return self._render_bars(frame_idx)
        elif self.style == "wave":
            return self._render_wave(frame_idx)
        elif self.style == "particles":
            return self._render_particles(frame_idx)
        elif self.style == "spectrum":
            return self._render_spectrum(frame_idx)
        else:
            return self._render_circular(frame_idx)
            
    def generate_video(
        self,
        audio_path: str,
        output_dir: Path,
        duration: Optional[float] = None,
        lyrics_overlay = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[Path]:
        """
        Generate all frames for a video.
        
        Args:
            audio_path: Path to audio file
            output_dir: Directory to save frames
            duration: Limit to first N seconds
            lyrics_overlay: Optional LyricsOverlay instance for text
            progress_callback: Callback(current, total)
            
        Returns:
            List of frame paths
        """
        self.load_audio(audio_path)
        self.analyze()
        
        # Reset particles for new generation
        self.particles = []
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Calculate frames
        if duration:
            total_frames = int(duration * self.fps)
        else:
            total_frames = int(self.duration * self.fps)
        
        total_frames = min(total_frames, self.spectrum.shape[1])
        
        logger.info(f"Generating {total_frames} frames with style '{self.style}'...")
        if lyrics_overlay:
            logger.info(f"Lyrics overlay: {len(lyrics_overlay.lyrics)} lines")
        
        frame_paths = []
        for i in tqdm(range(total_frames), desc=f"Rendering {self.style}"):
            img = self.render_frame(i)
            
            # Apply lyrics overlay if provided
            if lyrics_overlay:
                time = i / self.fps
                # Use word-level karaoke rendering if available
                if hasattr(lyrics_overlay, 'word_lyrics') and lyrics_overlay.word_lyrics:
                    img = lyrics_overlay.render_karaoke_frame(img, time)
                else:
                    img = lyrics_overlay.render_on_frame(img, time)
            
            path = output_dir / f"frame_{i:06d}.png"
            img.save(path, "PNG")
            frame_paths.append(path)
            
            if progress_callback:
                progress_callback(i + 1, total_frames)
        
        logger.info(f"Generated {len(frame_paths)} frames")
        return frame_paths


if __name__ == "__main__":
    print("Audio Visualizer Engine v2")
    print("Styles: circular, bars, wave, particles, spectrum")
    print("Palettes: neon, fire, ocean, purple, rainbow, spotify, sunset")
