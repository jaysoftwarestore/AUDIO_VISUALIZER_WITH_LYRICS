"""
Audio-to-Visual Pipeline - Main Orchestrator
=============================================
CLI entry point for generating Hollywood-level reactive videos from audio.

Usage:
    python main.py --audio song.mp3 --prompt "cosmic nebula art" --output video.mp4
    python main.py --audio song.mp3 --duration 30  # Process only first 30 seconds
"""

import sys
import shutil
import gc
from pathlib import Path
from datetime import datetime
from typing import Optional
import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.panel import Panel
from loguru import logger

from config import PipelineConfig, config
from audio_reactor import AudioReactor
from compositor import Compositor, cleanup_temp_frames

# Optional import for visual engine (requires torch)
try:
    from visual_engine import VisualEngine, DIFFUSERS_AVAILABLE
except ImportError:
    VisualEngine = None
    DIFFUSERS_AVAILABLE = False

# CLI setup
app = typer.Typer(
    name="audio-to-visual",
    help="Generate Hollywood-level reactive videos from audio using AI"
)
console = Console()


def setup_logging(verbose: bool = False) -> None:
    """Configure logging."""
    logger.remove()
    level = "DEBUG" if verbose else "INFO"
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{message}</cyan>",
        level=level
    )


def print_banner() -> None:
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║           🎵 AUDIO-TO-VISUAL PIPELINE 🎬                      ║
    ║       Hollywood-Level AI Video Generation                     ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    console.print(Panel(banner, style="bold blue"))


