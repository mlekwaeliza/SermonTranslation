"""
Text-to-Speech (TTS) Module

Supports multiple TTS backends:
- XTTS v2 (Coqui) - High quality, voice cloning capable, natural speech
- Piper - Fast, lightweight, good for CPU deployment
- Bark - Experimental, highly expressive

Features:
- Multiple Swahili voices (male/female)
- Voice cloning from reference audio
- Emotional expression control
- Adjustable speaking speed
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Union
from dataclasses import dataclass
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class SpeechSegment:
    """Represents a generated speech segment."""
    id: int
    text: str
    audio_path: str
    duration: float
    speaker: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class TTSEngine:
    """
    Main TTS engine supporting multiple backends.
    
    Features:
    - Natural Swahili voice generation
    - Voice cloning from reference audio
    - Speed and pitch control
    - Batch processing
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.backend = config.get('backend', 'xtts')  # xtts, piper, bark
        self.voice_name = config.get('voice_name', 'default')
        self.voice_path = config.get('voice_path', None)
        self.device = config.get('device', 'cuda')
        self.speed = config.get('speed', 1.0)
        self.output_dir = Path(config.get('output_dir', 'output/tts'))
        
        self.model = None
        self.speaker_wav = None
        self.language = config.get('language', 'sw')
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def _load_model(self):
        """Load the TTS model."""
        if self.model is not None:
            return
        
        logger.info(f"Loading TTS model: {self.backend}")
        
        if self.backend == 'xtts':
            self._load_xtts_model()
        elif self.backend == 'piper':
            self._load_piper_model()
        elif self.backend == 'bark':
            self._load_bark_model()
        else:
            raise ValueError(f"Unknown TTS backend: {self.backend}")
    
    def _load_xtts_model(self):
        """Load XTTS v2 model."""
        try:
            from TTS.api import TTS
            
            model_name = self.config.get('model_name', 'tts_models/multilingual/multi-dataset/xtts_v2')
            logger.info(f"Loading XTTS model: {model_name}")
            
            # Load model
            if self.device == 'cuda':
                self.model = TTS(model_name=model_name).to('cuda')
            else:
                self.model = TTS(model_name=model_name)
            
            # Load speaker voice if specified
            if self.voice_path:
                self.speaker_wav = str(self.voice_path)
                logger.info(f"Using speaker voice from: {self.voice_path}")
            
            logger.info("XTTS model loaded successfully")
        except ImportError:
            logger.error("TTS library not installed. Run: pip install TTS")
            raise
        except Exception as e:
            logger.error(f"Failed to load XTTS model: {e}")
            raise
    
    def _load_piper_model(self):
        """Load Piper TTS model."""
        try:
            from piper import PiperVoice
            
            model_path = self.config.get('model_path', 'models/piper/swahili.onnx')
            config_path = self.config.get('config_path', 'models/piper/swahili.json')
            
            logger.info(f"Loading Piper model: {model_path}")
            self.model = PiperVoice.load(model_path, config_path=config_path)
            
            logger.info("Piper model loaded successfully")
        except ImportError:
            logger.error("piper-tts not installed. Run: pip install piper-tts")
            raise
        except Exception as e:
            logger.error(f"Failed to load Piper model: {e}")
            raise
    
    def _load_bark_model(self):
        """Load Bark TTS model."""
        try:
            from bark import SAMPLE_RATE, generate_audio, preload_models
            
            logger.info("Loading Bark models...")
            preload_models()
            
            self.model = {
                'generate_audio': generate_audio,
                'sample_rate': SAMPLE_RATE
            }
            
            logger.info("Bark models loaded successfully")
        except ImportError:
            logger.error("bark library not installed. Run: pip install git+https://github.com/suno-ai/bark.git")
            raise
        except Exception as e:
            logger.error(f"Failed to load Bark model: {e}")
            raise
    
    def generate_speech(self, text: str, output_filename: Optional[str] = None) -> str:
        """
        Generate speech from text.
        
        Args:
            text: Text to synthesize
            output_filename: Optional output filename
            
        Returns:
            Path to generated audio file
        """
        self._load_model()
        
        if self.backend == 'xtts':
            return self._generate_xtts(text, output_filename)
        elif self.backend == 'piper':
            return self._generate_piper(text, output_filename)
        elif self.backend == 'bark':
            return self._generate_bark(text, output_filename)
        else:
            raise ValueError(f"Unknown backend: {self.backend}")
    
    def _generate_xtts(self, text: str, output_filename: Optional[str] = None) -> str:
        """Generate speech using XTTS."""
        import tempfile
        
        if output_filename:
            output_path = self.output_dir / output_filename
        else:
            output_path = self.output_dir / f"speech_{len(list(self.output_dir.glob('*.wav')))}.wav"
        
        try:
            # Generate speech
            if self.speaker_wav:
                # Use voice cloning
                self.model.tts_to_file(
                    text=text,
                    language=self.language,
                    speaker_wav=self.speaker_wav,
                    file_path=str(output_path),
                    speed=self.speed
                )
            else:
                # Use default voice
                self.model.tts_to_file(
                    text=text,
                    language=self.language,
                    file_path=str(output_path),
                    speed=self.speed
                )
            
            logger.info(f"Generated speech: {output_path} ({len(text)} chars)")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"XTTS generation failed: {e}")
            raise
    
    def _generate_piper(self, text: str, output_filename: Optional[str] = None) -> str:
        """Generate speech using Piper."""
        if output_filename:
            output_path = self.output_dir / output_filename
        else:
            output_path = self.output_dir / f"speech_{len(list(self.output_dir.glob('*.wav')))}.wav"
        
        try:
            import wave
            
            # Generate audio
            audio_data = self.model.synthesize(text)
            
            # Save to WAV file
            with wave.open(str(output_path), 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(22050)
                wf.writeframes(audio_data)
            
            logger.info(f"Generated speech: {output_path} ({len(text)} chars)")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Piper generation failed: {e}")
            raise
    
    def _generate_bark(self, text: str, output_filename: Optional[str] = None) -> str:
        """Generate speech using Bark."""
        from scipy.io.wavfile import write as write_wav
        
        if output_filename:
            output_path = self.output_dir / output_filename
        else:
            output_path = self.output_dir / f"speech_{len(list(self.output_dir.glob('*.wav')))}.wav"
        
        try:
            # Generate audio
            audio_array = self.model['generate_audio'](text)
            
            # Save to WAV file
            write_wav(str(output_path), self.model['sample_rate'], audio_array)
            
            logger.info(f"Generated speech: {output_path} ({len(text)} chars)")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"Bark generation failed: {e}")
            raise
    
    def generate_from_segments(self, segments: List[Dict], output_prefix: str = "segment") -> List[SpeechSegment]:
        """
        Generate speech from multiple segments (translated text).
        
        Args:
            segments: List of dicts with 'text', 'id', 'start', 'end' keys
            output_prefix: Prefix for output filenames
            
        Returns:
            List of SpeechSegment objects
        """
        results = []
        
        for i, segment in enumerate(segments):
            text = segment.get('translated_text', segment.get('text', ''))
            
            if not text.strip():
                continue
            
            logger.debug(f"Generating speech for segment {i+1}/{len(segments)}")
            
            try:
                output_filename = f"{output_prefix}_{segment.get('id', i):04d}.wav"
                audio_path = self.generate_speech(text, output_filename)
                
                # Get audio duration
                duration = self._get_audio_duration(audio_path)
                
                result = SpeechSegment(
                    id=segment.get('id', i),
                    text=text,
                    audio_path=audio_path,
                    duration=duration,
                    speaker=segment.get('speaker'),
                    start_time=segment.get('start'),
                    end_time=segment.get('end')
                )
                results.append(result)
                
            except Exception as e:
                logger.error(f"Speech generation failed for segment {i}: {e}")
                # Continue with next segment
        
        return results
    
    def _get_audio_duration(self, audio_path: str) -> float:
        """Get duration of audio file in seconds."""
        try:
            import wave
            
            with wave.open(audio_path, 'rb') as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                duration = frames / float(rate)
            
            return duration
        except Exception as e:
            logger.warning(f"Could not get audio duration: {e}")
            return 0.0
    
    def concatenate_segments(self, segments: List[SpeechSegment], output_path: str, 
                            silence_duration: float = 0.1) -> str:
        """
        Concatenate multiple speech segments into a single audio file.
        
        Args:
            segments: List of SpeechSegment objects
            output_path: Path to output audio file
            silence_duration: Duration of silence between segments (seconds)
            
        Returns:
            Path to concatenated audio file
        """
        try:
            import wave
            from pydub import AudioSegment
            
            # Create silent segment
            silence = AudioSegment.silent(duration=int(silence_duration * 1000))
            
            # Combine all segments
            combined = AudioSegment.empty()
            
            for segment in segments:
                # Load audio segment
                audio = AudioSegment.from_wav(segment.audio_path)
                combined += audio + silence
            
            # Export combined audio
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            combined.export(str(output_file), format="wav")
            
            logger.info(f"Concatenated {len(segments)} segments into {output_file}")
            return str(output_file)
            
        except ImportError:
            logger.error("pydub not installed. Run: pip install pydub")
            raise
        except Exception as e:
            logger.error(f"Concatenation failed: {e}")
            raise
    
    def adjust_speed(self, audio_path: str, speed_factor: float, output_path: str) -> str:
        """
        Adjust playback speed of audio file.
        
        Args:
            audio_path: Path to input audio file
            speed_factor: Speed multiplier (>1 faster, <1 slower)
            output_path: Path to output audio file
            
        Returns:
            Path to adjusted audio file
        """
        try:
            from pydub import AudioSegment, effects
            
            audio = AudioSegment.from_wav(audio_path)
            
            # Adjust speed by changing frame rate
            new_sample_rate = int(audio.frame_rate * speed_factor)
            adjusted = audio._spawn(audio.raw_data, overrides={
                'frame_rate': new_sample_rate
            })
            
            # Set back to original sample rate
            adjusted = adjusted.set_frame_rate(audio.frame_rate)
            
            # Export
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            adjusted.export(str(output_file), format="wav")
            
            logger.info(f"Adjusted speed of {audio_path} by factor {speed_factor}")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Speed adjustment failed: {e}")
            raise


# Factory function
def get_tts_engine(config: dict) -> TTSEngine:
    """Factory function to create TTS engine."""
    return TTSEngine(config)