"""
Beat Sync Engine v3.0 - Section Detection & Energy Mapping
===========================================================
Detects song sections (verse, chorus, drop) and maps energy for dynamic visuals.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from enum import Enum
from loguru import logger
import librosa


class SectionType(Enum):
    """Song section types."""
    INTRO = "intro"
    VERSE = "verse"
    PRECHORUS = "prechorus"  # Build-up
    CHORUS = "chorus"
    DROP = "drop"
    BRIDGE = "bridge"
    OUTRO = "outro"


@dataclass
class Section:
    """Represents a song section."""
    start_time: float  # seconds
    end_time: float
    section_type: SectionType
    energy: float  # Average energy 0-1
    prompt_style: str = ""  # Visual style for this section


@dataclass
class BeatInfo:
    """Enhanced beat information for sync."""
    time: float  # seconds
    frame_index: int
    beat_type: str  # 'kick', 'snare', 'hihat', 'downbeat'
    strength: float  # 0-1
    is_drop: bool = False
    section: Optional[SectionType] = None


class BeatSyncEngine:
    """
    Engine for detecting song structure and beat patterns.
    
    Features:
    - Section detection (verse/chorus/drop)
    - Energy curve generation
    - Beat classification (kick/snare)
    - Drop detection
    """
    
    # Visual style prompts for each section
    DEFAULT_PROMPTS = {
        SectionType.INTRO: "calm ethereal atmosphere, soft lighting, subtle movement",
        SectionType.VERSE: "flowing abstract art, moderate energy, smooth transitions",
        SectionType.PRECHORUS: "building intensity, rising energy, anticipation",
        SectionType.CHORUS: "vibrant explosive colors, high energy, dynamic movement",
        SectionType.DROP: "intense explosive visuals, maximum impact, dramatic contrast, neon lights",
        SectionType.BRIDGE: "emotional atmosphere, reflective mood, gentle flow",
        SectionType.OUTRO: "fading energy, peaceful resolution, soft colors"
    }
    
    def __init__(self, audio_path: str, sr: int = 22050):
        self.audio_path = audio_path
        self.sr = sr
        self.y: Optional[np.ndarray] = None
        self.duration: float = 0
        
        # Analysis results
        self.sections: List[Section] = []
        self.beats: List[BeatInfo] = []
        self.energy_curve: np.ndarray = np.array([])
        self.tempo: float = 0
        
    def load_audio(self) -> None:
        """Load audio file."""
        logger.info(f"Loading audio: {self.audio_path}")
        self.y, self.sr = librosa.load(self.audio_path, sr=self.sr)
        self.duration = len(self.y) / self.sr
        logger.info(f"Audio loaded: {self.duration:.1f}s at {self.sr}Hz")
    
    def detect_tempo_and_beats(self) -> None:
        """Detect tempo and beat positions."""
        if self.y is None:
            self.load_audio()
            
        # Tempo detection
        tempo, beat_frames = librosa.beat.beat_track(y=self.y, sr=self.sr)
        self.tempo = float(tempo)
        
        # Convert to times
        beat_times = librosa.frames_to_time(beat_frames, sr=self.sr)
        
        logger.info(f"Tempo: {self.tempo:.1f} BPM, {len(beat_times)} beats detected")
        
        # Classify beats
        for i, time in enumerate(beat_times):
            # Downbeats (1st beat of bar) - typically every 4 beats
            is_downbeat = (i % 4 == 0)
            
            # Estimate beat type based on position in bar
            bar_position = i % 4
            if bar_position == 0:
                beat_type = 'kick'  # 1
            elif bar_position == 2:
                beat_type = 'snare'  # 3
            else:
                beat_type = 'hihat'  # 2, 4
            
            self.beats.append(BeatInfo(
                time=time,
                frame_index=0,  # Will be set later
                beat_type=beat_type,
                strength=1.0 if is_downbeat else 0.7,
                is_drop=False
            ))
    
    def compute_energy_curve(self, hop_length: int = 512) -> None:
        """Compute energy over time."""
        if self.y is None:
            self.load_audio()
            
        # RMS energy
        rms = librosa.feature.rms(y=self.y, hop_length=hop_length)[0]
        
        # Normalize to 0-1
        self.energy_curve = (rms - rms.min()) / (rms.max() - rms.min() + 1e-6)
        
        # Smooth with rolling average
        window = 10
        self.energy_curve = np.convolve(
            self.energy_curve, 
            np.ones(window)/window, 
            mode='same'
        )
        
        logger.info(f"Energy curve computed: {len(self.energy_curve)} points")
    
    def detect_sections(self) -> None:
        """
        Detect song sections based on energy changes.
        
        Uses energy thresholds and change detection.
        """
        if len(self.energy_curve) == 0:
            self.compute_energy_curve()
        
        # Compute energy derivative for change detection
        energy_diff = np.diff(self.energy_curve, prepend=self.energy_curve[0])
        
        # Find significant changes
        threshold = np.std(energy_diff) * 1.5
        change_points = np.where(np.abs(energy_diff) > threshold)[0]
        
        # Add start and end
        points = [0] + list(change_points) + [len(self.energy_curve)]
        points = sorted(set(points))
        
        # Convert frame indices to times
        hop_length = 512
        times = librosa.frames_to_time(points, sr=self.sr, hop_length=hop_length)
        
        # Classify sections based on energy
        sections = []
        for i in range(len(times) - 1):
            start_time = times[i]
            end_time = times[i + 1]
            
            # Average energy in this section
            start_frame = points[i]
            end_frame = points[i + 1] if i + 1 < len(points) else len(self.energy_curve)
            avg_energy = np.mean(self.energy_curve[start_frame:end_frame])
            
            # Classify section type
            if i == 0 and avg_energy < 0.3:
                section_type = SectionType.INTRO
            elif i == len(times) - 2 and avg_energy < 0.3:
                section_type = SectionType.OUTRO
            elif avg_energy > 0.75:
                # Check if it's a drop (sudden energy spike)
                if i > 0 and np.mean(self.energy_curve[points[i-1]:start_frame]) < 0.5:
                    section_type = SectionType.DROP
                else:
                    section_type = SectionType.CHORUS
            elif avg_energy > 0.5:
                # Check if energy is rising (build-up)
                if start_frame > 0:
                    prev_energy = np.mean(self.energy_curve[max(0, start_frame-20):start_frame])
                    if avg_energy > prev_energy + 0.1:
                        section_type = SectionType.PRECHORUS
                    else:
                        section_type = SectionType.VERSE
                else:
                    section_type = SectionType.VERSE
            else:
                section_type = SectionType.VERSE
            
            sections.append(Section(
                start_time=start_time,
                end_time=end_time,
                section_type=section_type,
                energy=avg_energy,
                prompt_style=self.DEFAULT_PROMPTS[section_type]
            ))
        
        # Merge very short sections
        self.sections = self._merge_short_sections(sections, min_duration=2.0)
        
        logger.info(f"Detected {len(self.sections)} sections")
        for s in self.sections:
            logger.info(f"  {s.start_time:.1f}s-{s.end_time:.1f}s: {s.section_type.value} (energy={s.energy:.2f})")
    
    def _merge_short_sections(
        self, 
        sections: List[Section], 
        min_duration: float
    ) -> List[Section]:
        """Merge sections shorter than min_duration."""
        if not sections:
            return sections
            
        merged = [sections[0]]
        
        for section in sections[1:]:
            duration = section.end_time - section.start_time
            
            if duration < min_duration:
                # Merge with previous section
                merged[-1].end_time = section.end_time
                merged[-1].energy = (merged[-1].energy + section.energy) / 2
            else:
                merged.append(section)
        
        return merged
    
    def detect_drops(self) -> None:
        """Detect drop moments for special effects."""
        if len(self.energy_curve) == 0:
            self.compute_energy_curve()
            
        # Look for sudden energy spikes
        energy_diff = np.diff(self.energy_curve, prepend=self.energy_curve[0])
        
        # Find peaks in energy derivative
        threshold = np.percentile(energy_diff, 95)
        drop_frames = np.where(energy_diff > threshold)[0]
        
        # Convert to times
        hop_length = 512
        drop_times = librosa.frames_to_time(drop_frames, sr=self.sr, hop_length=hop_length)
        
        # Mark beats near drops
        for beat in self.beats:
            for drop_time in drop_times:
                if abs(beat.time - drop_time) < 0.1:  # Within 100ms
                    beat.is_drop = True
                    beat.beat_type = 'drop'
                    beat.strength = 1.0
                    break
        
        num_drops = sum(1 for b in self.beats if b.is_drop)
        logger.info(f"Detected {num_drops} drop moments")
    
    def map_beats_to_frames(self, fps: int = 30) -> None:
        """Assign frame indices to beats."""
        for beat in self.beats:
            beat.frame_index = int(beat.time * fps)
            
            # Find section for this beat
            for section in self.sections:
                if section.start_time <= beat.time < section.end_time:
                    beat.section = section.section_type
                    break
    
    def analyze(self, fps: int = 30) -> Dict:
        """
        Run full analysis pipeline.
        
        Returns:
            Dict with sections, beats, energy curve
        """
        logger.info("Starting beat sync analysis...")
        
        self.load_audio()
        self.detect_tempo_and_beats()
        self.compute_energy_curve()
        self.detect_sections()
        self.detect_drops()
        self.map_beats_to_frames(fps)
        
        return {
            'tempo': self.tempo,
            'duration': self.duration,
            'sections': self.sections,
            'beats': self.beats,
            'energy_curve': self.energy_curve
        }
    
    def get_prompt_for_time(self, time: float, base_prompt: str = "") -> str:
        """
        Get appropriate prompt for a given time in the song.
        
        Combines base prompt with section-specific style.
        """
        for section in self.sections:
            if section.start_time <= time < section.end_time:
                if base_prompt:
                    return f"{base_prompt}, {section.prompt_style}"
                return section.prompt_style
        
        return base_prompt or self.DEFAULT_PROMPTS[SectionType.VERSE]
    
    def get_energy_at_time(self, time: float) -> float:
        """Get energy level at a specific time."""
        if len(self.energy_curve) == 0:
            return 0.5
            
        hop_length = 512
        frame = int(time * self.sr / hop_length)
        frame = max(0, min(frame, len(self.energy_curve) - 1))
        
        return float(self.energy_curve[frame])


if __name__ == "__main__":
    print("Beat Sync Engine v3.0")
    print("  - Section detection (verse/chorus/drop)")
    print("  - Energy mapping") 
    print("  - Drop detection")
