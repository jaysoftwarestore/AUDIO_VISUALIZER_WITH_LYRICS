"""
Kinetic Typography v2.0
========================
Professional animated text effects for lyrics videos.
Features: Word-by-word, letter animations, motion paths, 3D transforms.
Inspired by Videobolt and After Effects kinetic typography.
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Callable
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
from loguru import logger


@dataclass
class TextElement:
    """Single animated text element (word or character)."""
    text: str
    x: float = 0
    y: float = 0
    scale: float = 1.0
    rotation: float = 0.0  # Degrees
    opacity: float = 1.0
    color: Tuple[int, int, int] = (255, 255, 255)
    
    # Animation state
    start_time: float = 0
    end_time: float = 1
    delay: float = 0  # Animation delay


@dataclass
class MotionPath:
    """Defines a motion path for text animation."""
    path_type: str = "linear"  # linear, curve, bounce, wave, spiral
    start_pos: Tuple[float, float] = (0, 0)
    end_pos: Tuple[float, float] = (0, 0)
    control_points: List[Tuple[float, float]] = field(default_factory=list)
    
    def get_position(self, progress: float) -> Tuple[float, float]:
        """Get position along path at progress (0-1)."""
        if self.path_type == "linear":
            x = self.start_pos[0] + (self.end_pos[0] - self.start_pos[0]) * progress
            y = self.start_pos[1] + (self.end_pos[1] - self.start_pos[1]) * progress
            return (x, y)
        
        elif self.path_type == "bounce":
            # Bounce easing
            t = progress
            if t < 0.5:
                t = 4 * t * t * t
            else:
                t = 1 - pow(-2 * t + 2, 3) / 2
            x = self.start_pos[0] + (self.end_pos[0] - self.start_pos[0]) * t
            y = self.start_pos[1] + (self.end_pos[1] - self.start_pos[1]) * t
            return (x, y)
        
        elif self.path_type == "wave":
            # Sine wave path
            x = self.start_pos[0] + (self.end_pos[0] - self.start_pos[0]) * progress
            amplitude = 50
            y = self.start_pos[1] + (self.end_pos[1] - self.start_pos[1]) * progress
            y += math.sin(progress * math.pi * 4) * amplitude * (1 - progress)
            return (x, y)
        
        elif self.path_type == "spiral":
            # Spiral inward
            angle = progress * math.pi * 4
            radius = 100 * (1 - progress)
            cx = (self.start_pos[0] + self.end_pos[0]) / 2
            cy = (self.start_pos[1] + self.end_pos[1]) / 2
            x = cx + math.cos(angle) * radius
            y = cy + math.sin(angle) * radius
            return (x, y)
        
        elif self.path_type == "curve" and len(self.control_points) >= 1:
            # Bezier curve
            cp = self.control_points[0]
            t = progress
            x = (1-t)**2 * self.start_pos[0] + 2*(1-t)*t*cp[0] + t**2*self.end_pos[0]
            y = (1-t)**2 * self.start_pos[1] + 2*(1-t)*t*cp[1] + t**2*self.end_pos[1]
            return (x, y)
        
        return self.end_pos


class KineticTypography:
    """
    Professional kinetic typography engine.
    
    Animation Types:
    - word_by_word: Each word appears sequentially
    - letter_by_letter: Character-by-character reveal
    - pop_in: Scale up with bounce
    - slide_up: Slide from bottom
    - fade_in: Opacity fade
    - typewriter: Classic typing effect
    - wave: Wave motion through text
    - shake: Beat-reactive shake
    """
    
    # Animation presets
    ANIMATIONS = [
        "word_by_word", "letter_by_letter", "pop_in", "slide_up",
        "fade_in", "typewriter", "wave", "shake", "rotate_in"
    ]
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        font_size: int = 64,
        animation_type: str = "word_by_word"
    ):
        self.width = width
        self.height = height
        self.font_size = font_size
        self.animation_type = animation_type
        
        self._font = None
        
    def _get_font(self, size: Optional[int] = None, bold: bool = True) -> ImageFont.FreeTypeFont:
        """Get font with specified size."""
        size = size or self.font_size
        try:
            font_paths = [
                "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
                "C:/Windows/Fonts/impact.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            ]
            for path in font_paths:
                if Path(path).exists():
                    return ImageFont.truetype(path, size)
            return ImageFont.load_default()
        except Exception:
            return ImageFont.load_default()
    
    def _ease_out_back(self, t: float) -> float:
        """Ease out with overshoot (for pop effects)."""
        c1 = 1.70158
        c3 = c1 + 1
        return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)
    
    def _ease_out_elastic(self, t: float) -> float:
        """Elastic ease out."""
        if t == 0 or t == 1:
            return t
        return pow(2, -10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1
    
    def _ease_in_out(self, t: float) -> float:
        """Smooth ease in-out."""
        if t < 0.5:
            return 2 * t * t
        return 1 - pow(-2 * t + 2, 2) / 2
    
    def render_animated_text(
        self,
        img: Image.Image,
        text: str,
        time: float,
        start_time: float,
        end_time: float,
        beat_energy: float = 0.0,
        animation: Optional[str] = None
    ) -> Image.Image:
        """
        Render text with kinetic animation.
        
        Args:
            img: Background image
            text: Text to render
            time: Current time in seconds
            start_time: When animation starts
            end_time: When animation ends
            beat_energy: Audio energy for reactive effects (0-1)
            animation: Override animation type
        """
        if not text or time < start_time:
            return img
        
        anim = animation or self.animation_type
        duration = end_time - start_time
        progress = min(1.0, (time - start_time) / duration) if duration > 0 else 1.0
        
        # Dispatch to animation handler
        if anim == "word_by_word":
            return self._animate_word_by_word(img, text, progress, beat_energy)
        elif anim == "letter_by_letter":
            return self._animate_letter_by_letter(img, text, progress, beat_energy)
        elif anim == "pop_in":
            return self._animate_pop_in(img, text, progress, beat_energy)
        elif anim == "slide_up":
            return self._animate_slide_up(img, text, progress, beat_energy)
        elif anim == "fade_in":
            return self._animate_fade_in(img, text, progress, beat_energy)
        elif anim == "typewriter":
            return self._animate_typewriter(img, text, progress, beat_energy)
        elif anim == "wave":
            return self._animate_wave(img, text, progress, beat_energy)
        elif anim == "shake":
            return self._animate_shake(img, text, progress, beat_energy)
        elif anim == "rotate_in":
            return self._animate_rotate_in(img, text, progress, beat_energy)
        else:
            return self._animate_fade_in(img, text, progress, beat_energy)
    
    def _get_text_position(self, text: str, font: ImageFont.FreeTypeFont) -> Tuple[int, int]:
        """Calculate centered text position."""
        temp = Image.new('RGB', (1, 1))
        draw = ImageDraw.Draw(temp)
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x = (self.width - text_width) // 2
        y = self.height - text_height - 200  # Bottom position
        return x, y
    
    def _animate_word_by_word(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Words appear one by one."""
        words = text.split()
        if not words:
            return img
        
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        # Calculate how many words to show
        words_to_show = int(progress * len(words)) + 1
        words_to_show = min(words_to_show, len(words))
        
        # Get full text position
        full_x, y = self._get_text_position(text, font)
        
        # Draw each visible word
        current_x = full_x
        for i, word in enumerate(words):
            bbox = draw.textbbox((0, 0), word + " ", font=font)
            word_width = bbox[2] - bbox[0]
            
            if i < words_to_show:
                # Calculate word-specific progress
                word_progress = min(1.0, (progress * len(words) - i))
                
                # Pop effect
                scale = self._ease_out_back(min(1.0, word_progress * 2))
                opacity = min(1.0, word_progress * 3)
                
                # Beat shake
                shake_x = random.uniform(-3, 3) * energy
                shake_y = random.uniform(-3, 3) * energy
                
                color = (255, 255, 255)
                
                # Draw with effects
                if opacity > 0:
                    draw.text(
                        (current_x + shake_x, y + shake_y),
                        word,
                        font=font,
                        fill=color
                    )
            
            current_x += word_width
        
        return result
    
    def _animate_letter_by_letter(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Characters appear one by one."""
        if not text:
            return img
        
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        chars_to_show = int(progress * len(text)) + 1
        visible_text = text[:chars_to_show]
        
        x, y = self._get_text_position(text, font)
        
        # Draw outline
        outline_color = (0, 0, 0)
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
            draw.text((x + dx, y + dy), visible_text, font=font, fill=outline_color)
        
        # Draw text
        draw.text((x, y), visible_text, font=font, fill=(255, 255, 255))
        
        # Cursor blink at end
        if chars_to_show < len(text):
            cursor_x = x + draw.textbbox((0, 0), visible_text, font=font)[2]
            if int(progress * 10) % 2 == 0:
                draw.rectangle([cursor_x, y, cursor_x + 3, y + self.font_size], fill=(255, 255, 255))
        
        return result
    
    def _animate_pop_in(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Text pops in with bounce effect."""
        result = img.copy()
        font = self._get_font()
        
        # Scale effect (starts small, pops big, settles)
        if progress < 0.3:
            scale = self._ease_out_back(progress / 0.3)
        else:
            scale = 1.0 + energy * 0.1  # Beat reactive
        
        # Adjust font size for scale
        scaled_size = int(self.font_size * scale)
        scaled_font = self._get_font(size=max(10, scaled_size))
        
        draw = ImageDraw.Draw(result)
        x, y = self._get_text_position(text, scaled_font)
        
        # Draw with glow
        for offset in range(3, 0, -1):
            glow_alpha = 100 - offset * 30
            draw.text((x, y), text, font=scaled_font, fill=(100, 100, 255))
        
        draw.text((x, y), text, font=scaled_font, fill=(255, 255, 255))
        
        return result
    
    def _animate_slide_up(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Text slides up from bottom."""
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        x, base_y = self._get_text_position(text, font)
        
        # Slide animation
        ease = self._ease_in_out(min(1.0, progress * 2))
        slide_offset = int((1 - ease) * 200)
        
        y = base_y + slide_offset
        opacity = min(1.0, progress * 3)
        
        # Draw
        draw.text((x, y), text, font=font, fill=(255, 255, 255))
        
        return result
    
    def _animate_fade_in(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Simple fade in effect."""
        font = self._get_font()
        x, y = self._get_text_position(text, font)
        
        # Create text layer
        text_layer = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 0))
        text_draw = ImageDraw.Draw(text_layer)
        
        # Fade progress
        fade = min(1.0, progress * 2)
        alpha = int(fade * 255)
        
        text_draw.text((x, y), text, font=font, fill=(255, 255, 255, alpha))
        
        # Composite
        result = img.convert('RGBA')
        result = Image.alpha_composite(result, text_layer)
        
        return result.convert('RGB')
    
    def _animate_typewriter(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Typewriter effect with cursor."""
        return self._animate_letter_by_letter(img, text, progress, energy)
    
    def _animate_wave(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Wave motion through characters."""
        if not text:
            return img
        
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        base_x, base_y = self._get_text_position(text, font)
        
        current_x = base_x
        for i, char in enumerate(text):
            char_bbox = draw.textbbox((0, 0), char, font=font)
            char_width = char_bbox[2] - char_bbox[0]
            
            # Wave offset
            phase = progress * math.pi * 4 + i * 0.3
            wave_y = math.sin(phase) * 15 * (1 + energy)
            
            draw.text((current_x, base_y + wave_y), char, font=font, fill=(255, 255, 255))
            current_x += char_width
        
        return result
    
    def _animate_shake(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """Beat-reactive shake effect."""
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        x, y = self._get_text_position(text, font)
        
        # Shake based on energy
        intensity = energy * 20
        shake_x = random.uniform(-intensity, intensity)
        shake_y = random.uniform(-intensity, intensity)
        
        # Draw outline
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
            draw.text((x + dx + shake_x, y + dy + shake_y), text, font=font, fill=(0, 0, 0))
        
        draw.text((x + shake_x, y + shake_y), text, font=font, fill=(255, 255, 255))
        
        return result
    
    def _animate_rotate_in(
        self, img: Image.Image, text: str, progress: float, energy: float
    ) -> Image.Image:
        """3D rotation effect (simulated)."""
        result = img.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        x, y = self._get_text_position(text, font)
        
        # Simulate rotation with horizontal scale
        if progress < 0.5:
            # Rotating in
            h_scale = abs(math.sin(progress * math.pi))
        else:
            h_scale = 1.0
        
        # Draw normal (full rotation effect would need more complex rendering)
        draw.text((x, y), text, font=font, fill=(255, 255, 255))
        
        return result


def get_animation_types() -> List[str]:
    """Get list of available animation types."""
    return KineticTypography.ANIMATIONS


if __name__ == "__main__":
    print("Kinetic Typography v2.0")
    print(f"Animations: {get_animation_types()}")
