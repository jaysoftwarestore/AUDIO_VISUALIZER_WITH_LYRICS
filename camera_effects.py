"""
Camera Effects v2.0
====================
Dynamic camera motion effects for music visualizers.
Features: Zoom pulse, pan/tilt, shake, parallax, depth effects.
Inspired by Resolume and After Effects camera work.
"""

import math
import random
from dataclasses import dataclass
from typing import Tuple, Optional, List
from PIL import Image
from loguru import logger


@dataclass
class CameraState:
    """Current camera transform state."""
    zoom: float = 1.0           # 1.0 = no zoom, >1 = zoom in
    pan_x: float = 0.0          # Horizontal offset (pixels)
    pan_y: float = 0.0          # Vertical offset (pixels)
    rotation: float = 0.0       # Rotation in degrees
    shake_x: float = 0.0        # Shake offset X
    shake_y: float = 0.0        # Shake offset Y


class CameraEffects:
    """
    Dynamic camera motion effects engine.
    
    Effects:
    - zoom_pulse: Beat-reactive zoom in/out
    - pan: Smooth horizontal/vertical movement
    - shake: Energy-reactive shake
    - parallax: Multi-layer depth movement
    - rotate: Slow rotation effect
    - drift: Subtle floating movement
    """
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        zoom_intensity: float = 0.15,
        shake_intensity: float = 15,
        pan_speed: float = 0.5
    ):
        self.width = width
        self.height = height
        self.zoom_intensity = zoom_intensity
        self.shake_intensity = shake_intensity
        self.pan_speed = pan_speed
        
        # State tracking
        self.current_zoom = 1.0
        self.target_zoom = 1.0
        self.pan_offset = (0.0, 0.0)
        self.shake_offset = (0.0, 0.0)
        self.rotation = 0.0
        
        # Smooth interpolation
        self.zoom_velocity = 0.0
        self.pan_velocity = (0.0, 0.0)
        
    def update(
        self,
        frame_idx: int,
        is_beat: bool = False,
        beat_energy: float = 0.0,
        bass_energy: float = 0.0,
        time: float = 0.0
    ) -> CameraState:
        """
        Update camera state based on audio.
        
        Args:
            frame_idx: Current frame number
            is_beat: Whether current frame is on a beat
            beat_energy: Overall beat strength (0-1)
            bass_energy: Bass frequency energy (0-1)
            time: Current time in seconds
            
        Returns:
            CameraState with current transforms
        """
        state = CameraState()
        
        # ═══════════════════════════════════════════════════════════════
        # Zoom Pulse Effect
        # ═══════════════════════════════════════════════════════════════
        if is_beat:
            # Trigger zoom pulse on beat
            self.target_zoom = 1.0 + self.zoom_intensity * (0.5 + beat_energy * 0.5)
        else:
            # Decay back to normal
            self.target_zoom = 1.0 + bass_energy * self.zoom_intensity * 0.3
        
        # Smooth zoom interpolation
        zoom_diff = self.target_zoom - self.current_zoom
        self.zoom_velocity = zoom_diff * 0.2
        self.current_zoom += self.zoom_velocity
        
        # Clamp zoom
        self.current_zoom = max(0.9, min(1.3, self.current_zoom))
        state.zoom = self.current_zoom
        
        # ═══════════════════════════════════════════════════════════════
        # Shake Effect
        # ═══════════════════════════════════════════════════════════════
        if beat_energy > 0.1:
            shake_amount = self.shake_intensity * beat_energy
            state.shake_x = random.uniform(-shake_amount, shake_amount)
            state.shake_y = random.uniform(-shake_amount, shake_amount)
        
        # ═══════════════════════════════════════════════════════════════
        # Pan/Drift Effect
        # ═══════════════════════════════════════════════════════════════
        # Slow sinusoidal drift
        drift_x = math.sin(time * self.pan_speed * 0.5) * 20
        drift_y = math.cos(time * self.pan_speed * 0.3) * 15
        
        state.pan_x = drift_x + state.shake_x
        state.pan_y = drift_y + state.shake_y
        
        # ═══════════════════════════════════════════════════════════════
        # Rotation Effect
        # ═══════════════════════════════════════════════════════════════
        # Very subtle rotation
        self.rotation = math.sin(time * 0.1) * 2  # ±2 degrees
        state.rotation = self.rotation
        
        return state
    
    def apply_to_image(
        self,
        img: Image.Image,
        state: CameraState
    ) -> Image.Image:
        """
        Apply camera transforms to an image.
        
        Args:
            img: Source image
            state: Camera state with transforms
            
        Returns:
            Transformed image
        """
        if state.zoom == 1.0 and state.pan_x == 0 and state.pan_y == 0 and state.rotation == 0:
            return img
        
        # Calculate new dimensions for zoom
        new_width = int(self.width * state.zoom)
        new_height = int(self.height * state.zoom)
        
        # Resize image
        resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Calculate crop box to center the zoomed image
        left = (new_width - self.width) // 2 - int(state.pan_x)
        top = (new_height - self.height) // 2 - int(state.pan_y)
        right = left + self.width
        bottom = top + self.height
        
        # Clamp to valid bounds
        left = max(0, min(left, new_width - self.width))
        top = max(0, min(top, new_height - self.height))
        right = left + self.width
        bottom = top + self.height
        
        # Crop to final size
        result = resized.crop((left, top, right, bottom))
        
        # Apply rotation if significant
        if abs(state.rotation) > 0.1:
            result = result.rotate(
                state.rotation, 
                resample=Image.Resampling.BILINEAR,
                expand=False,
                center=(self.width // 2, self.height // 2)
            )
        
        return result
    
    def create_parallax_layers(
        self,
        layers: List[Image.Image],
        state: CameraState,
        depth_factors: Optional[List[float]] = None
    ) -> Image.Image:
        """
        Composite multiple layers with parallax depth effect.
        
        Args:
            layers: List of image layers (back to front)
            state: Current camera state
            depth_factors: Depth multiplier for each layer (default: 0.2, 0.5, 1.0)
            
        Returns:
            Composited image with parallax effect
        """
        if not layers:
            return Image.new('RGB', (self.width, self.height), (0, 0, 0))
        
        if depth_factors is None:
            # Default: increasing depth for each layer
            depth_factors = [0.2 + (i * 0.4) for i in range(len(layers))]
        
        result = Image.new('RGBA', (self.width, self.height), (0, 0, 0, 255))
        
        for i, (layer, depth) in enumerate(zip(layers, depth_factors)):
            # Create layer-specific camera state with depth scaling
            layer_state = CameraState(
                zoom=1.0 + (state.zoom - 1.0) * depth,
                pan_x=state.pan_x * depth,
                pan_y=state.pan_y * depth,
                shake_x=state.shake_x * depth,
                shake_y=state.shake_y * depth,
                rotation=state.rotation * depth
            )
            
            # Apply transforms
            transformed = self.apply_to_image(layer.convert('RGBA'), layer_state)
            
            # Composite
            result = Image.alpha_composite(result, transformed)
        
        return result.convert('RGB')


class ZoomPulse:
    """Specialized zoom pulse effect for beats."""
    
    def __init__(self, intensity: float = 0.2, decay: float = 0.9):
        self.intensity = intensity
        self.decay = decay
        self.current_zoom = 1.0
        
    def trigger(self, strength: float = 1.0):
        """Trigger a zoom pulse."""
        self.current_zoom = 1.0 + self.intensity * strength
        
    def update(self) -> float:
        """Update and return current zoom value."""
        # Decay toward 1.0
        self.current_zoom = 1.0 + (self.current_zoom - 1.0) * self.decay
        return self.current_zoom


class RingPulse:
    """Expanding ring pulse effect on beats."""
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        max_rings: int = 5
    ):
        self.width = width
        self.height = height
        self.max_rings = max_rings
        self.rings: List[dict] = []
        
    def trigger(self, x: int = None, y: int = None, color: Tuple[int, int, int] = (255, 255, 255)):
        """Create a new expanding ring."""
        if x is None:
            x = self.width // 2
        if y is None:
            y = self.height // 2
            
        self.rings.append({
            'x': x,
            'y': y,
            'radius': 0,
            'max_radius': max(self.width, self.height),
            'color': color,
            'opacity': 255
        })
        
        # Limit number of rings
        if len(self.rings) > self.max_rings:
            self.rings.pop(0)
    
    def update(self, speed: float = 20) -> List[dict]:
        """Update rings and return active ones."""
        alive = []
        for ring in self.rings:
            ring['radius'] += speed
            ring['opacity'] = int(255 * (1 - ring['radius'] / ring['max_radius']))
            
            if ring['opacity'] > 0:
                alive.append(ring)
        
        self.rings = alive
        return self.rings
    
    def render(self, img: Image.Image) -> Image.Image:
        """Render rings onto image."""
        from PIL import ImageDraw
        
        result = img.copy()
        draw = ImageDraw.Draw(result)
        
        for ring in self.rings:
            r = int(ring['radius'])
            x, y = ring['x'], ring['y']
            opacity = max(0, ring['opacity'])
            
            # Draw ring (outline only)
            color = (*ring['color'][:3],)
            thickness = max(2, 6 - int(ring['radius'] / 100))
            
            for t in range(thickness):
                draw.ellipse(
                    [x - r - t, y - r - t, x + r + t, y + r + t],
                    outline=color
                )
        
        return result


def get_camera_effects() -> List[str]:
    """Get list of available camera effects."""
    return ["zoom_pulse", "pan", "shake", "parallax", "rotate", "drift", "ring_pulse"]


if __name__ == "__main__":
    print("Camera Effects v2.0")
    print(f"Effects: {get_camera_effects()}")
