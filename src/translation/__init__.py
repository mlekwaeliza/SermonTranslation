"""
Translation Engine Module

Supports multiple translation backends:
- NLLB-200 (No Language Left Behind) - Highest quality, non-commercial license
- MarianMT - Good quality, commercial-friendly license
- Custom glossary integration for theological terms
"""

import json
import re
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import time

logger = logging.getLogger(__name__)


@dataclass
class TranslationSegment:
    """Represents a translated segment with timing information."""
    id: int
    start: float
    end: float
    original_text: str
    translated_text: str
    speaker: Optional[str] = None


class TranslationEngine:
    """
    Main translation engine supporting multiple backends.
    
    Features:
    - Theological glossary integration
    - Scripture reference preservation
    - Proper name preservation
    - Batch translation support
    """
    
    def __init__(self, config: dict):
        self.config = config
        self.backend = config.get('backend', 'nllb')  # nllb or marianmt
        self.source_lang = config.get('source_lang', 'eng_Latn')
        self.target_lang = config.get('target_lang', 'swh_Latn')
        self.model_name = config.get('model_name', None)
        self.glossary_path = config.get('glossary_path', 'config/theological_glossary.json')
        self.device = config.get('device', 'cuda')
        
        self.model = None
        self.tokenizer = None
        self.glossary = {}
        self.preserve_patterns = []
        
        self._load_glossary()
        self._compile_preserve_patterns()
    
    def _load_glossary(self):
        """Load theological glossary from JSON file."""
        glossary_file = Path(self.glossary_path)
        if glossary_file.exists():
            try:
                with open(glossary_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.glossary = data.get('terms', {})
                    self.preserve_names = data.get('preserve_names', [])
                    logger.info(f"Loaded {len(self.glossary)} terms from glossary")
            except Exception as e:
                logger.warning(f"Failed to load glossary: {e}")
                self.glossary = {}
                self.preserve_names = []
        else:
            logger.warning(f"Glossary file not found: {glossary_file}")
            self.glossary = {}
            self.preserve_names = []
    
    def _compile_preserve_patterns(self):
        """Compile regex patterns for preserving scripture references and names."""
        # Scripture references (e.g., John 3:16, Genesis 1:1-5)
        scripture_pattern = r'\b([123]?[A-Za-z]+)\s+(\d{1,2}:\d{1,2}(?:-\d{1,2})?)\b'
        
        # Numbers (for verse numbers, years, etc.)
        number_pattern = r'\b\d+(?:,\d{3})*(?:\.\d+)?\b'
        
        # Proper names from glossary
        if hasattr(self, 'preserve_names') and self.preserve_names:
            names_pattern = r'\b(' + '|'.join(re.escape(name) for name in self.preserve_names) + r')\b'
            self.preserve_patterns = [
                (re.compile(scripture_pattern, re.IGNORECASE), 'SCRIPTURE_REF'),
                (re.compile(names_pattern, re.IGNORECASE), 'PROPER_NAME'),
            ]
        else:
            self.preserve_patterns = [
                (re.compile(scripture_pattern, re.IGNORECASE), 'SCRIPTURE_REF'),
            ]
    
    def preserve_scripture_references(self, text: str) -> str:
        """
        Extract and preserve scripture references from text.
        
        Args:
            text: Input text containing potential scripture references
            
        Returns:
            Text with scripture references preserved (unchanged)
        """
        # This method returns the text unchanged as scripture refs are auto-preserved
        # by the pattern matching in _preserve_entities
        for pattern, label in self.preserve_patterns:
            if label == 'SCRIPTURE_REF':
                matches = pattern.findall(text)
                if matches:
                    logger.debug(f"Found scripture references: {matches}")
        return text
    
    def _load_model(self):
        """Load the translation model."""
        if self.model is not None:
            return
        
        logger.info(f"Loading translation model: {self.backend}")
        
        if self.backend == 'nllb':
            self._load_nllb_model()
        elif self.backend == 'marianmt':
            self._load_marianmt_model()
        else:
            raise ValueError(f"Unknown backend: {self.backend}")
    
    def _load_nllb_model(self):
        """Load NLLB-200 model."""
        try:
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
            
            model_name = self.model_name or 'facebook/nllb-200-distilled-600M'
            logger.info(f"Loading NLLB model: {model_name}")
            
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
            
            if self.device == 'cuda':
                self.model = self.model.to('cuda')
            
            logger.info("NLLB model loaded successfully")
        except ImportError:
            logger.error("transformers library not installed. Run: pip install transformers")
            raise
        except Exception as e:
            logger.error(f"Failed to load NLLB model: {e}")
            raise
    
    def _load_marianmt_model(self):
        """Load MarianMT model for English to Swahili."""
        try:
            from transformers import MarianMTModel, MarianTokenizer
            
            # MarianMT has specific models for eng->swa
            model_name = self.model_name or 'Helsinki-NLP/opus-mt-en-swc'  # Swahili Congolese
            logger.info(f"Loading MarianMT model: {model_name}")
            
            self.tokenizer = MarianTokenizer.from_pretrained(model_name)
            self.model = MarianMTModel.from_pretrained(model_name)
            
            if self.device == 'cuda':
                self.model = self.model.to('cuda')
            
            logger.info("MarianMT model loaded successfully")
        except ImportError:
            logger.error("transformers library not installed. Run: pip install transformers")
            raise
        except Exception as e:
            logger.error(f"Failed to load MarianMT model: {e}")
            raise
    
    def _preserve_entities(self, text: str) -> Tuple[str, Dict[str, str]]:
        """
        Replace entities that should be preserved with placeholders.
        
        Returns:
            Tuple of (modified_text, placeholders_dict)
        """
        placeholders = {}
        counter = 0
        
        for pattern, entity_type in self.preserve_patterns:
            matches = list(pattern.finditer(text))
            for match in reversed(matches):  # Reverse to maintain positions
                placeholder = f"__PRESERVE_{entity_type}_{counter}__"
                placeholders[placeholder] = match.group(0)
                text = text[:match.start()] + placeholder + text[match.end():]
                counter += 1
        
        return text, placeholders
    
    def _restore_entities(self, text: str, placeholders: Dict[str, str]) -> str:
        """Restore preserved entities from placeholders."""
        for placeholder, original in placeholders.items():
            text = text.replace(placeholder, original)
        return text
    
    def _apply_glossary(self, text: str) -> str:
        """Apply theological glossary replacements before translation."""
        # Sort by length (longest first) to avoid partial replacements
        sorted_terms = sorted(self.glossary.keys(), key=len, reverse=True)
        
        for term in sorted_terms:
            replacement = self.glossary[term]
            # Case-insensitive replacement while preserving case pattern
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            
            def replace_match(match):
                original = match.group(0)
                # Preserve capitalization pattern
                if original.isupper():
                    return replacement.upper()
                elif original[0].isupper():
                    return replacement.capitalize()
                else:
                    return replacement
            
            text = pattern.sub(replace_match, text)
        
        return text
    
    def translate_text(self, text: str, max_length: int = 512) -> str:
        """
        Translate a single text segment.
        
        Args:
            text: Source text to translate
            max_length: Maximum length of generated tokens
            
        Returns:
            Translated text
        """
        self._load_model()
        
        # Preserve entities
        text, placeholders = self._preserve_entities(text)
        
        # Apply glossary
        text = self._apply_glossary(text)
        
        # Tokenize
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=max_length
        )
        
        if self.device == 'cuda':
            inputs = {k: v.to('cuda') for k, v in inputs.items()}
        
        # Generate translation
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_length=max_length,
                num_beams=5,
                early_stopping=True,
                no_repeat_ngram_size=3
            )
        
        # Decode
        translated = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Restore entities
        translated = self._restore_entities(translated, placeholders)
        
        return translated
    
    def translate_segments(self, segments: List[Dict]) -> List[TranslationSegment]:
        """
        Translate multiple segments (from ASR output).
        
        Args:
            segments: List of dicts with 'text', 'start', 'end', 'id' keys
            
        Returns:
            List of TranslationSegment objects
        """
        results = []
        
        for i, segment in enumerate(segments):
            logger.debug(f"Translating segment {i+1}/{len(segments)}")
            
            original_text = segment.get('text', '')
            
            if not original_text.strip():
                continue
            
            try:
                translated_text = self.translate_text(original_text)
                
                result = TranslationSegment(
                    id=segment.get('id', i),
                    start=segment.get('start', 0.0),
                    end=segment.get('end', 0.0),
                    original_text=original_text,
                    translated_text=translated_text,
                    speaker=segment.get('speaker')
                )
                results.append(result)
                
            except Exception as e:
                logger.error(f"Translation failed for segment {i}: {e}")
                # Include original text as fallback
                result = TranslationSegment(
                    id=segment.get('id', i),
                    start=segment.get('start', 0.0),
                    end=segment.get('end', 0.0),
                    original_text=original_text,
                    translated_text=original_text,  # Fallback to original
                    speaker=segment.get('speaker')
                )
                results.append(result)
        
        return results
    
    def translate_file(self, input_file: str, output_file: str) -> str:
        """
        Translate a JSON file containing ASR segments.
        
        Args:
            input_file: Path to input JSON file with segments
            output_file: Path to output JSON file with translations
            
        Returns:
            Path to output file
        """
        input_path = Path(input_file)
        output_path = Path(output_file)
        
        # Load segments
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        segments = data.get('segments', [])
        logger.info(f"Loaded {len(segments)} segments for translation")
        
        # Translate
        translated_segments = self.translate_segments(segments)
        
        # Prepare output
        output_data = {
            'source_language': self.source_lang,
            'target_language': self.target_lang,
            'backend': self.backend,
            'segments': [
                {
                    'id': seg.id,
                    'start': seg.start,
                    'end': seg.end,
                    'original_text': seg.original_text,
                    'translated_text': seg.translated_text,
                    'speaker': seg.speaker
                }
                for seg in translated_segments
            ]
        }
        
        # Save output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Translation saved to {output_path}")
        return str(output_path)
    
    def batch_translate(self, texts: List[str], batch_size: int = 8) -> List[str]:
        """
        Translate multiple texts in batches for efficiency.
        
        Args:
            texts: List of texts to translate
            batch_size: Number of texts to process in each batch
            
        Returns:
            List of translated texts
        """
        self._load_model()
        results = []
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i+batch_size]
            logger.debug(f"Processing batch {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1}")
            
            # Preserve entities and apply glossary for each text
            processed_batch = []
            placeholder_maps = []
            
            for text in batch:
                proc_text, placeholders = self._preserve_entities(text)
                proc_text = self._apply_glossary(proc_text)
                processed_batch.append(proc_text)
                placeholder_maps.append(placeholders)
            
            # Tokenize batch
            inputs = self.tokenizer(
                processed_batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512
            )
            
            if self.device == 'cuda':
                inputs = {k: v.to('cuda') for k, v in inputs.items()}
            
            # Generate translations
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_length=512,
                    num_beams=5,
                    early_stopping=True
                )
            
            # Decode and restore entities
            for j, output in enumerate(outputs):
                translated = self.tokenizer.decode(output, skip_special_tokens=True)
                translated = self._restore_entities(translated, placeholder_maps[j])
                results.append(translated)
        
        return results


# Lazy loading helper
def get_translation_engine(config: dict) -> TranslationEngine:
    """Factory function to create translation engine."""
    return TranslationEngine(config)


# Import torch at module level for type hints
try:
    import torch
except ImportError:
    torch = None
    logger.warning("PyTorch not available. Install with: pip install torch")