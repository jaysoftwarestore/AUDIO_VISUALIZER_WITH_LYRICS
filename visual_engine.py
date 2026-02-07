"""
VisualEngine v2.0 - LCM Turbo + Beat-Aligned Generation
========================================================
MAJOR IMPROVEMENTS:
- LCM-LoRA for 4-step inference (4x faster)
- Beat-aligned keyframe generation
- 768x768 default resolution
- Better color stability
"""

import gc
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import torch
from tqdm import tqdm
from loguru import logger

try:
    from diffusers import (
        StableDiffusionImg2ImgPipeline,
        AutoPipelineForImage2Image,
        DPMSolverMultistepScheduler,
        LCMScheduler
    )
    DIFFUSERS_AVAILABLE = True
except ImportError:
    DIFFUSERS_AVAILABLE = False
    logger.warning("Diffusers not installed. Visual generation disabled.")

from config import PipelineConfig, config as default_config
from audio_reactor import KeyframeData


class VisualEngineV2:
    """
    v2.0 Visual Engine with LCM Turbo acceleration.
    
    Key improvements:
    - LCM-LoRA: 4 inference steps vs 8+ (2-4x faster)
    - Beat-aligned: Generate frames on beats for better sync
    - Stable colors: No brightness accumulation
    """
    
    def __init__(self, config: Optional[PipelineConfig] = None):
        self.config = config or default_config
        self.visual_cfg = self.config.visual
        
        self._pipeline = None
        self._device: Optional[str] = None
        self._generator: Optional[torch.Generator] = None
        self._use_lcm = False
        
        if not DIFFUSERS_AVAILABLE:
            raise ImportError("Diffusers library not available.")
    
    def initialize_model(
        self,
        device: Optional[str] = None,
        seed: int = 42,
        use_lcm: bool = True
    ) -> None:
        """Initialize with LCM-LoRA for turbo speed."""
        if device is None:
            if torch.cuda.is_available():
                device = "cuda"
            elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"
                logger.warning("No GPU detected. Using CPU.")
        
        self._device = device
        self._use_lcm = use_lcm
        self._generator = torch.Generator(device=device).manual_seed(seed)
        
        dtype = torch.float16 if device == "cuda" else torch.float32
        
        logger.info(f"Loading model: {self.visual_cfg.model_id}")
        
        # Load base pipeline
        self._pipeline = StableDiffusionImg2ImgPipeline.from_pretrained(
            self.visual_cfg.model_id,
            torch_dtype=dtype,
            safety_checker=None,
            requires_safety_checker=False
        )
        
        # Apply LCM-LoRA for 4-step generation
        if use_lcm:
            try:
                logger.info("Loading LCM-LoRA adapter...")
                self._pipeline.load_lora_weights("latent-consistency/lcm-lora-sdv1-5")
                self._pipeline.fuse_lora()
                self._pipeline.scheduler = LCMScheduler.from_config(
                    self._pipeline.scheduler.config
                )
                logger.info("LCM-LoRA enabled: 4-step inference!")
            except Exception as e:
                logger.warning(f"LCM-LoRA failed, using DPM++: {e}")
                self._pipeline.scheduler = DPMSolverMultistepScheduler.from_config(
                    self._pipeline.scheduler.config,
                    algorithm_type="dpmsolver++",
                    use_karras_sigmas=True
                )
                self._use_lcm = False
        else:
            self._pipeline.scheduler = DPMSolverMultistepScheduler.from_config(
                self._pipeline.scheduler.config,
                algorithm_type="dpmsolver++",
                use_karras_sigmas=True
            )
        
        self._pipeline = self._pipeline.to(device)
        
        # Memory optimizations
        self._pipeline.enable_attention_slicing()
        if hasattr(self._pipeline, 'vae'):
            self._pipeline.vae.enable_slicing()
        
        try:
            self._pipeline.enable_xformers_memory_efficient_attention()
            logger.info("Enabled xformers")
        except:
            pass
        
        logger.info(f"v2.0 Engine ready (LCM={self._use_lcm})")
    
    def generate_seed_frame(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        steps: int = 4
    ) -> Image.Image:
        """Generate initial seed frame."""
        if self._pipeline is None:
            raise RuntimeError("Model not initialized.")
        
        negative_prompt = negative_prompt or self.config.negative_prompt
        width, height = self.visual_cfg.resolution
        
        # Create noise image
        noise_array = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
        noise_image = Image.fromarray(noise_array)
        
        # LCM uses lower guidance scale
        guidance = 1.5 if self._use_lcm else 7.5
        actual_steps = 4 if self._use_lcm else steps
        
        result = self._pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt,
            image=noise_image,
            strength=0.99,
            guidance_scale=guidance,
            num_inference_steps=actual_steps,
            generator=self._generator
        )
        
        return result.images[0]
    
    def apply_transformations(
        self,
        image: Image.Image,
        keyframe: KeyframeData
    ) -> Image.Image:
        """Apply audio-reactive transformations (v2.0 - stable)."""
        img = image.copy()
        width, height = img.size
        
        # Subtle zoom on bass (reduced from v1)
        zoom = 1.0 + (keyframe.zoom_factor - 1.0) * 0.15
        if abs(zoom - 1.0) > 0.002:
            new_w = int(width * zoom)
            new_h = int(height * zoom)
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            left = (new_w - width) // 2
            top = (new_h - height) // 2
            img = img.crop((left, top, left + width, top + height))
        
        # Subtle rotation
        rotation = keyframe.rotation_degrees * 0.2
        if abs(rotation) > 0.1:
            img = img.rotate(rotation, resample=Image.Resampling.BICUBIC, expand=False)
        
        # Beat flash ONLY (very subtle)
        if keyframe.is_beat and keyframe.beat_strength > 0.8:
            enhancer = ImageEnhance.Brightness(img)
            img = enhancer.enhance(1.0 + keyframe.beat_strength * 0.03)
        
        # Clamp to prevent white-out
        arr = np.array(img)
        arr = np.clip(arr, 10, 245)
        img = Image.fromarray(arr.astype(np.uint8))
        
        return img
    
    def generate_reactive_frame(
        self,
        prev_frame: Image.Image,
        keyframe: KeyframeData,
        prompt: str,
        negative_prompt: Optional[str] = None
    ) -> Image.Image:
        """Generate frame with LCM (4 steps)."""
        if self._pipeline is None:
            raise RuntimeError("Model not initialized.")
        
        negative_prompt = negative_prompt or self.config.negative_prompt
        
        # Apply transformations
        transformed = self.apply_transformations(prev_frame, keyframe)
        
        target_size = self.visual_cfg.resolution
        if transformed.size != target_size:
            transformed = transformed.resize(target_size, Image.Resampling.LANCZOS)
        
        # Dynamic strength based on beat
        base_strength = self.visual_cfg.strength
        if keyframe.is_beat and keyframe.beat_strength > 0.5:
            dynamic_strength = base_strength + 0.1
        else:
            dynamic_strength = base_strength
        dynamic_strength = min(dynamic_strength, 0.7)
        
        # LCM settings
        guidance = 1.5 if self._use_lcm else 5.0
        steps = 4 if self._use_lcm else 6
        
        result = self._pipeline(
            prompt=prompt,
            negative_prompt=negative_prompt,
            image=transformed,
            strength=dynamic_strength,
            guidance_scale=guidance,
            num_inference_steps=steps,
            generator=self._generator
        )
        
        return result.images[0]
    
    def _interpolate_frames(
        self,
        frame1: Image.Image,
        frame2: Image.Image,
        num_between: int
    ) -> List[Image.Image]:
        """Linear interpolation between keyframes."""
        frames = []
        arr1 = np.array(frame1, dtype=np.float32)
        arr2 = np.array(frame2, dtype=np.float32)
        
        for i in range(1, num_between + 1):
            alpha = i / (num_between + 1)
            blended = (1 - alpha) * arr1 + alpha * arr2
            frames.append(Image.fromarray(blended.astype(np.uint8)))
        
        return frames
    
    def generate_beat_aligned(
        self,
        keyframes: List[KeyframeData],
        prompt: str,
        negative_prompt: Optional[str] = None,
        output_dir: Optional[Union[str, Path]] = None,
        seed_image: Optional[Image.Image] = None,
        progress_callback: Optional[callable] = None
    ) -> List[Path]:
        """
        v2.0: Generate frames aligned to beats for better sync.
        
        Instead of uniform frame skip, generates AI frames on beat positions
        and interpolates between them.
        """
        if self._pipeline is None:
            raise RuntimeError("Model not initialized.")
        
        output_dir = Path(output_dir or self.config.temp_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        negative_prompt = negative_prompt or self.config.negative_prompt
        total_frames = len(keyframes)
        
        # Find beat positions for AI generation
        beat_indices = [0]  # Always start with first frame
        for i, kf in enumerate(keyframes):
            if kf.is_beat and kf.beat_strength > 0.3:
                # Don't generate too frequently (min 3 frames apart)
                if i - beat_indices[-1] >= 3:
                    beat_indices.append(i)
        
        # Ensure last frame is included
        if beat_indices[-1] != total_frames - 1:
            beat_indices.append(total_frames - 1)
        
        logger.info(f"BEAT-ALIGNED: {len(beat_indices)} AI frames on beats")
        logger.info(f"Interpolating to {total_frames} total frames")
        
        # Generate seed frame
        if seed_image is not None:
            current_frame = seed_image
            if current_frame.size != self.visual_cfg.resolution:
                current_frame = current_frame.resize(
                    self.visual_cfg.resolution,
                    Image.Resampling.LANCZOS
                )
        else:
            current_frame = self.generate_seed_frame(prompt, negative_prompt)
        
        # Generate AI frames at beat positions
        ai_frames: List[Tuple[int, Image.Image]] = [(0, current_frame)]
        
        for i, beat_idx in enumerate(tqdm(beat_indices[1:], desc="Generating on beats")):
            keyframe = keyframes[beat_idx]
            
            current_frame = self.generate_reactive_frame(
                current_frame,
                keyframe,
                prompt,
                negative_prompt
            )
            
            ai_frames.append((beat_idx, current_frame))
            
            if progress_callback:
                progress_callback(len(ai_frames), len(beat_indices))
            
            # Memory cleanup
            if len(ai_frames) % 15 == 0:
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
        
        logger.info("Interpolating between beat frames...")
        
        # Interpolate and save all frames
        frame_paths: List[Path] = []
        
        for idx in range(len(ai_frames) - 1):
            frame_idx1, frame1 = ai_frames[idx]
            frame_idx2, frame2 = ai_frames[idx + 1]
            
            # Save AI keyframe
            path = output_dir / f"frame_{frame_idx1:06d}.png"
            frame1.save(path, "PNG")
            frame_paths.append(path)
            
            # Interpolate between
            num_between = frame_idx2 - frame_idx1 - 1
            if num_between > 0:
                interp_frames = self._interpolate_frames(frame1, frame2, num_between)
                for j, interp_frame in enumerate(interp_frames):
                    interp_idx = frame_idx1 + j + 1
                    path = output_dir / f"frame_{interp_idx:06d}.png"
                    interp_frame.save(path, "PNG")
                    frame_paths.append(path)
        
        # Save last AI frame
        last_idx, last_frame = ai_frames[-1]
        path = output_dir / f"frame_{last_idx:06d}.png"
        last_frame.save(path, "PNG")
        frame_paths.append(path)
        
        logger.info(f"Saved {len(frame_paths)} frames")
        return frame_paths
    
    def generate_sequence_fast(
        self,
        keyframes: List[KeyframeData],
        prompt: str,
        negative_prompt: Optional[str] = None,
        output_dir: Optional[Union[str, Path]] = None,
        seed_image: Optional[Image.Image] = None,
        frame_skip: int = 3,
        steps: int = 4,
        progress_callback: Optional[callable] = None
    ) -> List[Path]:
        """v2.0 default: Use beat-aligned generation."""
        return self.generate_beat_aligned(
            keyframes=keyframes,
            prompt=prompt,
            negative_prompt=negative_prompt,
            output_dir=output_dir,
            seed_image=seed_image,
            progress_callback=progress_callback
        )
    
    def generate_dynamic_v3(
        self,
        keyframes: List[KeyframeData],
        base_prompt: str,
        sections: List,  # List of Section objects from BeatSyncEngine
        beats: List,  # List of BeatInfo objects
        output_dir: Optional[Union[str, Path]] = None,
        negative_prompt: Optional[str] = None,
        progress_callback: Optional[callable] = None
    ) -> Tuple[List[Path], List]:
        """
        v3.0 Dynamic generation with section-aware prompts and energy-based regeneration.
        
        Key differences from v2:
        - Regenerates frames when section changes (not just transforms)
        - Uses different prompts for different sections
        - Returns beat events for effects layer
        
        Returns:
            Tuple of (frame_paths, beat_events_for_effects)
        """
        from effects_layer import BeatEvent
        
        if self._pipeline is None:
            raise RuntimeError("Model not initialized.")
        
        if output_dir is None:
            output_dir = Path("temp/frames")
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        negative_prompt = negative_prompt or self.config.negative_prompt
        total_frames = len(keyframes)
        
        logger.info(f"v3.0 Dynamic generation: {total_frames} frames, {len(sections)} sections")
        
        # Create section lookup by time
        def get_section_at_time(time: float):
            for s in sections:
                if s.start_time <= time < s.end_time:
                    return s
            return sections[0] if sections else None
        
        # Generate frames with section-aware prompts
        frame_paths: List[Path] = []
        beat_events: List[BeatEvent] = []
        
        current_base_frame = None
        current_section = None
        frames_since_regen = 0
        regen_threshold = 90  # Frames between regenerations (3 sec at 30fps)
        
        fps = 30
        
        for i, kf in enumerate(tqdm(keyframes, desc="v3.0 Dynamic generation")):
            time = i / fps
            section = get_section_at_time(time)
            
            # Decide if we need to regenerate
            should_regen = (
                current_base_frame is None or  # First frame
                (section and current_section and section.section_type != current_section.section_type) or  # Section change
                frames_since_regen >= regen_threshold or  # Time-based regen
                (section and section.energy > 0.7 and frames_since_regen >= 45)  # Faster regen in high-energy
            )
            
            if should_regen:
                # Build section-aware prompt
                if section:
                    full_prompt = f"{base_prompt}, {section.prompt_style}"
                    current_section = section
                else:
                    full_prompt = base_prompt
                
                logger.info(f"Regenerating at {time:.1f}s ({section.section_type.value if section else 'unknown'})")
                
                if current_base_frame is not None:
                    # Generate from previous frame for continuity
                    current_base_frame = self.generate_reactive_frame(
                        current_base_frame, kf, full_prompt, negative_prompt
                    )
                else:
                    # First frame
                    current_base_frame = self.generate_seed_frame(full_prompt, negative_prompt)
                
                frames_since_regen = 0
            else:
                # Apply transformations only
                current_base_frame = self.apply_transformations(current_base_frame, kf)
                frames_since_regen += 1
            
            # Save frame
            path = output_dir / f"frame_{i:06d}.png"
            current_base_frame.save(path, "PNG")
            frame_paths.append(path)
            
            # Check for beat events (for effects layer)
            if kf.is_beat and kf.beat_strength > 0.5:
                # Classify beat type based on energy and section
                if section and section.section_type.value == 'drop':
                    beat_type = 'drop'
                elif kf.beat_strength > 0.9:
                    beat_type = 'kick'
                elif kf.beat_strength > 0.7:
                    beat_type = 'snare'
                else:
                    beat_type = 'hihat'
                
                beat_events.append(BeatEvent(
                    frame_index=i,
                    beat_type=beat_type,
                    strength=kf.beat_strength
                ))
            
            if progress_callback:
                progress_callback(i + 1, total_frames)
            
            # Memory cleanup every 50 frames
            if i % 50 == 0:
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
        
        logger.info(f"v3.0 Generated {len(frame_paths)} frames, {len(beat_events)} beat events")
        return frame_paths, beat_events
    
    def cleanup(self) -> None:
        """Release model from memory."""
        if self._pipeline is not None:
            del self._pipeline
            self._pipeline = None
        
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        logger.info("v2.0 Engine cleanup complete")


# Keep v1 for backwards compatibility
class VisualEngine(VisualEngineV2):
    """Alias for backwards compatibility."""
    pass


if __name__ == "__main__":
    print("VisualEngine v2.0 - LCM Turbo + Beat-Aligned")
    print("  - 4-step LCM inference (4x faster)")  
    print("  - Beat-aligned keyframes")
    print("  - Stable colors (no white-out)")
