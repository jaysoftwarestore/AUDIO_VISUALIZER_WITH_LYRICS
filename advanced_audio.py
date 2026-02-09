"""
Advanced Audio Analysis v2.0
=============================
Professional-grade audio analysis with frequency bands, beat detection, and BPM sync.
Inspired by Resolume, Synesthesia, and other VJ software.
"""

import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
from pathlib import Path
import librosa
from scipy.ndimage import gaussian_filter1d
from loguru import logger


@dataclass
class FrequencyBands:
    """Audio frequency band data."""
    sub_bass: float = 0.0      # 20-60 Hz
    bass: float = 0.0          # 60-250 Hz
    low_mid: float = 0.0       # 250-500 Hz
    mid: float = 0.0           # 500-2000 Hz
    high_mid: float = 0.0      # 2000-4000 Hz
    high: float = 0.0          # 4000-20000 Hz
    
    def as_dict(self) -> Dict[str, float]:
        return {
            "sub_bass": self.sub_bass,
            "bass": self.bass,
            "low_mid": self.low_mid,
            "mid": self.mid,
            "high_mid": self.high_mid,
            "high": self.high
        }
    
    def as_list(self) -> List[float]:
        return [self.sub_bass, self.bass, self.low_mid, self.mid, self.high_mid, self.high]


@dataclass
class BeatInfo:
    """Beat detection information."""
    is_beat: bool = False
    is_kick: bool = False       # Low frequency beat (bass drum)
    is_snare: bool = False      # Mid frequency beat (snare)
    is_hihat: bool = False      # High frequency beat (hi-hat)
    beat_strength: float = 0.0  # 0.0 to 1.0
    time_since_beat: float = 0.0


@dataclass 
class AudioFrame:
    """Complete audio analysis for a single frame."""
    time: float
    bands: FrequencyBands
    beat: BeatInfo
    energy: float = 0.0         # Overall energy 0-1
    rms: float = 0.0            # Root mean square amplitude
    spectral_centroid: float = 0.0  # Brightness
    spectral_flux: float = 0.0  # Change/transient
    onset_strength: float = 0.0


