"""
Unit tests for the Swahili Dubbing Platform.
"""

import pytest
from pathlib import Path
import tempfile
import os


class TestConfig:
    """Tests for configuration module."""
    
    def test_config_load_default(self):
        """Test loading default configuration."""
        from src.utils.config import Config
        
        config = Config()
        assert config is not None
        assert isinstance(config.get("pipeline.temp_dir", str), str)
    
    def test_config_get_nested_value(self):
        """Test retrieving nested configuration values."""
        from src.utils.config import Config
        
        config = Config()
        # Test accessing nested values with dot notation
        value = config.get("asr.model", "default")
        assert value is not None
    
    def test_config_override(self):
        """Test configuration overrides."""
        from src.utils.config import Config
        
        config = Config()
        overrides = {"pipeline.temp_dir": "/tmp/test"}
        config.override(overrides)
        assert config.get("pipeline.temp_dir") == "/tmp/test"


class TestVideoImport:
    """Tests for video import module."""
    
    def test_video_info_dataclass(self):
        """Test VideoInfo dataclass creation."""
        from src.video_import import VideoInfo
        
        info = VideoInfo(
            path="/test/video.mp4",
            duration=120.5,
            width=1920,
            height=1080,
            fps=30.0,
            format="mp4",
            size_bytes=1024000,
            source="local",
            title="Test Video",
            thumbnail=None
        )
        assert info.duration == 120.5
        assert info.width == 1920
    
    def test_video_importer_initialization(self):
        """Test VideoImporter initialization."""
        from src.video_import import VideoImporter
        from src.utils.config import Config
        
        config = Config()
        importer = VideoImporter(config)
        assert importer is not None
    
    def test_youtube_url_detection(self):
        """Test YouTube URL detection."""
        from src.video_import import VideoImporter
        from src.utils.config import Config
        
        config = Config()
        importer = VideoImporter(config)
        
        # Test various YouTube URL formats
        urls = [
            "https://youtube.com/watch?v=abc123",
            "https://www.youtube.com/watch?v=abc123",
            "https://youtu.be/abc123",
        ]
        
        for url in urls:
            assert importer.is_youtube_url(url)


class TestAudioExtraction:
    """Tests for audio extraction module."""
    
    def test_audio_extractor_initialization(self):
        """Test AudioExtractor initialization."""
        from src.audio_extraction import AudioExtractor
        from src.utils.config import Config
        
        config = Config()
        extractor = AudioExtractor(config)
        assert extractor is not None
    
    def test_supported_formats(self):
        """Test supported audio formats."""
        from src.audio_extraction import AudioExtractor
        from src.utils.config import Config
        
        config = Config()
        extractor = AudioExtractor(config)
        
        # Should support common formats
        assert "wav" in extractor.supported_formats
        assert "mp3" in extractor.supported_formats


class TestASR:
    """Tests for automatic speech recognition module."""
    
    def test_asr_engine_initialization(self):
        """Test ASREngine initialization."""
        from src.asr import ASREngine
        from src.utils.config import Config
        
        config = Config()
        engine = ASREngine(config)
        assert engine is not None
    
    def test_transcription_result_dataclass(self):
        """Test TranscriptionResult dataclass."""
        from src.asr import TranscriptionResult, Segment, WordSegment
        
        segment = Segment(
            id=1,
            start=0.0,
            end=5.0,
            text="Hello world",
            words=[]
        )
        
        result = TranscriptionResult(
            text="Hello world",
            segments=[segment],
            language="en",
            duration=5.0,
            words=[]
        )
        
        assert len(result.segments) == 1
        assert result.language == "en"


class TestTranslation:
    """Tests for translation module."""
    
    def test_translation_engine_initialization(self):
        """Test TranslationEngine initialization."""
        from src.translation import TranslationEngine
        from src.utils.config import Config
        
        config = Config()
        engine = TranslationEngine(config)
        assert engine is not None
    
    def test_theological_glossary_loading(self):
        """Test theological glossary loading."""
        from src.translation import TranslationEngine
        from src.utils.config import Config
        
        config = Config()
        engine = TranslationEngine(config)
        
        # Check that glossary has entries
        assert len(engine.glossary) > 0
    
    def test_scripture_reference_preservation(self):
        """Test scripture reference preservation pattern."""
        from src.translation import TranslationEngine
        from src.utils.config import Config
        
        config = Config()
        engine = TranslationEngine(config)
        
        # Test pattern matching for Bible references
        test_cases = [
            "John 3:16",
            "Genesis 1:1",
            "Psalm 23:1-6",
        ]
        
        for text in test_cases:
            # Should detect and preserve scripture references
            preserved = engine.preserve_scripture_references(text)
            assert preserved is not None


class TestTTS:
    """Tests for text-to-speech module."""
    
    def test_tts_engine_initialization(self):
        """Test TTSEngine initialization."""
        from src.tts import TTSEngine
        from src.utils.config import Config
        
        config = Config()
        engine = TTSEngine(config)
        assert engine is not None
    
    def test_voice_selection(self):
        """Test voice selection functionality."""
        from src.tts import TTSEngine
        from src.utils.config import Config
        
        config = Config()
        engine = TTSEngine(config)
        
        # Should have available voices
        voices = engine.get_available_voices()
        assert isinstance(voices, list)


class TestSynchronization:
    """Tests for audio synchronization module."""
    
    def test_synchronizer_initialization(self):
        """Test AudioSynchronizer initialization."""
        from src.synchronization import AudioSynchronizer
        from src.utils.config import Config
        
        config = Config()
        sync = AudioSynchronizer(config)
        assert sync is not None


class TestSubtitles:
    """Tests for subtitle generation module."""
    
    def test_subtitle_generator_initialization(self):
        """Test SubtitleGenerator initialization."""
        from src.subtitles import SubtitleGenerator
        from src.utils.config import Config
        
        config = Config()
        generator = SubtitleGenerator(config)
        assert generator is not None
    
    def test_srt_format_generation(self):
        """Test SRT subtitle format generation."""
        from src.subtitles import SubtitleGenerator
        from src.asr import Segment
        from src.utils.config import Config
        
        config = Config()
        generator = SubtitleGenerator(config)
        
        segments = [
            Segment(id=1, start=0.0, end=3.0, text="Hello", words=[]),
            Segment(id=2, start=3.5, end=6.0, text="World", words=[]),
        ]
        
        srt_content = generator.generate_srt(segments)  # No output_path, returns string
        assert "00:00:00,000" in srt_content
        assert "Hello" in srt_content
    
    def test_vtt_format_generation(self):
        """Test VTT subtitle format generation."""
        from src.subtitles import SubtitleGenerator
        from src.asr import Segment
        from src.utils.config import Config
        
        config = Config()
        generator = SubtitleGenerator(config)
        
        segments = [
            Segment(id=1, start=0.0, end=3.0, text="Hello", words=[]),
        ]
        
        vtt_content = generator.generate_vtt(segments)  # No output_path, returns string
        assert "WEBVTT" in vtt_content


class TestRendering:
    """Tests for video rendering module."""
    
    def test_renderer_initialization(self):
        """Test VideoRenderer initialization."""
        from src.rendering import VideoRenderer
        from src.utils.config import Config
        
        config = Config()
        renderer = VideoRenderer(config)
        assert renderer is not None


class TestPipeline:
    """Tests for main pipeline orchestration."""
    
    def test_pipeline_initialization(self):
        """Test DubbingPipeline initialization."""
        from src.pipeline import DubbingPipeline
        from src.utils.config import Config
        
        config = Config()
        pipeline = DubbingPipeline(config)
        assert pipeline is not None
    
    def test_pipeline_result_dataclass(self):
        """Test PipelineResult dataclass."""
        from src.pipeline import PipelineResult
        from pathlib import Path
        
        result = PipelineResult(
            success=True,
            output_video=Path("/test/output.mp4"),
            subtitles={"sw": Path("/test/subtitles_sw.srt"), "en": Path("/test/subtitles_en.srt")},
            transcript_en=Path("/test/transcript_en.json"),
            transcript_sw=Path("/test/transcript_sw.json"),
            duration_seconds=120.5
        )
        
        assert result.success is True
        assert result.duration_seconds == 120.5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
