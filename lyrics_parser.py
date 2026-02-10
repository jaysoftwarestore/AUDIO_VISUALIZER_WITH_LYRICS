"""
Lyrics Parser - Support for TXT, SRT, LRC formats
==================================================
Parses external lyrics files with or without timing information.
"""

import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class LyricLine:
    """A single line of lyrics with optional timing."""
    text: str
    start_time: Optional[float] = None  # seconds
    end_time: Optional[float] = None    # seconds


def parse_lyrics_file(file_path: str) -> List[LyricLine]:
    """
    Parse lyrics from file based on extension.
    
    Supports:
    - .txt: Plain text (no timing)
    - .srt: SubRip subtitle format (with timing)
    - .lrc: LRC lyric format (with timing)
    
    Returns list of LyricLine objects.
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Lyrics file not found: {file_path}")
    
    ext = path.suffix.lower()
    content = path.read_text(encoding='utf-8')
    
    if ext == '.txt':
        return parse_txt(content)
    elif ext == '.srt':
        return parse_srt(content)
    elif ext == '.lrc':
        return parse_lrc(content)
    else:
        # Try to auto-detect format
        if '-->' in content:
            return parse_srt(content)
        elif re.search(r'\[\d{2}:\d{2}', content):
            return parse_lrc(content)
        else:
            return parse_txt(content)


def parse_txt(content: str) -> List[LyricLine]:
    """Parse plain text lyrics (no timing)."""
    lines = []
    for line in content.strip().split('\n'):
        text = line.strip()
        if text:
            lines.append(LyricLine(text=text))
    return lines


def parse_srt(content: str) -> List[LyricLine]:
    """
    Parse SRT subtitle format.
    
    Format:
    1
    00:00:01,000 --> 00:00:04,000
    First line of lyrics
    
    2
    00:00:05,000 --> 00:00:08,000
    Second line
    """
    lines = []
    # Split by double newlines (subtitle blocks)
    blocks = re.split(r'\n\s*\n', content.strip())
    
    for block in blocks:
        block_lines = block.strip().split('\n')
        if len(block_lines) < 2:
            continue
        
        # Find timing line (contains -->)
        timing_line = None
        text_lines = []
        
        for line in block_lines:
            if '-->' in line:
                timing_line = line
            elif not line.strip().isdigit():  # Skip subtitle numbers
                text_lines.append(line.strip())
        
        if timing_line and text_lines:
            start, end = parse_srt_timing(timing_line)
            text = ' '.join(text_lines)
            lines.append(LyricLine(text=text, start_time=start, end_time=end))
    
    return lines


def parse_srt_timing(timing_line: str) -> Tuple[float, float]:
    """Parse SRT timing line: 00:00:01,000 --> 00:00:04,000"""
    pattern = r'(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})'
    match = re.search(pattern, timing_line)
    
    if match:
        h1, m1, s1, ms1, h2, m2, s2, ms2 = match.groups()
        start = int(h1) * 3600 + int(m1) * 60 + int(s1) + int(ms1) / 1000
        end = int(h2) * 3600 + int(m2) * 60 + int(s2) + int(ms2) / 1000
        return start, end
    
    return 0.0, 0.0


def parse_lrc(content: str) -> List[LyricLine]:
    """
    Parse LRC lyric format.
    
    Format:
    [00:12.00]First line
    [00:17.20]Second line
    
    Also supports enhanced LRC with end times:
    [00:12.00-00:17.00]First line
    """
    lines = []
    
    # Match [mm:ss.xx] or [mm:ss.xx-mm:ss.xx] patterns
    pattern = r'\[(\d{2}):(\d{2})\.(\d{2,3})(?:-(\d{2}):(\d{2})\.(\d{2,3}))?\](.+?)(?=\[|$)'
    
    for match in re.finditer(pattern, content, re.DOTALL):
        m1, s1, ms1, m2, s2, ms2, text = match.groups()
        
        start = int(m1) * 60 + int(s1) + int(ms1) / (100 if len(ms1) == 2 else 1000)
        
        if m2 and s2 and ms2:
            end = int(m2) * 60 + int(s2) + int(ms2) / (100 if len(ms2) == 2 else 1000)
        else:
            end = None
        
        text = text.strip()
        if text:
            lines.append(LyricLine(text=text, start_time=start, end_time=end))
    
    # If no matches found, try simpler pattern
    if not lines:
        simple_pattern = r'\[(\d{2}):(\d{2})\.(\d{2,3})\](.+)'
        for line in content.split('\n'):
            match = re.match(simple_pattern, line.strip())
            if match:
                m, s, ms, text = match.groups()
                start = int(m) * 60 + int(s) + int(ms) / (100 if len(ms) == 2 else 1000)
                lines.append(LyricLine(text=text.strip(), start_time=start))
    
    # CRITICAL: Sort by start_time to handle out-of-order LRC files
    lines.sort(key=lambda l: l.start_time if l.start_time is not None else 0)
    
    # Compute end_time from next line's start_time if not set
    for i in range(len(lines)):
        if lines[i].end_time is None:
            if i + 1 < len(lines) and lines[i + 1].start_time is not None:
                lines[i].end_time = lines[i + 1].start_time
            elif lines[i].start_time is not None:
                # Last line: assume 5 seconds duration
                lines[i].end_time = lines[i].start_time + 5.0
    
    return lines


def get_lyrics_for_timerange(
    lyrics: List[LyricLine],
    start_time: float,
    end_time: float
) -> Dict:
    """
    Get lyrics that fall within a time range.
    
    Returns:
        Dict with 'text' and 'word_timings' keys
    """
    if not lyrics:
        return {"text": "", "word_timings": []}
    
    # Check if lyrics have timing
    has_timing = any(line.start_time is not None for line in lyrics)
    
    if not has_timing:
        # No timing — distribute lyrics evenly across chunks
        # Calculate which portion of total lyrics this chunk represents
        total_lines = len(lyrics)
        if total_lines == 0:
            return {"text": "", "word_timings": [], "has_timing": False}
        
        return {
            "text": " ".join(line.text for line in lyrics),
            "word_timings": [],
            "has_timing": False
        }
    
    # With timing - filter to range
    matching_lines = []
    word_timings = []
    
    for line in lyrics:
        line_start = line.start_time or 0
        line_end = line.end_time or (line_start + 5)  # Default 5s if no end
        
        # Check if line overlaps with chunk time range
        # A line overlaps if it starts before the chunk ends AND ends after the chunk starts
        if line_start < end_time and line_end > start_time:
            matching_lines.append(line.text)
            word_timings.append({
                "text": line.text,
                "start": round(max(line_start - start_time, 0), 3),
                "end": round(min(line_end - start_time, end_time - start_time), 3)
            })
    
    return {
        "text": " ".join(matching_lines),
        "word_timings": word_timings,
        "has_timing": True
    }


def format_lyrics_preview(lyrics: List[LyricLine], max_lines: int = 5) -> str:
    """Format lyrics for preview display."""
    if not lyrics:
        return "No lyrics"
    
    preview_lines = []
    for i, line in enumerate(lyrics[:max_lines]):
        if line.start_time is not None:
            time_str = f"[{int(line.start_time // 60):02d}:{line.start_time % 60:05.2f}]"
            preview_lines.append(f"{time_str} {line.text}")
        else:
            preview_lines.append(line.text)
    
    if len(lyrics) > max_lines:
        preview_lines.append(f"... ({len(lyrics) - max_lines} more lines)")
    
    return "\n".join(preview_lines)


if __name__ == "__main__":
    # Test examples
    print("=== TXT Test ===")
    txt_content = """
    First verse line
    Second line
    Chorus here
    """
    print(parse_txt(txt_content))
    
    print("\n=== SRT Test ===")
    srt_content = """
1
00:00:01,000 --> 00:00:04,000
Hello world

2
00:00:05,000 --> 00:00:08,000
Second line here
    """
    print(parse_srt(srt_content))
    
    print("\n=== LRC Test ===")
    lrc_content = """
[00:12.00]First line of lyrics
[00:17.20]Second line here
[00:25.50]Third line
    """
    print(parse_lrc(lrc_content))
