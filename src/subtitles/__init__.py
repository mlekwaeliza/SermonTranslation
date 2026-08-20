"""
Subtitle Generation Module

Generates subtitles in multiple formats with support for:
- SRT (SubRip)
- VTT (WebVTT)
- ASS (Advanced SubStation Alpha)
- Dual-language mode

Features:
- Word-level timing from ASR
- Multiple language support
- Customizable styling
- Bible verse formatting
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import timedelta

logger = logging.getLogger(__name__)


@dataclass
class SubtitleSegment:
    """Represents a subtitle segment."""
    id: int
    start: float
    end: float
    text: str
    original_text: Optional[str] = None
    speaker: Optional[str] = None


class SubtitleGenerator:
    """
    Generate subtitles in various formats.
    
    Supported formats:
    - SRT: Most widely supported
    - VTT: Web standard with styling support
    - ASS: Advanced styling and positioning
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.output_dir = Path(config.get('output_dir', 'output/subtitles'))
        self.max_line_length = config.get('max_line_length', 42)
        self.lines_per_subtitle = config.get('lines_per_subtitle', 2)
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def _format_timestamp_srt(self, seconds: float) -> str:
        """Format timestamp for SRT format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    def _format_timestamp_vtt(self, seconds: float) -> str:
        """Format timestamp for VTT format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
    
    def _wrap_text(self, text: str, max_length: int) -> List[str]:
        """Wrap text to fit within line length limits."""
        words = text.split()
        lines = []
        current_line = []
        current_length = 0
        
        for word in words:
            if current_length + len(word) + 1 <= max_length:
                current_line.append(word)
                current_length += len(word) + 1
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
                current_length = len(word)
        
        if current_line:
            lines.append(' '.join(current_line))
        
        return lines
    
    def generate_srt(self, segments, 
                    output_path=None,
                    dual_language: bool = False) -> str:
        """
        Generate SRT subtitle content or file.
        
        Args:
            segments: List of subtitle segments (dict or SubtitleSegment)
            output_path: Optional path to output file. If None, returns string content
            dual_language: Include both original and translated text
            
        Returns:
            Path to generated file if output_path provided, else string content
        """
        # Convert dict segments to SubtitleSegment if needed
        processed_segments = []
        for seg in segments:
            if isinstance(seg, dict):
                processed_segments.append(SubtitleSegment(
                    id=seg.get('id', 0),
                    start=seg.get('start', 0.0),
                    end=seg.get('end', 0.0),
                    text=seg.get('text', ''),
                    original_text=seg.get('original_text'),
                    speaker=seg.get('speaker')
                ))
            else:
                processed_segments.append(seg)
        
        # Build SRT content
        lines = []
        for i, seg in enumerate(processed_segments, 1):
            # Write sequence number
            lines.append(f"{i}")
            
            # Write timestamps
            start_ts = self._format_timestamp_srt(seg.start)
            end_ts = self._format_timestamp_srt(seg.end)
            lines.append(f"{start_ts} --> {end_ts}")
            
            # Write text
            if dual_language and seg.original_text:
                wrapped_original = self._wrap_text(seg.original_text, self.max_line_length)
                wrapped_translated = self._wrap_text(seg.text, self.max_line_length)
                
                for line in wrapped_original:
                    lines.append(line)
                lines.append("")  # Blank line between languages
                for line in wrapped_translated:
                    lines.append(line)
            else:
                wrapped = self._wrap_text(seg.text, self.max_line_length)
                for line in wrapped:
                    lines.append(line)
            
            # Blank line between subtitles
            lines.append("")
        
        content = '\n'.join(lines)
        
        # Write to file if path provided
        if output_path:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(content)
                logger.info(f"Generated SRT file: {output_file} ({len(processed_segments)} segments)")
                return str(output_file)
            except Exception as e:
                logger.error(f"Failed to write SRT file: {e}")
                raise
        
        return content
    
    def generate_vtt(self, segments,
                    output_path=None,
                    dual_language: bool = False,
                    include_styles: bool = True) -> str:
        """
        Generate WebVTT subtitle content or file.
        
        Args:
            segments: List of subtitle segments (dict or SubtitleSegment)
            output_path: Optional path to output file. If None, returns string content
            dual_language: Include both original and translated text
            include_styles: Include CSS styling
            
        Returns:
            Path to generated file if output_path provided, else string content
        """
        # Convert dict segments to SubtitleSegment if needed
        processed_segments = []
        for seg in segments:
            if isinstance(seg, dict):
                processed_segments.append(SubtitleSegment(
                    id=seg.get('id', 0),
                    start=seg.get('start', 0.0),
                    end=seg.get('end', 0.0),
                    text=seg.get('text', ''),
                    original_text=seg.get('original_text'),
                    speaker=seg.get('speaker')
                ))
            else:
                processed_segments.append(seg)
        
        # Build VTT content
        lines = ["WEBVTT", "Kind: captions", "Language: sw", ""]
        
        if include_styles:
            lines.append("STYLE")
            lines.append("::cuedata {")
            lines.append("  font-family: Arial;")
            lines.append("  font-size: 24px;")
            lines.append("  background-color: rgba(0, 0, 0, 0.7);")
            lines.append("  color: white;")
            lines.append("  text-shadow: 2px 2px 4px black;")
            lines.append("}")
            lines.append(".original {")
            lines.append("  color: #aaa;")
            lines.append("  font-size: 18px;")
            lines.append("}")
            lines.append(".translated {")
            lines.append("  color: white;")
            lines.append("  font-weight: bold;")
            lines.append("}")
            lines.append("")
        
        for seg in processed_segments:
            start_ts = self._format_timestamp_vtt(seg.start)
            end_ts = self._format_timestamp_vtt(seg.end)
            
            lines.append(f"{start_ts} --> {end_ts}")
            
            if dual_language and seg.original_text:
                wrapped_original = self._wrap_text(seg.original_text, self.max_line_length)
                wrapped_translated = self._wrap_text(seg.text, self.max_line_length)
                
                for line in wrapped_original:
                    lines.append(f'<span class="original">{line}</span>')
                for line in wrapped_translated:
                    lines.append(f'<span class="translated">{line}</span>')
            else:
                wrapped = self._wrap_text(seg.text, self.max_line_length)
                for line in wrapped:
                    lines.append(line)
            
            lines.append("")
        
        content = '\n'.join(lines)
        
        # Write to file if path provided
        if output_path:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(content)
                logger.info(f"Generated VTT file: {output_file} ({len(processed_segments)} segments)")
                return str(output_file)
            except Exception as e:
                logger.error(f"Failed to write VTT file: {e}")
                raise
        
        return content
    
    def generate_ass(self, segments: List[SubtitleSegment],
                    output_path: str,
                    dual_language: bool = False) -> str:
        """
        Generate ASS subtitle file with advanced styling.
        
        Args:
            segments: List of subtitle segments
            output_path: Path to output file
            dual_language: Include both original and translated text
            
        Returns:
            Path to generated file
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                # Write script info
                f.write("[Script Info]\n")
                f.write("Title: Swahili Dubbing Subtitles\n")
                f.write("ScriptType: v4.00+\n")
                f.write("PlayResX: 1920\n")
                f.write("PlayResY: 1080\n")
                f.write("Timer: 100.0000\n")
                f.write("\n")
                
                # Write styles
                f.write("[V4+ Styles]\n")
                f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
                f.write("Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,2,2,10,10,50,1\n")
                f.write("Style: Original,Arial,36,&H00AAAAAA,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,1,1,2,10,10,50,1\n")
                f.write("\n")
                
                # Write events
                f.write("[Events]\n")
                f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
                
                for seg in segments:
                    start_ts = self._format_timestamp_ass(seg.start)
                    end_ts = self._format_timestamp_ass(seg.end)
                    
                    if dual_language and seg.original_text:
                        # Two separate events for dual language
                        wrapped_original = self._wrap_text(seg.original_text, self.max_line_length)
                        wrapped_translated = self._wrap_text(seg.text, self.max_line_length)
                        
                        original_text = '\\N'.join(wrapped_original)
                        translated_text = '\\N'.join(wrapped_translated)
                        
                        f.write(f"Dialogue: 0,{start_ts},{end_ts},Original,,0,0,0,,{original_text}\\N{{\\fscx100\\fscy100}}{translated_text}\n")
                    else:
                        wrapped = self._wrap_text(seg.text, self.max_line_length)
                        text = '\\N'.join(wrapped)
                        f.write(f"Dialogue: 0,{start_ts},{end_ts},Default,,0,0,0,,{text}\n")
            
            logger.info(f"Generated ASS file: {output_file} ({len(segments)} segments)")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Failed to generate ASS: {e}")
            raise
    
    def _format_timestamp_ass(self, seconds: float) -> str:
        """Format timestamp for ASS format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centis = int((seconds % 1) * 100)
        
        return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"
    
    def generate_all_formats(self, segments: List[SubtitleSegment],
                            output_dir: str,
                            base_name: str,
                            dual_language: bool = False) -> Dict[str, str]:
        """
        Generate all subtitle formats.
        
        Args:
            segments: List of subtitle segments
            output_dir: Output directory
            base_name: Base filename (without extension)
            dual_language: Include both languages
            
        Returns:
            Dict mapping format to file path
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        results = {}
        
        # Generate SRT
        srt_path = output_path / f"{base_name}.srt"
        results['srt'] = self.generate_srt(segments, str(srt_path), dual_language)
        
        # Generate VTT
        vtt_path = output_path / f"{base_name}.vtt"
        results['vtt'] = self.generate_vtt(segments, str(vtt_path), dual_language)
        
        # Generate ASS
        ass_path = output_path / f"{base_name}.ass"
        results['ass'] = self.generate_ass(segments, str(ass_path), dual_language)
        
        logger.info(f"Generated all subtitle formats: {list(results.keys())}")
        return results
    
    def create_segments_from_translation(self, translation_data: Dict) -> List[SubtitleSegment]:
        """
        Create subtitle segments from translation JSON.
        
        Args:
            translation_data: Translation JSON with segments
            
        Returns:
            List of SubtitleSegment objects
        """
        segments = []
        
        for seg in translation_data.get('segments', []):
            subtitle_seg = SubtitleSegment(
                id=seg.get('id', len(segments)),
                start=seg.get('start', 0.0),
                end=seg.get('end', 0.0),
                text=seg.get('translated_text', ''),
                original_text=seg.get('original_text'),
                speaker=seg.get('speaker')
            )
            segments.append(subtitle_seg)
        
        return segments


# Factory function
def get_subtitle_generator(config: dict) -> SubtitleGenerator:
    """Factory function to create subtitle generator."""
    return SubtitleGenerator(config)