"""
Video Rendering Module

Combines video, dubbed audio, and subtitles into final output.

Features:
- FFmpeg-based rendering
- Multiple output formats
- Subtitle burning (hardcoded) or embedding (soft)
- Audio track management
- Quality control
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
import subprocess

logger = logging.getLogger(__name__)


class VideoRenderer:
    """
    Render final video with dubbed audio and optional subtitles.
    
    Features:
    - Replace original audio with dubbed audio
    - Burn in subtitles (hardcoded)
    - Embed subtitles as soft tracks
    - Multiple output formats and quality settings
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.output_dir = Path(config.get('output_dir', 'output/final'))
        self.video_codec = config.get('video_codec', 'libx264')
        self.audio_codec = config.get('audio_codec', 'aac')
        self.video_bitrate = config.get('video_bitrate', '4M')
        self.audio_bitrate = config.get('audio_bitrate', '192k')
        self.crf = config.get('crf', 23)  # Constant Rate Factor for quality
        self.preset = config.get('preset', 'medium')
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def render_with_dubbed_audio(self, video_path: str,
                                 audio_path: str,
                                 output_path: str,
                                 subtitle_path: Optional[str] = None,
                                 burn_subtitles: bool = False) -> str:
        """
        Render video with dubbed audio, optionally with subtitles.
        
        Args:
            video_path: Path to original video
            audio_path: Path to dubbed audio
            output_path: Path to output video
            subtitle_path: Optional path to subtitle file
            burn_subtitles: Whether to hardcode subtitles
            
        Returns:
            Path to rendered video
        """
        video_file = Path(video_path)
        audio_file = Path(audio_path)
        output_file = Path(output_path)
        
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        if not video_file.exists():
            raise FileNotFoundError(f"Video file not found: {video_file}")
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
        
        try:
            # Build FFmpeg command
            cmd = [
                'ffmpeg', '-y',  # Overwrite output
                '-i', str(video_file),  # Input video
                '-i', str(audio_file),  # Input dubbed audio
            ]
            
            # Map streams: video from first input, audio from second
            cmd.extend(['-map', '0:v', '-map', '1:a'])
            
            # Video codec settings
            cmd.extend([
                '-c:v', self.video_codec,
                '-crf', str(self.crf),
                '-preset', self.preset,
            ])
            
            # Audio codec settings
            cmd.extend([
                '-c:a', self.audio_codec,
                '-b:a', self.audio_bitrate,
            ])
            
            # Handle subtitles
            if subtitle_path and Path(subtitle_path).exists():
                if burn_subtitles:
                    # Hardcode subtitles into video
                    subtitle_file = Path(subtitle_path)
                    ext = subtitle_file.suffix.lower()
                    
                    if ext in ['.srt', '.vtt']:
                        # Use subtitles filter
                        cmd.extend([
                            '-vf', f"subtitles={str(subtitle_file).replace(':', '\\:')}"
                        ])
                    elif ext == '.ass':
                        # ASS subtitles need libass
                        cmd.extend([
                            '-vf', f"ass={str(subtitle_file).replace(':', '\\:')}"
                        ])
                else:
                    # Embed as soft subtitle track
                    cmd.extend(['-map', '2:s:0'])
                    cmd.extend(['-i', str(subtitle_path)])
                    cmd.extend(['-c:s', 'mov_text'])  # Subtitle codec for MP4
            
            # Additional settings
            cmd.extend([
                '-shortest',  # End when shortest stream ends
                '-pix_fmt', 'yuv420p',  # Compatible pixel format
            ])
            
            cmd.append(str(output_file))
            
            logger.info(f"Rendering video: {' '.join(cmd)}")
            
            # Execute FFmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout
            )
            
            if result.returncode != 0:
                logger.error(f"FFmpeg error: {result.stderr}")
                raise RuntimeError(f"FFmpeg failed with code {result.returncode}: {result.stderr}")
            
            logger.info(f"Rendered video: {output_file}")
            return str(output_file)
            
        except subprocess.TimeoutExpired:
            logger.error("Rendering timed out after 1 hour")
            raise
        except FileNotFoundError:
            logger.error("FFmpeg not found. Install with: sudo apt install ffmpeg")
            raise
        except Exception as e:
            logger.error(f"Rendering failed: {e}")
            raise
    
    def create_multitrack_video(self, video_path: str,
                               audio_tracks: List[Dict],
                               output_path: str,
                               subtitle_tracks: Optional[List[Dict]] = None) -> str:
        """
        Create video with multiple audio tracks (for multilingual support).
        
        Args:
            video_path: Path to original video
            audio_tracks: List of dicts with 'path', 'language', 'name' keys
            output_path: Path to output video
            subtitle_tracks: Optional list of subtitle tracks
            
        Returns:
            Path to rendered video
        """
        video_file = Path(video_path)
        output_file = Path(output_path)
        
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Build FFmpeg command
            cmd = ['ffmpeg', '-y', '-i', str(video_file)]
            
            # Add all audio inputs
            for i, track in enumerate(audio_tracks):
                cmd.extend(['-i', track['path']])
            
            # Map video stream
            stream_maps = ['0:v']
            
            # Map all audio streams
            for i in range(len(audio_tracks)):
                stream_maps.append(f'{i+1}:a')
            
            cmd.extend(['-map', '0:v'])
            for i in range(len(audio_tracks)):
                cmd.extend(['-map', f'{i+1}:a'])
            
            # Video codec
            cmd.extend([
                '-c:v', 'copy',  # Copy video without re-encoding
                '-c:a', self.audio_codec,
                '-b:a', self.audio_bitrate,
            ])
            
            # Set metadata for each audio track
            for i, track in enumerate(audio_tracks):
                cmd.extend([
                    f'-metadata:s:a:{i}', f"language={track.get('language', 'und')}",
                ])
                if 'name' in track:
                    cmd.extend([
                        f'-metadata:s:a:{i}', f"title={track['name']}",
                    ])
            
            # Handle subtitle tracks
            if subtitle_tracks:
                for i, sub_track in enumerate(subtitle_tracks):
                    cmd.extend(['-i', sub_track['path']])
                    sub_index = len(audio_tracks) + i
                    cmd.extend(['-map', f'{sub_index}:s'])
                    cmd.extend([
                        f'-metadata:s:s:{i}', f"language={sub_track.get('language', 'und')}",
                    ])
            
            cmd.extend([
                '-shortest',
                str(output_file)
            ])
            
            logger.info(f"Creating multitrack video: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600
            )
            
            if result.returncode != 0:
                logger.error(f"FFmpeg error: {result.stderr}")
                raise RuntimeError(f"FFmpeg failed: {result.stderr}")
            
            logger.info(f"Created multitrack video: {output_file}")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Multitrack creation failed: {e}")
            raise
    
    def extract_audio(self, video_path: str, output_path: str,
                     audio_format: str = 'wav') -> str:
        """
        Extract audio from video file.
        
        Args:
            video_path: Path to video file
            output_path: Path to output audio file
            audio_format: Output format (wav, mp3, aac, etc.)
            
        Returns:
            Path to extracted audio
        """
        video_file = Path(video_path)
        output_file = Path(output_path)
        
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', str(video_file),
                '-vn',  # No video
                '-acodec', 'pcm_s16le' if audio_format == 'wav' else self.audio_codec,
                '-ar', '44100',
                '-ac', '2',
            ]
            
            if audio_format != 'wav':
                cmd.extend(['-b:a', self.audio_bitrate])
            
            cmd.append(str(output_file))
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise RuntimeError(f"FFmpeg failed: {result.stderr}")
            
            logger.info(f"Extracted audio: {output_file}")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Audio extraction failed: {e}")
            raise
    
    def get_video_info(self, video_path: str) -> Dict:
        """
        Get video file information using ffprobe.
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dict with video information
        """
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                str(video_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise RuntimeError(f"ffprobe failed: {result.stderr}")
            
            info = json.loads(result.stdout)
            
            video_info = {
                'duration': float(info.get('format', {}).get('duration', 0)),
                'size': int(info.get('format', {}).get('size', 0)),
                'bitrate': int(info.get('format', {}).get('bit_rate', 0)),
                'streams': []
            }
            
            for stream in info.get('streams', []):
                stream_info = {
                    'type': stream.get('codec_type'),
                    'codec': stream.get('codec_name'),
                    'width': stream.get('width'),
                    'height': stream.get('height'),
                    'fps': stream.get('r_frame_rate'),
                    'sample_rate': stream.get('sample_rate'),
                    'channels': stream.get('channels'),
                }
                video_info['streams'].append(stream_info)
            
            return video_info
            
        except Exception as e:
            logger.error(f"Failed to get video info: {e}")
            return {}


# Factory function
def get_renderer(config: dict) -> VideoRenderer:
    """Factory function to create video renderer."""
    return VideoRenderer(config)