"""
Configuration loader for the Swahili Dubbing Platform.
"""

import os
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

logger = logging.getLogger(__name__)


class Config:
    """Configuration manager for the dubbing platform."""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration.
        
        Args:
            config_path: Path to configuration YAML file.
                        Defaults to config/config.yaml in project root.
        """
        if config_path is None:
            # Default to config/config.yaml relative to project root
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "config" / "config.yaml"
        
        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        self.load()
    
    def load(self) -> None:
        """Load configuration from YAML file."""
        if not self.config_path.exists():
            logger.warning(f"Config file not found: {self.config_path}")
            logger.info("Using default configuration")
            self._config = self._get_defaults()
            return
        
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f)
            logger.info(f"Configuration loaded from {self.config_path}")
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            self._config = self._get_defaults()
    
    def _get_defaults(self) -> Dict[str, Any]:
        """Return default configuration."""
        return {
            "app": {
                "name": "Swahili Dubbing Platform",
                "version": "0.1.0",
                "debug": False,
                "log_level": "INFO"
            },
            "hardware": {
                "device": "cuda",
                "gpu_id": 0,
                "compute_type": "float16",
                "num_workers": 4
            },
            "models": {
                "asr": {
                    "model_name": "Systran/faster-whisper-large-v3",
                    "local_path": ""
                },
                "translation": {
                    "model_name": "facebook/nllb-200-distilled-600M",
                    "local_path": ""
                },
                "tts": {
                    "model_name": "tts_models/multilingual/multi-dataset/xtts_v2",
                    "local_path": ""
                }
            },
            "asr": {
                "language": "en",
                "task": "transcribe",
                "beam_size": 5,
                "vad_filter": True,
                "word_timestamps": True
            },
            "translation": {
                "source_language": "eng_Latn",
                "target_language": "swh_Latn",
                "max_length": 512,
                "num_beams": 5,
                "preserve_scripture_refs": True,
                "preserve_names": True
            },
            "tts": {
                "speaker_wav": "",
                "language": "sw",
                "speed": 1.0,
                "sample_rate": 22050,
                "volume_normalization": True
            },
            "synchronization": {
                "method": "dynamic_time_warping",
                "min_pause_duration": 0.3,
                "max_pause_duration": 1.5,
                "crossfade_duration": 0.1,
                "normalize_audio": True,
                "target_loudness": -16
            },
            "subtitles": {
                "enabled": True,
                "formats": ["srt", "vtt"],
                "languages": ["en", "sw"],
                "dual_language": False
            },
            "rendering": {
                "output_format": "mp4",
                "video_codec": "h264",
                "audio_codec": "aac",
                "video_bitrate": "5M",
                "audio_bitrate": "192k",
                "resolution": "original",
                "fps": "original"
            },
            "output": {
                "directory": "output",
                "filename_pattern": "{original_name}_{target_lang}_dubbed.{ext}"
            }
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation key.
        
        Args:
            key: Configuration key (e.g., "asr.language")
            default: Default value if key not found
            
        Returns:
            Configuration value or default
        """
        keys = key.split(".")
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """
        Set configuration value by dot-notation key.
        
        Args:
            key: Configuration key (e.g., "asr.language")
            value: Value to set
        """
        keys = key.split(".")
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    @property
    def device(self) -> str:
        """Get hardware device (cuda/cpu/mps)."""
        return self.get("hardware.device", "cuda")
    
    @property
    def gpu_id(self) -> int:
        """Get GPU ID."""
        return self.get("hardware.gpu_id", 0)
    
    @property
    def asr_model(self) -> str:
        """Get ASR model name."""
        return self.get("models.asr.model_name", "Systran/faster-whisper-large-v3")
    
    @property
    def translation_model(self) -> str:
        """Get translation model name."""
        return self.get("models.translation.model_name", "facebook/nllb-200-distilled-600M")
    
    @property
    def tts_model(self) -> str:
        """Get TTS model name."""
        return self.get("models.tts.model_name", "tts_models/multilingual/multi-dataset/xtts_v2")
    
    @property
    def source_language(self) -> str:
        """Get source language code."""
        return self.get("asr.language", "en")
    
    @property
    def target_language(self) -> str:
        """Get target language code."""
        return self.get("translation.target_language", "swh_Latn")
    
    @property
    def output_dir(self) -> Path:
        """Get output directory path."""
        output_dir = self.get("output.directory", "output")
        project_root = Path(__file__).parent.parent.parent
        return project_root / output_dir
    
    def override(self, overrides: Dict[str, Any]) -> None:
        """
        Apply configuration overrides.
        
        Args:
            overrides: Dictionary of dot-notation keys and values to override
                      e.g., {"pipeline.temp_dir": "/tmp/test"}
        """
        for key, value in overrides.items():
            self.set(key, value)
        logger.info(f"Applied {len(overrides)} configuration overrides")
    
    def save(self, path: Optional[str] = None) -> None:
        """
        Save configuration to YAML file.
        
        Args:
            path: Path to save configuration. Defaults to original config path.
        """
        save_path = Path(path) if path else self.config_path
        
        with open(save_path, "w", encoding="utf-8") as f:
            yaml.dump(self._config, f, default_flow_style=False, allow_unicode=True)
        
        logger.info(f"Configuration saved to {save_path}")
    
    def __repr__(self) -> str:
        return f"Config({self.config_path})"


# Global configuration instance
_config: Optional[Config] = None


def get_config(config_path: Optional[str] = None) -> Config:
    """
    Get global configuration instance.
    
    Args:
        config_path: Optional path to configuration file
        
    Returns:
        Config instance
    """
    global _config
    if _config is None or config_path is not None:
        _config = Config(config_path)
    return _config


def reload_config(config_path: Optional[str] = None) -> Config:
    """
    Reload configuration from file.
    
    Args:
        config_path: Optional path to configuration file
        
    Returns:
        Config instance
    """
    global _config
    _config = Config(config_path)
    return _config
