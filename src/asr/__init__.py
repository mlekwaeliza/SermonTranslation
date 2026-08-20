"""
Automatic Speech Recognition (ASR) module using Faster-Whisper.

Features:
- High-accuracy speech-to-text with Swahili support
- Word-level timestamps
- Voice activity detection (VAD)
- Multi-speaker detection
- Long-form transcription support
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

try:
    from faster_whisper import WhisperModel
    FASTER_WHISPER_AVAILABLE = True
except ImportError:
    WhisperModel = None
    FASTER_WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed. Install with: pip install faster-whisper")

from src.utils.config import Config


@dataclass
class WordSegment:
    """Word-level segment with timestamp."""
    start: float
    end: float
    word: str
    probability: float


@dataclass
class Segment:
    """Transcription segment."""
    id: int
    start: float
    end: float
    text: str
    words: List[WordSegment]
    speaker: Optional[str] = None


@dataclass
class TranscriptionResult:
    """Complete transcription result."""
    text: str
    segments: List[Segment]
    language: str
    duration: float
    words: List[WordSegment]


class ASREngine:
    """Automatic Speech Recognition engine using Faster-Whisper."""
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize ASR engine.
        
        Args:
            config: Configuration object
        """
        self.config = config or Config()
        
        # Get model settings from config
        model_name = self.config.get(
            "models.asr.model_name",
            "Systran/faster-whisper-large-v3"
        )
        device = self.config.get("hardware.device", "cuda")
        compute_type = self.config.get("hardware.compute_type", "float16")
        
        logger.info(f"Loading ASR model: {model_name} on {device}")
        
        # Determine model size from name
        model_size = self._extract_model_size(model_name)
        
        self.model = WhisperModel(
            model_size=model_size if model_size else "large-v3",
            device=device,
            compute_type=compute_type,
            download_root=self.config.get("models.asr.local_path", None)
        )
        
        logger.info("ASR model loaded successfully")
    
    def _extract_model_size(self, model_name: str) -> Optional[str]:
        """Extract model size from model name."""
        size_keywords = ["tiny", "base", "small", "medium", "large"]
        for keyword in size_keywords:
            if keyword in model_name.lower():
                return keyword
        return None
    
    def transcribe(
        self,
        audio_path: Union[str, Path],
        language: Optional[str] = None,
        task: str = "transcribe",
        beam_size: int = 5,
        vad_filter: bool = True,
        word_timestamps: bool = True
    ) -> TranscriptionResult:
        """
        Transcribe audio file to text.
        
        Args:
            audio_path: Path to audio file
            language: Source language code (e.g., 'en', 'sw')
            task: Task type ('transcribe' or 'translate')
            beam_size: Beam size for decoding
            vad_filter: Enable voice activity detection
            word_timestamps: Include word-level timestamps
            
        Returns:
            TranscriptionResult with text and segments
        """
        audio_path = Path(audio_path)
        
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        # Get ASR settings from config
        if language is None:
            language = self.config.get("asr.language", "en")
        
        vad_params = self.config.get("asr.vad_parameters", {})
        
        logger.info(f"Transcribing {audio_path} (language: {language})")
        
        # Prepare options
        options = {
            "beam_size": beam_size,
            "vad_filter": vad_filter,
            "word_timestamps": word_timestamps,
        }
        
        if vad_filter and vad_params:
            options["vad_parameters"] = vad_params
        
        if language:
            options["language"] = language
        
        # Run transcription
        segments_gen, info = self.model.transcribe(
            str(audio_path),
            **options
        )
        
        # Process segments
        segments = []
        all_words = []
        
        for segment in segments_gen:
            word_segments = []
            
            if hasattr(segment, 'words') and segment.words:
                for word in segment.words:
                    ws = WordSegment(
                        start=word.start,
                        end=word.end,
                        word=word.word,
                        probability=word.probability
                    )
                    word_segments.append(ws)
                    all_words.append(ws)
            
            seg = Segment(
                id=len(segments),
                start=segment.start,
                end=segment.end,
                text=segment.text,
                words=word_segments,
                speaker=None  # Speaker diarization can be added later
            )
            segments.append(seg)
        
        # Combine all text
        full_text = " ".join([seg.text.strip() for seg in segments])
        
        result = TranscriptionResult(
            text=full_text,
            segments=segments,
            language=info.language,
            duration=info.duration,
            words=all_words
        )
        
        logger.info(
            f"Transcription complete: {len(segments)} segments, "
            f"{len(all_words)} words, duration: {info.duration:.2f}s"
        )
        
        return result
    
    def transcribe_with_speakers(
        self,
        audio_path: Union[str, Path],
        num_speakers: Optional[int] = None
    ) -> TranscriptionResult:
        """
        Transcribe with speaker diarization.
        
        Note: This is a placeholder. Full speaker diarization requires
        additional libraries like pyannote.audio.
        
        Args:
            audio_path: Path to audio file
            num_speakers: Expected number of speakers
            
        Returns:
            TranscriptionResult with speaker labels
        """
        logger.warning(
            "Speaker diarization not fully implemented. "
            "Using basic transcription."
        )
        return self.transcribe(audio_path)
    
    def save_transcription(
        self,
        result: TranscriptionResult,
        output_path: Union[str, Path],
        format: str = "json"
    ) -> Path:
        """
        Save transcription to file.
        
        Args:
            result: TranscriptionResult to save
            output_path: Output file path
            format: Output format ('json', 'txt', 'srt')
            
        Returns:
            Path to saved file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if format == "json":
            data = {
                "text": result.text,
                "language": result.language,
                "duration": result.duration,
                "segments": [
                    {
                        "id": seg.id,
                        "start": seg.start,
                        "end": seg.end,
                        "text": seg.text,
                        "words": [
                            {"start": w.start, "end": w.end, "word": w.word}
                            for w in seg.words
                        ]
                    }
                    for seg in result.segments
                ]
            }
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        
        elif format == "txt":
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(result.text)
        
        elif format == "srt":
            self._save_as_srt(result, output_path)
        
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        logger.info(f"Transcription saved to {output_path}")
        return output_path
    
    def _save_as_srt(self, result: TranscriptionResult, path: Path) -> None:
        """Save transcription as SRT subtitle file."""
        with open(path, "w", encoding="utf-8") as f:
            for i, seg in enumerate(result.segments, 1):
                start = self._format_srt_time(seg.start)
                end = self._format_srt_time(seg.end)
                text = seg.text.strip()
                
                f.write(f"{i}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")
    
    def _format_srt_time(self, seconds: float) -> str:
        """Format seconds as SRT timestamp."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def transcribe_audio(
    audio_path: Union[str, Path],
    config: Optional[Config] = None
) -> TranscriptionResult:
    """
    Convenience function to transcribe audio.
    
    Args:
        audio_path: Path to audio file
        config: Optional configuration
        
    Returns:
        TranscriptionResult
    """
    engine = ASREngine(config)
    return engine.transcribe(audio_path)
