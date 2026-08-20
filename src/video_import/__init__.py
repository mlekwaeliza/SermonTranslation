"""
Video import module for handling video inputs from various sources.

Supports:
- Local file uploads (MP4, MOV, MKV, AVI, WebM)
- YouTube URLs
- Video validation and metadata extraction
"""

import os
import subprocess
import tempfile
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass

import yt_dlp

logger = logging.getLogger(__name__)

from ..utils.config import Config


@dataclass
class VideoInfo:
    """Video metadata."""
    path: str
    duration: float
    width: int
    height: int
    fps: float
    format: str
    size_bytes: int
    source: str  # "local" or "youtube"
    title: Optional[str] = None
    thumbnail: Optional[str] = None


class VideoImporter:
    """Handles video import from various sources."""
    
    SUPPORTED_FORMATS = [".mp4", ".mov", ".mkv", ".avi", ".webm"]
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize video importer.
        
        Args:
            config: Configuration object
        """
        self.config = config or Config()
        self.temp_dir = Path(self.config.get("pipeline.temp_dir", "data/temp"))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def import_video(self, source: Union[str, Path]) -> VideoInfo:
        """
        Import video from local file or YouTube URL.
        
        Args:
            source: Local file path or YouTube URL
            
        Returns:
            VideoInfo object with video metadata
            
        Raises:
            ValueError: If source is invalid or unsupported
            FileNotFoundError: If local file doesn't exist
        """
        source_str = str(source)
        
        # Check if it's a YouTube URL
        if self._is_youtube_url(source_str):
            return self._download_youtube_video(source_str)
        
        # Otherwise treat as local file
        return self._validate_local_file(Path(source_str))
    
    def is_youtube_url(self, url: str) -> bool:
        """Check if string is a YouTube URL (public method)."""
        return self._is_youtube_url(url)
    
    def _is_youtube_url(self, url: str) -> bool:
        """Check if string is a YouTube URL (private method)."""
        youtube_domains = [
            "youtube.com",
            "youtu.be",
            "www.youtube.com",
            "m.youtube.com"
        ]
        return any(domain in url for domain in youtube_domains)
    
    def _download_youtube_video(self, url: str) -> VideoInfo:
        """
        Download video from YouTube.
        
        Args:
            url: YouTube video URL
            
        Returns:
            VideoInfo object
        """
        logger.info(f"Downloading YouTube video: {url}")
        
        preferred_quality = self.config.get(
            "video_import.youtube.preferred_quality",
            "1080p"
        )
        
        ydl_opts = {
            "format": f"bestvideo[height<={preferred_quality.replace('p', '')}]+bestaudio/best",
            "outtmpl": str(self.temp_dir / "%(id)s.%(ext)s"),
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Get video info
                info = ydl.extract_info(url, download=True)
                
                # Find the downloaded file
                video_id = info.get("id")
                video_path = self.temp_dir / f"{video_id}.mp4"
                
                # If merge didn't happen, look for other extensions
                if not video_path.exists():
                    for ext in [".mkv", ".webm", ".avi"]:
                        test_path = self.temp_dir / f"{video_id}{ext}"
                        if test_path.exists():
                            video_path = test_path
                            break
                
                if not video_path.exists():
                    raise FileNotFoundError(
                        f"Downloaded video not found. Info: {info.get('title', 'Unknown')}"
                    )
                
                logger.info(f"YouTube video downloaded: {video_path}")
                
                return VideoInfo(
                    path=str(video_path),
                    duration=float(info.get("duration", 0)),
                    width=int(info.get("width", 0)),
                    height=int(info.get("height", 0)),
                    fps=float(info.get("fps", 30)),
                    format="mp4",
                    size_bytes=video_path.stat().st_size,
                    source="youtube",
                    title=info.get("title"),
                    thumbnail=info.get("thumbnail")
                )
                
        except Exception as e:
            logger.error(f"Error downloading YouTube video: {e}")
            raise
    
    def _validate_local_file(self, file_path: Path) -> VideoInfo:
        """
        Validate local video file and extract metadata.
        
        Args:
            file_path: Path to video file
            
        Returns:
            VideoInfo object
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Video file not found: {file_path}")
        
        if file_path.suffix.lower() not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format: {file_path.suffix}. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )
        
        # Check file size limit
        max_size_gb = self.config.get("video_import.max_file_size_gb", 10)
        max_size_bytes = max_size_gb * 1024 * 1024 * 1024
        
        file_size = file_path.stat().st_size
        if file_size > max_size_bytes:
            raise ValueError(
                f"File too large: {file_size / (1024**3):.2f}GB. "
                f"Maximum allowed: {max_size_gb}GB"
            )
        
        # Extract metadata using ffprobe
        metadata = self._get_video_metadata(file_path)
        
        logger.info(f"Local video validated: {file_path}")
        
        return VideoInfo(
            path=str(file_path),
            duration=metadata["duration"],
            width=metadata["width"],
            height=metadata["height"],
            fps=metadata["fps"],
            format=file_path.suffix.lower().replace(".", ""),
            size_bytes=file_size,
            source="local",
            title=file_path.stem
        )
    
    def _get_video_metadata(self, file_path: Path) -> Dict:
        """
        Extract video metadata using ffprobe.
        
        Args:
            file_path: Path to video file
            
        Returns:
            Dictionary with video metadata
        """
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(file_path)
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
            
            # Find video stream
            video_stream = None
            for stream in data.get("streams", []):
                if stream.get("codec_type") == "video":
                    video_stream = stream
                    break
            
            if not video_stream:
                raise ValueError("No video stream found")
            
            format_info = data.get("format", {})
            
            return {
                "duration": float(format_info.get("duration", 0)),
                "width": int(video_stream.get("width", 0)),
                "height": int(video_stream.get("height", 0)),
                "fps": float(video_stream.get("r_frame_rate", "30/1").split("/")[0]) / 
                       float(video_stream.get("r_frame_rate", "30/1").split("/")[1] or 1),
            }
            
        except subprocess.CalledProcessError as e:
            logger.error(f"ffprobe error: {e.stderr}")
            raise ValueError(f"Failed to read video metadata: {e}")
    
    def get_supported_formats(self) -> List[str]:
        """Return list of supported video formats."""
        return self.SUPPORTED_FORMATS.copy()
    
    def cleanup_temp(self) -> None:
        """Clean up temporary directory."""
        if self.temp_dir.exists():
            for file in self.temp_dir.glob("*"):
                try:
                    file.unlink()
                except Exception as e:
                    logger.warning(f"Could not delete temp file {file}: {e}")


def import_video(source: Union[str, Path], config: Optional[Config] = None) -> VideoInfo:
    """
    Convenience function to import a video.
    
    Args:
        source: Local file path or YouTube URL
        config: Optional configuration
        
    Returns:
        VideoInfo object
    """
    importer = VideoImporter(config)
    return importer.import_video(source)
