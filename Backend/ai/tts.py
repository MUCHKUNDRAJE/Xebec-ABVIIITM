
import logging
import torch
from TTS.api import TTS

from config import COMPATIBLE_MODELS

logger = logging.getLogger(__name__)

def check_gpu():
    """Check if CUDA GPU is available."""
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        logger.info(f"GPU detected: {gpu_name}")
        logger.info(f"CUDA version: {torch.version.cuda}")
        return True
    else:
        logger.warning("No GPU detected. Using CPU for TTS.")
        return False

def select_female_speaker(speakers):
    """Select a female speaker from available speakers."""
    female_keywords = [
        'female', 'woman', 'girl', 'lady', 'fem', 'ana', 'emma', 'sofia', 
        'olivia', 'lisa', 'maria', 'emily', 'sarah', 'jessica', 'jennifer', 
        'linda', 'f_', '_f', 'speaker_f', 'female_'
    ]
    
    speaker_list = list(speakers) if not isinstance(speakers, list) else speakers
    
    for speaker in speaker_list:
        speaker_lower = str(speaker).lower()
        if any(keyword in speaker_lower for keyword in female_keywords):
            logger.info(f"Found female speaker by keyword: {speaker}")
            return speaker
    
    xtts_female_speakers = [
        'Claribel Dervla', 'Daisy Studious', 'Gracie Wise', 'Tammie Ema',
        'Alison Dietlinde', 'Ana Florence', 'Annmarie Nele', 'Asya Anara',
        'Brenda Stern', 'Gitta Nikolina', 'Henriette Usha', 'Sofia Hellen',
        'Tammy Grit', 'Tanja Adelina', 'Vjollca Johnnie'
    ]
    
    for speaker in speaker_list:
        if speaker in xtts_female_speakers:
            logger.info(f"Found known XTTS female speaker: {speaker}")
            return speaker
    
    logger.warning("Could not identify female speaker, using first available speaker")
    return speaker_list[0] if speaker_list else None

def initialize_tts(model_choice="4", use_gpu=True):
    """Initialize TTS model with optimization."""
    model_info = COMPATIBLE_MODELS.get(model_choice, COMPATIBLE_MODELS["4"])
    language = model_info["language"]
    is_multilingual = model_info["is_multilingual"]
    
    logger.info(f"Loading {model_info['name']}...")
    try:
        tts = TTS(model_info["model"], gpu=use_gpu)
        
        if use_gpu and hasattr(tts, 'synthesizer'):
            if hasattr(tts.synthesizer.tts_model, 'eval'):
                tts.synthesizer.tts_model.eval()
            torch.set_grad_enabled(False)
        
        logger.info(f"TTS loaded on {'GPU' if use_gpu else 'CPU'}")
        
        speaker = None
        if model_info["has_speakers"]:
            if hasattr(tts, 'speakers') and tts.speakers:
                speaker = select_female_speaker(tts.speakers)
                logger.info(f"Using speaker: {speaker}")
        
        return tts, speaker, language, is_multilingual
    
    except Exception as e:
        logger.error(f"TTS loading error: {e}", exc_info=True)
        raise
