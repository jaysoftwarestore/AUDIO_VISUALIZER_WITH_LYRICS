"""
AudioReactor - Production-Grade Audio Analysis Engine
======================================================
Extracts musical features for visual reactivity mapping.

Features:
- BPM detection and beat synchronization
- Onset detection (kick, snare, hi-hat classification)  
- Harmonic-Percussive Source Separation (HPSS)
- Chromagram for pitch/harmony analysis
- Spectral features (centroid, bandwidth, rolloff)
- Per-frame keyframe generation for video sync
"""

import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
import librosa
from loguru import logger

from config import PipelineConfig, config as default_config
from utils.helpers import (
    normalize_array, 
    interpolate_to_fps, 
    smooth_curve,
    exponential_decay
)


@dataclass
class KeyframeData:
    """Data structure for a single video frame's audio-reactive parameters."""
    frame_index: int
    timestamp: float
    
    # Raw audio features (normalized 0-1)
    onset_strength: float
    bass_intensity: float
    mid_intensity: float
    high_intensity: float
    harmonic_content: float
    percussive_content: float
    
    # Derived visual parameters
    zoom_factor: float
    rotation_degrees: float
    hue_shift: float
    brightness_boost: float
    saturation_boost: float
    
    # Beat information
    is_beat: bool
    beat_strength: float
    
    # Pitch/harmony
    dominant_pitch_class: int  # 0-11 (C, C#, D, ...)
    pitch_energy: float


