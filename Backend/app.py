import asyncio
import base64
import io
import logging
import re
import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Optional
import numpy as np
import soundfile as sf
import torch
import ollama
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from TTS.api import TTS
import socketio
import chromadb
from chromadb.config import Settings
from pydantic import BaseModel
import hashlib

# --- Basic Setup ---
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)

# --- Directory and File Setup ---
STATIC_DIR = "static"
OUTPUT_DIR = "output"
CHROMA_DIR = "chroma_db"

for directory in [STATIC_DIR, OUTPUT_DIR, CHROMA_DIR]:
    if not os.path.exists(directory):
        logger.info(f"'{directory}' directory not found. Creating it.")
        os.makedirs(directory)

# --- FastAPI and Socket.IO Setup ---
app = FastAPI(title="AI Debate System with RAG", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins="*", ping_timeout=60, ping_interval=25)
socket_app = socketio.ASGIApp(sio)

# Thread pool for CPU-bound TTS operations
TTS_EXECUTOR = ThreadPoolExecutor(max_workers=2)

# --- Pydantic Models for API ---
class ChatRequest(BaseModel):
    prompt: str
    model: Optional[str] = "llama3.2:latest"
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 500
    session_id: Optional[str] = None
    use_context: Optional[bool] = True

class ChatResponse(BaseModel):
    response: str
    model: str
    timestamp: str
    session_id: str
    cached: bool = False
    context_used: bool = False

# --- TTS Model Configuration ---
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

assistant = None
ollama_client = ollama.AsyncClient()

# --- Ollama-based Embedding Generator ---
class OllamaEmbeddings:
    """Generate embeddings using Ollama instead of Hugging Face."""
    
    def __init__(self, model_name="mahonzhan/all-MiniLM-L6-v2:latest"):
        self.model_name = model_name
        self.ollama_client = ollama.Client()
        logger.info(f"Using Ollama embeddings model: {model_name}")
        
        # Verify model is available
        try:
            # Test embedding generation
            test_result = self.ollama_client.embeddings(
                model=self.model_name,
                prompt="test"
            )
            logger.info(f"✓ Ollama embedding model loaded successfully")
            logger.info(f"✓ Embedding dimension: {len(test_result['embedding'])}")
        except Exception as e:
            logger.error(f"Failed to load Ollama embedding model: {e}")
            raise
    
    def encode(self, text, normalize_embeddings=True):
        """Generate embeddings for text using Ollama."""
        try:
            # Handle both single string and list of strings
            if isinstance(text, str):
                result = self.ollama_client.embeddings(
                    model=self.model_name,
                    prompt=text
                )
                embedding = np.array(result['embedding'])
                
                if normalize_embeddings:
                    norm = np.linalg.norm(embedding)
                    if norm > 0:
                        embedding = embedding / norm
                
                return embedding
            
            elif isinstance(text, list):
                embeddings = []
                for t in text:
                    result = self.ollama_client.embeddings(
                        model=self.model_name,
                        prompt=t
                    )
                    embedding = np.array(result['embedding'])
                    
                    if normalize_embeddings:
                        norm = np.linalg.norm(embedding)
                        if norm > 0:
                            embedding = embedding / norm
                    
                    embeddings.append(embedding)
                
                return np.array(embeddings)
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise


# --- Enhanced RAG System with Ollama Embeddings ---
class ConversationRAG:
    """Enhanced RAG system using Ollama for embeddings instead of Hugging Face."""
    
    def __init__(self, max_messages=5):
        self.max_messages = max_messages
        
        # Use Ollama for embeddings
        try:
            self.embedding_model = OllamaEmbeddings("mahonzhan/all-MiniLM-L6-v2:latest")
            logger.info("✓ Using Ollama embeddings (no Hugging Face download needed)")
        except Exception as e:
            logger.error(f"Failed to initialize Ollama embeddings: {e}")
            raise
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=CHROMA_DIR,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Create or get collections
        self._initialize_collections()
        
        self.message_counter = 0
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def _initialize_collections(self):
        """Initialize all ChromaDB collections."""
        # Debate history collection
        try:
            self.collection = self.chroma_client.get_collection(name="debate_history")
            logger.info("✓ Loaded existing debate_history collection")
        except:
            self.collection = self.chroma_client.create_collection(
                name="debate_history",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("✓ Created new debate_history collection")
        
        # API chat cache collection
        try:
            self.cache_collection = self.chroma_client.get_collection(name="api_chat_cache")
            logger.info("✓ Loaded existing api_chat_cache collection")
        except:
            self.cache_collection = self.chroma_client.create_collection(
                name="api_chat_cache",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("✓ Created new api_chat_cache collection")
        
        # API conversation history collection
        try:
            self.api_history_collection = self.chroma_client.get_collection(name="api_conversation_history")
            logger.info("✓ Loaded existing api_conversation_history collection")
        except:
            self.api_history_collection = self.chroma_client.create_collection(
                name="api_conversation_history",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("✓ Created new api_conversation_history collection")
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text using Ollama."""
        embedding = self.embedding_model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
    
    def _generate_cache_key(self, prompt: str, model: str) -> str:
        """Generate a unique cache key based on prompt and model."""
        cache_string = f"{prompt}|{model}"
        return hashlib.sha256(cache_string.encode()).hexdigest()
    
    async def check_cache(self, prompt: str, model: str, similarity_threshold: float = 0.95) -> Optional[Dict]:
        """Check if a similar prompt exists in cache."""
        try:
            # Query cache with semantic search
            results = self.cache_collection.query(
                query_embeddings=[self._generate_embedding(prompt)],
                n_results=1
            )
            
            if results['documents'] and len(results['documents'][0]) > 0:
                # Check if similarity is high enough
                distance = results['distances'][0][0] if 'distances' in results else 1.0
                similarity = 1 - distance
                
                if similarity >= similarity_threshold:
                    metadata = results['metadatas'][0][0]
                    
                    if metadata.get('model') == model:
                        logger.info(f"Cache hit! Similarity: {similarity:.2f}")
                        return {
                            'response': metadata.get('response'),
                            'cached': True,
                            'similarity': similarity,
                            'timestamp': metadata.get('timestamp')
                        }
            
            logger.info("Cache miss - generating new response")
            return None
            
        except Exception as e:
            logger.error(f"Error checking cache: {e}", exc_info=True)
            return None
    
    async def add_to_cache(self, prompt: str, response: str, model: str):
        """Add prompt-response pair to cache."""
        try:
            cache_key = self._generate_cache_key(prompt, model)
            timestamp = datetime.now().isoformat()
            
            metadata = {
                "prompt": prompt,
                "response": response,
                "model": model,
                "timestamp": timestamp,
                "cache_key": cache_key
            }
            
            self.cache_collection.add(
                documents=[prompt],
                embeddings=[self._generate_embedding(prompt)],
                metadatas=[metadata],
                ids=[cache_key]
            )
            
            logger.info(f"Added to cache: {prompt[:50]}...")
            
        except Exception as e:
            logger.error(f"Error adding to cache: {e}", exc_info=True)
    
    async def add_api_message(self, session_id: str, role: str, content: str, model: str = None):
        """Add API chat message to conversation history."""
        try:
            doc_id = f"{session_id}_{int(datetime.now().timestamp() * 1000)}"
            timestamp = datetime.now().isoformat()
            
            metadata = {
                "role": role,
                "timestamp": timestamp,
                "session_id": session_id,
                "model": model
            }
            
            self.api_history_collection.add(
                documents=[content],
                embeddings=[self._generate_embedding(content)],
                metadatas=[metadata],
                ids=[doc_id]
            )
            
            logger.info(f"Added API {role} message to session {session_id}: {content[:50]}...")
            await self._cleanup_api_session(session_id)
            
        except Exception as e:
            logger.error(f"Error adding API message: {e}", exc_info=True)
    
    async def _cleanup_api_session(self, session_id: str):
        """Keep only recent messages in API session."""
        try:
            results = self.api_history_collection.get(
                where={"session_id": session_id}
            )
            
            if len(results['ids']) > self.max_messages * 2:
                sorted_ids = sorted(
                    zip(results['ids'], results['metadatas']),
                    key=lambda x: x[1]['timestamp']
                )
                
                ids_to_remove = [id for id, _ in sorted_ids[:-self.max_messages * 2]]
                
                if ids_to_remove:
                    self.api_history_collection.delete(ids=ids_to_remove)
                    logger.info(f"Cleaned up {len(ids_to_remove)} old API messages")
        
        except Exception as e:
            logger.error(f"Error cleaning up API session: {e}", exc_info=True)
    
    async def get_api_context(self, session_id: str, n_results: int = 5) -> str:
        """Retrieve conversation context for API chat session."""
        try:
            results = self.api_history_collection.get(
                where={"session_id": session_id}
            )
            
            if not results['documents']:
                return ""
            
            messages = sorted(
                zip(results['documents'], results['metadatas']),
                key=lambda x: x[1]['timestamp']
            )
            
            recent_messages = messages[-n_results:]
            
            context_parts = []
            for doc, meta in recent_messages:
                role = meta.get('role', 'unknown')
                context_parts.append(f"{role.upper()}: {doc}")
            
            context = "\n".join(context_parts)
            logger.info(f"Retrieved API context for session {session_id}: {len(context_parts)} messages")
            return context
            
        except Exception as e:
            logger.error(f"Error retrieving API context: {e}", exc_info=True)
            return ""
    
    async def clear_api_session(self, session_id: str):
        """Clear specific API session history."""
        try:
            results = self.api_history_collection.get(
                where={"session_id": session_id}
            )
            if results['ids']:
                self.api_history_collection.delete(ids=results['ids'])
                logger.info(f"Cleared API session {session_id}")
        
        except Exception as e:
            logger.error(f"Error clearing API session: {e}", exc_info=True)
    
    async def add_message(self, role: str, content: str, metadata: Dict = None):
        """Add a message to the conversation history."""
        try:
            doc_id = f"{self.session_id}_{self.message_counter}"
            timestamp = datetime.now().isoformat()
            
            meta = {
                "role": role,
                "timestamp": timestamp,
                "session_id": self.session_id,
                "message_id": self.message_counter
            }
            if metadata:
                meta.update(metadata)
            
            self.collection.add(
                documents=[content],
                embeddings=[self._generate_embedding(content)],
                metadatas=[meta],
                ids=[doc_id]
            )
            
            self.message_counter += 1
            logger.info(f"Added {role} message to RAG: {content[:50]}...")
            await self._cleanup_old_messages()
            
        except Exception as e:
            logger.error(f"Error adding message to RAG: {e}", exc_info=True)
    
    async def _cleanup_old_messages(self):
        """Remove messages older than max_messages."""
        try:
            results = self.collection.get(
                where={"session_id": self.session_id}
            )
            
            if len(results['ids']) > self.max_messages:
                ids_to_remove = sorted(
                    results['ids'],
                    key=lambda x: int(x.split('_')[-1])
                )[:-self.max_messages]
                
                if ids_to_remove:
                    self.collection.delete(ids=ids_to_remove)
                    logger.info(f"Cleaned up {len(ids_to_remove)} old messages")
        
        except Exception as e:
            logger.error(f"Error cleaning up old messages: {e}", exc_info=True)
    
    async def get_context(self, query: str = None, n_results: int = 5) -> str:
        """Retrieve relevant context from conversation history."""
        try:
            if query:
                results = self.collection.query(
                    query_embeddings=[self._generate_embedding(query)],
                    n_results=min(n_results, self.message_counter),
                    where={"session_id": self.session_id}
                )
            else:
                results = self.collection.get(
                    where={"session_id": self.session_id},
                    limit=min(n_results, self.message_counter)
                )
            
            if not results['documents']:
                return ""
            
            context_parts = []
            if query:
                documents = results['documents'][0]
                metadatas = results['metadatas'][0]
            else:
                documents = results['documents']
                metadatas = results['metadatas']
            
            for doc, meta in zip(documents, metadatas):
                role = meta.get('role', 'unknown')
                context_parts.append(f"{role.upper()}: {doc}")
            
            context_parts.sort(key=lambda x: metadatas[context_parts.index(x)].get('message_id', 0))
            
            context = "\n".join(context_parts)
            logger.info(f"Retrieved context: {len(context_parts)} messages")
            return context
            
        except Exception as e:
            logger.error(f"Error retrieving context: {e}", exc_info=True)
            return ""
    
    async def clear_session(self):
        """Clear current session history."""
        try:
            results = self.collection.get(
                where={"session_id": self.session_id}
            )
            if results['ids']:
                self.collection.delete(ids=results['ids'])
                logger.info(f"Cleared session {self.session_id}")
            
            self.message_counter = 0
            self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        except Exception as e:
            logger.error(f"Error clearing session: {e}", exc_info=True)


# Initialize global RAG instance for API
api_rag = ConversationRAG(max_messages=10)


# --- Core Logic Classes (keeping the rest of your code) ---
class AsyncStreamingAudioGenerator:
    """Handles async audio generation and streaming via Socket.IO with optimization."""
    
    def __init__(self, tts_engine, speaker=None, language="en", is_multilingual=False, socketio_instance=None):
        self.tts_engine = tts_engine
        self.speaker = speaker
        self.language = language
        self.is_multilingual = is_multilingual
        self.socketio = socketio_instance
        self.text_queue = asyncio.Queue()
        self.audio_queue = asyncio.Queue(maxsize=3)
        self.stop_event = asyncio.Event()
        self.generation_complete = asyncio.Event()
        
        self.generator_task = asyncio.create_task(self._audio_generator_worker())
        self.streamer_task = asyncio.create_task(self._audio_streamer_worker())
    
    async def _audio_generator_worker(self):
        """Worker that generates audio from larger text chunks."""
        chunk_id = 0
        while not self.stop_event.is_set():
            try:
                text_data = await asyncio.wait_for(self.text_queue.get(), timeout=0.1)
                if text_data is None:
                    self.generation_complete.set()
                    await self.audio_queue.put(None)
                    break
                
                paragraph = text_data['text']
                logger.info(f"Generating audio for paragraph ({len(paragraph)} chars)")
                
                kwargs = {
                    'text': paragraph,
                    'split_sentences': True
                }
                if self.speaker:
                    kwargs['speaker'] = self.speaker
                if self.is_multilingual:
                    kwargs['language'] = self.language
                
                loop = asyncio.get_event_loop()
                audio = await loop.run_in_executor(
                    TTS_EXECUTOR,
                    lambda: self.tts_engine.tts(**kwargs)
                )
                
                if not isinstance(audio, np.ndarray):
                    audio = np.array(audio)
                
                sample_rate = self.tts_engine.synthesizer.output_sample_rate
                audio_base64 = await self._audio_to_base64(audio, sample_rate)
                
                await self.audio_queue.put({
                    'chunk_id': chunk_id,
                    'audio': audio_base64,
                    'sample_rate': sample_rate,
                    'text': paragraph
                })
                chunk_id += 1
                self.text_queue.task_done()
            
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Audio generation error: {e}", exc_info=True)
                continue
    
    async def _audio_streamer_worker(self):
        """Optimized streaming worker with immediate emission."""
        while not self.stop_event.is_set():
            try:
                audio_data = await asyncio.wait_for(self.audio_queue.get(), timeout=0.1)
                if audio_data is None:
                    if self.socketio:
                        await self.socketio.emit('audio_complete', {'message': 'All audio chunks sent'})
                    break
                
                chunk_id = audio_data['chunk_id']
                if self.socketio:
                    await self.socketio.emit('audio_chunk', {
                        'chunk_id': chunk_id,
                        'audio': audio_data['audio'],
                        'sample_rate': audio_data['sample_rate'],
                        'text': audio_data['text']
                    })
                
                logger.info(f"Streamed audio for paragraph chunk {chunk_id}")
                self.audio_queue.task_done()
            
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Audio streaming error: {e}", exc_info=True)
                continue
    
    async def _audio_to_base64(self, audio_array, sample_rate):
        """Optimized audio encoding with normalization."""
        max_val = np.abs(audio_array).max()
        if max_val > 0:
            audio_int16 = np.int16(audio_array * (32767 / max_val))
        else:
            audio_int16 = np.int16(audio_array)
        
        byte_io = io.BytesIO()
        sf.write(byte_io, audio_int16, sample_rate, format='WAV', subtype='PCM_16')
        wav_bytes = byte_io.getvalue()
        return base64.b64encode(wav_bytes).decode('utf-8')
    
    async def add_text(self, text):
        """Add a complete paragraph of text to the generation queue."""
        MIN_TEXT_LENGTH = 10
        if not self.stop_event.is_set() and text.strip():
            cleaned_text = text.strip()
            if len(cleaned_text) < MIN_TEXT_LENGTH:
                logger.warning(f"Skipping text too short for TTS ({len(cleaned_text)} chars): '{cleaned_text}'")
                return
            await self.text_queue.put({'text': cleaned_text})
            logger.info(f"Queued paragraph for TTS ({len(cleaned_text)} chars).")
    
    async def finish_generation(self):
        """Signal completion."""
        await self.text_queue.put(None)
    
    async def stop(self):
        """Stop all workers gracefully."""
        logger.info("Stopping audio generator...")
        self.stop_event.set()
        for task in [self.generator_task, self.streamer_task]:
            if not task.done():
                task.cancel()
        await asyncio.gather(self.generator_task, self.streamer_task, return_exceptions=True)
        logger.info("Audio generator stopped")


class StreamingAIAssistant:
    """Optimized assistant using the official 'ollama' library with RAG."""
    
    def __init__(self, model_choice="4", use_gpu=True, socketio_instance=None):
        self.tts = None
        self.speaker = None
        self.language = None
        self.is_multilingual = False
        self.model_choice = model_choice
        self.use_gpu = use_gpu and check_gpu()
        self.socketio = socketio_instance
        self.audio_generator = None
        self.ollama_client = ollama.AsyncClient()
        self.rag = ConversationRAG(max_messages=5)
        self._initialize_tts()
    
    def _initialize_tts(self):
        """Initialize TTS model with optimization."""
        model_info = COMPATIBLE_MODELS.get(self.model_choice, COMPATIBLE_MODELS["4"])
        self.language = model_info["language"]
        self.is_multilingual = model_info["is_multilingual"]
        
        logger.info(f"Loading {model_info['name']}...")
        try:
            self.tts = TTS(model_info["model"], gpu=self.use_gpu)
            
            if self.use_gpu and hasattr(self.tts, 'synthesizer'):
                if hasattr(self.tts.synthesizer.tts_model, 'eval'):
                    self.tts.synthesizer.tts_model.eval()
                torch.set_grad_enabled(False)
            
            logger.info(f"TTS loaded on {'GPU' if self.use_gpu else 'CPU'}")
            
            if model_info["has_speakers"]:
                if hasattr(self.tts, 'speakers') and self.tts.speakers:
                    self.speaker = self._select_female_speaker(self.tts.speakers)
                    logger.info(f"Using speaker: {self.speaker}")
                else:
                    self.speaker = None
            else:
                self.speaker = None
        
        except Exception as e:
            logger.error(f"TTS loading error: {e}", exc_info=True)
            raise
    
    def _select_female_speaker(self, speakers):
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
    
    async def process_user_message(self, prompt, model="llama3.2:latest", topic=None, stance=None):
        """Process message with optimized streaming and RAG context."""
        logger.info(f"Processing: {prompt[:50]}...")
        
        await self.rag.add_message(
            role="user",
            content=prompt,
            metadata={"topic": topic, "stance": stance} if topic else None
        )
        
        if self.audio_generator:
            await self.audio_generator.stop()
        
        self.audio_generator = AsyncStreamingAudioGenerator(
            self.tts,
            speaker=self.speaker,
            language=self.language,
            is_multilingual=self.is_multilingual,
            socketio_instance=self.socketio
        )
        
        asyncio.create_task(self._get_streaming_ollama_response(prompt, model))
    
    async def _get_streaming_ollama_response(self, prompt, model="llama3.2:latest"):
        """Get streaming response from Ollama with RAG context."""
        try:
            if self.socketio:
                await self.socketio.emit('ai_status', {'status': 'thinking'})
            
            context = await self.rag.get_context(query=prompt, n_results=5)
            
            if context:
                enhanced_prompt = f"""Previous conversation context:
{context}

Current question: {prompt}

Act as a skilled debate competitor. Respond as if you are debating to win—be concise, precise, and impactful. Consider the previous conversation context. Provide your answer in a single paragraph, not in bullet points, and keep it under 10-20 words. Make sure to give answer like a human."""
            else:
                enhanced_prompt = f"""{prompt}

Act as a skilled debate competitor. Respond as if you are debating to win—be concise, precise, and impactful. Provide your answer in a single paragraph, not in bullet points, and keep it under 10-20 words. Make sure to give answer like a human."""
            
            full_response = ""
            paragraph_buffer = ""
            sentence_endings = re.compile(r'(?<=[.!?])\s+')
            MIN_BUFFER_LENGTH = 30
            
            stream = await self.ollama_client.chat(
                model=model,
                messages=[{'role': 'user', 'content': enhanced_prompt}],
                stream=True,
                options={
                    'temperature': 0.1,
                    'top_p': 0.9,
                    'num_predict': 100
                }
            )
            
            async for chunk in stream:
                text_chunk = chunk['message']['content']
                full_response += text_chunk
                paragraph_buffer += text_chunk
                
                if self.socketio:
                    await self.socketio.emit('text_chunk', {'text': text_chunk})
                
                if len(paragraph_buffer) < MIN_BUFFER_LENGTH:
                    continue
                
                if '\n' in paragraph_buffer or len(paragraph_buffer) > 150:
                    sentences = sentence_endings.split(paragraph_buffer)
                    if len(sentences) > 1:
                        text_to_speak = "".join(sentences[:-1]).strip()
                        paragraph_buffer = sentences[-1]
                    else:
                        continue
                    
                    if text_to_speak and len(text_to_speak) >= MIN_BUFFER_LENGTH:
                        await self.audio_generator.add_text(text_to_speak)
                    elif text_to_speak:
                        paragraph_buffer = text_to_speak + paragraph_buffer
            
            remaining_text = paragraph_buffer.strip()
            if remaining_text and len(remaining_text) >= 10:
                await self.audio_generator.add_text(remaining_text)
            elif remaining_text:
                logger.warning(f"Skipping final text fragment too short: '{remaining_text}'")
            
            await self.rag.add_message(role="assistant", content=full_response)
            await self.audio_generator.finish_generation()
            
            if self.socketio:
                await self.socketio.emit('ai_status', {
                    'status': 'complete',
                    'full_text': full_response
                })
        
        except Exception as e:
            error_msg = f"Ollama error: {str(e)}"
            logger.error(error_msg, exc_info=True)
            if self.socketio:
                await self.socketio.emit('error', {'message': error_msg})


# --- REST API Endpoints ---

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "AI Debate System with RAG (Using Ollama Embeddings)",
        "version": "2.0.0",
        "endpoints": {
            "chat": "/api/chat",
            "health": "/api/health",
            "models": "/api/models",
            "clear_session": "/api/chat/clear/{session_id}",
            "history": "/api/chat/history/{session_id}",
            "output": "/output"
        },
        "embedding_model": "mahonzhan/all-MiniLM-L6-v2:latest (Ollama)"
    }

@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    try:
        models = await ollama_client.list()
        return {
            "status": "healthy",
            "ollama_connected": True,
            "assistant_initialized": assistant is not None,
            "available_models": len(models.get('models', [])),
            "rag_initialized": api_rag is not None,
            "embedding_model": "mahonzhan/all-MiniLM-L6-v2:latest"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "ollama_connected": False,
                "error": str(e)
            }
        )

@app.get("/api/models")
async def list_models():
    """List available Ollama models."""
    try:
        models = await ollama_client.list()
        model_list = [
            {
                "name": model.get('name'),
                "size": model.get('size'),
                "modified": model.get('modified_at')
            }
            for model in models.get('models', [])
        ]
        return {
            "models": model_list,
            "count": len(model_list)
        }
    except Exception as e:
        logger.error(f"Failed to list models: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list models: {str(e)}")

@app.post("/api/chat", response_model=ChatResponse)
async def chat_api(request: ChatRequest):
    """
    Enhanced chat endpoint with caching and context memory using ChromaDB and Ollama embeddings.
    
    Features:
    - Semantic caching for similar prompts (using Ollama embeddings)
    - Conversation context memory using session_id
    - ChromaDB for persistent storage
    - No Hugging Face dependencies
    
    Example POST request:
    ```bash
    curl -X POST http://localhost:8000/api/chat \
      -H "Content-Type: application/json" \
      -d '{
        "prompt": "What is AI?", 
        "model": "llama3.2:latest",
        "session_id": "user123",
        "use_context": true
      }'
    ```
    
    Python example:
    ```python
    import requests
    
    # First message
    response = requests.post(
        "http://localhost:8000/api/chat",
        json={
            "prompt": "Tell me about quantum computing",
            "model": "llama3.2:latest",
            "session_id": "user123",
            "use_context": true
        }
    )
    print(response.json())
    
    # Follow-up with context
    response2 = requests.post(
        "http://localhost:8000/api/chat",
        json={
            "prompt": "Can you explain more about qubits?",
            "session_id": "user123",
            "use_context": true
        }
    )
    print(response2.json())
    ```
    """
    try:
        logger.info(f"API chat request: {request.prompt[:50]}... (session: {request.session_id})")
        
        if not request.session_id:
            request.session_id = f"api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            logger.info(f"Generated new session_id: {request.session_id}")
        
        # Check cache first (only if not using context)
        cached_result = None
        if not request.use_context:
            cached_result = await api_rag.check_cache(request.prompt, request.model)
        
        if cached_result:
            logger.info("Returning cached response")
            return ChatResponse(
                response=cached_result['response'],
                model=request.model,
                timestamp=cached_result['timestamp'],
                session_id=request.session_id,
                cached=True,
                context_used=False
            )
        
        # Get conversation context if enabled
        context = ""
        if request.use_context:
            context = await api_rag.get_api_context(request.session_id, n_results=5)
            logger.info(f"Using context: {len(context)} characters")
        
        # Build prompt with context
        if context and request.use_context:
            enhanced_prompt = f"""Previous conversation:
{context}

Current question: {request.prompt}

Please provide a natural, conversational response that considers the previous context."""
        else:
            enhanced_prompt = request.prompt
        
        # Store user message in ChromaDB
        await api_rag.add_api_message(
            session_id=request.session_id,
            role="user",
            content=request.prompt,
            model=request.model
        )
        
        # Get response from Ollama
        response = await ollama_client.chat(
            model=request.model,
            messages=[{'role': 'user', 'content': enhanced_prompt}],
            options={
                'temperature': request.temperature,
                'num_predict': request.max_tokens
            }
        )
        
        message_content = response['message']['content']
        logger.info(f"API response generated: {len(message_content)} characters")
        
        # Store assistant message in ChromaDB
        await api_rag.add_api_message(
            session_id=request.session_id,
            role="assistant",
            content=message_content,
            model=request.model
        )
        
        # Add to cache if not using context
        if not request.use_context:
            await api_rag.add_to_cache(request.prompt, message_content, request.model)
        
        return ChatResponse(
            response=message_content,
            model=request.model,
            timestamp=datetime.now().isoformat(),
            session_id=request.session_id,
            cached=False,
            context_used=request.use_context and bool(context)
        )
    
    except Exception as e:
        logger.error(f"API chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

@app.post("/api/chat/simple")
async def chat_simple(prompt: str, model: str = "llama3.2:latest", session_id: str = None):
    """
    Simplified chat endpoint with automatic context memory.
    
    Example: POST /api/chat/simple?prompt=Hello&model=llama3.2:latest&session_id=user123
    """
    try:
        logger.info(f"Simple API chat: {prompt[:50]}... (session: {session_id})")
        
        if not session_id:
            session_id = f"api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        context = await api_rag.get_api_context(session_id, n_results=5)
        
        if context:
            enhanced_prompt = f"""Previous conversation:
{context}

Current question: {prompt}

Please provide a natural response considering the context."""
        else:
            enhanced_prompt = prompt
        
        await api_rag.add_api_message(
            session_id=session_id,
            role="user",
            content=prompt,
            model=model
        )
        
        response = await ollama_client.chat(
            model=model,
            messages=[{'role': 'user', 'content': enhanced_prompt}]
        )
        
        message_content = response['message']['content']
        
        await api_rag.add_api_message(
            session_id=session_id,
            role="assistant",
            content=message_content,
            model=model
        )
        
        return {
            "response": message_content,
            "model": model,
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            "context_used": bool(context)
        }
    
    except Exception as e:
        logger.error(f"Simple chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/chat/clear/{session_id}")
async def clear_chat_session(session_id: str):
    """
    Clear conversation history for a specific session.
    
    Example: DELETE /api/chat/clear/user123
    """
    try:
        await api_rag.clear_api_session(session_id)
        return {
            "status": "success",
            "message": f"Cleared session {session_id}",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error clearing session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/chat/history/{session_id}")
async def get_chat_history(session_id: str, limit: int = 10):
    """
    Get conversation history for a specific session.
    
    Example: GET /api/chat/history/user123?limit=10
    """
    try:
        context = await api_rag.get_api_context(session_id, n_results=limit)
        
        return {
            "session_id": session_id,
            "history": context,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# --- Socket.IO Event Handlers ---

@sio.event
async def connect(sid, environ):
    logger.info(f'Client connected: {sid}')
    await sio.emit('connection_response', {'status': 'connected'}, to=sid)

@sio.event
async def disconnect(sid):
    logger.info(f'Client disconnected: {sid}')

@sio.event
async def user_message(sid, data):
    """Handle incoming user message."""
    print("=" * 100)
    print("#" * 100)
    
    title = data.get('topic')
    side = data.get('stance')
    model = data.get('model', 'llama3.2:latest')
    
    print(f"Title: {title} ,, Side: {side} ,, Model: {model}")
    logger.info(f"Message from {sid}")
    
    if not assistant:
        await sio.emit('error', {'message': 'Assistant not initialized'}, to=sid)
        return
    
    await assistant.process_user_message(title, model, topic=title, stance=side)

@sio.event
async def debate_topic(sid, data):
    """Start the debate based on topic and stance"""
    title = data.get('topic')
    stance = data.get('stance')
    
    if not title or not stance:
        await sio.emit('error', {'message': 'Missing topic or stance'}, to=sid)
        return
    
    logger.info(f"Debate initialized: '{title}' | User stance: {stance}")
    
    if not assistant:
        await sio.emit('error', {'message': 'Assistant not initialized'}, to=sid)
        return
    
    await assistant.rag.clear_session()
    
    prompt = (
        f"The debate topic is: '{title}'. "
        f"The user is arguing {stance} the motion. "
        "Start the debate with a confident 1-2 sentence opening argument under 25 words."
    )
    
    await sio.emit('initialize_response', {
        'status': 'success',
        'message': f"Debate started on '{title}' ({stance})"
    }, to=sid)
    
    await assistant.process_user_message(prompt, topic=title, stance=stance)

@sio.event
async def clear_history(sid, data):
    """Clear conversation history."""
    if assistant and assistant.rag:
        await assistant.rag.clear_session()
        await sio.emit('history_cleared', {'status': 'success'}, to=sid)
        logger.info(f"Cleared history for {sid}")

@sio.event
async def initialize(sid, data):
    """Initialize assistant with selected model."""
    global assistant
    
    model_choice = data.get('model_choice', '4')
    use_gpu = data.get('use_gpu', True)
    
    try:
        loop = asyncio.get_event_loop()
        assistant = await loop.run_in_executor(
            None,
            StreamingAIAssistant,
            model_choice,
            use_gpu,
            sio
        )
        
        await sio.emit('initialize_response', {
            'status': 'success',
            'message': 'Assistant ready with RAG system (Ollama embeddings)'
        }, to=sid)
    
    except Exception as e:
        logger.error(f"Init error: {e}", exc_info=True)
        await sio.emit('initialize_response', {
            'status': 'error',
            'message': str(e)
        }, to=sid)

# --- Startup/Shutdown Events ---

@app.on_event("startup")
async def startup_event():
    logger.info("Starting AI Debate System with RAG (Ollama Embeddings)...")
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info(f"ChromaDB directory: {CHROMA_DIR}")
    logger.info("Using Ollama for embeddings - No Hugging Face downloads!")
    try:
        models = await ollama_client.list()
        logger.info(f"Connected to Ollama. Available models: {len(models.get('models', []))}")
    except Exception as e:
        logger.warning(f"Could not connect to Ollama: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    TTS_EXECUTOR.shutdown(wait=False)
    if assistant and assistant.rag:
        await assistant.rag.clear_session()
    logger.info("Shutdown complete")

# --- Mount Socket.IO and Static Files ---
app.mount("/socket.io", socket_app)
app.mount("/output", StaticFiles(directory=OUTPUT_DIR), name="output")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

# --- Run Server ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )