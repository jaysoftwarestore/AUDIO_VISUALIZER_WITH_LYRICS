"""
Lyrics Overlay System
=====================
Handles lyrics display synced to audio for music videos.
Supports manual input, LRC files, and SRT files.
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from loguru import logger


@dataclass
class LyricLine:
    """Single line of lyrics with timing."""
    start_time: float  # seconds
    end_time: float    # seconds
    text: str


@dataclass 
class WordTiming:
    """Single word with precise timing."""
    word: str
    start: float  # seconds
    end: float    # seconds


@dataclass
class WordLyricLine:
    """Line of lyrics with word-level timing for karaoke."""
    start_time: float
    end_time: float
    text: str
    words: List[WordTiming]  # Word-by-word timing
    

class LyricsOverlay:
    """
    Renders lyrics on video frames.
    
    Supports:
    - LRC format (timed lyrics)
    - SRT format (subtitles)
    - Manual text (split by newlines, auto-timed)
    """
    
    def __init__(
        self,
        width: int = 1080,
        height: int = 1920,
        font_size: int = 48,
        font_color: Tuple[int, int, int] = (255, 255, 255),
        outline_color: Tuple[int, int, int] = (0, 0, 0),
        position: str = "bottom",  # "top", "center", "bottom"
        margin: int = 100,
        # Template options
        text_style: str = "simple",  # simple, minimal_glow, neon, graffiti, shadow_3d, karaoke
        background_theme: str = "none",  # none, gradient, noir, particles, clouds
        animation: str = "fade"  # fade, slide, scale, none
    ):
        self.width = width
        self.height = height
        self.font_size = font_size
        self.font_color = font_color
        self.outline_color = outline_color
        self.position = position
        self.margin = margin
        
        # Template settings
        self.text_style = text_style
        self.background_theme = background_theme
        self.animation = animation
        self._template = None  # Lazy loaded
        
        self.lyrics: List[LyricLine] = []
        self.word_lyrics: List[WordLyricLine] = []  # Word-level timing
        self._font = None
        
    def _get_font(self) -> ImageFont.FreeTypeFont:
        """Get or create font."""
        if self._font is None:
            try:
                # Try system fonts - prioritize fonts with Hindi/Devanagari support
                font_paths = [
                    "C:/Windows/Fonts/Nirmala.ttc",    # Windows Hindi/Devanagari
                    "C:/Windows/Fonts/NirmalaB.ttf",   # Nirmala Bold
                    "C:/Windows/Fonts/mangal.ttf",     # Mangal Hindi
                    "C:/Windows/Fonts/arialuni.ttf",   # Arial Unicode (multi-language)
                    "C:/Windows/Fonts/seguiemj.ttf",   # Segoe UI Emoji (backup)
                    "C:/Windows/Fonts/arialbd.ttf",    # Windows Bold
                    "C:/Windows/Fonts/arial.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",  # Linux Hindi
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
                    "/System/Library/Fonts/Kohinoor.ttc",  # Mac Hindi
                    "/System/Library/Fonts/Helvetica.ttc",  # Mac
                ]
                for path in font_paths:
                    if Path(path).exists():
                        self._font = ImageFont.truetype(path, self.font_size)
                        break
                        
                if self._font is None:
                    self._font = ImageFont.load_default()
            except Exception:
                self._font = ImageFont.load_default()
        return self._font
        
    def load_lrc(self, lrc_path: str) -> None:
        """Load lyrics from LRC file."""
        logger.info(f"Loading LRC: {lrc_path}")
        
        with open(lrc_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Parse LRC format: [mm:ss.xx]lyrics
        pattern = r'\[(\d+):(\d+)\.(\d+)\](.+?)(?=\[\d|$)'
        matches = re.findall(pattern, content, re.DOTALL)
        
        self.lyrics = []
        for i, (mins, secs, ms, text) in enumerate(matches):
            start = int(mins) * 60 + int(secs) + int(ms) / 100
            text = text.strip()
            
            if text:
                # End time is start of next line or +3 seconds
                if i + 1 < len(matches):
                    next_m, next_s, next_ms, _ = matches[i + 1]
                    end = int(next_m) * 60 + int(next_s) + int(next_ms) / 100
                else:
                    end = start + 3.0
                    
                self.lyrics.append(LyricLine(start, end, text))
                
        logger.info(f"Loaded {len(self.lyrics)} lyric lines")
        
    def load_srt(self, srt_path: str) -> None:
        """Load lyrics from SRT subtitle file."""
        logger.info(f"Loading SRT: {srt_path}")
        
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Parse SRT format
        pattern = r'(\d+)\s+(\d+):(\d+):(\d+),(\d+)\s+-->\s+(\d+):(\d+):(\d+),(\d+)\s+(.+?)(?=\n\n|\Z)'
        matches = re.findall(pattern, content, re.DOTALL)
        
        self.lyrics = []
        for match in matches:
            _, h1, m1, s1, ms1, h2, m2, s2, ms2, text = match
            start = int(h1) * 3600 + int(m1) * 60 + int(s1) + int(ms1) / 1000
            end = int(h2) * 3600 + int(m2) * 60 + int(s2) + int(ms2) / 1000
            text = text.replace('\n', ' ').strip()
            
            if text:
                self.lyrics.append(LyricLine(start, end, text))
                
        logger.info(f"Loaded {len(self.lyrics)} lyric lines")
        
    def load_text(self, text: str, duration: float, lines_per_screen: int = 2) -> None:
        """
        Load plain text lyrics and auto-time them.
        
        Args:
            text: Lyrics with each line on a new line
            duration: Total audio duration in seconds
            lines_per_screen: How many lines to show at once
        """
        lines = [l.strip() for l in text.strip().split('\n') if l.strip()]
        
        if not lines:
            return
            
        time_per_line = duration / len(lines)
        
        self.lyrics = []
        for i, line in enumerate(lines):
            start = i * time_per_line
            end = start + time_per_line
            self.lyrics.append(LyricLine(start, end, line))
            
        logger.info(f"Auto-timed {len(self.lyrics)} lines over {duration:.1f}s")
        
    def get_current_lyric(self, time: float) -> Optional[str]:
        """Get the lyric text at the given time."""
        for lyric in self.lyrics:
            if lyric.start_time <= time < lyric.end_time:
                return lyric.text
        return None
        
    def render_on_frame(self, frame: Image.Image, time: float) -> Image.Image:
        """
        Render lyrics onto a frame.
        
        Args:
            frame: PIL Image to render on
            time: Current time in seconds
            
        Returns:
            Frame with lyrics overlaid
        """
        # Find current lyric and its timing
        current_lyric = None
        for lyric in self.lyrics:
            if lyric.start_time <= time < lyric.end_time:
                current_lyric = lyric
                break
        
        if not current_lyric:
            return frame
        
        text = current_lyric.text
            
        # Use templates for styled text
        if self.text_style != "simple":
            try:
                from lyrics_templates import LyricsTemplates
                if self._template is None:
                    self._template = LyricsTemplates(
                        width=self.width,
                        height=self.height,
                        text_style=self.text_style,
                        background_theme="none",  # Background handled separately
                        font_size=self.font_size
                    )
                
                return self._template.render_text(
                    img=frame,
                    text=text,
                    time=time,
                    lyric_start=current_lyric.start_time,
                    lyric_end=current_lyric.end_time,
                    animation=self.animation
                )
            except ImportError:
                pass  # Fall back to simple rendering
            
        # Simple rendering (fallback)
        result = frame.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        # Calculate text size
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        # Calculate position
        x = (self.width - text_width) // 2
        
        if self.position == "top":
            y = self.margin
        elif self.position == "center":
            y = (self.height - text_height) // 2
        else:  # bottom
            y = self.height - text_height - self.margin
            
        # Draw outline (stroke effect)
        outline_width = 3
        for dx in range(-outline_width, outline_width + 1):
            for dy in range(-outline_width, outline_width + 1):
                if dx != 0 or dy != 0:
                    draw.text((x + dx, y + dy), text, font=font, fill=self.outline_color)
        
        # Draw main text
        draw.text((x, y), text, font=font, fill=self.font_color)
        
        return result
    
    def render_karaoke_frame(
        self, 
        frame: Image.Image, 
        time: float,
        highlight_color: Tuple[int, int, int] = (255, 255, 0),
        normal_color: Tuple[int, int, int] = (180, 180, 180)
    ) -> Image.Image:
        """
        Render lyrics with word-by-word karaoke highlight.
        Shows exact word being sung at current time.
        
        Args:
            frame: PIL Image to render on
            time: Current time in seconds
            highlight_color: Color for current/sung words
            normal_color: Color for upcoming words
        """
        if not self.word_lyrics:
            return self.render_on_frame(frame, time)
        
        # Find current line
        current_line = None
        for line in self.word_lyrics:
            if line.start_time <= time <= line.end_time:
                current_line = line
                break
        
        if not current_line:
            return frame
        
        result = frame.copy()
        draw = ImageDraw.Draw(result)
        font = self._get_font()
        
        # Calculate position
        bbox = draw.textbbox((0, 0), current_line.text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        base_x = (self.width - text_width) // 2
        
        if self.position == "top":
            y = self.margin
        elif self.position == "center":
            y = (self.height - text_height) // 2
        else:  # bottom
            y = self.height - text_height - self.margin
        
        # Draw each word with appropriate color
        current_x = base_x
        for word_timing in current_line.words:
            word = word_timing.word
            word_bbox = draw.textbbox((0, 0), word + " ", font=font)
            word_width = word_bbox[2] - word_bbox[0]
            
            # Determine if word is currently being sung
            if time >= word_timing.start:
                color = highlight_color
            else:
                color = normal_color
            
            # Draw outline
            outline_width = 2
            for dx in range(-outline_width, outline_width + 1):
                for dy in range(-outline_width, outline_width + 1):
                    if dx != 0 or dy != 0:
                        draw.text((current_x + dx, y + dy), word, font=font, fill=(0, 0, 0))
            
            # Draw word
            draw.text((current_x, y), word, font=font, fill=color)
            current_x += word_width
        
        return result
    
    def export_lrc(self, output_path: str) -> None:
        """
        Export lyrics to LRC format (editable timestamped lyrics).
        
        Args:
            output_path: Path to save the LRC file
        """
        lines = []
        for lyric in self.lyrics:
            minutes = int(lyric.start_time // 60)
            seconds = lyric.start_time % 60
            # LRC format: [mm:ss.xx]text
            lines.append(f"[{minutes:02d}:{seconds:05.2f}]{lyric.text}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        logger.info(f"Exported {len(self.lyrics)} lines to LRC: {output_path}")
    
    def export_srt(self, output_path: str) -> None:
        """
        Export lyrics to SRT format (subtitle file).
        
        Args:
            output_path: Path to save the SRT file
        """
        lines = []
        for i, lyric in enumerate(self.lyrics, 1):
            # SRT format: index, timestamp range, text
            start_h = int(lyric.start_time // 3600)
            start_m = int((lyric.start_time % 3600) // 60)
            start_s = lyric.start_time % 60
            
            end_h = int(lyric.end_time // 3600)
            end_m = int((lyric.end_time % 3600) // 60)
            end_s = lyric.end_time % 60
            
            lines.append(str(i))
            lines.append(f"{start_h:02d}:{start_m:02d}:{start_s:06.3f}".replace('.', ',') + 
                        f" --> " +
                        f"{end_h:02d}:{end_m:02d}:{end_s:06.3f}".replace('.', ','))
            lines.append(lyric.text)
            lines.append("")  # Empty line between entries
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))
        
        logger.info(f"Exported {len(self.lyrics)} lines to SRT: {output_path}")
    
    def export_json(self, output_path: str) -> None:
        """
        Export lyrics to JSON format (for editing and re-importing).
        
        Args:
            output_path: Path to save the JSON file
        """
        import json
        
        data = {
            "lyrics": [
                {
                    "start": lyric.start_time,
                    "end": lyric.end_time,
                    "text": lyric.text
                }
                for lyric in self.lyrics
            ]
        }
        
        # Include word-level timing if available
        if self.word_lyrics:
            data["word_lyrics"] = [
                {
                    "start": wl.start_time,
                    "end": wl.end_time,
                    "text": wl.text,
                    "words": [
                        {"word": w.word, "start": w.start, "end": w.end}
                        for w in wl.words
                    ]
                }
                for wl in self.word_lyrics
            ]
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Exported lyrics to JSON: {output_path}")


def parse_lyrics_file(path: str) -> LyricsOverlay:
    """Auto-detect and parse lyrics file."""
    overlay = LyricsOverlay()
    
    path_obj = Path(path)
    ext = path_obj.suffix.lower()
    
    if ext == '.lrc':
        overlay.load_lrc(path)
    elif ext == '.srt':
        overlay.load_srt(path)
    else:
        # Try to read as plain text
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
        overlay.load_text(text, 60)  # Default 60s
        
    return overlay


def auto_transcribe_lyrics(
    audio_path: str,
    width: int = 1080,
    height: int = 1920,
    model_size: str = "base"
) -> LyricsOverlay:
    """
    Automatically transcribe audio and create synced lyrics overlay.
    Uses OpenAI Whisper for speech-to-text with timestamps.
    
    Args:
        audio_path: Path to audio file
        width: Video width
        height: Video height  
        model_size: Whisper model size (tiny, base, small, medium, large)
        
    Returns:
        LyricsOverlay with auto-synced lyrics
    """
    logger.info(f"Auto-transcribing lyrics from: {audio_path}")
    
    try:
        import whisper
    except ImportError:
        logger.warning("Whisper not installed. Install with: pip install openai-whisper")
        logger.info("Falling back to empty lyrics overlay")
        return LyricsOverlay(width=width, height=height)
    
    try:
        # Load Whisper model
        logger.info(f"Loading Whisper model: {model_size}")
        model = whisper.load_model(model_size)
        
        # Transcribe with word timestamps
        logger.info("Transcribing audio...")
        result = model.transcribe(
            audio_path,
            word_timestamps=True,
            language=None,  # Auto-detect language
            verbose=False
        )
        
        # Create lyrics overlay
        overlay = LyricsOverlay(
            width=width,
            height=height,
            font_size=56,
            position="bottom"
        )
        
        # Extract segments with timing - split into smaller lines (5-7 words max)
        MAX_WORDS_PER_LINE = 6
        
        if "segments" in result:
            for segment in result["segments"]:
                # Use word-level timestamps if available
                if "words" in segment and segment["words"]:
                    words = segment["words"]
                    
                    # Split into smaller chunks
                    for i in range(0, len(words), MAX_WORDS_PER_LINE):
                        chunk = words[i:i + MAX_WORDS_PER_LINE]
                        if chunk:
                            start = chunk[0].get("start", segment["start"])
                            end = chunk[-1].get("end", segment["end"])
                            text = " ".join(w.get("word", "").strip() for w in chunk).strip()
                            
                            if text:
                                overlay.lyrics.append(LyricLine(start, end, text))
                                
                                # Also store word timing for karaoke
                                word_timings = [
                                    WordTiming(
                                        word=w.get("word", "").strip(),
                                        start=w.get("start", start),
                                        end=w.get("end", end)
                                    )
                                    for w in chunk if w.get("word", "").strip()
                                ]
                                overlay.word_lyrics.append(WordLyricLine(start, end, text, word_timings))
                else:
                    # Fall back to segment-level - split by word count
                    text = segment["text"].strip()
                    words = text.split()
                    seg_start = segment["start"]
                    seg_end = segment["end"]
                    duration_per_word = (seg_end - seg_start) / max(len(words), 1)
                    
                    for i in range(0, len(words), MAX_WORDS_PER_LINE):
                        chunk = words[i:i + MAX_WORDS_PER_LINE]
                        if chunk:
                            start = seg_start + i * duration_per_word
                            end = start + len(chunk) * duration_per_word
                            line_text = " ".join(chunk)
                            
                            if line_text:
                                overlay.lyrics.append(LyricLine(start, end, line_text))
        
        logger.info(f"Auto-transcribed {len(overlay.lyrics)} lines with word timing")
        return overlay
        
    except Exception as e:
        logger.error(f"Auto-transcription failed: {e}")
        return LyricsOverlay(width=width, height=height)


def match_lyrics_to_audio(
    lyrics_text: str,
    audio_path: str,
    width: int = 1080,
    height: int = 1920
) -> LyricsOverlay:
    """
    Match provided lyrics text to audio using Whisper alignment.
    This provides more accurate timing than simple division.
    
    Args:
        lyrics_text: Plain text lyrics (one line per row)
        audio_path: Path to audio file
        width: Video width
        height: Video height
        
    Returns:
        LyricsOverlay with matched timing
    """
    logger.info("Matching lyrics to audio using Whisper (word-level)...")
    
    try:
        import whisper
    except ImportError:
        logger.warning("Whisper not installed, using simple timing")
        overlay = LyricsOverlay(width=width, height=height)
        import librosa
        duration = librosa.get_duration(path=audio_path)
        overlay.load_text(lyrics_text, duration)
        return overlay
    
    try:
        # Transcribe with word-level timestamps
        model = whisper.load_model("base")
        result = model.transcribe(audio_path, word_timestamps=True, verbose=False)
        
        segments = result.get("segments", [])
        
        # Extract ALL words with timing from transcription
        all_words = []
        for seg in segments:
            for word_data in seg.get("words", []):
                word_text = word_data.get("word", "").strip()
                if word_text:
                    all_words.append(WordTiming(
                        word=word_text,
                        start=word_data.get("start", 0),
                        end=word_data.get("end", 0)
                    ))
        
        logger.info(f"Extracted {len(all_words)} words with timestamps from audio")
        
        overlay = LyricsOverlay(width=width, height=height, font_size=56)
        overlay.word_lyrics = []  # Store word-level lyrics
        
        if not lyrics_text or not lyrics_text.strip():
            # No user lyrics - use transcribed text with word timing
            for seg in segments:
                words = []
                for word_data in seg.get("words", []):
                    word_text = word_data.get("word", "").strip()
                    if word_text:
                        words.append(WordTiming(
                            word=word_text,
                            start=word_data.get("start", 0),
                            end=word_data.get("end", 0)
                        ))
                
                if words:
                    line = WordLyricLine(
                        start_time=seg.get("start", 0),
                        end_time=seg.get("end", 0),
                        text=seg.get("text", "").strip(),
                        words=words
                    )
                    overlay.word_lyrics.append(line)
                    overlay.lyrics.append(LyricLine(line.start_time, line.end_time, line.text))
            
            logger.info(f"Auto-transcribed {len(overlay.word_lyrics)} lines with word timing")
            return overlay
        
        # User provided lyrics - match to transcribed timing
        user_lines = [l.strip() for l in lyrics_text.strip().split('\n') if l.strip()]
        
        if not user_lines:
            return overlay
            
        if not all_words:
            # No words detected - use simple timing
            import librosa
            duration = librosa.get_duration(path=audio_path)
            overlay.load_text(lyrics_text, duration)
            return overlay
        
        # Distribute transcribed words across user lines
        words_per_line = len(all_words) / len(user_lines)
        
        for i, user_line in enumerate(user_lines):
            # Get user words
            user_words = user_line.split()
            
            # Find matching word range from transcription
            start_word_idx = int(i * words_per_line)
            end_word_idx = int((i + 1) * words_per_line)
            end_word_idx = min(end_word_idx, len(all_words))
            
            if start_word_idx >= len(all_words):
                # No more transcribed words, use simple timing
                import librosa
                duration = librosa.get_duration(path=audio_path)
                remaining_lines = len(user_lines) - i
                time_per_line = (duration - all_words[-1].end) / remaining_lines if remaining_lines > 0 else 3
                
                start_time = all_words[-1].end + (i - len(overlay.lyrics)) * time_per_line
                end_time = start_time + time_per_line
            else:
                start_time = all_words[start_word_idx].start
                end_time = all_words[min(end_word_idx - 1, len(all_words) - 1)].end
            
            # Create word timing for each user word
            word_duration = (end_time - start_time) / len(user_words) if user_words else 1
            words = []
            for j, word in enumerate(user_words):
                words.append(WordTiming(
                    word=word,
                    start=start_time + j * word_duration,
                    end=start_time + (j + 1) * word_duration
                ))
            
            line = WordLyricLine(
                start_time=start_time,
                end_time=end_time,
                text=user_line,
                words=words
            )
            overlay.word_lyrics.append(line)
            overlay.lyrics.append(LyricLine(start_time, end_time, user_line))
        
        logger.info(f"Matched {len(overlay.word_lyrics)} lines with word-level timing")
        return overlay
        
    except Exception as e:
        logger.error(f"Lyrics matching failed: {e}")
        overlay = LyricsOverlay(width=width, height=height)
        import librosa
        duration = librosa.get_duration(path=audio_path)
        overlay.load_text(lyrics_text, duration)
        return overlay


if __name__ == "__main__":
    print("Lyrics Overlay System")
    print("Supports: LRC, SRT, TXT, Auto-transcribe (Whisper)")

