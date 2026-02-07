# 🎵 Audio-to-Visual Pipeline 🎬

**Hollywood-Level AI Video Generation from Audio**

Transform any audio file into a stunning, AI-generated reactive video using Stable Diffusion. The video reacts to musical elements like beats, bass, and harmonics.

## 🌟 Features

- **Audio Analysis Engine**: Extracts BPM, beats, frequency bands, chromagram, and spectral features using Librosa
- **AI Visual Generation**: Stable Diffusion Img2Img feedback loop for temporal coherence
- **Audio-Reactive Effects**: Zoom (bass), rotation (highs), color shift (harmony), brightness (percussive hits)
- **FFmpeg Compositing**: High-quality video output with original audio muxing
- **CLI Interface**: Easy-to-use command line with progress tracking

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- NVIDIA GPU with 8GB+ VRAM (recommended)
- FFmpeg installed and in PATH

### Installation

```bash
# Clone/navigate to project
cd audio_to_visual

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Install PyTorch with CUDA (if using GPU)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```

### Usage

```bash
# Generate video from audio
python main.py generate --audio song.mp3 --prompt "cosmic nebula, vibrant colors" --output my_video.mp4

# Analyze audio only (export keyframes)
python main.py analyze-only --audio song.mp3 --output keyframes.json

# Test GPU availability
python main.py test-gpu
```

## 📊 Pipeline Architecture

```
Audio File → [Audio Engine] → Keyframes JSON
                                    ↓
                            [Visual Engine]
                                    ↓
                            Frame Sequence
                                    ↓
                            [Compositor] ← Original Audio
                                    ↓
                            Final Video (MP4)
```

## 🎛️ Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `--audio` | Input audio file (MP3, WAV, FLAC) | Required |
| `--output` | Output video path | `outputs/<name>_<timestamp>.mp4` |
| `--prompt` | AI generation prompt | Cosmic art theme |
| `--fps` | Frames per second | 30 |
| `--resolution` | Output resolution | 512x512 |
| `--duration` | Limit processing duration (seconds) | Full audio |
| `--strength` | Img2Img strength (0-1) | 0.6 |
| `--steps` | Diffusion steps per frame | 30 |
| `--seed` | Random seed | 42 |

## 📁 Project Structure

```
audio_to_visual/
├── main.py              # CLI entry point
├── audio_reactor.py     # Audio analysis engine
├── visual_engine.py     # Stable Diffusion generation
├── compositor.py        # FFmpeg video assembly
├── config.py            # Configuration management
├── requirements.txt     # Dependencies
├── utils/
│   ├── __init__.py
│   └── helpers.py       # Utility functions
├── outputs/             # Generated videos
└── temp/                # Temporary frames
```

## 🎨 Example Prompts

- `"cosmic nebula, vibrant colors, flowing energy, cinematic, 8k"`
- `"abstract geometric shapes, neon lights, cyberpunk"`
- `"underwater dream, bioluminescent creatures, ethereal"`
- `"fire and smoke, dramatic lighting, epic battle"`
- `"nature forest, magical particles, peaceful"`

## ⚙️ Audio Feature → Visual Effect Mapping

| Audio Feature | Visual Effect |
|---------------|---------------|
| Bass intensity | Zoom in/out |
| High frequencies | Rotation |
| Onset/beats | Brightness flash |
| Harmonic content | Hue/color shift |
| Spectral centroid | Saturation |

## 📝 License

MIT License - Feel free to use and modify!

## 🤝 Contributing

Contributions welcome! Please open an issue or PR.
