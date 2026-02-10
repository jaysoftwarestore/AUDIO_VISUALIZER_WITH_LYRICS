"""
Veo3 Preprocessor - Complete Audio-to-JSON Pipeline
====================================================
Generates Veo3-compatible training data with:
- Audio features (energy, bass, beats)
- Whisper lyrics with word timestamps
- Mel spectrograms for conditioning
- Auto-generated visual prompts
- Beat-synced camera keyframes

100% Local - No external API calls required.
"""

import json
import subprocess
import shutil
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict, field
from typing import List, Dict, Optional, Tuple, Any
import numpy as np
from loguru import logger

from advanced_audio import AdvancedAudioAnalyzer, AudioFrame
from beat_sync_engine import BeatSyncEngine, Section, SectionType


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class WordTiming:
    """Single word with timing."""
    word: str
    start: float
    end: float


@dataclass
class LyricsData:
    """Lyrics with word-level timestamps."""
    text: str
    language: str
    words: List[Dict]
    lines: List[Dict]


@dataclass
class VisualPrompt:
    """Auto-generated visual prompt from audio features."""
    auto_prompt: str
    scene_description: str
    mood: str
    motion_style: str
    color_scheme: List[str]
    effects_hints: List[str]


@dataclass
class CameraKeyframe:
    """Beat-synced camera action."""
    frame: int
    time: float
    action: str
    intensity: float
    trigger: str  # "beat", "drop", "section_change"


@dataclass
class ChunkMetadata:
    """Metadata for a single audio chunk."""
    chunk_index: int
    audio_file: str
    start_time: float
    end_time: float
    duration: float
    section_type: str
    bpm: float
    fps: int
    num_frames: int
    energy_level: str
    dominant_frequency: str


@dataclass 
class Veo3ChunkData:
    """Complete Veo3-ready data for a single chunk."""
    metadata: ChunkMetadata
    lyrics: Dict
    visual_prompt: Dict
    camera_keyframes: List[Dict]
    audio_conditioning: Dict
    keyframes: List[Dict]


# =============================================================================
# VISUAL PROMPT TEMPLATES
# =============================================================================

SECTION_TEMPLATES = {
    "intro": "Opening scene with building anticipation, {color} atmospheric lighting",
    "verse": "Narrative sequence with flowing {motion} motion, {color} tones",
    "prechorus": "Rising tension, accelerating {motion} movement, bright {color} highlights",
    "chorus": "Peak energy explosion, {color} neon bursts, maximum {motion} intensity",
    "drop": "Massive impact moment, screen-shaking {motion}, {color} strobes",
    "bridge": "Transitional phase, shifting {color} gradients, contemplative {motion}",
    "outro": "Resolving scene, fading {color} glow, gentle {motion} drift",
    "unknown": "Dynamic {color} visuals with {motion} movement"
}

MOOD_MAPPING = {
    ("high", "bass"): ("intense, powerful", "bold, driving"),
    ("high", "mid"): ("euphoric, soaring", "fast, sweeping"),
    ("high", "high"): ("bright, electric", "sharp, precise"),
    ("medium", "bass"): ("groovy, deep", "smooth, steady"),
    ("medium", "mid"): ("warm, melodic", "flowing, organic"),
    ("medium", "high"): ("airy, sparkling", "light, dancing"),
    ("low", "bass"): ("brooding, atmospheric", "slow, heavy"),
    ("low", "mid"): ("calm, introspective", "gentle, drifting"),
    ("low", "high"): ("ethereal, delicate", "subtle, floating"),
}

COLOR_SCHEMES = {
    "intro": ["#1a1a2e", "#16213e", "#0f3460"],
    "verse": ["#2d4059", "#ea5455", "#f07b3f"],
    "prechorus": ["#ff9a3c", "#ff6b6b", "#feca57"],
    "chorus": ["#ff00ff", "#00ffff", "#ff6b00", "#00ff00"],
    "drop": ["#ff0000", "#ff00ff", "#ffff00", "#00ffff"],
    "bridge": ["#7b68ee", "#9370db", "#ba55d3"],
    "outro": ["#2c3e50", "#34495e", "#95a5a6"],
    "unknown": ["#ff6b6b", "#4ecdc4", "#45b7d1"]
}

