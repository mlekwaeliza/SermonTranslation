"""
Audio extraction module for separating audio from video files.

Features:
- High-quality audio extraction
- Multiple output formats (WAV, MP3, FLAC)
- Maintains original audio quality
"""

import subprocess
import logging
from pathlib import Path
from typing import Optional, Union

logger = logging.getLogger(__name__)

from ..utils.config import Config


class AudioExtractor:
    """Extracts audio from video files."""
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize audio extractor.
        
        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self.temp_dir = Path(self.config.get("pipeline.temp_dir", "data/temp"))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def extract_audio(
        self,
        video_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        format: str = "wav",
        sample_rate: int = 16000,
        channels: int = 1,
        bitrate: str = "192k"
    ) -> Path:
        """
        Extract audio from video file.
        
        Args:
            video_path: Path to input video file
            output_path: Optional output path. If None, creates temp file.
            format: Output audio format (wav, mp3, flac, m4a)
            sample_rate: Audio sample rate in Hz
            channels: Number of audio channels (1=mono, 2=stereo)
            bitrate: Audio bitrate for lossy formats
            
        Returns:
            Path to extracted audio file
        """
        video_path = Path(video_path)
        
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        # Generate output path if not provided
        if output_path is None:
            output_path = self.temp_dir / f"{video_path.stem}_audio.{format}"
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Extracting audio from {video_path} to {output_path}")
        
        # Build FFmpeg command
        cmd = [
            "ffmpeg",
            "-i", str(video_path),
            "-vn",  # No video
            "-acodec", self._get_audio_codec(format),
            "-ar", str(sample_rate),
            "-ac", str(channels),
        ]
        
        # Add bitrate for lossy formats
        if format in ["mp3", "m4a"]:
            cmd.extend(["-b:a", bitrate])
        
        # Add output path
        cmd.append(str(output_path))
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            
            if not output_path.exists():
                raise RuntimeError("FFmpeg completed but output file not created")
            
            logger.info(
                f"Audio extracted: {output_path} "
                f"({output_path.stat().st_size / 1024 / 1024:.2f} MB)"
            )
            
            return output_path
            
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg error: {e.stderr}")
            raise RuntimeError(f"Failed to extract audio: {e}")
    
    def _get_audio_codec(self, format: str) -> str:
        """Get FFmpeg audio codec for format."""
        codecs = {
            "wav": "pcm_s16le",
            "mp3": "libmp3lame",
            "flac": "flac",
            "m4a": "aac",
            "ogg": "libvorbis",
        }
        return codecs.get(format.lower(), "pcm_s16le")
    
    def get_audio_info(self, audio_path: Union[str, Path]) -> dict:
        """
        Get audio file information.
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Dictionary with audio metadata
        """
        audio_path = Path(audio_path)
        
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(audio_path)
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            
            import json
            data = json.loads(result.stdout)
            
            audio_stream = None
            for stream in data.get("streams", []):
                if stream.get("codec_type") == "audio":
                    audio_stream = stream
                    break
            
            if not audio_stream:
                raise ValueError("No audio stream found")
            
            format_info = data.get("format", {})
            
            return {
                "duration": float(format_info.get("duration", 0)),
                "sample_rate": int(audio_stream.get("sample_rate", 0)),
                "channels": int(audio_stream.get("channels", 0)),
                "codec": audio_stream.get("codec_name", ""),
                "bitrate": int(format_info.get("bit_rate", 0)),
                "size_bytes": int(format_info.get("size", 0)),
            }
            
        except subprocess.CalledProcessError as e:
            logger.error(f"ffprobe error: {e.stderr}")
            raise ValueError(f"Failed to read audio metadata: {e}")


def extract_audio(
    video_path: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    config: Optional[Config] = None
) -> Path:
    """
    Convenience function to extract audio from video.
    
    Args:
        video_path: Path to input video file
        output_path: Optional output path
        config: Optional configuration
        
    Returns:
        Path to extracted audio file
    """
    extractor = AudioExtractor(config)
    return extractor.extract_audio(video_path, output_path)
