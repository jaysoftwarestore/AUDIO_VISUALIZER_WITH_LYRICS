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


if __name__ == "__main__":
    app()