CAMERA_ACTIONS = {
    "beat": ["zoom_pulse", "flash", "vibrate"],
    "drop": ["zoom_in_fast", "shake_heavy", "strobe"],
    "section_change": ["pan", "rotate", "transition"],
    "energy_peak": ["burst", "explode", "radiate"]
}


# =============================================================================
# VEO3 PREPROCESSOR
# =============================================================================

class Veo3Preprocessor:
    """
    Complete Veo3 training data generator.
    
    Features:
    - Section-aware audio splitting
    - Whisper lyrics extraction (local)
    - Mel spectrogram export
    - Rule-based OR LLM visual prompt generation
    - Beat-synced camera keyframes
    """
    
    def __init__(
        self,
        target_duration: float = 8.0,
        min_duration: float = 7.0,   # Section-aware: 7s minimum
        max_duration: float = 9.0,   # Section-aware: 9s maximum
        fps: int = 30,
        extract_lyrics: bool = True,
        export_mel: bool = True,
        whisper_model: str = "base",
        use_llm: bool = True,        # Use Mistral LLM for prompts
        llm_model_path: str = None,  # Custom LLM model path
        external_lyrics_path: str = None  # External lyrics file (TXT, SRT, LRC)
    ):
        self.target_duration = target_duration
        self.min_duration = min_duration
        self.max_duration = max_duration
        self.fps = fps
        self.extract_lyrics = extract_lyrics
        self.export_mel = export_mel
        self.whisper_model = whisper_model
        self.use_llm = use_llm
        self.llm_model_path = llm_model_path
        self.external_lyrics_path = external_lyrics_path
        
        # LLM generator (lazy loaded)
        self._llm_generator = None
        
        # External lyrics (parsed)
        self._external_lyrics = None
        
        # State
        self.audio_path: Optional[Path] = None
        self.duration: float = 0.0
        self.bpm: float = 120.0
        self.sections: List[Section] = []
        self.frames: List[AudioFrame] = []
        self.beat_times: List[float] = []
        self.drop_times: List[float] = []
        
        # Whisper data (cached for full audio)
        self._whisper_result: Optional[Dict] = None
        self._audio_samples: Optional[np.ndarray] = None
        self._sample_rate: int = 22050
        
    def process(
        self,
        audio_path: str,
        output_dir: str = "outputs/veo_dataset"
    ) -> List[Path]:
        """
        Main processing pipeline.
        
        Returns list of generated JSON file paths.
        """
        self.audio_path = Path(audio_path)
        
        # Create output directory with songname_timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        song_folder = f"{self.audio_path.stem}_{timestamp}"
        output_path = Path(output_dir) / song_folder
        output_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Processing: {self.audio_path.name}")
        logger.info(f"Output dir: {output_path}")

        
        # Step 1: Global audio analysis
        logger.info("Step 1: Analyzing full audio...")
        self._analyze_audio()
        
        # Step 2: Detect sections
        logger.info("Step 2: Detecting sections...")
        self._detect_sections()
        
        # Step 3: Load lyrics (external file OR Whisper)
        if self.external_lyrics_path:
            logger.info(f"Step 3: Loading external lyrics: {Path(self.external_lyrics_path).name}")
            self._load_external_lyrics()
        elif self.extract_lyrics:
            logger.info("Step 3: Extracting lyrics with Whisper...")
            self._transcribe_audio()
        else:
            logger.info("Step 3: Skipping lyrics extraction")
        
        # Step 4: Compute split points
        logger.info("Step 4: Computing split points...")
        split_points = self._compute_split_points()
        
        # Step 5: Generate chunks
        logger.info(f"Step 5: Generating {len(split_points)} chunks...")
        json_files = []
        
        for i, (start, end, section_type) in enumerate(split_points):
            chunk_files = self._generate_chunk(i, start, end, section_type, output_path)
            json_files.append(chunk_files['json'])
            
        logger.success(f"Generated {len(json_files)} chunk pairs in {output_path}")
        return json_files
    
    # =========================================================================
    # AUDIO ANALYSIS
    # =========================================================================
    
    def _analyze_audio(self):
        """Run full audio analysis."""
        import librosa
        
        # Load with librosa for mel spectrograms later
        self._audio_samples, self._sample_rate = librosa.load(
            str(self.audio_path), 
            sr=self._sample_rate
        )
        
        # Use AdvancedAudioAnalyzer for frame data
        analyzer = AdvancedAudioAnalyzer(fps=self.fps)
        self.duration = analyzer.load_audio(str(self.audio_path))
        analyzer.analyze()
        
        self.frames = analyzer.frames
        self.bpm = analyzer.bpm
        self.beat_times = list(analyzer.beat_times)
        
        logger.info(f"  Duration: {self.duration:.1f}s, BPM: {self.bpm:.1f}, Frames: {len(self.frames)}")
    
    def _detect_sections(self):
        """Detect song sections and drops."""
        engine = BeatSyncEngine(str(self.audio_path))
        analysis = engine.analyze(fps=self.fps)
        
        self.sections = analysis.get('sections', [])
        self.drop_times = [d.time for d in analysis.get('beats', []) if getattr(d, 'is_drop', False)]
        
        logger.info(f"  Detected {len(self.sections)} sections, {len(self.drop_times)} drops")
    
    def _transcribe_audio(self):
        """Extract lyrics using local Whisper."""
        try:
            import whisper
        except ImportError:
            logger.warning("Whisper not installed. Skipping lyrics extraction.")
            logger.info("Install with: pip install openai-whisper")
            return
        
        try:
            logger.info(f"  Loading Whisper model: {self.whisper_model}")
            model = whisper.load_model(self.whisper_model)
            
            logger.info("  Transcribing audio (this may take a while)...")
            self._whisper_result = model.transcribe(
                str(self.audio_path),
                word_timestamps=True,
                language=None,  # Auto-detect
                verbose=False
            )
            
            # Count words for logging
            word_count = 0
            if "segments" in self._whisper_result:
                for seg in self._whisper_result["segments"]:
                    if "words" in seg:
                        word_count += len(seg["words"])
            
            detected_lang = self._whisper_result.get("language", "unknown")
            logger.info(f"  Transcribed {word_count} words (language: {detected_lang})")
            
        except Exception as e:
            logger.error(f"Whisper transcription failed: {e}")
            self._whisper_result = None
    
    def _load_external_lyrics(self):
        """Load lyrics from external file (TXT, SRT, LRC)."""
        if not self.external_lyrics_path:
            return
        
        try:
            from lyrics_parser import parse_lyrics_file, format_lyrics_preview
            
            lyrics_path = Path(self.external_lyrics_path)
            if not lyrics_path.exists():
                logger.warning(f"External lyrics file not found: {lyrics_path}")
                return
            
            self._external_lyrics = parse_lyrics_file(str(lyrics_path))
            
            # Check if lyrics have timing
            has_timing = any(line.start_time is not None for line in self._external_lyrics)
            timing_info = "with timing" if has_timing else "no timing"
            
            logger.info(f"  Loaded {len(self._external_lyrics)} lines ({timing_info})")
            logger.debug(f"  Preview:\n{format_lyrics_preview(self._external_lyrics)}")
            
        except Exception as e:
            logger.error(f"Failed to load external lyrics: {e}")
            self._external_lyrics = None
    
    # =========================================================================
    # SPLIT POINTS
    # =========================================================================
    
    def _compute_split_points(self) -> List[Tuple[float, float, str]]:
        """
        Compute optimal split points using section boundaries.
        
        Strategy:
        1. Prefer splitting at section boundaries (verse/chorus/bridge)
        2. Constrain chunks to 7-9s range
        3. If section > 9s, subdivide at nearest beat
        4. If section < 7s, merge with adjacent section
        """
        split_points = []
        
        if not self.sections:
            # Fallback: fixed-duration splits at beat boundaries
            logger.warning("No sections detected, using beat-aligned fixed splits")
            return self._fallback_beat_aligned_splits()
        
        # Pass 1: Section-aware splitting with 7-9s constraint
        for section in self.sections:
            section_start = section.start_time
            section_end = section.end_time
            section_duration = section_end - section_start
            section_type = section.section_type.value
            
            if section_duration <= self.max_duration:
                # Section fits within max, use as-is
                if section_duration >= self.min_duration:
                    split_points.append((section_start, section_end, section_type))
                else:
                    # Too short - will be merged in pass 2
                    split_points.append((section_start, section_end, section_type))
            else:
                # Section too long - subdivide at beat boundaries
                sub_splits = self._subdivide_section_at_beats(
                    section_start, section_end, section_type
                )
                split_points.extend(sub_splits)
        
        # Pass 2: Merge short chunks
        merged = self._merge_short_chunks(split_points)
        
        logger.info(f"  Created {len(merged)} section-aware split points (7-9s)")
        for i, (start, end, stype) in enumerate(merged):
            logger.debug(f"    Chunk {i}: {start:.1f}s - {end:.1f}s ({end-start:.1f}s) [{stype}]")
        
        return merged
    
    def _subdivide_section_at_beats(
        self,
        start: float,
        end: float,
        section_type: str
    ) -> List[Tuple[float, float, str]]:
        """
        Subdivide a long section at beat boundaries.
        Targets chunks in the 7-9s range.
        """
        duration = end - start
        target = self.target_duration  # 8s
        
        # Calculate number of chunks
        num_chunks = max(1, int(np.ceil(duration / target)))
        
        # Get beats in this section
        section_beats = [b for b in self.beat_times if start <= b < end]
        
        if not section_beats:
            # No beats - use uniform splits
            chunk_len = duration / num_chunks
            return [
                (start + i * chunk_len, min(start + (i + 1) * chunk_len, end), section_type)
                for i in range(num_chunks)
            ]
        
        # Find optimal split points near beat boundaries
        splits = []
        chunk_start = start
        
        for i in range(num_chunks - 1):
            target_end = chunk_start + target
            
            # Find nearest beat to target end
            best_beat = None
            min_dist = float('inf')
            
            for beat in section_beats:
                if chunk_start + self.min_duration <= beat <= min(chunk_start + self.max_duration, end):
                    dist = abs(beat - target_end)
                    if dist < min_dist:
                        min_dist = dist
                        best_beat = beat
            
            if best_beat:
                splits.append((chunk_start, best_beat, section_type))
                chunk_start = best_beat
            else:
                # No beat in range, use target
                actual_end = min(target_end, end)
                if actual_end - chunk_start >= self.min_duration:
                    splits.append((chunk_start, actual_end, section_type))
                    chunk_start = actual_end
        
        # Add final chunk
        if end - chunk_start >= self.min_duration:
            splits.append((chunk_start, end, section_type))
        elif splits:
            # Extend last chunk to end
            last = splits[-1]
            splits[-1] = (last[0], end, last[2])
        
        return splits
    
    def _fallback_beat_aligned_splits(self) -> List[Tuple[float, float, str]]:
        """Fallback: split at beat boundaries with 7-9s target."""
        splits = []
        t = 0.0
        
        while t < self.duration:
            target_end = t + self.target_duration
            
            # Find nearest beat
            best_end = target_end
            for beat in self.beat_times:
                if t + self.min_duration <= beat <= min(t + self.max_duration, self.duration):
                    if abs(beat - target_end) < abs(best_end - target_end):
                        best_end = beat
            
            actual_end = min(best_end, self.duration)
            splits.append((t, actual_end, "unknown"))
            t = actual_end
        
        return splits
    
    def _merge_short_chunks(
        self,
        split_points: List[Tuple[float, float, str]]
    ) -> List[Tuple[float, float, str]]:
        """Merge chunks shorter than min_duration with neighbors."""
        if not split_points:
            return split_points
        
        merged = [split_points[0]]
        
        for point in split_points[1:]:
            duration = point[1] - point[0]
            prev = merged[-1]
            prev_duration = prev[1] - prev[0]
            
            if duration < self.min_duration:
                # Merge with previous if combined <= max_duration
                combined_duration = prev_duration + duration
                if combined_duration <= self.max_duration + 1:  # Allow slight overflow
                    merged[-1] = (prev[0], point[1], prev[2])
                else:
                    merged.append(point)
            else:
                merged.append(point)
        
        return merged
    
    # =========================================================================
    # CHUNK GENERATION
    # =========================================================================
    
    def _generate_chunk(
        self,
        index: int,
        start_time: float,
        end_time: float,
        section_type: str,
        output_dir: Path
    ) -> Dict[str, Path]:
        """Generate a single complete chunk."""
        
        chunk_name = f"{self.audio_path.stem}_chunk_{index:03d}"
        mp3_path = output_dir / f"{chunk_name}.mp3"
        json_path = output_dir / f"{chunk_name}.json"
        mel_path = output_dir / f"{chunk_name}_mel.npy"
        
        # 1. Split audio using FFmpeg
        self._split_audio(start_time, end_time, mp3_path)
        
        # 2. Extract frames for this chunk
        start_frame = int(start_time * self.fps)
        end_frame = int(end_time * self.fps)
        chunk_frames = self.frames[start_frame:end_frame]
        
        # 3. Get keyframe data
        keyframes = self._frames_to_keyframes(chunk_frames, start_time)
        
        # 4. Get beats in this chunk
        chunk_beats = [b - start_time for b in self.beat_times 
                      if start_time <= b < end_time]
        
        # 5. Extract lyrics for this chunk
        lyrics_data = self._extract_chunk_lyrics(start_time, end_time)
        
        # 6. Generate visual prompt
        visual_prompt = self._generate_visual_prompt(
            chunk_frames, section_type, lyrics_data
        )
        
        # 7. Generate camera keyframes
        camera_keyframes = self._generate_camera_keyframes(
            start_time, end_time, chunk_beats
        )
        
        # 8. Export mel spectrogram
        mel_spectrogram_path = None
        if self.export_mel:
            mel_spectrogram_path = self._export_mel_spectrogram(
                start_time, end_time, mel_path
            )
        
        # 9. Compute segment summary
        segment_summary = self._compute_segment_summary(chunk_frames)
        
        # 10. Create metadata
        metadata = ChunkMetadata(
            chunk_index=index,
            audio_file=mp3_path.name,
            start_time=round(start_time, 3),
            end_time=round(end_time, 3),
            duration=round(end_time - start_time, 3),
            section_type=section_type,
            bpm=round(self.bpm, 1),
            fps=self.fps,
            num_frames=len(keyframes),
            energy_level=segment_summary['energy_level'],
            dominant_frequency=segment_summary['dominant_frequency']
        )
        
        # 11. Create complete chunk data
        chunk_data = {
            "metadata": asdict(metadata),
            "lyrics": lyrics_data,
            "visual_prompt": visual_prompt,
            "camera_keyframes": camera_keyframes,
            "audio_conditioning": {
                "bpm": round(self.bpm, 1),
                "energy_curve": segment_summary.get('energy_curve', []),
                "beat_frames": [int((b - start_time) * self.fps) for b in self.beat_times 
                               if start_time <= b < end_time],
                "mel_spectrogram_path": mel_path.name if mel_spectrogram_path else None
            },
            "segment_summary": {
                k: v for k, v in segment_summary.items() if k != 'energy_curve'
            },
            "keyframes": keyframes
        }
        
        # 12. Write JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(chunk_data, f, indent=2, ensure_ascii=False)
        
        logger.debug(f"  Chunk {index}: {start_time:.1f}s-{end_time:.1f}s ({section_type})")
        
        return {'mp3': mp3_path, 'json': json_path, 'mel': mel_path}
    
    # =========================================================================
    # LYRICS EXTRACTION
    # =========================================================================
    
    def _extract_chunk_lyrics(self, start_time: float, end_time: float) -> Dict:
        """Extract lyrics for a specific time range."""
        
        # Priority 1: Use external lyrics if available
        if self._external_lyrics:
            try:
                from lyrics_parser import get_lyrics_for_timerange
                result = get_lyrics_for_timerange(self._external_lyrics, start_time, end_time)
                return {
                    "text": result.get("text", ""),
                    "language": "external",
                    "source": "external_file",
                    "has_timing": result.get("has_timing", False),
                    "words": [],  # External lyrics don't have word-level timing
                    "lines": result.get("word_timings", [])
                }
            except Exception as e:
                logger.warning(f"External lyrics extraction failed: {e}")
        
        # Priority 2: Use Whisper results
        if not self._whisper_result or "segments" not in self._whisper_result:
            return {
                "text": "",
                "language": "unknown",
                "words": [],
                "lines": []
            }
        
        language = self._whisper_result.get("language", "unknown")
        words = []
        lines = []
        full_text_parts = []
        
        for segment in self._whisper_result["segments"]:
            seg_start = segment.get("start", 0)
            seg_end = segment.get("end", 0)
            
            # Check if segment overlaps with our chunk
            if seg_end < start_time or seg_start > end_time:
                continue
            
            seg_text = segment.get("text", "").strip()
            if seg_text:
                full_text_parts.append(seg_text)
                
                # Add line data
                lines.append({
                    "text": seg_text,
                    "start": round(max(seg_start - start_time, 0), 3),
                    "end": round(min(seg_end - start_time, end_time - start_time), 3)
                })
            
            # Extract word-level timestamps
            if "words" in segment:
                for word_data in segment["words"]:
                    w_start = word_data.get("start", seg_start)
                    w_end = word_data.get("end", seg_end)
                    
                    # Only include words in our time range
                    if w_start >= start_time and w_end <= end_time:
                        words.append({
                            "word": word_data.get("word", "").strip(),
                            "start": round(w_start - start_time, 3),
                            "end": round(w_end - start_time, 3)
                        })
        
        return {
            "text": " ".join(full_text_parts),
            "language": language,
            "words": words,
            "lines": lines
        }
    
    # =========================================================================
    # VISUAL PROMPT GENERATION
    # =========================================================================
    
    def _generate_visual_prompt(
        self,
        frames: List[AudioFrame],
        section_type: str,
        lyrics_data: Dict
    ) -> Dict:
        """Generate visual prompt from audio features and lyrics (LLM or templates)."""
        if not frames:
            return {
                "auto_prompt": "ambient music visualization",
                "scene_description": "calm atmospheric visuals",
                "mood": "neutral",
                "motion_style": "gentle",
                "color_scheme": COLOR_SCHEMES.get(section_type, COLOR_SCHEMES["unknown"]),
                "effects_hints": [],
                "generated_by": "default"
            }
        
        # Calculate average features
        avg_energy = np.mean([f.energy for f in frames])
        avg_bass = np.mean([f.bands.bass for f in frames])
        avg_mid = np.mean([f.bands.mid for f in frames])
        avg_high = np.mean([f.bands.high for f in frames])
        beat_density = sum(1 for f in frames if f.beat.is_beat) / len(frames)
        
        # Determine energy level
        if avg_energy > 0.6:
            energy_level = "high"
        elif avg_energy > 0.3:
            energy_level = "medium"
        else:
            energy_level = "low"
        
        # Determine dominant frequency
        if avg_bass > avg_mid and avg_bass > avg_high:
            dominant = "bass"
        elif avg_high > avg_mid:
            dominant = "high"
        else:
            dominant = "mid"
        
        # Get mood and motion from mapping
        mood, motion = MOOD_MAPPING.get(
            (energy_level, dominant),
            ("dynamic", "varied")
        )
        
        # Get color scheme
        colors = COLOR_SCHEMES.get(section_type, COLOR_SCHEMES["unknown"])
        
        # Get lyrics text
        lyrics_text = lyrics_data.get("text", "").strip()
        
        # Try LLM generation first
        auto_prompt = None
        scene_description = None
        generated_by = "template"
        
        if self.use_llm:
            auto_prompt = self._generate_llm_prompt(
                section_type, energy_level, mood, dominant, lyrics_text
            )
            if auto_prompt:
                scene_description = auto_prompt
                generated_by = "mistral-7b"
        
        # Fallback to template-based generation
        if not auto_prompt:
            template = SECTION_TEMPLATES.get(section_type, SECTION_TEMPLATES["unknown"])
            color_word = "neon" if energy_level == "high" else "warm" if energy_level == "medium" else "cool"
            motion_word = "fast" if beat_density > 0.1 else "flowing" if beat_density > 0.05 else "gentle"
            scene_description = template.format(color=color_word, motion=motion_word)
            
            # Build auto-prompt from template
            prompt_parts = [scene_description]
            if lyrics_text:
                lyrics_snippet = lyrics_text[:50].strip()
                if len(lyrics_text) > 50:
                    lyrics_snippet += "..."
                prompt_parts.append(f"lyrics: '{lyrics_snippet}'")
            prompt_parts.append(f"{int(self.bpm)} BPM")
            prompt_parts.append(f"{section_type} section")
            auto_prompt = ", ".join(prompt_parts)
        
        # Determine effects based on features
        effects = []
        if beat_density > 0.1:
            effects.extend(["pulse_on_beat", "flash"])
        if avg_bass > 0.6:
            effects.append("bass_shake")
        if avg_high > 0.5:
            effects.append("shimmer")
        if section_type == "drop":
            effects.extend(["strobe", "zoom_burst"])
        
        return {
            "auto_prompt": auto_prompt,
            "scene_description": scene_description,
            "mood": mood,
            "motion_style": motion,
            "color_scheme": colors,
            "effects_hints": effects,
            "generated_by": generated_by
        }
    
    def _generate_llm_prompt(
        self,
        section_type: str,
        energy_level: str,
        mood: str,
        dominant_freq: str,
        lyrics: str
    ) -> Optional[str]:
        """Generate prompt using local LLM."""
        try:
            # Lazy load LLM generator
            if self._llm_generator is None:
                from llm_prompt_generator import LLMPromptGenerator
                self._llm_generator = LLMPromptGenerator(
                    model_path=self.llm_model_path
                )
            
            if not self._llm_generator.available:
                return None
            
            return self._llm_generator.generate_prompt(
                section_type=section_type,
                energy_level=energy_level,
                mood=mood,
                dominant_freq=dominant_freq,
                lyrics=lyrics,
                bpm=self.bpm
            )
        except Exception as e:
            logger.warning(f"LLM prompt generation failed: {e}")
            return None
    
    # =========================================================================
    # CAMERA KEYFRAMES
    # =========================================================================
    
    def _generate_camera_keyframes(
        self,
        start_time: float,
        end_time: float,
        chunk_beats: List[float]
    ) -> List[Dict]:
        """Generate beat-synced camera keyframes."""
        keyframes = []
        
        # Get drops in this chunk
        chunk_drops = [d - start_time for d in self.drop_times 
                      if start_time <= d < end_time]
        
        # Add keyframe for each beat
        for i, beat_time in enumerate(chunk_beats):
            frame_idx = int(beat_time * self.fps)
            
            # Check if this is also a drop
            is_drop = any(abs(beat_time - d) < 0.1 for d in chunk_drops)
            
            if is_drop:
                action = np.random.choice(CAMERA_ACTIONS["drop"])
                intensity = 1.0
                trigger = "drop"
            else:
                action = np.random.choice(CAMERA_ACTIONS["beat"])
                intensity = 0.5 + (i % 4 == 0) * 0.3  # Stronger on downbeats
                trigger = "beat"
            
            keyframes.append({
                "frame": frame_idx,
                "time": round(beat_time, 3),
                "action": action,
                "intensity": round(intensity, 2),
                "trigger": trigger
            })
        
        return keyframes
    
    # =========================================================================
    # MEL SPECTROGRAM EXPORT
    # =========================================================================
    
    def _export_mel_spectrogram(
        self,
        start_time: float,
        end_time: float,
        output_path: Path
    ) -> Optional[Path]:
        """Export mel spectrogram for the chunk."""
        try:
            import librosa
            
            # Extract audio segment
            start_sample = int(start_time * self._sample_rate)
            end_sample = int(end_time * self._sample_rate)
            audio_segment = self._audio_samples[start_sample:end_sample]
            
            # Compute mel spectrogram
            mel = librosa.feature.melspectrogram(
                y=audio_segment,
                sr=self._sample_rate,
                n_mels=128,
                fmax=8000
            )
            
            # Convert to log scale
            mel_db = librosa.power_to_db(mel, ref=np.max)
            
            # Save as numpy array
            np.save(output_path, mel_db)
            
            return output_path
            
        except Exception as e:
            logger.warning(f"Failed to export mel spectrogram: {e}")
            return None
    
    # =========================================================================
    # UTILITIES
    # =========================================================================
    
    def _split_audio(self, start_time: float, end_time: float, output_path: Path):
        """Split audio segment using FFmpeg."""
        duration = end_time - start_time
        
        cmd = [
            'ffmpeg', '-y',
            '-ss', str(start_time),
            '-t', str(duration),
            '-i', str(self.audio_path),
            '-c:a', 'libmp3lame',
            '-q:a', '2',
            str(output_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr}")
    
    def _frames_to_keyframes(
        self,
        frames: List[AudioFrame],
        offset: float
    ) -> List[Dict]:
        """Convert AudioFrame objects to JSON-serializable keyframes.
        
        Only includes the first beat in each beat cluster + sampled non-beat frames.
        Targeting ~15-25 keyframes per chunk for compact output.
        """
        keyframes = []
        total = len(frames)
        # Sample every Nth frame to get ~15 non-beat keyframes
        sample_interval = max(1, total // 15)
        
        prev_was_beat = False
        
        for i, frame in enumerate(frames):
            is_beat = frame.beat.is_beat
            
            # For beat frames: only include the FIRST frame of a beat cluster
            if is_beat:
                if prev_was_beat:
                    # Skip consecutive beat frames
                    continue
                prev_was_beat = True
                kf = {
                    'frame_index': i,
                    'timestamp': round(frame.time - offset, 3),
                    'energy': round(float(frame.energy), 3),
                    'is_beat': True,
                    'beat_strength': round(float(frame.beat.beat_strength), 3),
                    'bass': round(float(frame.bands.bass), 3),
                    'mid': round(float(frame.bands.mid), 3),
                    'high': round(float(frame.bands.high), 3),
                }
                keyframes.append(kf)
            else:
                prev_was_beat = False
                # Only include sampled non-beat frames
                if i % sample_interval == 0:
                    kf = {
                        'frame_index': i,
                        'timestamp': round(frame.time - offset, 3),
                        'energy': round(float(frame.energy), 3),
                        'is_beat': False,
                    }
                    keyframes.append(kf)
        
        return keyframes
    
    def _compute_segment_summary(self, frames: List[AudioFrame]) -> Dict:
        """Compute summary statistics for a segment."""
        if not frames:
            return {
                'energy_level': 'low',
                'dominant_frequency': 'balanced',
                'avg_energy': 0.0,
                'max_energy': 0.0,
                'beat_count': 0,
                'energy_curve': []
            }
        
        energies = [f.energy for f in frames]
        avg_energy = np.mean(energies)
        max_energy = np.max(energies)
        
        # Energy level
        if avg_energy > 0.6:
            energy_level = 'high'
        elif avg_energy > 0.3:
            energy_level = 'medium'
        else:
            energy_level = 'low'
        
        # Dominant frequency
        avg_bass = np.mean([f.bands.bass for f in frames])
        avg_mid = np.mean([f.bands.mid for f in frames])
        avg_high = np.mean([f.bands.high for f in frames])
        
        if avg_bass > avg_mid and avg_bass > avg_high:
            dominant = 'bass'
        elif avg_high > avg_mid and avg_high > avg_bass:
            dominant = 'high'
        else:
            dominant = 'mid'
        
        beat_count = sum(1 for f in frames if f.beat.is_beat)
        
        # Sample energy curve (every 10 frames)
        energy_curve = [float(energies[i]) for i in range(0, len(energies), 10)]
        
        return {
            'energy_level': energy_level,
            'dominant_frequency': dominant,
            'avg_energy': round(float(avg_energy), 3),
            'max_energy': round(float(max_energy), 3),
            'beat_count': beat_count,
            'avg_bass': round(float(avg_bass), 3),
            'avg_mid': round(float(avg_mid), 3),
            'avg_high': round(float(avg_high), 3),
            'energy_curve': [round(float(energies[i]), 3) for i in range(0, len(energies), 10)]
        }


# =============================================================================
# CONVENIENCE FUNCTION
# =============================================================================

def prepare_veo3_dataset(
    audio_path: str,
    output_dir: str = "outputs/veo_dataset",
    segment_duration: float = 8.0,
    fps: int = 30,
    extract_lyrics: bool = True,
    export_mel: bool = True
) -> List[Path]:
    """
    Convenience function to prepare Veo3 training data.
    
    Args:
        audio_path: Path to input audio file
        output_dir: Output directory for chunks
        segment_duration: Target duration per chunk (seconds)
        fps: Frames per second
        extract_lyrics: Use Whisper for lyrics extraction
        export_mel: Export mel spectrograms
        
    Returns:
        List of generated JSON file paths
    """
    preprocessor = Veo3Preprocessor(
        target_duration=segment_duration,
        fps=fps,
        extract_lyrics=extract_lyrics,
        export_mel=export_mel
    )
    return preprocessor.process(audio_path, output_dir)


if __name__ == "__main__":
    print("Veo3 Preprocessor - Complete Pipeline")
    print("=====================================")
    print("Usage: python main.py prepare-veo3 --audio <file>")
    print("")
    print("Features:")
    print("  - Section-aware audio splitting")
    print("  - Whisper lyrics with word timestamps")
    print("  - Mel spectrogram export")
    print("  - Auto-generated visual prompts")
    print("  - Beat-synced camera keyframes")
    print("")
    print("100% Local - No API calls required")
