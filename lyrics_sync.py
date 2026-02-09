"""
Lyrics Synchronization Tool
============================
Takes audio + plain text lyrics and generates synced LRC/SRT files.

Uses Whisper for speech recognition and timing, then aligns with provided lyrics.
"""

import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from difflib import SequenceMatcher

try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(handler)
    logger.success = logger.info


@dataclass
class SyncedLine:
    """A synced line of lyrics with timing."""
    text: str
    start_time: float  # seconds
    end_time: float    # seconds


class LyricsSynchronizer:
    """
    Synchronizes plain text lyrics with audio using Whisper.
    
    Workflow:
    1. Transcribe audio with Whisper (word timestamps)
    2. Parse plain text lyrics into lines
    3. Align lyrics lines with Whisper segments using fuzzy matching
    4. Export as LRC or SRT
    """
    
    def __init__(self, whisper_model: str = "base"):
        self.whisper_model = whisper_model
        self._model = None
    
    def sync(
        self,
        audio_path: str,
        lyrics_text: str,
        output_format: str = "lrc"  # "lrc" or "srt"
    ) -> Tuple[str, List[SyncedLine]]:
        """
        Synchronize lyrics with audio.
        
        Args:
            audio_path: Path to audio file
            lyrics_text: Plain text lyrics (line by line)
            output_format: "lrc" or "srt"
        
        Returns:
            Tuple of (formatted output string, list of SyncedLine objects)
        """
        logger.info(f"Starting lyrics synchronization for: {Path(audio_path).name}")
        
        # Step 1: Parse lyrics into lines
        lyric_lines = self._parse_lyrics(lyrics_text)
        logger.info(f"  Parsed {len(lyric_lines)} lines of lyrics")
        
        # Step 2: Transcribe with Whisper
        whisper_segments = self._transcribe(audio_path)
        logger.info(f"  Got {len(whisper_segments)} segments from Whisper")
        
        # Step 3: Align lyrics with Whisper segments
        synced_lines = self._align_lyrics(lyric_lines, whisper_segments)
        logger.info(f"  Aligned {len(synced_lines)} lines")
        
        # Step 4: Export
        if output_format.lower() == "srt":
            output = self._export_srt(synced_lines)
        else:
            output = self._export_lrc(synced_lines)
        
        return output, synced_lines
    
    def sync_to_file(
        self,
        audio_path: str,
        lyrics_path: str,
        output_path: Optional[str] = None,
        output_format: str = "lrc"
    ) -> Path:
        """
        Sync lyrics and save to file.
        
        Args:
            audio_path: Path to audio file
            lyrics_path: Path to plain text lyrics file
            output_path: Output path (auto-generated if None)
            output_format: "lrc" or "srt"
        
        Returns:
            Path to generated file
        """
        # Read lyrics
        lyrics_text = Path(lyrics_path).read_text(encoding='utf-8')
        
        # Sync
        output, synced_lines = self.sync(audio_path, lyrics_text, output_format)
        
        # Determine output path
        if output_path is None:
            audio_stem = Path(audio_path).stem
            output_path = Path(audio_path).parent / f"{audio_stem}_synced.{output_format}"
        else:
            output_path = Path(output_path)
        
        # Write
        output_path.write_text(output, encoding='utf-8')
        logger.success(f"Saved synced lyrics to: {output_path}")
        
        return output_path
    
    def _parse_lyrics(self, lyrics_text: str) -> List[str]:
        """Parse lyrics text into clean lines."""
        lines = []
        for line in lyrics_text.strip().split('\n'):
            # Clean line
            clean = line.strip()
            # Skip empty lines and metadata (like [Verse], [Chorus])
            if clean and not re.match(r'^\[.*\]$', clean):
                lines.append(clean)
        return lines
    
    def _transcribe(self, audio_path: str) -> List[Dict]:
        """Transcribe audio with Whisper and get segment timings."""
        try:
            import whisper
        except ImportError:
            raise ImportError("Please install whisper: pip install openai-whisper")
        
        # Load model (lazy)
        if self._model is None:
            logger.info(f"  Loading Whisper model: {self.whisper_model}")
            self._model = whisper.load_model(self.whisper_model)
        
        # Transcribe
        logger.info("  Transcribing audio (this may take a while)...")
        result = self._model.transcribe(
            audio_path,
            word_timestamps=True,
            language=None,  # Auto-detect
            verbose=False
        )
        
        # Extract segments with timing
        segments = []
        for seg in result.get("segments", []):
            segments.append({
                "text": seg.get("text", "").strip(),
                "start": seg.get("start", 0),
                "end": seg.get("end", 0),
                "words": seg.get("words", [])
            })
        
        return segments
    
    def _align_lyrics(
        self,
        lyric_lines: List[str],
        whisper_segments: List[Dict]
    ) -> List[SyncedLine]:
        """Align provided lyrics with Whisper transcription using fuzzy matching."""
        synced = []
        
        if not whisper_segments:
            # No transcription - distribute evenly
            return self._distribute_evenly(lyric_lines, 0, 180)  # Assume 3 min
        
        # Get total duration
        total_duration = whisper_segments[-1]["end"] if whisper_segments else 180
        
        # Build whisper text segments with timing
        whisper_texts = []
        for seg in whisper_segments:
            whisper_texts.append({
                "text": self._normalize_text(seg["text"]),
                "start": seg["start"],
                "end": seg["end"],
                "original": seg["text"]
            })
        
        # Try to match each lyric line to a whisper segment
        used_segments = set()
        line_timings = []
        
        for line in lyric_lines:
            norm_line = self._normalize_text(line)
            best_match = None
            best_score = 0.0
            best_idx = -1
            
            for i, wseg in enumerate(whisper_texts):
                if i in used_segments:
                    continue
                
                # Calculate similarity
                score = self._similarity(norm_line, wseg["text"])
                
                # Also check if line is contained in segment
                if norm_line in wseg["text"] or wseg["text"] in norm_line:
                    score = max(score, 0.8)
                
                if score > best_score:
                    best_score = score
                    best_match = wseg
                    best_idx = i
            
            if best_match and best_score > 0.3:
                line_timings.append({
                    "text": line,
                    "start": best_match["start"],
                    "end": best_match["end"],
                    "score": best_score
                })
                used_segments.add(best_idx)
            else:
                # No good match - will interpolate later
                line_timings.append({
                    "text": line,
                    "start": None,
                    "end": None,
                    "score": 0
                })
        
        # Interpolate missing timings
        line_timings = self._interpolate_timings(line_timings, total_duration)
        
        # Create SyncedLine objects
        for lt in line_timings:
            synced.append(SyncedLine(
                text=lt["text"],
                start_time=lt["start"],
                end_time=lt["end"]
            ))
        
        return synced
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text for comparison."""
        # Lowercase, remove punctuation, normalize whitespace
        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)
        text = ' '.join(text.split())
        return text
    
    def _similarity(self, a: str, b: str) -> float:
        """Calculate similarity ratio between two strings."""
        return SequenceMatcher(None, a, b).ratio()
    
    def _interpolate_timings(
        self,
        line_timings: List[Dict],
        total_duration: float
    ) -> List[Dict]:
        """Fill in missing timings by interpolation."""
        if not line_timings:
            return []
        
        # Find anchor points (lines with timing)
        anchors = [(i, lt) for i, lt in enumerate(line_timings) if lt["start"] is not None]
        
        if not anchors:
            # No anchors - distribute evenly
            duration_per_line = total_duration / len(line_timings)
            for i, lt in enumerate(line_timings):
                lt["start"] = i * duration_per_line
                lt["end"] = (i + 1) * duration_per_line
            return line_timings
        
        # Interpolate between anchors
        for i, lt in enumerate(line_timings):
            if lt["start"] is not None:
                continue
            
            # Find prev and next anchor
            prev_anchor = None
            next_anchor = None
            
            for idx, anc in anchors:
                if idx < i:
                    prev_anchor = (idx, anc)
                elif idx > i and next_anchor is None:
                    next_anchor = (idx, anc)
                    break
            
            if prev_anchor and next_anchor:
                # Interpolate between anchors
                prev_idx, prev_lt = prev_anchor
                next_idx, next_lt = next_anchor
                
                # Linear interpolation
                ratio = (i - prev_idx) / (next_idx - prev_idx)
                lt["start"] = prev_lt["end"] + ratio * (next_lt["start"] - prev_lt["end"])
                lt["end"] = lt["start"] + (next_lt["start"] - prev_lt["end"]) / (next_idx - prev_idx)
                
            elif prev_anchor:
                # After last anchor
                prev_idx, prev_lt = prev_anchor
                lines_after = len(line_timings) - prev_idx
                remaining = total_duration - prev_lt["end"]
                per_line = remaining / lines_after
                
                lt["start"] = prev_lt["end"] + (i - prev_idx) * per_line
                lt["end"] = lt["start"] + per_line
                
            elif next_anchor:
                # Before first anchor
                next_idx, next_lt = next_anchor
                per_line = next_lt["start"] / next_idx
                
                lt["start"] = i * per_line
                lt["end"] = (i + 1) * per_line
        
        return line_timings
    
    def _distribute_evenly(
        self,
        lines: List[str],
        start: float,
        end: float
    ) -> List[SyncedLine]:
        """Distribute lines evenly across time range."""
        duration = end - start
        per_line = duration / len(lines) if lines else 0
        
        synced = []
        for i, line in enumerate(lines):
            synced.append(SyncedLine(
                text=line,
                start_time=start + i * per_line,
                end_time=start + (i + 1) * per_line
            ))
        return synced
    
    def _export_lrc(self, synced_lines: List[SyncedLine]) -> str:
        """Export to LRC format."""
        lines = []
        
        # Add metadata
        lines.append("[ti:Synced Lyrics]")
        lines.append("[ar:Unknown]")
        lines.append("[by:Audio-to-Visual Sync Tool]")
        lines.append("")
        
        for sl in synced_lines:
            minutes = int(sl.start_time // 60)
            seconds = sl.start_time % 60
            lines.append(f"[{minutes:02d}:{seconds:05.2f}]{sl.text}")
        
        return '\n'.join(lines)
    
    def _export_srt(self, synced_lines: List[SyncedLine]) -> str:
        """Export to SRT format."""
        lines = []
        
        for i, sl in enumerate(synced_lines, 1):
            # Subtitle index
            lines.append(str(i))
            
            # Timing line
            start_str = self._format_srt_time(sl.start_time)
            end_str = self._format_srt_time(sl.end_time)
            lines.append(f"{start_str} --> {end_str}")
            
            # Text
            lines.append(sl.text)
            
            # Blank line separator
            lines.append("")
        
        return '\n'.join(lines)
    
    def _format_srt_time(self, seconds: float) -> str:
        """Format seconds to SRT time format: HH:MM:SS,mmm"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def sync_lyrics(
    audio_path: str,
    lyrics_path: str,
    output_format: str = "lrc",
    whisper_model: str = "base"
) -> Path:
    """
    Convenience function to sync lyrics.
    
    Args:
        audio_path: Path to audio file
        lyrics_path: Path to plain text lyrics (.txt)
        output_format: "lrc" or "srt"
        whisper_model: Whisper model to use
    
    Returns:
        Path to generated synced lyrics file
    """
    syncer = LyricsSynchronizer(whisper_model=whisper_model)
    return syncer.sync_to_file(audio_path, lyrics_path, output_format=output_format)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python lyrics_sync.py <audio_file> <lyrics.txt> [lrc|srt]")
        print("\nExample:")
        print("  python lyrics_sync.py song.mp3 lyrics.txt lrc")
        sys.exit(1)
    
    audio = sys.argv[1]
    lyrics = sys.argv[2]
    fmt = sys.argv[3] if len(sys.argv) > 3 else "lrc"
    
    output = sync_lyrics(audio, lyrics, fmt)
    print(f"Generated: {output}")