class AdvancedAudioAnalyzer:
    """
    Professional audio analysis engine.
    
    Features:
    - 6-band frequency analysis (sub-bass to high)
    - Multi-type beat detection (kick, snare, hi-hat)
    - BPM detection and sync
    - Onset/transient detection
    - Spectral analysis (centroid, flux)
    """
    
    # Frequency band ranges (Hz)
    BAND_RANGES = {
        "sub_bass": (20, 60),
        "bass": (60, 250),
        "low_mid": (250, 500),
        "mid": (500, 2000),
        "high_mid": (2000, 4000),
        "high": (4000, 20000)
    }
    
    def __init__(
        self,
        sample_rate: int = 22050,
        hop_length: int = 512,
        n_fft: int = 2048,
        fps: int = 30
    ):
        self.sample_rate = sample_rate
        self.hop_length = hop_length
        self.n_fft = n_fft
        self.fps = fps
        
        # Analysis results
        self.audio_data: Optional[np.ndarray] = None
        self.duration: float = 0
        self.bpm: float = 120
        self.beat_times: List[float] = []
        self.frames: List[AudioFrame] = []
        
        # Cached analysis
        self._stft: Optional[np.ndarray] = None
        self._mel_spec: Optional[np.ndarray] = None
        self._onset_env: Optional[np.ndarray] = None
        
    def load_audio(self, audio_path: str) -> float:
        """Load and analyze audio file. Returns duration."""
        logger.info(f"Loading audio: {audio_path}")
        
        self.audio_data, _ = librosa.load(
            audio_path, 
            sr=self.sample_rate,
            mono=True
        )
        self.duration = len(self.audio_data) / self.sample_rate
        
        logger.info(f"Audio loaded: {self.duration:.1f}s @ {self.sample_rate}Hz")
        return self.duration
    
    def analyze(self) -> int:
        """
        Perform complete audio analysis.
        Returns number of frames analyzed.
        """
        if self.audio_data is None:
            raise ValueError("No audio loaded. Call load_audio() first.")
        
        logger.info("Performing advanced audio analysis...")
        
        # Compute STFT
        self._stft = np.abs(librosa.stft(
            self.audio_data, 
            n_fft=self.n_fft,
            hop_length=self.hop_length
        ))
        
        # Compute mel spectrogram
        self._mel_spec = librosa.feature.melspectrogram(
            y=self.audio_data,
            sr=self.sample_rate,
            n_mels=128,
            hop_length=self.hop_length
        )
        
        # Detect BPM
        self._detect_bpm()
        
        # Detect beats
        self._detect_beats()
        
        # Compute onset envelope
        self._onset_env = librosa.onset.onset_strength(
            y=self.audio_data,
            sr=self.sample_rate,
            hop_length=self.hop_length
        )
        
        # Compute RMS energy
        rms = librosa.feature.rms(
            y=self.audio_data,
            hop_length=self.hop_length
        )[0]
        
        # Compute spectral centroid
        centroid = librosa.feature.spectral_centroid(
            y=self.audio_data,
            sr=self.sample_rate,
            hop_length=self.hop_length
        )[0]
        
        # Compute spectral flux
        flux = librosa.onset.onset_strength(
            y=self.audio_data,
            sr=self.sample_rate,
            hop_length=self.hop_length
        )
        
        # Build frame data
        n_frames = int(self.duration * self.fps)
        self.frames = []
        
        stft_frames = self._stft.shape[1]
        
        for i in range(n_frames):
            time = i / self.fps
            
            # Map frame to STFT index
            stft_idx = int((i / n_frames) * stft_frames)
            stft_idx = min(stft_idx, stft_frames - 1)
            
            # Get frequency bands
            bands = self._get_frequency_bands(stft_idx)
            
            # Get beat info
            beat = self._get_beat_info(time)
            
            # Get other metrics
            rms_val = float(rms[min(stft_idx, len(rms)-1)])
            centroid_val = float(centroid[min(stft_idx, len(centroid)-1)])
            flux_val = float(flux[min(stft_idx, len(flux)-1)])
            onset_val = float(self._onset_env[min(stft_idx, len(self._onset_env)-1)])
            
            # Normalize values
            energy = min(1.0, rms_val * 3)  # Scale RMS to 0-1
            centroid_norm = min(1.0, centroid_val / 5000)  # Normalize centroid
            flux_norm = min(1.0, flux_val / np.max(flux) if np.max(flux) > 0 else 0)
            onset_norm = min(1.0, onset_val / np.max(self._onset_env) if np.max(self._onset_env) > 0 else 0)
            
            frame = AudioFrame(
                time=time,
                bands=bands,
                beat=beat,
                energy=energy,
                rms=rms_val,
                spectral_centroid=centroid_norm,
                spectral_flux=flux_norm,
                onset_strength=onset_norm
            )
            self.frames.append(frame)
        
        logger.info(f"Analysis complete: {len(self.frames)} frames, BPM: {self.bpm:.1f}")
        return len(self.frames)
    
    def _detect_bpm(self):
        """Detect tempo/BPM of audio."""
        tempo, _ = librosa.beat.beat_track(
            y=self.audio_data,
            sr=self.sample_rate,
            hop_length=self.hop_length
        )
        self.bpm = float(tempo) if isinstance(tempo, (int, float)) else float(tempo[0])
        logger.info(f"Detected BPM: {self.bpm:.1f}")
    
    def _detect_beats(self):
        """Detect beat times."""
        _, beat_frames = librosa.beat.beat_track(
            y=self.audio_data,
            sr=self.sample_rate,
            hop_length=self.hop_length
        )
        self.beat_times = librosa.frames_to_time(
            beat_frames,
            sr=self.sample_rate,
            hop_length=self.hop_length
        ).tolist()
        logger.info(f"Detected {len(self.beat_times)} beats")
    
    def _get_frequency_bands(self, stft_idx: int) -> FrequencyBands:
        """Extract frequency band energies from STFT frame."""
        if self._stft is None:
            return FrequencyBands()
        
        spectrum = self._stft[:, stft_idx]
        freqs = librosa.fft_frequencies(sr=self.sample_rate, n_fft=self.n_fft)
        
        bands = FrequencyBands()
        
        for band_name, (low, high) in self.BAND_RANGES.items():
            # Find frequency bin indices
            low_idx = np.searchsorted(freqs, low)
            high_idx = np.searchsorted(freqs, high)
            
            # Get band energy
            if high_idx > low_idx:
                band_energy = np.mean(spectrum[low_idx:high_idx])
                # Normalize (adjust scale as needed)
                band_energy = min(1.0, band_energy / 50)
            else:
                band_energy = 0.0
            
            setattr(bands, band_name, band_energy)
        
        return bands
    
    def _get_beat_info(self, time: float) -> BeatInfo:
        """Get beat information for a given time."""
        beat = BeatInfo()
        
        # Check if on a beat
        beat_threshold = 0.05  # 50ms window
        for beat_time in self.beat_times:
            if abs(time - beat_time) < beat_threshold:
                beat.is_beat = True
                beat.beat_strength = 1.0
                beat.time_since_beat = 0.0
                break
            elif beat_time < time:
                beat.time_since_beat = time - beat_time
        
        # Classify beat type based on frequency content
        if beat.is_beat and self._stft is not None:
            stft_idx = int(time * self.sample_rate / self.hop_length)
            stft_idx = min(stft_idx, self._stft.shape[1] - 1)
            
            spectrum = self._stft[:, stft_idx]
            freqs = librosa.fft_frequencies(sr=self.sample_rate, n_fft=self.n_fft)
            
            # Low frequencies = kick
            low_energy = np.mean(spectrum[np.searchsorted(freqs, 50):np.searchsorted(freqs, 150)])
            # Mid frequencies = snare
            mid_energy = np.mean(spectrum[np.searchsorted(freqs, 200):np.searchsorted(freqs, 1000)])
            # High frequencies = hi-hat
            high_energy = np.mean(spectrum[np.searchsorted(freqs, 5000):np.searchsorted(freqs, 15000)])
            
            max_energy = max(low_energy, mid_energy, high_energy)
            if max_energy > 0:
                if low_energy == max_energy:
                    beat.is_kick = True
                elif mid_energy == max_energy:
                    beat.is_snare = True
                else:
                    beat.is_hihat = True
        
        return beat
    
    def get_frame(self, frame_idx: int) -> AudioFrame:
        """Get analysis data for a specific frame."""
        if not self.frames:
            return AudioFrame(time=0, bands=FrequencyBands(), beat=BeatInfo())
        
        idx = max(0, min(frame_idx, len(self.frames) - 1))
        return self.frames[idx]
    
    def get_frame_at_time(self, time: float) -> AudioFrame:
        """Get analysis data for a specific time."""
        frame_idx = int(time * self.fps)
        return self.get_frame(frame_idx)
    
    def get_smoothed_bands(self, frame_idx: int, smoothing: int = 3) -> FrequencyBands:
        """Get smoothed frequency bands (reduces jitter)."""
        if not self.frames:
            return FrequencyBands()
        
        start = max(0, frame_idx - smoothing)
        end = min(len(self.frames), frame_idx + smoothing + 1)
        
        avg = FrequencyBands()
        count = end - start
        
        for i in range(start, end):
            frame = self.frames[i]
            avg.sub_bass += frame.bands.sub_bass
            avg.bass += frame.bands.bass
            avg.low_mid += frame.bands.low_mid
            avg.mid += frame.bands.mid
            avg.high_mid += frame.bands.high_mid
            avg.high += frame.bands.high
        
        if count > 0:
            avg.sub_bass /= count
            avg.bass /= count
            avg.low_mid /= count
            avg.mid /= count
            avg.high_mid /= count
            avg.high /= count
        
        return avg


def analyze_audio(audio_path: str, fps: int = 30) -> AdvancedAudioAnalyzer:
    """Convenience function to load and analyze audio."""
    analyzer = AdvancedAudioAnalyzer(fps=fps)
    analyzer.load_audio(audio_path)
    analyzer.analyze()
    return analyzer


if __name__ == "__main__":
    print("Advanced Audio Analyzer v2.0")
    print("Features: FFT bands, beat detection, BPM sync, onset detection")
