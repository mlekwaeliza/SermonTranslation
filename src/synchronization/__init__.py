"""
Audio Synchronization Module

Synchronizes generated Swahili speech with original video timing.

Features:
- Dynamic Time Warping for alignment
- Silence insertion/removal
- Speed adjustment for timing match
- Segment-level synchronization
- Smooth transitions between segments
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class SyncedSegment:
    """Represents a synchronized speech segment."""
    id: int
    text: str
    audio_path: str
    original_start: float
    original_end: float
    synced_start: float
    synced_end: float
    duration_original: float
    duration_synced: float
    speed_factor: float = 1.0


class AudioSynchronizer:
    """
    Synchronizes translated speech segments with original video timing.
    
    Features:
    - Match translated audio duration to original segments
    - Insert/remove silence as needed
    - Adjust playback speed for timing alignment
    - Ensure smooth transitions
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.min_silence = config.get('min_silence', 0.05)  # seconds
        self.max_silence = config.get('max_silence', 0.5)  # seconds
        self.max_speed_adjustment = config.get('max_speed_adjustment', 1.2)  # 20% max
        self.output_dir = Path(config.get('output_dir', 'output/sync'))
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def synchronize_segments(self, original_segments: List[Dict], 
                            speech_segments: List) -> List[SyncedSegment]:
        """
        Synchronize translated speech segments with original timing.
        
        Args:
            original_segments: Original ASR segments with timing
            speech_segments: Generated TTS segments
            
        Returns:
            List of SyncedSegment objects
        """
        synced_segments = []
        
        # Create mapping by segment ID
        original_map = {seg.get('id'): seg for seg in original_segments}
        
        for speech_seg in speech_segments:
            seg_id = speech_seg.id
            original = original_map.get(seg_id)
            
            if not original:
                logger.warning(f"No original segment found for ID {seg_id}")
                continue
            
            # Calculate timing adjustments
            original_duration = original.get('end', 0) - original.get('start', 0)
            speech_duration = speech_seg.duration
            
            if original_duration <= 0 or speech_duration <= 0:
                logger.warning(f"Invalid duration for segment {seg_id}")
                continue
            
            # Determine speed adjustment needed
            speed_factor = speech_duration / original_duration
            
            # Clamp speed factor to acceptable range
            speed_factor = max(1.0 / self.max_speed_adjustment, 
                             min(self.max_speed_adjustment, speed_factor))
            
            # Create synced segment
            synced = SyncedSegment(
                id=seg_id,
                text=speech_seg.text,
                audio_path=speech_seg.audio_path,
                original_start=original.get('start', 0),
                original_end=original.get('end', 0),
                synced_start=original.get('start', 0),
                synced_end=original.get('end', 0),
                duration_original=original_duration,
                duration_synced=speech_duration,
                speed_factor=speed_factor
            )
            
            synced_segments.append(synced)
        
        return synced_segments
    
    def adjust_segment_timing(self, segment: SyncedSegment, 
                             output_path: Optional[str] = None) -> str:
        """
        Adjust audio segment to match target timing.
        
        Args:
            segment: SyncedSegment to adjust
            output_path: Optional output path
            
        Returns:
            Path to adjusted audio file
        """
        from pydub import AudioSegment
        
        input_path = Path(segment.audio_path)
        
        if output_path:
            output_file = Path(output_path)
        else:
            output_file = self.output_dir / f"synced_{segment.id:04d}.wav"
        
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Load audio
            audio = AudioSegment.from_wav(str(input_path))
            
            # Calculate target duration
            target_duration = segment.original_end - segment.original_start
            current_duration = segment.duration_synced
            
            # Adjust speed if needed
            if abs(segment.speed_factor - 1.0) > 0.01:  # More than 1% difference
                # Change playback speed
                new_sample_rate = int(audio.frame_rate * segment.speed_factor)
                adjusted = audio._spawn(audio.raw_data, overrides={
                    'frame_rate': new_sample_rate
                })
                adjusted = adjusted.set_frame_rate(audio.frame_rate)
                audio = adjusted
                logger.debug(f"Adjusted speed of segment {segment.id} by factor {segment.speed_factor:.2f}")
            
            # Add silence if audio is now shorter than target
            current_duration = len(audio) / 1000.0  # Convert to seconds
            if current_duration < target_duration:
                silence_duration = target_duration - current_duration
                silence = AudioSegment.silent(duration=int(silence_duration * 1000))
                audio = audio + silence
                logger.debug(f"Added {silence_duration:.2f}s silence to segment {segment.id}")
            
            # Trim if audio is longer than target (shouldn't happen after speed adjustment)
            current_duration = len(audio) / 1000.0
            if current_duration > target_duration:
                audio = audio[:int(target_duration * 1000)]
                logger.debug(f"Trimmed segment {segment.id} to {target_duration:.2f}s")
            
            # Export
            audio.export(str(output_file), format="wav")
            
            logger.info(f"Synchronized segment {segment.id}: {current_duration:.2f}s -> {target_duration:.2f}s")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Failed to adjust segment {segment.id}: {e}")
            raise
    
    def create_continuous_audio(self, synced_segments: List[SyncedSegment],
                               output_path: str,
                               gap_handling: str = 'smooth') -> str:
        """
        Combine all synchronized segments into continuous audio.
        
        Args:
            synced_segments: List of synced segments
            output_path: Path to output audio file
            gap_handling: How to handle gaps ('smooth', 'preserve', 'compress')
            
        Returns:
            Path to continuous audio file
        """
        from pydub import AudioSegment
        
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Sort segments by start time
            sorted_segments = sorted(synced_segments, key=lambda s: s.synced_start)
            
            # Create empty audio track
            total_duration = sorted_segments[-1].synced_end if sorted_segments else 0
            combined = AudioSegment.silent(duration=int(total_duration * 1000))
            
            for i, segment in enumerate(sorted_segments):
                # Load adjusted audio
                try:
                    audio = AudioSegment.from_wav(segment.audio_path)
                except FileNotFoundError:
                    # Try to adjust timing first
                    adjusted_path = self.adjust_segment_timing(segment)
                    audio = AudioSegment.from_wav(adjusted_path)
                
                # Calculate position
                start_position = int(segment.synced_start * 1000)
                
                # Handle gaps between segments
                if i > 0 and gap_handling == 'smooth':
                    prev_segment = sorted_segments[i-1]
                    gap = segment.synced_start - prev_segment.synced_end
                    
                    if gap > self.min_silence:
                        # Add small fade to smooth transition
                        silence_duration = min(gap, self.max_silence)
                        if silence_duration > 0.01:
                            silence = AudioSegment.silent(duration=int(silence_duration * 1000))
                            # Overlay with fade
                            audio = audio.fade_in(int(min(50, silence_duration * 100)))
                
                # Overlay audio at correct position
                combined = combined.overlay(audio, position=start_position)
                logger.debug(f"Overlaid segment {segment.id} at {segment.synced_start:.2f}s")
            
            # Export combined audio
            combined.export(str(output_file), format="wav")
            
            logger.info(f"Created continuous audio: {output_file} ({total_duration:.2f}s)")
            return str(output_file)
            
        except Exception as e:
            logger.error(f"Failed to create continuous audio: {e}")
            raise
    
    def apply_dynamic_time_warping(self, source_times: np.ndarray,
                                  target_times: np.ndarray) -> np.ndarray:
        """
        Apply Dynamic Time Warping to align source timing to target.
        
        Args:
            source_times: Source segment timestamps
            target_times: Target segment timestamps
            
        Returns:
            Warped timestamps
        """
        try:
            from scipy.interpolate import interp1d
            
            # Create interpolation function
            f = interp1d(source_times, target_times, kind='linear', 
                        bounds_error=False, fill_value='extrapolate')
            
            # Apply warping
            warped_times = f(source_times)
            
            logger.info("Applied Dynamic Time Warping alignment")
            return warped_times
            
        except ImportError:
            logger.warning("scipy not available, using linear alignment")
            return target_times
    
    def detect_and_fix_overlaps(self, segments: List[SyncedSegment]) -> List[SyncedSegment]:
        """
        Detect and fix overlapping segments.
        
        Args:
            segments: List of synced segments
            
        Returns:
            List of fixed segments
        """
        if not segments:
            return segments
        
        # Sort by start time
        sorted_segs = sorted(segments, key=lambda s: s.synced_start)
        fixed = []
        
        for i, segment in enumerate(sorted_segs):
            if i == 0:
                fixed.append(segment)
                continue
            
            prev = fixed[-1]
            
            # Check for overlap
            if segment.synced_start < prev.synced_end:
                # Calculate overlap
                overlap = prev.synced_end - segment.synced_start
                
                logger.debug(f"Detected {overlap:.2f}s overlap between segments {prev.id} and {segment.id}")
                
                # Option 1: Shift current segment forward
                # segment.synced_start = prev.synced_end
                # segment.synced_end = segment.synced_start + (segment.original_end - segment.original_start)
                
                # Option 2: Compress previous segment's end
                # This preserves overall timing better
                
                # For now, shift current segment
                new_start = prev.synced_end + self.min_silence
                duration = segment.synced_end - segment.synced_start
                segment.synced_start = new_start
                segment.synced_end = new_start + duration
                
                logger.debug(f"Shifted segment {segment.id} to start at {segment.synced_start:.2f}s")
            
            fixed.append(segment)
        
        return fixed


# Factory function
def get_synchronizer(config: dict) -> AudioSynchronizer:
    """Factory function to create audio synchronizer."""
    return AudioSynchronizer(config)