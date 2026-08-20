"""
Swahili Video Dubbing Platform - Main Entry Point

Usage:
    python -m src.main --input <video_path_or_url> --output <output_path>
    python -m src.main --input sermon.mp4 --output dubbed_sermon.mp4
    python -m src.main --input "https://youtube.com/watch?v=..." --output output.mp4
"""

import argparse
import sys
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from .utils.config import get_config, Config
from .pipeline import DubbingPipeline, PipelineResult


def setup_logging(config: Config) -> None:
    """Configure logging based on configuration."""
    log_level = config.get("logging.level", "INFO")
    log_file = config.get("logging.file", "logs/app.log")
    console_output = config.get("logging.console", True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Add console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
    
    # Add file handler
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    file_handler = logging.FileHandler(log_path)
    file_handler.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    logger.info(f"Logging configured (level={log_level})")


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Swahili Video Dubbing Platform - Translate and dub videos into Swahili",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --input sermon.mp4 --output sermon_swahili.mp4
  %(prog)s --input "https://youtube.com/watch?v=xyz" --output dubbed.mp4
  %(prog)s --input video.mkv --target-language sw
  %(prog)s --input speech.mp4 --subtitles-only
        """
    )
    
    parser.add_argument(
        "--input", "-i",
        type=str,
        required=True,
        help="Input video file path or YouTube URL"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Output video file path (default: output/<name>_sw_dubbed.mp4)"
    )
    
    parser.add_argument(
        "--target-language", "-t",
        type=str,
        default="sw",
        help="Target language code (default: sw for Swahili)"
    )
    
    parser.add_argument(
        "--config", "-c",
        type=str,
        default=None,
        help="Path to configuration file (default: config/config.yaml)"
    )
    
    parser.add_argument(
        "--subtitles-only",
        action="store_true",
        help="Generate subtitles only, without audio dubbing"
    )
    
    parser.add_argument(
        "--subtitle-languages",
        type=str,
        nargs="+",
        default=["en", "sw"],
        help="Languages for subtitle generation (default: en sw)"
    )
    
    parser.add_argument(
        "--keep-original-audio",
        action="store_true",
        help="Keep original audio as secondary track"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose/debug logging"
    )
    
    return parser.parse_args()


def main() -> int:
    """Main entry point."""
    args = parse_arguments()
    
    # Load configuration
    config = get_config(args.config)
    
    # Override config with command-line arguments
    if args.verbose:
        config.set("logging.level", "DEBUG")
    
    if args.subtitle_languages:
        config.set("subtitles.languages", args.subtitle_languages)
    
    if args.keep_original_audio:
        config.set("rendering.keep_original_audio", True)
    
    # Setup logging
    setup_logging(config)
    
    logger.info("=" * 60)
    logger.info("Swahili Video Dubbing Platform v0.1.0")
    logger.info("=" * 60)
    
    # Validate input
    input_path = args.input
    if not input_path.startswith(("http://", "https://")):
        if not Path(input_path).exists():
            logger.error(f"Input file not found: {input_path}")
            return 1
    
    # Create and run pipeline
    pipeline = DubbingPipeline(config)
    
    try:
        result = pipeline.process(
            input_source=input_path,
            output_path=args.output,
            target_language=args.target_language
        )
        
        if result.success:
            logger.info("=" * 60)
            logger.info("✅ Pipeline completed successfully!")
            logger.info(f"Output video: {result.output_video}")
            logger.info(f"Processing time: {result.duration_seconds:.2f}s")
            
            if result.subtitles:
                logger.info(f"Subtitles: {list(result.subtitles.keys())}")
            
            logger.info("=" * 60)
            return 0
            
        else:
            logger.error(f"❌ Pipeline failed: {result.error_message}")
            return 1
            
    except KeyboardInterrupt:
        logger.warning("\n⚠️  Process interrupted by user")
        return 130
        
    except Exception as e:
        logger.exception(f"❌ Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
