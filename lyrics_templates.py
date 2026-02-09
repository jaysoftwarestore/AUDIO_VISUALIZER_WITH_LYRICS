"""
Professional Lyrics Templates
==============================
Advanced text styles, backgrounds, and animations for lyrics videos.
Features: Glow, Neon, Graffiti, 3D, Karaoke styles + animated backgrounds.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
from pathlib import Path
from typing import List, Optional, Tuple, Callable
from dataclasses import dataclass
import colorsys
import math
import random
from loguru import logger


@dataclass
class AnimatedText:
    """Text with animation state."""
    text: str
    start_time: float
    end_time: float
    x: float = 0
    y: float = 0
    opacity: float = 1.0
    scale: float = 1.0
    words: Optional[List[str]] = None
    current_word_idx: int = 0


class LyricsTemplates:
    """
    Professional lyrics video template system.
    
    Text Styles:
    - minimal_glow: Clean white text with soft glow
    - neon: Bright neon tube effect
    - graffiti: Urban street art style
    - shadow_3d: 3D depth effect
    - karaoke: Word-by-word highlight
    
    Background Themes:
    - clouds: Animated cloud patterns
    - particles: Floating bokeh particles
    - gradient: Smooth color gradients
    - noir: Dark cinematic look
    """
    
    # Color presets for different styles
    STYLE_COLORS = {
        "minimal_glow": {"text": (255, 255, 255), "glow": (200, 200, 255)},
        "neon": {"text": (255, 255, 255), "glow": (0, 255, 255)},
        "neon_pink": {"text": (255, 255, 255), "glow": (255, 0, 128)},
        "neon_green": {"text": (255, 255, 255), "glow": (0, 255, 100)},
        "graffiti": {"text": (255, 255, 0), "outline": (255, 0, 0), "shadow": (0, 0, 0)},
        "shadow_3d": {"text": (255, 255, 255), "shadow": (50, 50, 80)},
        "karaoke": {"text": (200, 200, 200), "highlight": (255, 255, 0)},
    }
    
    # Gradient presets for backgrounds
    GRADIENTS = {
        "sunset": [(255, 94, 77), (255, 154, 0), (255, 206, 86)],
        "ocean": [(0, 50, 100), (0, 100, 150), (0, 150, 200)],
        "purple": [(50, 0, 80), (100, 0, 150), (150, 50, 200)],
        "noir": [(10, 10, 15), (20, 20, 30), (30, 30, 45)],
        "forest": [(0, 50, 30), (0, 80, 50), (50, 120, 80)],
    }
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        text_style: str = "minimal_glow",
        background_theme: str = "gradient",
        font_size: int = 64
    ):
        self.width = width
        self.height = height
        self.text_style = text_style
        self.background_theme = background_theme
        self.font_size = font_size
        
        # Animation state
        self.particles: List[dict] = []
        self.cloud_offset = 0
        
        # Font cache
        self._font = None
        self._bold_font = None
        
    def _get_font(self, size: Optional[int] = None, bold: bool = False) -> ImageFont.FreeTypeFont:
        """Get font with specified size."""
        size = size or self.font_size
        try:
            font_paths = [
                "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/impact.ttf",  # Good for graffiti
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            ]
            for path in font_paths:
                if Path(path).exists():
                    return ImageFont.truetype(path, size)
            return ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()
    
    # ═══════════════════════════════════════════════════════════════
    # Background Generators
    # ═══════════════════════════════════════════════════════════════
    
    def _create_gradient_background(self, frame_idx: int) -> Image.Image:
        """Create smooth gradient background with animation."""
        img = Image.new('RGB', (self.width, self.height))
        draw = ImageDraw.Draw(img)
        
        colors = self.GRADIENTS.get("purple", self.GRADIENTS["sunset"])
        
        # Animate gradient shift
        shift = (frame_idx * 0.5) % 100
        
        for y in range(self.height):
            progress = (y / self.height + shift / 100) % 1.0
            
            # Interpolate between gradient colors
            segment = progress * (len(colors) - 1)
            idx1 = int(segment) % len(colors)
            idx2 = (idx1 + 1) % len(colors)
            t = segment - int(segment)
            
            c1, c2 = colors[idx1], colors[idx2]
            r = int(c1[0] * (1 - t) + c2[0] * t)
            g = int(c1[1] * (1 - t) + c2[1] * t)
            b = int(c1[2] * (1 - t) + c2[2] * t)
            
            draw.line([(0, y), (self.width, y)], fill=(r, g, b))
        
        return img
    
    def _create_noir_background(self, frame_idx: int) -> Image.Image:
        """Create dark cinematic background with subtle grain."""
        img = Image.new('RGB', (self.width, self.height), (12, 12, 18))
        
        # Add subtle noise/grain
        pixels = np.array(img)
        noise = np.random.randint(-8, 8, pixels.shape, dtype=np.int16)
        pixels = np.clip(pixels.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(pixels)
        
        # Add subtle vignette
        draw = ImageDraw.Draw(img)
        cx, cy = self.width // 2, self.height // 2
        max_dist = math.sqrt(cx ** 2 + cy ** 2)
        
        # Create vignette overlay
        for i in range(10, 0, -1):
            alpha = int(15 * (10 - i))
            r = int(max_dist * (0.7 + i * 0.03))
            draw.ellipse(
                [cx - r, cy - r, cx + r, cy + r],
                outline=(0, 0, 0, alpha)
            )
        
        return img
    
    def _update_particles(self, frame_idx: int, beat_energy: float = 0.5):
        """Update floating particle system."""
        # Spawn new particles
        if len(self.particles) < 50 and random.random() < 0.3:
            self.particles.append({
                'x': random.uniform(0, self.width),
                'y': self.height + 20,
                'size': random.uniform(3, 15),
                'speed': random.uniform(0.5, 2),
                'brightness': random.uniform(0.3, 1.0),
                'wobble': random.uniform(0, 2 * math.pi)
            })
        
        # Update existing particles
        alive = []
        for p in self.particles:
            p['y'] -= p['speed'] * (1 + beat_energy)
            p['x'] += math.sin(frame_idx * 0.02 + p['wobble']) * 0.5
            p['wobble'] += 0.01
            
            if p['y'] > -20:
                alive.append(p)
        self.particles = alive
    
    def _create_particles_background(self, frame_idx: int, energy: float = 0.5) -> Image.Image:
        """Create floating particles/bokeh background."""
        img = Image.new('RGB', (self.width, self.height), (15, 15, 25))
        draw = ImageDraw.Draw(img)
        
        self._update_particles(frame_idx, energy)
        
        for p in self.particles:
            # Bokeh effect - soft circle
            size = int(p['size'] * (0.8 + energy * 0.4))
            brightness = p['brightness']
            
            color = (
                int(100 * brightness),
                int(150 * brightness),
                int(255 * brightness)
            )
            
            # Draw multiple circles for blur effect
            for offset in range(3, 0, -1):
                alpha = brightness / offset
                s = size + offset * 3
                c = tuple(int(v * alpha) for v in color)
                draw.ellipse(
                    [p['x'] - s, p['y'] - s, p['x'] + s, p['y'] + s],
                    fill=c
                )
        
        # Apply slight blur for bokeh effect
        img = img.filter(ImageFilter.GaussianBlur(2))
        
        return img
    
    def _create_clouds_background(self, frame_idx: int) -> Image.Image:
        """Create animated cloud pattern."""
        img = Image.new('RGB', (self.width, self.height), (135, 180, 220))
        draw = ImageDraw.Draw(img)
        
        # Update cloud offset for animation
        self.cloud_offset += 0.5
        
        # Draw multiple cloud layers
        for layer in range(3):
            speed = 1 + layer * 0.5
            y_base = self.height * (0.2 + layer * 0.25)
            
            for i in range(8):
                x = ((i * 200 + self.cloud_offset * speed) % (self.width + 200)) - 100
                y = y_base + math.sin(i + frame_idx * 0.01) * 30
                
                # Draw fluffy cloud
                cloud_color = (255 - layer * 20, 255 - layer * 20, 255 - layer * 15)
                for blob in range(5):
                    bx = x + blob * 25 - 50
                    by = y + math.sin(blob) * 15
                    size = 40 + blob * 10
                    draw.ellipse(
                        [bx - size, by - size, bx + size, by + size],
                        fill=cloud_color
                    )
        
        return img
    
    def render_background(self, frame_idx: int, energy: float = 0.5) -> Image.Image:
        """Render background based on theme."""
        if self.background_theme == "gradient":
            return self._create_gradient_background(frame_idx)
        elif self.background_theme == "noir":
            return self._create_noir_background(frame_idx)
        elif self.background_theme == "particles":
            return self._create_particles_background(frame_idx, energy)
        elif self.background_theme == "clouds":
            return self._create_clouds_background(frame_idx)
        else:
            return self._create_gradient_background(frame_idx)
    
    # ═══════════════════════════════════════════════════════════════
    # Text Style Renderers
    # ═══════════════════════════════════════════════════════════════
    
    def _render_minimal_glow(self, img: Image.Image, text: str, x: int, y: int) -> Image.Image:
        """Render clean text with soft glow."""
        colors = self.STYLE_COLORS["minimal_glow"]
        
        # Create glow layer
        glow_layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow_layer)
        font = self._get_font()
        
        # Draw glow (multiple passes with blur)
        for offset in range(3):
            alpha = 150 - offset * 40
            glow_color = (*colors["glow"], alpha)
            glow_draw.text((x, y), text, font=font, fill=glow_color)
        
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(12))
        
        # Composite glow
        img = img.convert('RGBA')
        img = Image.alpha_composite(img, glow_layer)
        
        # Draw main text
        draw = ImageDraw.Draw(img)
        draw.text((x, y), text, font=font, fill=(*colors["text"], 255))
        
        return img.convert('RGB')
    
    def _render_neon(self, img: Image.Image, text: str, x: int, y: int, color_key: str = "neon") -> Image.Image:
        """Render bright neon tube effect."""
        colors = self.STYLE_COLORS.get(color_key, self.STYLE_COLORS["neon"])
        
        img = img.convert('RGBA')
        font = self._get_font(bold=True)
        
        # Outer glow (wide, dim)
        glow_outer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow_outer)
        glow_draw.text((x, y), text, font=font, fill=(*colors["glow"], 100))
        glow_outer = glow_outer.filter(ImageFilter.GaussianBlur(25))
        img = Image.alpha_composite(img, glow_outer)
        
        # Inner glow (narrow, bright)
        glow_inner = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow_inner)
        glow_draw.text((x, y), text, font=font, fill=(*colors["glow"], 200))
        glow_inner = glow_inner.filter(ImageFilter.GaussianBlur(8))
        img = Image.alpha_composite(img, glow_inner)
        
        # Core text (white/bright)
        draw = ImageDraw.Draw(img)
        draw.text((x, y), text, font=font, fill=(255, 255, 255, 255))
        
        return img.convert('RGB')
    
    def _render_graffiti(self, img: Image.Image, text: str, x: int, y: int) -> Image.Image:
        """Render urban graffiti style text."""
        colors = self.STYLE_COLORS["graffiti"]
        draw = ImageDraw.Draw(img)
        font = self._get_font(size=int(self.font_size * 1.1), bold=True)
        
        # Shadow offset
        shadow_offset = 6
        
        # Draw shadow
        draw.text(
            (x + shadow_offset, y + shadow_offset), 
            text, font=font, 
            fill=colors["shadow"]
        )
        
        # Draw outline (thick)
        outline_width = 4
        for dx in range(-outline_width, outline_width + 1):
            for dy in range(-outline_width, outline_width + 1):
                if dx != 0 or dy != 0:
                    draw.text((x + dx, y + dy), text, font=font, fill=colors["outline"])
        
        # Draw main text
        draw.text((x, y), text, font=font, fill=colors["text"])
        
        return img
    
    def _render_shadow_3d(self, img: Image.Image, text: str, x: int, y: int) -> Image.Image:
        """Render 3D shadowed text."""
        colors = self.STYLE_COLORS["shadow_3d"]
        draw = ImageDraw.Draw(img)
        font = self._get_font(bold=True)
        
        # Draw 3D extrusion (multiple shadow layers)
        for depth in range(8, 0, -1):
            shade = int(50 + depth * 5)
            shadow_color = (shade, shade, shade + 10)
            draw.text((x + depth, y + depth), text, font=font, fill=shadow_color)
        
        # Draw main text
        draw.text((x, y), text, font=font, fill=colors["text"])
        
        return img
    
    def _render_karaoke(
        self, 
        img: Image.Image, 
        text: str, 
        x: int, 
        y: int,
        progress: float = 0.5  # 0.0 to 1.0, how much of text is highlighted
    ) -> Image.Image:
        """Render karaoke-style word-by-word highlight."""
        colors = self.STYLE_COLORS["karaoke"]
        draw = ImageDraw.Draw(img)
        font = self._get_font(bold=True)
        
        words = text.split()
        if not words:
            return img
        
        # Calculate which word is currently highlighted
        highlighted_idx = int(progress * len(words))
        
        current_x = x
        for i, word in enumerate(words):
            bbox = draw.textbbox((0, 0), word + " ", font=font)
            word_width = bbox[2] - bbox[0]
            
            if i <= highlighted_idx:
                # Highlighted (sung)
                color = colors["highlight"]
            else:
                # Not yet sung
                color = colors["text"]
            
            draw.text((current_x, y), word, font=font, fill=color)
            current_x += word_width
        
        return img
    
    def render_text(
        self,
        img: Image.Image,
        text: str,
        time: float = 0,
        lyric_start: float = 0,
        lyric_end: float = 1,
        animation: str = "fade"
    ) -> Image.Image:
        """
        Render styled text with animation.
        
        Args:
            img: Background image
            text: Text to render
            time: Current time in seconds
            lyric_start: When this lyric starts
            lyric_end: When this lyric ends
            animation: Animation type (fade, slide, scale, karaoke)
        """
        if not text:
            return img
        
        font = self._get_font()
        
        # Calculate text position (centered)
        temp_draw = ImageDraw.Draw(img)
        bbox = temp_draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x = (self.width - text_width) // 2
        y = self.height - text_height - 200  # Bottom position
        
        # Calculate animation progress
        duration = lyric_end - lyric_start
        if duration <= 0:
            duration = 1
        progress = (time - lyric_start) / duration
        progress = max(0, min(1, progress))
        
        # Apply animation modifications
        opacity = 1.0
        
        if animation == "fade":
            # Fade in first 20%, fade out last 20%
            if progress < 0.2:
                opacity = progress / 0.2
            elif progress > 0.8:
                opacity = (1 - progress) / 0.2
        elif animation == "slide":
            # Slide up from bottom
            if progress < 0.2:
                y += int((1 - progress / 0.2) * 100)
            if progress > 0.8:
                opacity = (1 - progress) / 0.2
        elif animation == "scale":
            # Pop in with scale (simulated with font size not implemented fully)
            if progress < 0.1:
                opacity = progress / 0.1
        
        # Render based on style
        if self.text_style == "minimal_glow":
            result = self._render_minimal_glow(img, text, x, y)
        elif self.text_style.startswith("neon"):
            result = self._render_neon(img, text, x, y, self.text_style)
        elif self.text_style == "graffiti":
            result = self._render_graffiti(img, text, x, y)
        elif self.text_style == "shadow_3d":
            result = self._render_shadow_3d(img, text, x, y)
        elif self.text_style == "karaoke":
            result = self._render_karaoke(img, text, x, y, progress)
        else:
            result = self._render_minimal_glow(img, text, x, y)
        
        # Apply opacity fade
        if opacity < 1.0 and opacity > 0:
            # Blend with original background
            result = Image.blend(img, result, opacity)
        elif opacity <= 0:
            return img
        
        return result


# Convenience functions
def get_available_styles() -> List[str]:
    """Get list of available text styles."""
    return ["minimal_glow", "neon", "neon_pink", "neon_green", "graffiti", "shadow_3d", "karaoke"]


def get_available_themes() -> List[str]:
    """Get list of available background themes."""
    return ["gradient", "noir", "particles", "clouds"]


def get_available_animations() -> List[str]:
    """Get list of available animations."""
    return ["fade", "slide", "scale", "none"]


if __name__ == "__main__":
    print("Professional Lyrics Templates")
    print(f"Styles: {get_available_styles()}")
    print(f"Themes: {get_available_themes()}")
    print(f"Animations: {get_available_animations()}")
