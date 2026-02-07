"""
Compositor - FFmpeg-Powered Video Assembly Engine
==================================================
Stitches frames into video and muxes original audio.

Features:
- Frame sequence to video conversion
- High-quality audio muxing
- Configurable codecs and quality settings
- Progress tracking
- Post-processing effects
"""

import subprocess
import shutil
from pathlib import Path
from typing import List, Optional, Union
from loguru import logger

try:
    import ffmpeg
    FFMPEG_PYTHON_AVAILABLE = True
except ImportError:
    FFMPEG_PYTHON_AVAILABLE = False
    logger.warning("ffmpeg-python not installed. Using subprocess fallback.")

from config import PipelineConfig, config as default_config


class Compositor:
    """
    FFmpeg-powered video assembly and compositing.
    
    Combines generated frames with original audio into final video.
    
    Usage:
        compositor = Compositor(fps=30)
        output_path = compositor.compose(
            frames_dir="temp/frames",
            audio_path="song.mp3",
            output_path="output.mp4"
        )
    """
    
    def __init__(
        self,
        fps: int = 30,
        config: Optional[PipelineConfig] = None
    ):
        """
        Initialize Compositor.
        
        Args:
            fps: Frames per second for output video
            config: Pipeline configuration
        """
        self.fps = fps
        self.config = config or default_config
        self.output_cfg = self.config.output
        
        # Verify FFmpeg is available
        self._ffmpeg_path = self._find_ffmpeg()
        if self._ffmpeg_path is None:
            raise RuntimeError(
                "FFmpeg not found. Please install FFmpeg and ensure it's in PATH.\n"
                "Download from: https://ffmpeg.org/download.html"
            )
        logger.info(f"FFmpeg found at: {self._ffmpeg_path}")
    
    def _find_ffmpeg(self) -> Optional[str]:
        """Find FFmpeg executable."""
        ffmpeg_path = shutil.which("ffmpeg")
        if ffmpeg_path:
            return ffmpeg_path
        
        # Check common installation paths on Windows
        common_paths = [
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
        ]
        
        for path in common_paths:
            if Path(path).exists():
                return path
        
        return None
    
    def compose(
        self,
        frames_dir: Union[str, Path],
        audio_path: Union[str, Path],
        output_path: Union[str, Path],
        frame_pattern: str = "frame_%06d.png"
    ) -> Path:
        """
        Compose video from frames and audio.
        
        Args:
            frames_dir: Directory containing frame images
            audio_path: Path to audio file
            output_path: Path for output video
            frame_pattern: Frame filename pattern (default: frame_%06d.png)
            
        Returns:
            Path to output video
        """
        frames_dir = Path(frames_dir)
        audio_path = Path(audio_path)
        output_path = Path(output_path)
        
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if not frames_dir.exists():
            raise FileNotFoundError(f"Frames directory not found: {frames_dir}")
        
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        # Count frames
        frame_count = len(list(frames_dir.glob("frame_*.png")))
        logger.info(f"Composing {frame_count} frames with audio")
        
        # Always use subprocess fallback - more reliable on Windows
        return self._compose_with_subprocess(
            frames_dir, audio_path, output_path, frame_pattern
        )
    
    def _compose_with_ffmpeg_python(
        self,
        frames_dir: Path,
        audio_path: Path,
        output_path: Path,
        frame_pattern: str
    ) -> Path:
        """Compose using ffmpeg-python library."""
        logger.info("Composing with ffmpeg-python...")
        
        input_pattern = str(frames_dir / frame_pattern)
        
        # Create video stream from frames
        video_stream = ffmpeg.input(
            input_pattern,
            framerate=self.fps,
            pattern_type='sequence'
        )
        
        # Create audio stream
        audio_stream = ffmpeg.input(str(audio_path))
        
        # Combine and output
        output = ffmpeg.output(
            video_stream,
            audio_stream,
            str(output_path),
            vcodec=self.output_cfg.video_codec,
            acodec=self.output_cfg.audio_codec,
            video_bitrate=self.output_cfg.video_bitrate,
            audio_bitrate=self.output_cfg.audio_bitrate,
            pix_fmt=self.output_cfg.pixel_format,
            crf=self.output_cfg.crf,
            shortest=None,  # End when shorter stream ends
            **{'preset': 'medium'}
        )
        
        # Run with overwrite
        try:
            ffmpeg.run(output, overwrite_output=True, capture_stderr=True)
        except ffmpeg.Error as e:
            logger.error(f"FFmpeg error: {e.stderr.decode()}")
            raise
        
        logger.info(f"Video composed: {output_path}")
        return output_path
    
    def _compose_with_subprocess(
        self,
        frames_dir: Path,
        audio_path: Path,
        output_path: Path,
        frame_pattern: str
    ) -> Path:
        """Compose using subprocess (fallback)."""
        logger.info("Composing with subprocess...")
        
        input_pattern = str(frames_dir / frame_pattern)
        
        cmd = [
            self._ffmpeg_path,
            '-y',  # Overwrite output
            '-framerate', str(self.fps),
            '-i', input_pattern,
            '-i', str(audio_path),
            '-c:v', self.output_cfg.video_codec,
            '-c:a', self.output_cfg.audio_codec,
            '-b:v', self.output_cfg.video_bitrate,
            '-b:a', self.output_cfg.audio_bitrate,
            '-pix_fmt', self.output_cfg.pixel_format,
            '-crf', str(self.output_cfg.crf),
            '-preset', 'medium',
            '-shortest',  # End when shorter stream ends
            '-movflags', '+faststart',  # Web optimization
            str(output_path)
        ]
        
        logger.debug(f"Running: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr}")
            raise RuntimeError(f"FFmpeg failed: {result.stderr}")
        
        logger.info(f"Video composed: {output_path}")
        return output_path
    
    def stitch_frames_only(
        self,
        frames_dir: Union[str, Path],
        output_path: Union[str, Path],
        frame_pattern: str = "frame_%06d.png"
    ) -> Path:
        """
        Create video from frames without audio.
        
        Args:
            frames_dir: Directory containing frame images
            output_path: Path for output video
            frame_pattern: Frame filename pattern
            
        Returns:
            Path to output video
        """
        frames_dir = Path(frames_dir)
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        input_pattern = str(frames_dir / frame_pattern)
        
        cmd = [
            self._ffmpeg_path,
            '-y',
            '-framerate', str(self.fps),
            '-i', input_pattern,
            '-c:v', self.output_cfg.video_codec,
            '-b:v', self.output_cfg.video_bitrate,
            '-pix_fmt', self.output_cfg.pixel_format,
            '-crf', str(self.output_cfg.crf),
            '-preset', 'medium',
            str(output_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {result.stderr}")
        
        return output_path
    
    def add_audio_to_video(
        self,
        video_path: Union[str, Path],
        audio_path: Union[str, Path],
        output_path: Union[str, Path]
    ) -> Path:
        """
        Add or replace audio track in video.
        
        Args:
            video_path: Input video path
            audio_path: Audio track path
            output_path: Output video path
            
        Returns:
            Path to output video
        """
        video_path = Path(video_path)
        audio_path = Path(audio_path)
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        cmd = [
            self._ffmpeg_path,
            '-y',
            '-i', str(video_path),
            '-i', str(audio_path),
            '-c:v', 'copy',  # Copy video stream
            '-c:a', self.output_cfg.audio_codec,
            '-b:a', self.output_cfg.audio_bitrate,
            '-shortest',
            '-map', '0:v:0',
            '-map', '1:a:0',
            str(output_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {result.stderr}")
        
        return output_path
    
    def get_video_info(self, video_path: Union[str, Path]) -> dict:
        """Get video file information."""
        video_path = Path(video_path)
        
        # Try to find ffprobe in same directory as ffmpeg
        ffprobe_path = self._ffmpeg_path.replace('ffmpeg.EXE', 'ffprobe.EXE')
        ffprobe_path = ffprobe_path.replace('ffmpeg.exe', 'ffprobe.exe')
        ffprobe_path = ffprobe_path.replace('ffmpeg', 'ffprobe')
        
        # If ffprobe doesn't exist, skip video info
        if not Path(ffprobe_path).exists():
            return {}
        
        cmd = [
            ffprobe_path,
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            str(video_path)
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                return {}
            
            import json
            return json.loads(result.stdout)
        except Exception:
            return {}
    
    def create_preview(
        self,
        video_path: Union[str, Path],
        output_path: Union[str, Path],
        max_duration: float = 10.0
    ) -> Path:
        """
        Create a short preview clip.
        
        Args:
            video_path: Source video path
            output_path: Preview output path
            max_duration: Maximum preview duration in seconds
            
        Returns:
            Path to preview video
        """
        video_path = Path(video_path)
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        cmd = [
            self._ffmpeg_path,
            '-y',
            '-i', str(video_path),
            '-t', str(max_duration),
            '-c', 'copy',
            str(output_path)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {result.stderr}")
        
        return output_path


def cleanup_temp_frames(frames_dir: Union[str, Path]) -> int:
    """
    Delete temporary frame files.
    
    Args:
        frames_dir: Directory containing temporary frames
        
    Returns:
        Number of files deleted
    """
    frames_dir = Path(frames_dir)
    
    if not frames_dir.exists():
        return 0
    
    count = 0
    for frame_file in frames_dir.glob("frame_*.png"):
        frame_file.unlink()
        count += 1
    
    logger.info(f"Cleaned up {count} temporary frames")
    return count


# CLI test
if __name__ == "__main__":
    print("Testing Compositor...")
    
    try:
        compositor = Compositor(fps=30)
        print(f"FFmpeg path: {compositor._ffmpeg_path}")
        print("Compositor initialized successfully!")
        
    except Exception as e:
        print(f"Error: {e}")
