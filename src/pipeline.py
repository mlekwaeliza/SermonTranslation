"""
Main processing pipeline for the Swahili Dubbing Platform.

Orchestrates all components:
1. Video import
2. Audio extraction
3. Speech recognition
4. Translation
5. Text-to-speech
6. Audio synchronization
7. Subtitle generation
8. Video rendering
"""

import time
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union
from dataclasses import dataclass

logger = logging.getLogger(__name__)

from src.utils.config import Config, get_config
from src.video_import import VideoImporter, VideoInfo
from src.audio_extraction import AudioExtractor
from src.asr import ASREngine, TranscriptionResult


@dataclass
class PipelineResult:
    """Result of complete pipeline execution."""
    success: bool
    output_video: Optional[Path]
    subtitles: Dict[str, Path]
    transcript_en: Optional[Path]
    transcript_sw: Optional[Path]
    duration_seconds: float
    error_message: Optional[str] = None


class DubbingPipeline:
    """Main dubbing pipeline orchestrator."""
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize the dubbing pipeline.
        
        Args:
            config: Configuration object
        """
        self.config = config or get_config()
        self.temp_dir = Path(self.config.get("pipeline.temp_dir", "data/temp"))
        self.output_dir = Path(self.config.get("output.directory", "output"))
        
        # Create directories
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components (lazy loading)
        self._video_importer: Optional[VideoImporter] = None
        self._audio_extractor: Optional[AudioExtractor] = None
        self._asr_engine: Optional[ASREngine] = None
        self._translator = None
        self._tts_engine = None
        self._synchronizer = None
        self._subtitle_generator = None
        self._renderer = None
        
        logger.info("DubbingPipeline initialized")
    
    @property
    def video_importer(self) -> VideoImporter:
        """Lazy load video importer."""
        if self._video_importer is None:
            self._video_importer = VideoImporter(self.config)
        return self._video_importer
    
    @property
    def audio_extractor(self) -> AudioExtractor:
        """Lazy load audio extractor."""
        if self._audio_extractor is None:
            self._audio_extractor = AudioExtractor(self.config)
        return self._audio_extractor
    
    @property
    def asr_engine(self) -> ASREngine:
        """Lazy load ASR engine."""
        if self._asr_engine is None:
            self._asr_engine = ASREngine(self.config)
        return self._asr_engine
    
    def process(
        self,
        input_source: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        target_language: str = "sw"
    ) -> PipelineResult:
        """
        Process a video through the complete dubbing pipeline.
        
        Args:
            input_source: Local file path or YouTube URL
            output_path: Optional output video path
            target_language: Target language code (default: 'sw' for Swahili)
            
        Returns:
            PipelineResult with output paths and status
        """
        start_time = time.time()
        logger.info(f"Starting pipeline for: {input_source}")
        
        try:
            # Step 1: Import video
            logger.info("Step 1/8: Importing video...")
            video_info = self.video_importer.import_video(input_source)
            logger.info(f"Video imported: {video_info.title} ({video_info.duration:.2f}s)")
            
            # Step 2: Extract audio
            logger.info("Step 2/8: Extracting audio...")
            audio_path = self.audio_extractor.extract_audio(
                video_info.path,
                format="wav",
                sample_rate=16000
            )
            logger.info(f"Audio extracted: {audio_path}")
            
            # Step 3: Transcribe audio (ASR)
            logger.info("Step 3/8: Transcribing audio...")
            transcription = self.asr_engine.transcribe(audio_path)
            
            # Save English transcript
            en_transcript_path = self.temp_dir / f"{video_info.title}_en.json"
            self.asr_engine.save_transcription(transcription, en_transcript_path, "json")
            logger.info(f"English transcript saved: {en_transcript_path}")
            
            # Step 4: Translate to Swahili
            logger.info("Step 4/8: Translating to Swahili...")
            swahili_text = self._translate(transcription.text)
            
            # Save Swahili transcript
            sw_transcript_path = self.temp_dir / f"{video_info.title}_sw.txt"
            with open(sw_transcript_path, "w", encoding="utf-8") as f:
                f.write(swahili_text)
            logger.info(f"Swahili translation saved: {sw_transcript_path}")
            
            # Step 5: Generate Swahili speech (TTS)
            logger.info("Step 5/8: Generating Swahili speech...")
            swahili_audio_path = self._generate_speech(swahili_text)
            logger.info(f"Swahili audio generated: {swahili_audio_path}")
            
            # Step 6: Synchronize audio
            logger.info("Step 6/8: Synchronizing audio...")
            synced_audio_path = self._synchronize_audio(
                swahili_audio_path,
                transcription.segments
            )
            logger.info(f"Audio synchronized: {synced_audio_path}")
            
            # Step 7: Generate subtitles
            logger.info("Step 7/8: Generating subtitles...")
            subtitle_paths = self._generate_subtitles(
                transcription,
                swahili_text,
                video_info.title
            )
            logger.info(f"Subtitles generated: {list(subtitle_paths.keys())}")
            
            # Step 8: Render final video
            logger.info("Step 8/8: Rendering final video...")
            
            if output_path is None:
                output_path = self.output_dir / f"{video_info.title}_sw_dubbed.mp4"
            else:
                output_path = Path(output_path)
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            final_video = self._render_video(
                video_info.path,
                synced_audio_path,
                output_path,
                subtitle_paths
            )
            logger.info(f"Final video rendered: {final_video}")
            
            duration = time.time() - start_time
            
            result = PipelineResult(
                success=True,
                output_video=final_video,
                subtitles=subtitle_paths,
                transcript_en=en_transcript_path,
                transcript_sw=sw_transcript_path,
                duration_seconds=duration
            )
            
            logger.info(
                f"Pipeline completed successfully in {duration:.2f}s. "
                f"Output: {final_video}"
            )
            
            # Cleanup if configured
            if self.config.get("pipeline.cleanup_temp", True):
                self._cleanup_temp(video_info, audio_path)
            
            return result
            
        except Exception as e:
            logger.exception(f"Pipeline failed: {e}")
            duration = time.time() - start_time
            
            return PipelineResult(
                success=False,
                output_video=None,
                subtitles={},
                transcript_en=None,
                transcript_sw=None,
                duration_seconds=duration,
                error_message=str(e)
            )
    
    def _translate(self, text: str) -> str:
        """
        Translate text from English to Swahili.
        
        Args:
            text: English text to translate
            
        Returns:
            Swahili translation
        """
        # Placeholder - will be implemented in translation module
        logger.warning("Translation not fully implemented. Returning placeholder.")
        
        # For now, return a simple placeholder
        # In production, this would call the translation engine
        return f"[Swahili translation of: {text[:100]}...]"
    
    def _generate_speech(self, text: str) -> Path:
        """
        Generate speech from Swahili text.
        
        Args:
            text: Swahili text
            
        Returns:
            Path to generated audio file
        """
        # Placeholder - will be implemented in TTS module
        logger.warning("TTS not fully implemented. Creating silent audio.")
        
        # Create a placeholder audio file
        audio_path = self.temp_dir / "swahili_speech.wav"
        
        # Generate silent audio as placeholder (1 second per 10 chars)
        import subprocess
        duration = len(text) / 10  # Rough estimate
        
        cmd = [
            "ffmpeg",
            "-f", "lavfi",
            "-i", f"anullsrc=r=22050:cl=mono:d={duration}",
            "-y",
            str(audio_path)
        ]
        
        subprocess.run(cmd, check=True, capture_output=True)
        
        return audio_path
    
    def _synchronize_audio(
        self,
        audio_path: Path,
        segments: List
    ) -> Path:
        """
        Synchronize generated audio with original timing.
        
        Args:
            audio_path: Path to generated speech audio
            segments: Original transcription segments
            
        Returns:
            Path to synchronized audio
        """
        # Placeholder - will be implemented in synchronization module
        logger.warning("Audio synchronization not fully implemented.")
        return audio_path
    
    def _generate_subtitles(
        self,
        transcription: TranscriptionResult,
        swahili_text: str,
        title: str
    ) -> Dict[str, Path]:
        """
        Generate subtitle files.
        
        Args:
            transcription: Original transcription with timestamps
            swahili_text: Swahili translation
            title: Video title
            
        Returns:
            Dictionary mapping language codes to subtitle paths
        """
        # Placeholder - will be implemented in subtitles module
        logger.warning("Subtitle generation not fully implemented.")
        
        subtitle_paths = {}
        
        # Create basic SRT for English
        en_srt = self.temp_dir / f"{title}_en.srt"
        self.asr_engine.save_transcription(transcription, en_srt, "srt")
        subtitle_paths["en"] = en_srt
        
        # Create placeholder Swahili SRT
        sw_srt = self.temp_dir / f"{title}_sw.srt"
        with open(sw_srt, "w", encoding="utf-8") as f:
            f.write("1\n00:00:00,000 --> 00:00:05,000\nSwahili subtitles placeholder\n\n")
        subtitle_paths["sw"] = sw_srt
        
        return subtitle_paths
    
    def _render_video(
        self,
        video_path: Path,
        audio_path: Path,
        output_path: Path,
        subtitle_paths: Dict[str, Path]
    ) -> Path:
        """
        Render final dubbed video.
        
        Args:
            video_path: Original video path
            audio_path: Dubbed audio path
            output_path: Output video path
            subtitle_paths: Subtitle file paths
            
        Returns:
            Path to rendered video
        """
        # Placeholder - will be implemented in rendering module
        logger.warning("Video rendering not fully implemented.")
        
        import subprocess
        
        # Simple audio replacement without subtitles
        cmd = [
            "ffmpeg",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            "-y",
            str(output_path)
        ]
        
        subprocess.run(cmd, check=True, capture_output=True)
        
        return output_path
    
    def _cleanup_temp(self, video_info: VideoInfo, audio_path: Path) -> None:
        """Clean up temporary files."""
        try:
            # Keep transcripts, remove intermediate audio
            if audio_path.exists() and "temp" in str(audio_path):
                audio_path.unlink()
            logger.debug("Temporary files cleaned up")
        except Exception as e:
            logger.warning(f"Could not cleanup temp files: {e}")


def run_pipeline(
    input_source: Union[str, Path],
    output_path: Optional[Union[str, Path]] = None,
    config: Optional[Config] = None
) -> PipelineResult:
    """
    Convenience function to run the dubbing pipeline.
    
    Args:
        input_source: Local file path or YouTube URL
        output_path: Optional output video path
        config: Optional configuration
        
    Returns:
        PipelineResult
    """
    pipeline = DubbingPipeline(config)
    return pipeline.process(input_source, output_path)
