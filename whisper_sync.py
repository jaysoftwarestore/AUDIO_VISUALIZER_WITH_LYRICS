"""
Whisper Word-Level Lyrics Sync
================================
Uses Whisper AI to transcribe audio with word-level timestamps.
Provides precise synchronization for lyrics display.
"""

import whisper
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from pathlib import Path
from loguru import logger


@dataclass
class Word:
    """Single word with precise timing."""
    text: str
    start: float  # seconds
    end: float    # seconds
    
    
@dataclass
class LyricSegment:
    """A segment of lyrics (usually a line or phrase)."""
    text: str
    start: float
    end: float
    words: List[Word] = field(default_factory=list)
    
    
class WhisperSync:
    """
    Word-level lyrics synchronization using Whisper.
    
    Features:
    - Auto-transcribe audio to get lyrics
    - Word-by-word timestamps
    - Match user lyrics to audio timing
    """
    
    def __init__(self, model_size: str = "base"):
        """
        Initialize Whisper sync.
        
        Args:
            model_size: Whisper model size 
                       'tiny', 'base', 'small', 'medium', 'large'
        """
        self.model_size = model_size
        self.model = None
        self.segments: List[LyricSegment] = []
        self.all_words: List[Word] = []
        
    def _load_model(self):
        """Load Whisper model (lazy loading)."""
        if self.model is None:
            logger.info(f"Loading Whisper model: {self.model_size}")
            self.model = whisper.load_model(self.model_size)
            logger.info("Whisper model loaded")
            
    def transcribe(self, audio_path: str, language: str = None) -> str:
        """
        Transcribe audio and extract word-level timestamps.
        
        Args:
            audio_path: Path to audio file
            language: Optional language code ('en', 'hi', etc.)
            
        Returns:
            Full transcribed text
        """
        self._load_model()
        
        logger.info(f"Transcribing audio: {audio_path}")
        
        # Transcribe with word timestamps enabled
        result = self.model.transcribe(
            audio_path,
            language=language,
            word_timestamps=True,  # Enable word-level timestamps
            verbose=False
        )
        
        self.segments = []
        self.all_words = []
        
        for segment in result.get("segments", []):
            words = []
            
            # Extract word-level timing
            for word_data in segment.get("words", []):
                word = Word(
                    text=word_data.get("word", "").strip(),
                    start=word_data.get("start", 0),
                    end=word_data.get("end", 0)
                )
                if word.text:
                    words.append(word)
                    self.all_words.append(word)
            
            if words:
                seg = LyricSegment(
                    text=segment.get("text", "").strip(),
                    start=segment.get("start", 0),
                    end=segment.get("end", 0),
                    words=words
                )
                self.segments.append(seg)
        
        logger.info(f"Transcribed {len(self.segments)} segments, {len(self.all_words)} words")
        
        return result.get("text", "")
    
    def get_word_at_time(self, time: float) -> Optional[Word]:
        """Get the word being spoken at exact time."""
        for word in self.all_words:
            if word.start <= time <= word.end:
                return word
        return None
    
    def get_segment_at_time(self, time: float) -> Optional[LyricSegment]:
        """Get the segment active at given time."""
        for segment in self.segments:
            if segment.start <= time <= segment.end:
                return segment
        return None
    
    def get_current_word_index(self, segment: LyricSegment, time: float) -> int:
        """Get index of word currently being spoken in segment."""
        for i, word in enumerate(segment.words):
            if word.start <= time <= word.end:
                return i
            elif word.start > time:
                return max(0, i - 1)
        return len(segment.words) - 1
    
    def match_user_lyrics(self, user_lyrics: str, audio_path: str) -> List[LyricSegment]:
        """
        Match user-provided lyrics to audio timing.
        
        Uses Whisper to detect speech timing from audio,
        then maps user lyrics to those timings.
        
        Args:
            user_lyrics: User's lyrics text
            audio_path: Path to audio file
            
        Returns:
            List of LyricSegments with word-level timing
        """
        # First, transcribe to get timing
        self.transcribe(audio_path)
        
        if not self.segments:
            logger.warning("No segments detected, using simple timing")
            return self._simple_timing(user_lyrics, audio_path)
        
        # Split user lyrics into lines
        user_lines = [line.strip() for line in user_lyrics.strip().split('\n') 
                     if line.strip()]
        
        if not user_lines:
            # No user lyrics - use transcribed
            return self.segments
        
        # Match user lines to transcribed segments
        result_segments = []
        
        # Calculate segments per user line
        segments_per_line = max(1, len(self.segments) / len(user_lines))
        
        for i, user_line in enumerate(user_lines):
            # Find matching segment range
            start_seg_idx = int(i * segments_per_line)
            end_seg_idx = int((i + 1) * segments_per_line)
            end_seg_idx = min(end_seg_idx, len(self.segments))
            
            if start_seg_idx >= len(self.segments):
                break
                
            # Get timing from segments
            start_time = self.segments[start_seg_idx].start
            end_time = self.segments[min(end_seg_idx, len(self.segments)-1)].end
            
            # Create word-level timing for user line
            user_words = user_line.split()
            word_duration = (end_time - start_time) / len(user_words) if user_words else 0
            
            words = []
            for j, word_text in enumerate(user_words):
                word = Word(
                    text=word_text,
                    start=start_time + j * word_duration,
                    end=start_time + (j + 1) * word_duration
                )
                words.append(word)
            
            segment = LyricSegment(
                text=user_line,
                start=start_time,
                end=end_time,
                words=words
            )
            result_segments.append(segment)
        
        logger.info(f"Matched {len(result_segments)} user lines to audio")
        return result_segments
    
    def _simple_timing(self, lyrics: str, audio_path: str) -> List[LyricSegment]:
        """Fallback: simple equal-duration timing."""
        import librosa
        duration = librosa.get_duration(path=audio_path)
        
        lines = [l.strip() for l in lyrics.strip().split('\n') if l.strip()]
        if not lines:
            return []
            
        time_per_line = duration / len(lines)
        
        segments = []
        for i, line in enumerate(lines):
            start = i * time_per_line
            end = (i + 1) * time_per_line
            
            words = line.split()
            word_duration = (end - start) / len(words) if words else 0
            
            word_list = []
            for j, word_text in enumerate(words):
                word = Word(
                    text=word_text,
                    start=start + j * word_duration,
                    end=start + (j + 1) * word_duration
                )
                word_list.append(word)
            
            seg = LyricSegment(
                text=line,
                start=start,
                end=end,
                words=word_list
            )
            segments.append(seg)
        
        return segments


def sync_lyrics_to_audio(
    audio_path: str,
    lyrics_text: str = None,
    model_size: str = "base"
) -> Tuple[List[LyricSegment], str]:
    """
    Sync lyrics to audio with word-level precision.
    
    Args:
        audio_path: Path to audio file
        lyrics_text: Optional user lyrics (if None, auto-transcribe)
        model_size: Whisper model size
        
    Returns:
        Tuple of (segments with word timing, full lyrics text)
    """
    syncer = WhisperSync(model_size=model_size)
    
    if lyrics_text and lyrics_text.strip():
        # User provided lyrics - match to audio
        segments = syncer.match_user_lyrics(lyrics_text, audio_path)
        return segments, lyrics_text
    else:
        # No lyrics - auto-transcribe
        full_text = syncer.transcribe(audio_path)
        return syncer.segments, full_text


if __name__ == "__main__":
    print("Whisper Word-Level Sync")
    print("Usage: sync_lyrics_to_audio(audio_path, lyrics_text)")