class AudioReactor:
    """
    Senior-level audio analysis engine for visual reactivity.
    
    Extracts comprehensive musical features and generates per-frame
    keyframe data for driving visual effects.
    
    Usage:
        reactor = AudioReactor("song.mp3", fps=30)
        keyframes = reactor.analyze()
        reactor.export_keyframes("keyframes.json")
    """
    
    def __init__(
        self,
        audio_path: Union[str, Path],
        fps: int = 30,
        config: Optional[PipelineConfig] = None
    ):
        """
        Initialize AudioReactor.
        
        Args:
            audio_path: Path to audio file (MP3, WAV, FLAC, etc.)
            fps: Target frames per second for keyframe generation
            config: Pipeline configuration (uses default if None)
        """
        self.audio_path = Path(audio_path)
        self.fps = fps
        self.config = config or default_config
        
        if not self.audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {self.audio_path}")
        
        logger.info(f"Initializing AudioReactor for: {self.audio_path.name}")
        
        # Audio data containers
        self._y: Optional[np.ndarray] = None  # Audio time series
        self._sr: Optional[int] = None  # Sample rate
        self._duration: Optional[float] = None
        
        # Analysis results cache
        self._onset_env: Optional[np.ndarray] = None
        self._beats: Optional[Tuple[np.ndarray, np.ndarray]] = None
        self._bpm: Optional[float] = None
        self._harmonic: Optional[np.ndarray] = None
        self._percussive: Optional[np.ndarray] = None
        self._chromagram: Optional[np.ndarray] = None
        self._spectral_features: Optional[Dict] = None
        self._frequency_bands: Optional[Dict] = None
        
        # Output
        self._keyframes: Optional[List[KeyframeData]] = None
        
        # Load audio on init
        self._load_audio()
    
    def _load_audio(self) -> None:
        """Load and preprocess audio file."""
        logger.info(f"Loading audio: {self.audio_path}")
        
        self._y, self._sr = librosa.load(
            str(self.audio_path),
            sr=self.config.audio.sample_rate,
            mono=True
        )
        
        self._duration = librosa.get_duration(y=self._y, sr=self._sr)
        logger.info(f"Loaded {self._duration:.2f}s audio at {self._sr}Hz")
    
    @property
    def duration(self) -> float:
        """Audio duration in seconds."""
        return self._duration
    
    @property
    def num_frames(self) -> int:
        """Total number of video frames based on FPS and duration."""
        return int(self._duration * self.fps)
    
    def get_bpm(self) -> float:
        """
        Detect tempo (BPM) of the audio.
        
        Returns:
            Estimated beats per minute
        """
        if self._bpm is None:
            logger.info("Detecting BPM...")
            tempo, _ = librosa.beat.beat_track(
                y=self._y,
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
            self._bpm = float(tempo[0]) if isinstance(tempo, np.ndarray) else float(tempo)
            logger.info(f"Detected BPM: {self._bpm:.1f}")
        
        return self._bpm
    
    def get_beats(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Detect beat positions.
        
        Returns:
            Tuple of (beat_times, beat_frames)
        """
        if self._beats is None:
            logger.info("Detecting beats...")
            tempo, beat_frames = librosa.beat.beat_track(
                y=self._y,
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
            beat_times = librosa.frames_to_time(
                beat_frames,
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
            self._beats = (beat_times, beat_frames)
            self._bpm = float(tempo[0]) if isinstance(tempo, np.ndarray) else float(tempo)
            logger.info(f"Detected {len(beat_times)} beats")
        
        return self._beats
    
    def get_onset_strength(self) -> np.ndarray:
        """
        Calculate onset strength envelope.
        
        Returns:
            Onset strength curve as numpy array
        """
        if self._onset_env is None:
            logger.info("Computing onset strength...")
            self._onset_env = librosa.onset.onset_strength(
                y=self._y,
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
        
        return self._onset_env
    
    def get_hpss(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Perform Harmonic-Percussive Source Separation.
        
        Returns:
            Tuple of (harmonic_component, percussive_component)
        """
        if self._harmonic is None or self._percussive is None:
            logger.info("Performing HPSS separation...")
            
            # Compute STFT
            D = librosa.stft(
                self._y,
                n_fft=self.config.audio.n_fft,
                hop_length=self.config.audio.hop_length
            )
            
            # Separate harmonic and percussive
            H, P = librosa.decompose.hpss(D)
            
            # Convert back to magnitude
            self._harmonic = np.abs(H).mean(axis=0)
            self._percussive = np.abs(P).mean(axis=0)
            
            logger.info("HPSS separation complete")
        
        return self._harmonic, self._percussive
    
    def get_chromagram(self) -> np.ndarray:
        """
        Compute chromagram (pitch class energy distribution).
        
        Returns:
            Chromagram array (12 x num_frames)
        """
        if self._chromagram is None:
            logger.info("Computing chromagram...")
            self._chromagram = librosa.feature.chroma_cqt(
                y=self._y,
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
        
        return self._chromagram
    
    def get_spectral_features(self) -> Dict[str, np.ndarray]:
        """
        Extract spectral features.
        
        Returns:
            Dictionary with centroid, bandwidth, and rolloff arrays
        """
        if self._spectral_features is None:
            logger.info("Computing spectral features...")
            
            self._spectral_features = {
                'centroid': librosa.feature.spectral_centroid(
                    y=self._y,
                    sr=self._sr,
                    hop_length=self.config.audio.hop_length
                )[0],
                'bandwidth': librosa.feature.spectral_bandwidth(
                    y=self._y,
                    sr=self._sr,
                    hop_length=self.config.audio.hop_length
                )[0],
                'rolloff': librosa.feature.spectral_rolloff(
                    y=self._y,
                    sr=self._sr,
                    hop_length=self.config.audio.hop_length
                )[0],
                'flatness': librosa.feature.spectral_flatness(
                    y=self._y,
                    hop_length=self.config.audio.hop_length
                )[0]
            }
        
        return self._spectral_features
    
    def get_frequency_bands(self) -> Dict[str, np.ndarray]:
        """
        Extract energy in frequency bands (bass, mid, high).
        
        Returns:
            Dictionary with bass, mid, high energy arrays
        """
        if self._frequency_bands is None:
            logger.info("Computing frequency band energies...")
            
            # Compute mel spectrogram
            mel_spec = librosa.feature.melspectrogram(
                y=self._y,
                sr=self._sr,
                n_mels=self.config.audio.n_mels,
                hop_length=self.config.audio.hop_length
            )
            
            # Convert to dB
            mel_db = librosa.power_to_db(mel_spec, ref=np.max)
            
            # Frequency bins for each band (approximate mapping)
            n_mels = mel_db.shape[0]
            bass_bins = int(n_mels * 0.1)  # Bottom 10% = bass
            mid_bins = int(n_mels * 0.5)   # 10-50% = mids
            
            self._frequency_bands = {
                'bass': mel_db[:bass_bins, :].mean(axis=0),
                'mid': mel_db[bass_bins:mid_bins, :].mean(axis=0),
                'high': mel_db[mid_bins:, :].mean(axis=0)
            }
            
            # Normalize each band
            for key in self._frequency_bands:
                self._frequency_bands[key] = normalize_array(
                    self._frequency_bands[key], 0, 1
                )
        
        return self._frequency_bands
    
    def analyze(self) -> List[KeyframeData]:
        """
        Run complete audio analysis and generate keyframes.
        
        Returns:
            List of KeyframeData for each video frame
        """
        logger.info("Starting full audio analysis...")
        
        # Run all analyses
        bpm = self.get_bpm()
        beat_times, _ = self.get_beats()
        onset_env = self.get_onset_strength()
        harmonic, percussive = self.get_hpss()
        chromagram = self.get_chromagram()
        spectral = self.get_spectral_features()
        freq_bands = self.get_frequency_bands()
        
        # Get time axis for librosa features
        analysis_times = librosa.frames_to_time(
            np.arange(len(onset_env)),
            sr=self._sr,
            hop_length=self.config.audio.hop_length
        )
        
        # Interpolate all features to target FPS
        logger.info(f"Interpolating to {self.fps} FPS ({self.num_frames} frames)...")
        
        onset_fps = interpolate_to_fps(
            normalize_array(onset_env),
            analysis_times, self.fps, self._duration
        )
        
        bass_fps = interpolate_to_fps(
            freq_bands['bass'], analysis_times, self.fps, self._duration
        )
        
        mid_fps = interpolate_to_fps(
            freq_bands['mid'], analysis_times, self.fps, self._duration
        )
        
        high_fps = interpolate_to_fps(
            freq_bands['high'], analysis_times, self.fps, self._duration
        )
        
        harmonic_fps = interpolate_to_fps(
            normalize_array(harmonic), analysis_times, self.fps, self._duration
        )
        
        percussive_fps = interpolate_to_fps(
            normalize_array(percussive), analysis_times, self.fps, self._duration
        )
        
        centroid_fps = interpolate_to_fps(
            normalize_array(spectral['centroid']),
            analysis_times, self.fps, self._duration
        )
        
        # Apply smoothing for less jittery visuals
        bass_fps = smooth_curve(bass_fps, window_size=3)
        high_fps = smooth_curve(high_fps, window_size=3)
        
        # Apply decay to onset for smooth pulses
        onset_fps = exponential_decay(onset_fps, decay_rate=0.85)
        
        # Chromagram interpolation (12 pitch classes)
        chroma_fps = np.zeros((12, self.num_frames))
        for i in range(12):
            chroma_times = librosa.frames_to_time(
                np.arange(chromagram.shape[1]),
                sr=self._sr,
                hop_length=self.config.audio.hop_length
            )
            chroma_fps[i] = interpolate_to_fps(
                chromagram[i], chroma_times, self.fps, self._duration
            )
        
        # Create beat lookup for quick beat detection
        beat_set = set()
        for bt in beat_times:
            frame_idx = int(bt * self.fps)
            beat_set.add(frame_idx)
            # Also mark adjacent frames for smoother beat response
            if frame_idx > 0:
                beat_set.add(frame_idx - 1)
            beat_set.add(frame_idx + 1)
        
        # Generate keyframes
        logger.info("Generating keyframes...")
        self._keyframes = []
        
        for i in range(self.num_frames):
            timestamp = i / self.fps
            
            # Safety bound check
            idx = min(i, len(onset_fps) - 1)
            
            # Get dominant pitch class
            chroma_frame = chroma_fps[:, idx]
            dominant_pitch = int(np.argmax(chroma_frame))
            pitch_energy = float(chroma_frame[dominant_pitch])
            
            # Calculate visual parameters from audio features
            visual_cfg = self.config.visual
            
            # Zoom based on bass (1.0 = no zoom, higher = zoom in)
            zoom_factor = 1.0 + (bass_fps[idx] * visual_cfg.zoom_intensity)
            
            # Rotation based on high frequencies
            rotation_degrees = (high_fps[idx] - 0.5) * visual_cfg.rotation_intensity * 2
            
            # Hue shift based on harmonic content + pitch
            hue_shift = (harmonic_fps[idx] * visual_cfg.color_shift_intensity) + \
                       (dominant_pitch / 12.0 * 30)  # Pitch adds color variation
            
            # Brightness boost on percussive hits
            brightness_boost = percussive_fps[idx] * 0.3
            
            # Saturation boost based on spectral centroid (brighter sound = more saturated)
            saturation_boost = centroid_fps[idx] * 0.2
            
            # Beat detection
            is_beat = i in beat_set
            beat_strength = onset_fps[idx] if is_beat else 0.0
            
            keyframe = KeyframeData(
                frame_index=i,
                timestamp=timestamp,
                onset_strength=float(onset_fps[idx]),
                bass_intensity=float(bass_fps[idx]),
                mid_intensity=float(mid_fps[idx]),
                high_intensity=float(high_fps[idx]),
                harmonic_content=float(harmonic_fps[idx]),
                percussive_content=float(percussive_fps[idx]),
                zoom_factor=float(zoom_factor),
                rotation_degrees=float(rotation_degrees),
                hue_shift=float(hue_shift),
                brightness_boost=float(brightness_boost),
                saturation_boost=float(saturation_boost),
                is_beat=is_beat,
                beat_strength=float(beat_strength),
                dominant_pitch_class=dominant_pitch,
                pitch_energy=float(pitch_energy)
            )
            
            self._keyframes.append(keyframe)
        
        logger.info(f"Generated {len(self._keyframes)} keyframes")
        return self._keyframes
    
    def get_keyframes(self) -> List[KeyframeData]:
        """Get keyframes, running analysis if not yet done."""
        if self._keyframes is None:
            return self.analyze()
        return self._keyframes
    
    def export_keyframes(self, output_path: Union[str, Path]) -> Path:
        """
        Export keyframes to JSON file.
        
        Args:
            output_path: Path for output JSON file
            
        Returns:
            Path to saved JSON file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        keyframes = self.get_keyframes()
        
        export_data = {
            'metadata': {
                'audio_file': str(self.audio_path),
                'duration': self._duration,
                'fps': self.fps,
                'bpm': self._bpm,
                'num_frames': len(keyframes)
            },
            'keyframes': [asdict(kf) for kf in keyframes]
        }
        
        with open(output_path, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        logger.info(f"Exported keyframes to: {output_path}")
        return output_path
    
    def get_summary(self) -> Dict:
        """Get analysis summary statistics."""
        keyframes = self.get_keyframes()
        
        return {
            'audio_file': str(self.audio_path),
            'duration_seconds': self._duration,
            'bpm': self._bpm,
            'fps': self.fps,
            'total_frames': len(keyframes),
            'beat_count': sum(1 for kf in keyframes if kf.is_beat),
            'avg_onset_strength': np.mean([kf.onset_strength for kf in keyframes]),
            'avg_bass_intensity': np.mean([kf.bass_intensity for kf in keyframes]),
            'avg_high_intensity': np.mean([kf.high_intensity for kf in keyframes])
        }


# CLI test
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python audio_reactor.py <audio_file>")
        sys.exit(1)
    
    audio_file = sys.argv[1]
    reactor = AudioReactor(audio_file, fps=30)
    
    # Run analysis
    keyframes = reactor.analyze()
    
    # Print summary
    summary = reactor.get_summary()
    print("\n=== Audio Analysis Summary ===")
    for key, value in summary.items():
        print(f"{key}: {value}")
    
    # Export keyframes
    output_file = Path(audio_file).stem + "_keyframes.json"
    reactor.export_keyframes(output_file)
    print(f"\nKeyframes exported to: {output_file}")
