"""
Effects Layer v3.0 - Beat-Sync Post-Processing Effects
=======================================================
Real-time effects synced to audio beats for engaging social media content.

Effects:
- Flash: Brightness pulse on snare hits
- Zoom Pulse: Scale effect on kick drums
- Screen Shake: Camera shake on drops
- Glitch: Digital glitch on transitions
- Color Shift: Hue rotation on hi-hats
"""

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw
from typing import List, Optional, Tuple
from dataclasses import dataclass
from loguru import logger


@dataclass
class BeatEvent:
    """Represents a beat event with timing and type."""
    frame_index: int
    beat_type: str  # 'kick', 'snare', 'hihat', 'drop', 'buildup'
    strength: float  # 0.0 to 1.0
    

class EffectsLayer:
    """
    Post-processing effects layer for beat-synced visuals.
    
    Apply effects after frame generation for maximum performance.
    """
    
    def __init__(self, intensity: str = "heavy"):
        """
        Args:
            intensity: 'subtle' for professional, 'heavy' for TikTok/Reels style
        """
        self.intensity = intensity
        self._multiplier = 1.5 if intensity == "heavy" else 0.6
        
    def apply_flash(
        self, 
        image: Image.Image, 
        strength: float,
        color: Tuple[int, int, int] = (255, 255, 255)
    ) -> Image.Image:
        """
        Apply brightness flash effect (for snare/clap hits).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
            color: Flash color (default white)
        """
        if strength < 0.1:
            return image
            
        strength = strength * self._multiplier
        strength = min(strength, 1.0)
        
        # Create white overlay
        overlay = Image.new('RGB', image.size, color)
        
        # Blend based on strength
        alpha = int(strength * 180)  # Max 70% opacity
        result = Image.blend(image, overlay, alpha / 255)
        
        return result
    
    def apply_zoom_pulse(
        self,
        image: Image.Image,
        strength: float,
        direction: str = "in"
    ) -> Image.Image:
        """
        Apply zoom pulse effect (for kick drums).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
            direction: 'in' or 'out'
        """
        if strength < 0.1:
            return image
            
        strength = strength * self._multiplier * 0.15  # Max ~15% zoom
        width, height = image.size
        
        if direction == "in":
            zoom = 1.0 + strength
        else:
            zoom = 1.0 - strength * 0.5
            
        new_width = int(width * zoom)
        new_height = int(height * zoom)
        
        # Resize
        zoomed = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Crop to original size
        left = (new_width - width) // 2
        top = (new_height - height) // 2
        result = zoomed.crop((left, top, left + width, top + height))
        
        return result
    
    def apply_shake(
        self,
        image: Image.Image,
        strength: float,
        frame_in_shake: int = 0
    ) -> Image.Image:
        """
        Apply screen shake effect (for drops/impacts).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
            frame_in_shake: Frame number within shake sequence (for direction)
        """
        if strength < 0.2:
            return image
            
        strength = strength * self._multiplier
        max_offset = int(strength * 30)  # Max 30px shake
        
        # Alternate shake direction based on frame
        directions = [(1, 0), (-1, 1), (1, -1), (-1, 0), (0, 1), (0, -1)]
        dx, dy = directions[frame_in_shake % len(directions)]
        
        offset_x = int(dx * max_offset * np.random.uniform(0.5, 1.0))
        offset_y = int(dy * max_offset * np.random.uniform(0.5, 1.0))
        
        # Apply offset by cropping and padding
        width, height = image.size
        
        # Create slightly larger canvas
        canvas = Image.new('RGB', (width + abs(offset_x) * 2, height + abs(offset_y) * 2), (0, 0, 0))
        paste_x = abs(offset_x) + offset_x
        paste_y = abs(offset_y) + offset_y
        canvas.paste(image, (paste_x, paste_y))
        
        # Crop back to original size
        crop_x = abs(offset_x)
        crop_y = abs(offset_y)
        result = canvas.crop((crop_x, crop_y, crop_x + width, crop_y + height))
        
        return result
    
    def apply_glitch(
        self,
        image: Image.Image,
        strength: float
    ) -> Image.Image:
        """
        Apply digital glitch effect (for transitions/drops).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
        """
        if strength < 0.3:
            return image
            
        strength = strength * self._multiplier
        arr = np.array(image)
        height, width = arr.shape[:2]
        
        # Number of glitch slices
        num_slices = int(strength * 10) + 2
        
        for _ in range(num_slices):
            # Random horizontal slice
            y1 = np.random.randint(0, height - 10)
            slice_height = np.random.randint(5, min(30, height - y1))
            
            # Random horizontal offset
            offset = np.random.randint(-int(width * 0.1 * strength), int(width * 0.1 * strength))
            
            # Shift the slice
            slice_data = arr[y1:y1+slice_height, :, :].copy()
            arr[y1:y1+slice_height, :, :] = np.roll(slice_data, offset, axis=1)
            
            # Optional: color channel separation
            if np.random.random() < 0.3:
                channel = np.random.randint(0, 3)
                arr[y1:y1+slice_height, :, channel] = np.roll(
                    arr[y1:y1+slice_height, :, channel], 
                    offset // 2, 
                    axis=1
                )
        
        return Image.fromarray(arr)
    
    def apply_color_shift(
        self,
        image: Image.Image,
        strength: float,
        hue_shift: Optional[float] = None
    ) -> Image.Image:
        """
        Apply color/hue shift effect (for hi-hats/rhythm).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
            hue_shift: Specific hue shift in degrees (0-360), or random if None
        """
        if strength < 0.2:
            return image
            
        strength = strength * self._multiplier
        
        # Convert to HSV
        hsv = image.convert('HSV')
        h, s, v = hsv.split()
        
        # Calculate hue shift
        if hue_shift is None:
            hue_shift = strength * 30  # Max 30 degree shift
        
        # Apply shift
        h_arr = np.array(h, dtype=np.int16)
        h_arr = (h_arr + int(hue_shift)) % 256
        h = Image.fromarray(h_arr.astype(np.uint8), mode='L')
        
        # Boost saturation slightly
        s_arr = np.array(s, dtype=np.int16)
        s_arr = np.clip(s_arr * (1 + strength * 0.3), 0, 255)
        s = Image.fromarray(s_arr.astype(np.uint8), mode='L')
        
        result = Image.merge('HSV', (h, s, v)).convert('RGB')
        return result
    
    def apply_vignette(
        self,
        image: Image.Image,
        strength: float = 0.5
    ) -> Image.Image:
        """
        Apply vignette effect (darker edges).
        
        Args:
            image: Input image
            strength: 0.0-1.0 intensity
        """
        width, height = image.size
        
        # Create radial gradient
        x = np.linspace(-1, 1, width)
        y = np.linspace(-1, 1, height)
        X, Y = np.meshgrid(x, y)
        
        # Distance from center
        distance = np.sqrt(X**2 + Y**2)
        
        # Vignette mask (1 at center, 0 at edges)
        vignette = 1 - np.clip(distance * strength, 0, 1)
        vignette = (vignette * 255).astype(np.uint8)
        
        # Apply to image
        arr = np.array(image)
        for c in range(3):
            arr[:, :, c] = (arr[:, :, c] * (vignette / 255)).astype(np.uint8)
        
        return Image.fromarray(arr)
    
    def apply_beat_effects(
        self,
        image: Image.Image,
        beat_type: str,
        strength: float,
        frame_offset: int = 0
    ) -> Image.Image:
        """
        Apply appropriate effects based on beat type.
        
        Args:
            image: Input image
            beat_type: 'kick', 'snare', 'hihat', 'drop', 'buildup'
            strength: 0.0-1.0
            frame_offset: Frame position within effect (for multi-frame effects)
        """
        result = image.copy()
        
        if beat_type == 'kick':
            # Zoom pulse on kick
            result = self.apply_zoom_pulse(result, strength, direction="in")
            
        elif beat_type == 'snare':
            # Flash on snare
            result = self.apply_flash(result, strength * 0.7)
            
        elif beat_type == 'hihat':
            # Subtle color shift on hi-hats
            result = self.apply_color_shift(result, strength * 0.5)
            
        elif beat_type == 'drop':
            # Full combo on drops!
            result = self.apply_flash(result, strength * 0.5)
            result = self.apply_shake(result, strength, frame_offset)
            result = self.apply_zoom_pulse(result, strength * 0.8, direction="out")
            if strength > 0.7:
                result = self.apply_glitch(result, strength * 0.5)
                
        elif beat_type == 'buildup':
            # Increasing color intensity
            result = self.apply_color_shift(result, strength * 0.3)
            enhancer = ImageEnhance.Contrast(result)
            result = enhancer.enhance(1 + strength * 0.3)
        
        return result
    
    def process_sequence(
        self,
        frames: List[Image.Image],
        beat_events: List[BeatEvent],
        apply_vignette: bool = True
    ) -> List[Image.Image]:
        """
        Process entire frame sequence with beat-synced effects.
        
        Args:
            frames: List of input frames
            beat_events: List of beat events with timing
            apply_vignette: Whether to add vignette to all frames
        """
        logger.info(f"Applying beat-sync effects to {len(frames)} frames")
        
        # Create beat event lookup
        beat_lookup = {e.frame_index: e for e in beat_events}
        
        # Effect decay (effects fade over multiple frames)
        effect_decay_frames = 3
        active_effects = {}  # frame_index -> (beat_type, strength, frames_remaining)
        
        processed = []
        for i, frame in enumerate(frames):
            result = frame.copy()
            
            # Check for new beat event
            if i in beat_lookup:
                event = beat_lookup[i]
                active_effects[i] = (event.beat_type, event.strength, effect_decay_frames)
            
            # Apply active effects with decay
            for start_frame, (beat_type, strength, frames_remaining) in list(active_effects.items()):
                if frames_remaining > 0:
                    # Decay strength over time
                    decay_factor = frames_remaining / effect_decay_frames
                    current_strength = strength * decay_factor
                    frame_offset = effect_decay_frames - frames_remaining
                    
                    result = self.apply_beat_effects(
                        result, 
                        beat_type, 
                        current_strength,
                        frame_offset
                    )
                    
                    # Update remaining frames
                    active_effects[start_frame] = (beat_type, strength, frames_remaining - 1)
                else:
                    del active_effects[start_frame]
            
            # Optional vignette
            if apply_vignette:
                result = self.apply_vignette(result, 0.3)
            
            processed.append(result)
        
        logger.info("Beat-sync effects applied successfully")
        return processed


if __name__ == "__main__":
    # Test effects
    print("Effects Layer v3.0")
    print("  - Flash, Zoom, Shake, Glitch, Color Shift")
    print("  - Beat-synced post-processing")
