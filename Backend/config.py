import os
import logging

# Logging
logger = logging.getLogger(__name__)

# Directory Setup
STATIC_DIR = "static"
OUTPUT_DIR = "output"
CHROMA_DIR = "chroma_db"

for directory in [STATIC_DIR, OUTPUT_DIR, CHROMA_DIR]:
    if not os.path.exists(directory):
        logger.info(f"'{directory}' directory not found. Creating it.")
        os.makedirs(directory)

# TTS Model Configuration
COMPATIBLE_MODELS = {
    "1": {
        "name": "English Tacotron2 (Fast and reliable)",
        "model": "tts_models/en/ljspeech/tacotron2-DDC",
        "language": "en",
        "has_speakers": False,
        "is_multilingual": False
    },
    "4": {
        "name": "XTTS v2 (Multi-language, High Quality)",
        "model": "tts_models/multilingual/multi-dataset/xtts_v2",
        "language": "en",
        "has_speakers": True,
        "is_multilingual": True
    }
}

# Ollama Configuration
OLLAMA_EMBEDDING_MODEL = "mahonzhan/all-MiniLM-L6-v2:latest"
DEFAULT_CHAT_MODEL = "llama3.2:latest"

# RAG Configuration
MAX_MESSAGES = 5
CACHE_SIMILARITY_THRESHOLD = 0.95