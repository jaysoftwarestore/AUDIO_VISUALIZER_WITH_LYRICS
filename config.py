"""
Configuration Management for Audio-to-Visual Pipeline
======================================================
Centralized settings using Pydantic for validation and type safety.
"""

from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class AudioConfig(BaseModel):
    """Audio analysis configuration."""
    sample_rate: int = Field(default=22050, description="Audio sample rate in Hz")
    hop_length: int = Field(default=512, description="Hop length for STFT")
    n_fft: int = Field(default=2048, description="FFT window size")
    n_mels: int = Field(default=128, description="Number of mel bands")
    
    # Frequency bands for separation
    bass_freq_max: float = Field(default=150.0, description="Max frequency for bass detection")
    mid_freq_range: tuple = Field(default=(150.0, 2000.0), description="Mid frequency range")
    high_freq_min: float = Field(default=2000.0, description="Min frequency for highs")
    
    # Onset detection
    onset_threshold: float = Field(default=0.1, description="Onset detection threshold")
    

class VisualConfig(BaseModel):
    """Visual generation configuration."""
    model_id: str = Field(
        default="runwayml/stable-diffusion-v1-5",
        description="Hugging Face model ID for Stable Diffusion"
    )
    resolution: tuple = Field(default=(768, 768), description="Output resolution (width, height)")
    guidance_scale: float = Field(default=1.5, description="Guidance scale (1.5 for LCM, 7.5 for normal)")
    num_inference_steps: int = Field(default=4, description="Denoising steps per frame (4 for LCM)")
    strength: float = Field(default=0.5, description="Img2Img strength (0-1)")
    
    # Reactivity mapping
    zoom_intensity: float = Field(default=0.03, description="Max zoom per frame based on bass")
    rotation_intensity: float = Field(default=2.0, description="Max rotation degrees based on highs")
    color_shift_intensity: float = Field(default=10.0, description="Max hue shift based on harmony")
    
    # Device settings
    device: Literal["cuda", "cpu", "mps"] = Field(default="cuda", description="Compute device")
    enable_attention_slicing: bool = Field(default=True, description="Memory optimization")
    enable_vae_slicing: bool = Field(default=True, description="VAE memory optimization")


class OutputConfig(BaseModel):
    """Output and video configuration."""
    fps: int = Field(default=30, description="Frames per second")
    video_codec: str = Field(default="libopenh264", description="Video codec")
    audio_codec: str = Field(default="aac", description="Audio codec")
    video_bitrate: str = Field(default="8M", description="Video bitrate")
    audio_bitrate: str = Field(default="320k", description="Audio bitrate")
    pixel_format: str = Field(default="yuv420p", description="Pixel format for compatibility")
    crf: int = Field(default=18, description="Constant Rate Factor (0-51, lower=better)")


class PipelineConfig(BaseSettings):
    """Main pipeline configuration."""
    
    # Sub-configurations
    audio: AudioConfig = Field(default_factory=AudioConfig)
    visual: VisualConfig = Field(default_factory=VisualConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    
    # Directories
    base_dir: Path = Field(default=Path("./"))
    temp_dir: Path = Field(default=Path("./temp"))
    output_dir: Path = Field(default=Path("./outputs"))
    
    # Default prompts
    default_prompt: str = Field(
        default="abstract cosmic art, vibrant colors, flowing nebula, cinematic lighting, 8k quality",
        description="Default visual prompt"
    )
    negative_prompt: str = Field(
        default="blurry, low quality, distorted, text, watermark, signature, ugly, deformed",
        description="Negative prompt for generation"
    )
    
    # Processing options
    save_keyframes_json: bool = Field(default=True, description="Save audio analysis to JSON")
    cleanup_temp_frames: bool = Field(default=True, description="Delete temp frames after compositing")
    max_duration_seconds: Optional[float] = Field(default=None, description="Limit processing duration")
    
    class Config:
        env_prefix = "ATV_"  # Environment variable prefix
        env_nested_delimiter = "__"
    
    def setup_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


# Default configuration instance
config = PipelineConfig()
