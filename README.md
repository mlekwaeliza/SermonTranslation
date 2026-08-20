# Swahili Video Dubbing Platform

AI-powered platform that translates and dubs videos into Swahili, eliminating language barriers by making high-quality educational and faith-based content accessible to millions of Swahili speakers.

## Mission

Make biblical teachings, theological education, and spiritual resources available to Tanzanians and Swahili-speaking communities who cannot fully understand English.

## Features

- 📹 **Video Import**: Local uploads & YouTube URLs (MP4, MOV, MKV, AVI)
- 🎵 **Audio Extraction**: High-quality audio separation
- 🎤 **Speech Recognition**: Accurate transcription with timestamps (Faster-Whisper)
- 🌐 **Translation**: English to Swahili with theological accuracy (NLLB/MarianMT)
- 🔊 **Text-to-Speech**: Natural Swahili voices (XTTS v2)
- ⏱️ **Audio Synchronization**: Precise timing alignment
- 📝 **Subtitles**: SRT, VTT, ASS formats (dual-language support)
- 🎬 **Video Rendering**: High-resolution dubbed output

## Quick Start

```bash
# Install dependencies
pip install -e .

# Run the pipeline
python src/main.py --input video.mp4 --output output/dubbed.mp4 --target-language sw

# Or with YouTube URL
python src/main.py --input "https://youtube.com/watch?v=..." --output output/dubbed.mp4
```

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Video Input │ ──► │ Audio Extract│ ──► │     ASR     │
└─────────────┘     └──────────────┘     └─────────────┘
                                                │
                                                ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Export    │ ◄── │   Render     │ ◄── │    Sync     │
└─────────────┘     └──────────────┘     └─────────────┘
                                                ▲
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Subtitles   │ ◄── │     TTS      │ ◄── │ Translation │
└─────────────┘     └──────────────┘     └─────────────┘
```

## Core Components

| Component | Technology | Purpose |
|-----------|------------|---------|
| ASR | Faster-Whisper large-v3 | Speech-to-text with Swahili support |
| Translation | NLLB-200 / MarianMT | English→Swahili with context preservation |
| TTS | XTTS v2 | Natural Swahili speech generation |
| Lip Sync | Wav2Lip / VideoReTalking | Visual synchronization |
| Subtitles | whisperX | Word-level timestamp alignment |

## Installation

### Prerequisites

- Python 3.10+
- CUDA-compatible GPU (recommended)
- FFmpeg
- 16GB+ RAM (32GB recommended)

### Setup

```bash
# Clone repository
git clone <repository-url>
cd swahili-dubbing-platform

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -e .

# Download models (first run will auto-download)
python src/utils/download_models.py
```

## Configuration

Edit `config/config.yaml` to customize:

- Model paths
- GPU settings
- Output formats
- Voice preferences
- Translation options

## Usage Examples

### Basic Translation

```bash
python src/main.py \
  --input sermon.mp4 \
  --output sermon_swahili.mp4 \
  --target-language sw
```

### With Custom Voice

```bash
python src/main.py \
  --input sermon.mp4 \
  --output sermon_swahili.mp4 \
  --voice male_narrator \
  --speed 1.0
```

### Generate Subtitles Only

```bash
python src/main.py \
  --input sermon.mp4 \
  --subtitles-only \
  --subtitle-languages en sw
```

### Batch Processing

```bash
python src/main.py \
  --input-dir ./videos \
  --output-dir ./output \
  --batch-size 5
```

## Project Structure

```
swahili-dubbing-platform/
├── config/                 # Configuration files
│   └── config.yaml
├── data/                   # Temporary processing data
├── models/                 # Downloaded AI models
├── output/                 # Final dubbed videos
├── logs/                   # Application logs
├── src/                    # Source code
│   ├── main.py            # Entry point
│   ├── pipeline.py        # Main processing pipeline
│   ├── video_import/      # Video input handling
│   ├── audio_extraction/  # Audio separation
│   ├── asr/               # Speech recognition
│   ├── translation/       # Language translation
│   ├── tts/               # Text-to-speech
│   ├── synchronization/   # Audio sync
│   ├── subtitles/         # Subtitle generation
│   ├── rendering/         # Video output
│   └── utils/             # Utilities
├── tests/                  # Test suite
├── requirements.txt        # Python dependencies
├── setup.py               # Package installation
└── README.md              # This file
```

## Hardware Requirements

### Minimum (MVP)
- GPU: RTX 3060 12GB
- RAM: 16GB
- Storage: 100GB SSD
- Processing: ~30 min per hour of video

### Recommended (Production)
- GPU: RTX 4090 24GB or A100 40GB
- RAM: 32-64GB
- Storage: 500GB NVMe SSD
- Processing: ~5-15 min per hour of video

## Roadmap

### Phase 1: MVP (Months 1-3)
- [x] Technical research completed
- [ ] Basic pipeline implementation
- [ ] Single video translation
- [ ] English → Swahili support
- [ ] Basic subtitle generation

### Phase 2: Enhanced Quality (Months 4-6)
- [ ] Theological glossary integration
- [ ] Voice selection options
- [ ] Improved audio synchronization
- [ ] Batch processing
- [ ] Web interface prototype

### Phase 3: Production Ready (Months 7-9)
- [ ] Lip synchronization
- [ ] Multiple African languages
- [ ] Cloud deployment
- [ ] API access
- [ ] User authentication

### Phase 4: Advanced Features (Months 10-12)
- [ ] Real-time translation
- [ ] Voice cloning (with consent)
- [ ] Mobile application
- [ ] Team collaboration
- [ ] Translation memory

## License

This project uses various open-source models with different licenses:
- Faster-Whisper: MIT License
- NLLB-200: CC-BY-NC-4.0 (non-commercial) / Apache 2.0 variants
- XTTS: Coqui Public Model License
- Wav2Lip: MIT License

See individual component licenses for details.

## Contributing

Contributions welcome! Please read our contributing guidelines before submitting PRs.

Special focus areas:
- Swahili language improvements
- Theological terminology accuracy
- Additional African language support
- Performance optimizations

## Acknowledgments

This project builds upon excellent open-source work from:
- OpenAI (Whisper)
- Meta AI (NLLB, Wav2Lip)
- Coqui AI (TTS)
- Microsoft (VibeVoice research)
- Hugging Face community

## Contact

For questions, suggestions, or collaborations related to making educational and faith-based content accessible to Swahili-speaking communities.