@app.command()
def generate(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file (MP3, WAV, FLAC)",
        exists=True
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output video path (default: outputs/<audio_name>_<timestamp>.mp4)"
    ),
    prompt: str = typer.Option(
        "abstract cosmic art, vibrant nebula colors, flowing energy, cinematic lighting, 8k quality",
        "--prompt", "-p",
        help="Text prompt for visual generation"
    ),
    negative_prompt: str = typer.Option(
        "blurry, low quality, distorted, text, watermark, signature, ugly, deformed",
        "--negative-prompt", "-np",
        help="Negative prompt to avoid unwanted elements"
    ),
    fps: int = typer.Option(
        30,
        "--fps", "-f",
        help="Frames per second (24 or 30 recommended)"
    ),
    resolution: str = typer.Option(
        "512x512",
        "--resolution", "-r",
        help="Output resolution (e.g., 512x512, 768x768)"
    ),
    duration: Optional[float] = typer.Option(
        None,
        "--duration", "-d",
        help="Limit processing to first N seconds of audio"
    ),
    seed: int = typer.Option(
        42,
        "--seed", "-s",
        help="Random seed for reproducibility"
    ),
    strength: float = typer.Option(
        0.6,
        "--strength",
        help="Img2Img strength (0.0-1.0, higher = more change per frame)"
    ),
    steps: int = typer.Option(
        30,
        "--steps",
        help="Number of diffusion steps per frame"
    ),
    guidance: float = typer.Option(
        7.5,
        "--guidance", "-g",
        help="Classifier-free guidance scale"
    ),
    keep_frames: bool = typer.Option(
        False,
        "--keep-frames",
        help="Keep temporary frame files after compositing"
    ),
    export_keyframes: bool = typer.Option(
        True,
        "--export-keyframes",
        help="Save audio analysis keyframes to JSON"
    ),
    frame_skip: int = typer.Option(
        3,
        "--frame-skip", "-fs",
        help="Generate every Nth frame (3=fast, 1=quality). Higher=faster"
    ),
    fast_steps: int = typer.Option(
        8,
        "--fast-steps",
        help="Inference steps in fast mode (8=fast, 15=quality)"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Enable verbose logging"
    ),
    cpu_only: bool = typer.Option(
        False,
        "--cpu",
        help="Force CPU-only mode (much slower)"
    )
) -> None:
    """
    Generate an AI-reactive video from audio.
    
    This pipeline:
    1. Analyzes audio for BPM, beats, frequency bands, harmony
    2. Generates AI frames using Stable Diffusion with Img2Img feedback
    3. Applies audio-reactive transformations (zoom, rotation, color)
    4. Composes final video with original audio
    """
    setup_logging(verbose)
    print_banner()
    
    # Validate inputs
    if not audio.exists():
        console.print(f"[red]Error: Audio file not found: {audio}[/red]")
        raise typer.Exit(1)
    
    # Parse resolution
    try:
        width, height = map(int, resolution.lower().split('x'))
    except ValueError:
        console.print(f"[red]Error: Invalid resolution format. Use WIDTHxHEIGHT (e.g., 512x512)[/red]")
        raise typer.Exit(1)
    
    # Setup output path
    if output is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = Path(f"outputs/{audio.stem}_{timestamp}.mp4")
    
    output.parent.mkdir(parents=True, exist_ok=True)
    
    # Update config
    config.visual.resolution = (width, height)
    config.visual.strength = strength
    config.visual.num_inference_steps = steps
    config.visual.guidance_scale = guidance
    config.output.fps = fps
    config.setup_directories()
    
    # Create temp directory for this run
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_frames_dir = config.temp_dir / f"frames_{run_id}"
    temp_frames_dir.mkdir(parents=True, exist_ok=True)
    
    console.print(f"\n[bold cyan]Configuration:[/bold cyan]")
    console.print(f"  Audio: {audio}")
    console.print(f"  Output: {output}")
    console.print(f"  Resolution: {width}x{height}")
    console.print(f"  FPS: {fps}")
    console.print(f"  [yellow]Frame Skip: {frame_skip}x (generate every {frame_skip}th frame)[/yellow]")
    console.print(f"  [yellow]Fast Steps: {fast_steps} (lower=faster)[/yellow]")
    console.print(f"  Prompt: {prompt[:50]}...")
    console.print()
    
    try:
        # ═══════════════════════════════════════════════════════════════
        # PHASE 1: Audio Analysis
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 1: Audio Analysis[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Analyzing audio...", total=None)
            
            reactor = AudioReactor(str(audio), fps=fps, config=config)
            keyframes = reactor.analyze()
            
            # Limit duration if specified
            if duration is not None:
                max_frames = int(duration * fps)
                keyframes = keyframes[:max_frames]
                console.print(f"  [yellow]Limited to {duration}s ({len(keyframes)} frames)[/yellow]")
            
            progress.update(task, completed=True)
        
        # Print analysis summary
        summary = reactor.get_summary()
        console.print(f"\n  [green]✓ Audio analyzed:[/green]")
        console.print(f"    Duration: {summary['duration_seconds']:.1f}s")
        console.print(f"    BPM: {summary['bpm']:.1f}")
        console.print(f"    Beats detected: {summary['beat_count']}")
        console.print(f"    Frames to generate: {len(keyframes)}")
        
        # Export keyframes if requested
        if export_keyframes:
            keyframes_path = output.with_suffix('.json')
            reactor.export_keyframes(keyframes_path)
            console.print(f"    Keyframes saved: {keyframes_path}")
        
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: Visual Generation
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 2: Visual Generation[/bold]", style="blue"))
        
        if not DIFFUSERS_AVAILABLE:
            console.print("[red]Error: Diffusers not installed. Cannot generate AI frames.[/red]")
            raise typer.Exit(1)
        
        # Initialize visual engine
        console.print("  Initializing Stable Diffusion...")
        device = "cpu" if cpu_only else None
        
        visual_engine = VisualEngine(config)
        visual_engine.initialize_model(device=device, seed=seed)
        
        console.print(f"  [green]✓ Model loaded on {visual_engine._device}[/green]")
        console.print()
        
        # Generate frames
        console.print("  Generating frames (this may take a while)...")
        console.print(f"  [dim]Temp directory: {temp_frames_dir}[/dim]")
        console.print()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            # Calculate actual AI frames needed
            ai_frames_needed = (len(keyframes) // frame_skip) + 1
            gen_task = progress.add_task("Generating AI frames...", total=ai_frames_needed)
            
            def update_progress(current: int, total: int):
                progress.update(gen_task, completed=current)
            
            frame_paths = visual_engine.generate_sequence_fast(
                keyframes=keyframes,
                prompt=prompt,
                negative_prompt=negative_prompt,
                output_dir=temp_frames_dir,
                frame_skip=frame_skip,
                steps=fast_steps,
                progress_callback=update_progress
            )
        
        console.print(f"\n  [green]✓ Generated {len(frame_paths)} frames[/green]")
        
        # Cleanup visual engine to free VRAM
        visual_engine.cleanup()
        gc.collect()
        
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # PHASE 3: Video Compositing
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 3: Video Compositing[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Compositing video...", total=None)
            
            compositor = Compositor(fps=fps, config=config)
            final_video = compositor.compose(
                frames_dir=temp_frames_dir,
                audio_path=audio,
                output_path=output
            )
            
            progress.update(task, completed=True)
        
        console.print(f"\n  [green]✓ Video composed: {final_video}[/green]")
        
        # Get video info
        video_info = compositor.get_video_info(final_video)
        if video_info and 'format' in video_info:
            size_mb = float(video_info['format'].get('size', 0)) / (1024 * 1024)
            console.print(f"    Size: {size_mb:.1f} MB")
        
        # Cleanup temp frames
        if not keep_frames:
            cleanup_temp_frames(temp_frames_dir)
            shutil.rmtree(temp_frames_dir, ignore_errors=True)
            console.print("    Temporary frames cleaned up")
        else:
            console.print(f"    Frames kept at: {temp_frames_dir}")
        
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # Complete
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel(
            f"[bold green]✓ Video generation complete![/bold green]\n\n"
            f"Output: {final_video}",
            style="green"
        ))
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Generation cancelled by user[/yellow]")
        cleanup_temp_frames(temp_frames_dir)
        raise typer.Exit(0)
        
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("Pipeline failed")
        raise typer.Exit(1)


@app.command()
def generate_v3(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file",
        exists=True
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output video path"
    ),
    prompt: str = typer.Option(
        "cinematic visuals, dynamic energy, vibrant colors",
        "--prompt", "-p",
        help="Base prompt (will be enhanced per section)"
    ),
    duration: Optional[float] = typer.Option(
        None,
        "--duration", "-d",
        help="Limit to first N seconds"
    ),
    effects_intensity: str = typer.Option(
        "heavy",
        "--effects",
        help="Effects intensity: 'subtle' or 'heavy'"
    ),
    keep_frames: bool = typer.Option(
        False,
        "--keep-frames",
        help="Keep temp frames after compositing"
    ),
    cpu_only: bool = typer.Option(
        False,
        "--cpu",
        help="Force CPU mode"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Verbose logging"
    )
) -> None:
    """
    🎬 v3.0 - DYNAMIC BEAT-SYNC GENERATION
    
    Creates engaging, reel-ready videos with:
    - Section detection (verse/chorus/drop)
    - Beat-synced effects (flash, shake, zoom)
    - Dynamic prompt changes per section
    - Engaging for Instagram/YouTube reels
    """
    setup_logging(verbose)
    print_banner()
    
    from beat_sync_engine import BeatSyncEngine
    from effects_layer import EffectsLayer
    from PIL import Image
    
    console.print(Panel("[bold magenta]v3.0 DYNAMIC BEAT-SYNC MODE[/bold magenta]", style="magenta"))
    
    # Validate
    if not audio.exists():
        console.print(f"[red]Audio not found: {audio}[/red]")
        raise typer.Exit(1)
    
    # Setup output
    if output is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = Path(f"outputs/v3_{audio.stem}_{timestamp}.mp4")
    output.parent.mkdir(parents=True, exist_ok=True)
    
    fps = 30
    
    try:
        # ═══════════════════════════════════════════════════════════════
        # PHASE 1: Beat Analysis + Section Detection
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 1: Beat-Sync Analysis[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Analyzing sections and beats...", total=None)
            
            # Beat sync analysis
            beat_engine = BeatSyncEngine(str(audio))
            analysis = beat_engine.analyze(fps=fps)
            
            progress.update(task, completed=True)
        
        console.print(f"  ✓ Tempo: {analysis['tempo']:.0f} BPM")
        console.print(f"  ✓ Sections: {len(analysis['sections'])}")
        console.print(f"  ✓ Beats: {len(analysis['beats'])}")
        
        # Show detected sections
        for s in analysis['sections']:
            console.print(f"    [{s.start_time:.1f}s - {s.end_time:.1f}s] {s.section_type.value.upper()}")
        
        # Standard audio analysis for keyframes
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Generating keyframes...", total=None)
            
            reactor = AudioReactor(str(audio), fps=fps, config=config)
            reactor.analyze()
            keyframes = reactor.get_keyframes()
            
            # Limit to duration if specified
            if duration is not None:
                max_frames = int(duration * fps)
                keyframes = keyframes[:max_frames]
            
            progress.update(task, completed=True)
        
        console.print(f"  ✓ Keyframes: {len(keyframes)}")
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: Dynamic Visual Generation
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 2: Dynamic Visual Generation[/bold]", style="blue"))
        
        if not DIFFUSERS_AVAILABLE:
            console.print("[red]ERROR: Diffusers not installed[/red]")
            raise typer.Exit(1)
        
        # Temp directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_frames_dir = Path(f"temp/frames_v3_{timestamp}")
        temp_frames_dir.mkdir(parents=True, exist_ok=True)
        
        console.print("  Initializing Stable Diffusion...")
        device = "cpu" if cpu_only else None
        
        visual_engine = VisualEngine(config)
        visual_engine.initialize_model(device=device, use_lcm=True)
        
        console.print(f"  [green]✓ Model loaded on {visual_engine._device}[/green]")
        console.print()
        
        console.print("  Generating dynamic frames (section-aware)...")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            gen_task = progress.add_task("Dynamic v3 generation...", total=len(keyframes))
            
            def update_progress(current: int, total: int):
                progress.update(gen_task, completed=current)
            
            frame_paths, beat_events = visual_engine.generate_dynamic_v3(
                keyframes=keyframes,
                base_prompt=prompt,
                sections=analysis['sections'],
                beats=analysis['beats'],
                output_dir=temp_frames_dir,
                progress_callback=update_progress
            )
        
        console.print(f"\n  [green]✓ Generated {len(frame_paths)} frames[/green]")
        console.print(f"  [green]✓ {len(beat_events)} beat events for effects[/green]")
        
        visual_engine.cleanup()
        gc.collect()
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # PHASE 3: Beat-Sync Effects
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 3: Beat-Sync Effects[/bold]", style="blue"))
        
        effects = EffectsLayer(intensity=effects_intensity)
        
        console.print(f"  Applying {effects_intensity} effects...")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            fx_task = progress.add_task("Applying effects...", total=len(frame_paths))
            
            # Load frames
            frames = [Image.open(p) for p in frame_paths]
            
            # Apply effects
            processed = effects.process_sequence(frames, beat_events)
            
            # Save back
            for i, (frame, path) in enumerate(zip(processed, frame_paths)):
                frame.save(path, "PNG")
                progress.update(fx_task, completed=i + 1)
        
        console.print(f"\n  [green]✓ Effects applied[/green]")
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # PHASE 4: Video Compositing
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Phase 4: Video Compositing[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Compositing video...", total=None)
            
            compositor = Compositor(fps=fps, config=config)
            final_video = compositor.compose(
                frames_dir=temp_frames_dir,
                audio_path=audio,
                output_path=output
            )
            
            progress.update(task, completed=True)
        
        console.print(f"\n  [green]✓ Video composed: {final_video}[/green]")
        
        # Cleanup
        if not keep_frames:
            cleanup_temp_frames(temp_frames_dir)
            shutil.rmtree(temp_frames_dir, ignore_errors=True)
            console.print("  Temp frames cleaned up")
        
        console.print()
        
        # Complete!
        console.print(Panel(
            f"[bold green]🎬 v3.0 VIDEO COMPLETE![/bold green]\n\n"
            f"Output: {final_video}\n"
            f"Sections: {len(analysis['sections'])} | Beats: {len(beat_events)} | Effects: {effects_intensity}",
            style="green"
        ))
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled[/yellow]")
        raise typer.Exit(0)
        
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("v3 Pipeline failed")
        raise typer.Exit(1)


@app.command()
def visualize(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file",
        exists=True
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output video path"
    ),
    style: str = typer.Option(
        "circular",
        "--style", "-s",
        help="Visualizer style: circular, bars, wave"
    ),
    palette: str = typer.Option(
        "neon",
        "--palette",
        help="Color palette: neon, fire, ocean, purple, rainbow"
    ),
    duration: Optional[float] = typer.Option(
        None,
        "--duration", "-d",
        help="Limit to first N seconds"
    ),
    vertical: bool = typer.Option(
        True,
        "--vertical",
        help="Vertical format for reels (1080x1920)"
    ),
    lyrics: Optional[str] = typer.Option(
        None,
        "--lyrics", "-l",
        help="Lyrics text (each line on new line)"
    ),
    lyrics_file: Optional[Path] = typer.Option(
        None,
        "--lyrics-file",
        help="Path to lyrics file (LRC, SRT, or TXT)"
    ),
    auto_sync: bool = typer.Option(
        False,
        "--auto-sync",
        help="Auto-sync lyrics with audio using Whisper AI"
    ),
    lyrics_style: str = typer.Option(
        "simple",
        "--lyrics-style",
        help="Lyrics text style: simple, minimal_glow, neon, neon_pink, graffiti, shadow_3d, karaoke"
    ),
    keep_frames: bool = typer.Option(
        False,
        "--keep-frames",
        help="Keep temp frames after compositing"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Verbose logging"
    )
) -> None:
    """
    🎨 AUDIO VISUALIZER - Professional Quality
    
    Creates smooth, professional visualizations:
    - circular: Circular spectrum analyzer (Spotify-style)
    - bars: Classic vertical bars with glow
    - wave: Flowing waveform
    - particles: Beat-reactive particle explosion
    - spectrum: Full frequency spectrum display
    
    Perfect for Instagram Reels & TikTok!
    """
    setup_logging(verbose)
    print_banner()
    
    from audio_visualizer import AudioVisualizer
    
    console.print(Panel("[bold cyan]🎨 AUDIO VISUALIZER[/bold cyan]", style="cyan"))
    
    # Setup output
    if output is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = Path(f"outputs/viz_{audio.stem}_{style}_{timestamp}.mp4")
    output.parent.mkdir(parents=True, exist_ok=True)
    
    # Dimensions
    if vertical:
        width, height = 1080, 1920  # Vertical for reels
    else:
        width, height = 1920, 1080  # Horizontal
    
    fps = 30
    
    try:
        # ═══════════════════════════════════════════════════════════════
        # Create Visualizer
        # ═══════════════════════════════════════════════════════════════
        console.print(f"  Style: [cyan]{style}[/cyan]")
        console.print(f"  Palette: [magenta]{palette}[/magenta]")
        console.print(f"  Format: {'Vertical (Reels)' if vertical else 'Horizontal'}")
        
        # Load lyrics if provided OR auto-transcribe
        lyrics_overlay_obj = None
        from lyrics_overlay import LyricsOverlay, match_lyrics_to_audio
        
        if lyrics or lyrics_file:
            if lyrics_file and lyrics_file.exists():
                ext = lyrics_file.suffix.lower()
                # For timed files (LRC/SRT), use direct loading
                if ext in ['.lrc', '.srt']:
                    lyrics_overlay_obj = LyricsOverlay(
                        width=width,
                        height=height,
                        font_size=60 if vertical else 48,
                        position="bottom",
                        text_style=lyrics_style
                    )
                    if ext == '.lrc':
                        lyrics_overlay_obj.load_lrc(str(lyrics_file))
                    else:
                        lyrics_overlay_obj.load_srt(str(lyrics_file))
                    console.print(f"  Lyrics: [green]Loaded from {lyrics_file.name}[/green]")
                else:
                    # Plain text - use Whisper to sync
                    with open(lyrics_file, 'r', encoding='utf-8') as f:
                        lyrics_text = f.read()
                    console.print("  Lyrics: [yellow]Syncing with audio (Whisper)...[/yellow]")
                    lyrics_overlay_obj = match_lyrics_to_audio(
                        lyrics_text=lyrics_text,
                        audio_path=str(audio),
                        width=width,
                        height=height
                    )
                    lyrics_overlay_obj.text_style = lyrics_style
                    console.print(f"  Lyrics: [green]Synced {len(lyrics_overlay_obj.lyrics)} lines (word-level)[/green]")
            elif lyrics:
                # Always use Whisper for word-level sync
                console.print("  Lyrics: [yellow]Syncing with audio (Whisper)...[/yellow]")
                lyrics_overlay_obj = match_lyrics_to_audio(
                    lyrics_text=lyrics,
                    audio_path=str(audio),
                    width=width,
                    height=height
                )
                lyrics_overlay_obj.text_style = lyrics_style
                console.print(f"  Lyrics: [green]Synced {len(lyrics_overlay_obj.lyrics)} lines (word-level)[/green]")
        else:
            # No lyrics provided - auto-transcribe from audio
            console.print("  Lyrics: [yellow]Auto-transcribing from audio (Whisper)...[/yellow]")
            lyrics_overlay_obj = match_lyrics_to_audio(
                lyrics_text=None,  # Will trigger auto-transcription
                audio_path=str(audio),
                width=width,
                height=height
            )
            lyrics_overlay_obj.text_style = lyrics_style
            if lyrics_overlay_obj.lyrics:
                console.print(f"  Lyrics: [green]Transcribed {len(lyrics_overlay_obj.lyrics)} lines (word-level)[/green]")
        
        console.print()
        
        visualizer = AudioVisualizer(
            width=width,
            height=height,
            fps=fps,
            style=style,
            palette=palette
        )
        
        # Temp directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_frames_dir = Path(f"temp/viz_frames_{timestamp}")
        temp_frames_dir.mkdir(parents=True, exist_ok=True)
        
        # ═══════════════════════════════════════════════════════════════
        # Generate Frames
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Generating Visualizer Frames[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Rendering...", total=100)
            
            def update_progress(current: int, total: int):
                progress.update(task, completed=int(current * 100 / total))
            
            frame_paths = visualizer.generate_video(
                audio_path=str(audio),
                output_dir=temp_frames_dir,
                duration=duration,
                lyrics_overlay=lyrics_overlay_obj,
                progress_callback=update_progress
            )
        
        console.print(f"\n  [green]✓ Generated {len(frame_paths)} frames[/green]")
        console.print()
        
        # ═══════════════════════════════════════════════════════════════
        # Compose Video
        # ═══════════════════════════════════════════════════════════════
        console.print(Panel("[bold]Compositing Video[/bold]", style="blue"))
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Compositing...", total=None)
            
            compositor = Compositor(fps=fps, config=config)
            final_video = compositor.compose(
                frames_dir=temp_frames_dir,
                audio_path=audio,
                output_path=output
            )
            
            progress.update(task, completed=True)
        
        console.print(f"\n  [green]✓ Video composed: {final_video}[/green]")
        
        # Export lyrics if generated
        if lyrics_overlay_obj and lyrics_overlay_obj.lyrics:
            output_stem = output.stem if output else f"lyrics_{timestamp}"
            output_dir = output.parent if output else Path(".")
            
            # Export LRC (editable timestamped lyrics)
            lrc_path = output_dir / f"{output_stem}.lrc"
            lyrics_overlay_obj.export_lrc(str(lrc_path))
            console.print(f"  [cyan]✓ Lyrics exported: {lrc_path.name}[/cyan]")
            
            # Export SRT (subtitle format)
            srt_path = output_dir / f"{output_stem}.srt"
            lyrics_overlay_obj.export_srt(str(srt_path))
            console.print(f"  [cyan]✓ Subtitles exported: {srt_path.name}[/cyan]")
            
            # Export JSON (with word-level timing if available)
            json_path = output_dir / f"{output_stem}_lyrics.json"
            lyrics_overlay_obj.export_json(str(json_path))
            console.print(f"  [cyan]✓ JSON exported: {json_path.name}[/cyan]")
        
        # Cleanup
        if not keep_frames:
            cleanup_temp_frames(temp_frames_dir)
            shutil.rmtree(temp_frames_dir, ignore_errors=True)
        
        console.print()
        console.print(Panel(
            f"[bold green]🎨 VISUALIZER COMPLETE![/bold green]\n\n"
            f"Output: {final_video}\n"
            f"Style: {style} | Palette: {palette}",
            style="green"
        ))
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled[/yellow]")
        raise typer.Exit(0)
        
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        logger.exception("Visualizer failed")
        raise typer.Exit(1)


@app.command()
def analyze_only(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file",
        exists=True
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Output JSON path for keyframes"
    ),
    fps: int = typer.Option(
        30,
        "--fps", "-f",
        help="Frames per second for keyframe generation"
    )
) -> None:
    """
    Analyze audio only without generating video.
    
    Useful for previewing audio analysis or using with external visualizers.
    """
    setup_logging()
    
    console.print("[bold]Analyzing audio...[/bold]")
    
    reactor = AudioReactor(str(audio), fps=fps)
    reactor.analyze()
    
    # Export
    if output is None:
        output = Path(f"{audio.stem}_keyframes.json")
    
    reactor.export_keyframes(output)
    
    # Print summary
    summary = reactor.get_summary()
    console.print(f"\n[green]✓ Analysis complete:[/green]")
    for key, value in summary.items():
        console.print(f"  {key}: {value}")
    console.print(f"\n  Keyframes exported to: {output}")


@app.command()
def test_gpu() -> None:
    """Test GPU availability and VRAM."""
    import torch
    
    console.print("[bold]GPU Test Results:[/bold]\n")
    
    if torch.cuda.is_available():
        console.print(f"[green]✓ CUDA available[/green]")
        console.print(f"  Device: {torch.cuda.get_device_name(0)}")
        console.print(f"  VRAM: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
        console.print(f"  CUDA version: {torch.version.cuda}")
    else:
        console.print("[yellow]✗ CUDA not available (CPU-only mode)[/yellow]")
    
    if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
        console.print("[green]✓ MPS (Apple Silicon) available[/green]")
    
    # Test diffusers
    if DIFFUSERS_AVAILABLE:
        console.print("[green]✓ Diffusers installed[/green]")
    else:
        console.print("[red]✗ Diffusers not installed[/red]")


@app.command()
def version() -> None:
    """Show version information."""
    console.print("[bold]Audio-to-Visual Pipeline[/bold]")
    console.print("Version: 1.0.0")
    console.print("Author: AI Pipeline Team")


@app.command()
def prepare_veo3(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file",
        exists=True
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output-dir", "-o",
        help="Output directory for chunks (default: outputs/veo_dataset)"
    ),
    segment_length: float = typer.Option(
        8.0,
        "--segment-len", "-s",
        help="Target segment duration in seconds"
    ),
    fps: int = typer.Option(
        30,
        "--fps", "-f",
        help="Frames per second for analysis"
    ),
    extract_lyrics: bool = typer.Option(
        True,
        "--lyrics/--no-lyrics",
        help="Extract lyrics using Whisper (local)"
    ),
    export_mel: bool = typer.Option(
        True,
        "--mel/--no-mel",
        help="Export mel spectrograms as .npy files"
    ),
    whisper_model: str = typer.Option(
        "base",
        "--whisper-model",
        help="Whisper model size: tiny, base, small, medium, large"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Verbose logging"
    )
) -> None:
    """
    🎬 PREPARE VEO3 DATASET (Complete Local Pipeline)
    
    Generate Veo3-compatible training data from audio:
    - Splits audio into section-aware chunks (~8s each)
    - Extracts lyrics with word timestamps (Whisper)
    - Generates mel spectrograms for audio conditioning
    - Auto-creates visual prompts from audio + lyrics
    - Adds beat-synced camera keyframes
    
    100% Local - No external API calls required.
    
    Output: MP3 + JSON + MEL files in outputs/veo_dataset/
    """
    setup_logging(verbose)
    print_banner()
    
    from veo3_preprocessor import Veo3Preprocessor
    
    console.print(Panel("[bold cyan]🎬 VEO3 DATASET GENERATOR[/bold cyan]", style="cyan"))
    
    # Set default output
    if output_dir is None:
        output_dir = Path("outputs/veo_dataset")
    
    console.print(f"[dim]Audio:      {audio}[/dim]")
    console.print(f"[dim]Output:     {output_dir}[/dim]")
    console.print(f"[dim]Segment:    {segment_length}s[/dim]")
    console.print(f"[dim]FPS:        {fps}[/dim]")
    console.print(f"[dim]Lyrics:     {'✓ Whisper ' + whisper_model if extract_lyrics else '✗ Disabled'}[/dim]")
    console.print(f"[dim]Mel Export: {'✓ Enabled' if export_mel else '✗ Disabled'}[/dim]")
    console.print()
    
    try:
        preprocessor = Veo3Preprocessor(
            target_duration=segment_length,
            fps=fps,
            extract_lyrics=extract_lyrics,
            export_mel=export_mel,
            whisper_model=whisper_model
        )
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Processing...", total=None)
            
            json_files = preprocessor.process(str(audio), str(output_dir))
            
            progress.update(task, completed=True)
        
        console.print(f"\n[green]✓ Generated {len(json_files)} chunk pairs[/green]")
        console.print(f"[dim]Output directory: {output_dir}[/dim]")
        
        # Show sample output structure
        if json_files:
            console.print(f"\n[bold]📁 Output files per chunk:[/bold]")
            console.print(f"  🎵 .mp3  - Audio segment")
            console.print(f"  📄 .json - Complete Veo3 data")
            if export_mel:
                console.print(f"  📊 .npy  - Mel spectrogram")
            
            console.print(f"\n[dim]Sample files:[/dim]")
            for f in json_files[:3]:
                console.print(f"  📄 {f.name}")
            if len(json_files) > 3:
                console.print(f"  ... and {len(json_files) - 3} more")
                
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        if verbose:
            import traceback
            traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def ray_server(
    port: int = typer.Option(
        4001,
        "--port", "-p",
        help="API server port"
    ),
    workers: int = typer.Option(
        2,
        "--workers", "-w",
        help="Number of Ray worker actors"
    ),
    dashboard_port: int = typer.Option(
        8265,
        "--dashboard-port",
        help="Ray dashboard port"
    )
) -> None:
    """
    🚀 START RAY SERVER
    
    Start Ray-based distributed Veo3 processing server with:
    - REST API for job submission
    - Ray dashboard for monitoring
    - Parallel audio processing
    
    Dashboard: http://localhost:8265
    API: http://localhost:4001
    """
    import os
    os.environ["VEO3_WORKERS"] = str(workers)
    os.environ["VEO3_API_PORT"] = str(port)
    
    print_banner()
    
    console.print(Panel("[bold cyan]🚀 VEO3 RAY SERVER[/bold cyan]", style="cyan"))
    console.print()
    console.print(f"[bold]API Server:[/bold]     http://localhost:{port}")
    console.print(f"[bold]Ray Dashboard:[/bold] http://localhost:{dashboard_port}")
    console.print(f"[bold]Workers:[/bold]       {workers}")
    console.print()
    console.print("[dim]Endpoints:[/dim]")
    console.print(f"  POST   /api/veo3/jobs       - Submit job")
    console.print(f"  GET    /api/veo3/jobs       - List jobs")
    console.print(f"  GET    /api/veo3/jobs/{{id}} - Get status")
    console.print(f"  DELETE /api/veo3/jobs/{{id}} - Cancel job")
    console.print()
    
    try:
        import uvicorn
        from veo3_ray_api import app as ray_app
        
        uvicorn.run(
            ray_app,
            host="0.0.0.0",
            port=port,
            log_level="info"
        )
    except ImportError as e:
        console.print(f"[red]Missing dependency: {e}[/red]")
        console.print("[dim]Install with: pip install uvicorn fastapi[/dim]")
        raise typer.Exit(1)


@app.command()
def ray_submit(
    audio: Path = typer.Option(
        ...,
        "--audio", "-a",
        help="Path to input audio file",
        exists=True
    ),
    server_url: str = typer.Option(
        "http://localhost:4001",
        "--server", "-s",
        help="Ray API server URL"
    ),
    wait: bool = typer.Option(
        True,
        "--wait/--no-wait",
        help="Wait for job completion"
    )
) -> None:
    """
    📤 SUBMIT JOB TO RAY SERVER
    
    Submit an audio file to the Ray server for processing.
    """
    import requests
    import time
    
    print_banner()
    
    console.print(Panel("[bold cyan]📤 RAY JOB SUBMISSION[/bold cyan]", style="cyan"))
    console.print(f"[dim]Audio:  {audio}[/dim]")
    console.print(f"[dim]Server: {server_url}[/dim]")
    console.print()
    
    try:
        # Submit job
        response = requests.post(
            f"{server_url}/api/veo3/jobs",
            json={"audio_path": str(audio.absolute())}
        )
        response.raise_for_status()
        result = response.json()
        
        job_id = result["job_id"]
        console.print(f"[green]✓ Job submitted: {job_id}[/green]")
        
        if wait:
            console.print("[dim]Waiting for completion...[/dim]")
            
            while True:
                status_response = requests.get(f"{server_url}/api/veo3/jobs/{job_id}")
                status = status_response.json()
                
                if status["status"] == "completed":
                    console.print(f"[green]✓ Job completed![/green]")
                    console.print(f"[dim]Files: {len(status.get('result_files', []))}[/dim]")
                    break
                elif status["status"] == "failed":
                    console.print(f"[red]✗ Job failed: {status.get('error')}[/red]")
                    break
                else:
                    time.sleep(2)
        else:
            console.print(f"[dim]Track at: {server_url}/api/veo3/jobs/{job_id}[/dim]")
            
    except requests.exceptions.ConnectionError:
        console.print(f"[red]Cannot connect to server at {server_url}[/red]")
        console.print("[dim]Start server with: python main.py ray-server[/dim]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()

