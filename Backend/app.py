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
from sentence_transformers import SentenceTransformer
from pydantic import BaseModel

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

class ChatResponse(BaseModel):
    response: str
    model: str
    timestamp: str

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

# --- RAG System with ChromaDB ---
class ConversationRAG:
    """RAG system for maintaining conversation context using ChromaDB."""
    
    def __init__(self, max_messages=5):
        self.max_messages = max_messages
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Initialize ChromaDB
        self.chroma_client = chromadb.PersistentClient(
            path=CHROMA_DIR,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True
            )
        )
        
        # Create or get collection
        try:
            self.collection = self.chroma_client.get_collection(name="debate_history")
            logger.info("Loaded existing ChromaDB collection")
        except:
            self.collection = self.chroma_client.create_collection(
                name="debate_history",
                metadata={"hnsw:space": "cosine"}
            )
            logger.info("Created new ChromaDB collection")
        
        self.message_counter = 0
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text."""
        embedding = self.embedding_model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
    
    async def add_message(self, role: str, content: str, metadata: Dict = None):
        """Add a message to the conversation history."""
        try:
            doc_id = f"{self.session_id}_{self.message_counter}"
            timestamp = datetime.now().isoformat()
            
            # Prepare metadata
            meta = {
                "role": role,
                "timestamp": timestamp,
                "session_id": self.session_id,
                "message_id": self.message_counter
            }
            if metadata:
                meta.update(metadata)
            
            # Add to ChromaDB
            self.collection.add(
                documents=[content],
                embeddings=[self._generate_embedding(content)],
                metadatas=[meta],
                ids=[doc_id]
            )
            
            self.message_counter += 1
            logger.info(f"Added {role} message to RAG: {content[:50]}...")
            
            # Keep only last N messages
            await self._cleanup_old_messages()
            
        except Exception as e:
            logger.error(f"Error adding message to RAG: {e}", exc_info=True)
    
    async def _cleanup_old_messages(self):
        """Remove messages older than max_messages."""
        try:
            # Get all documents in current session
            results = self.collection.get(
                where={"session_id": self.session_id}
            )
            
            if len(results['ids']) > self.max_messages:
                # Sort by message_id and remove oldest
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
                # Query with semantic search
                results = self.collection.query(
                    query_embeddings=[self._generate_embedding(query)],
                    n_results=min(n_results, self.message_counter),
                    where={"session_id": self.session_id}
                )
            else:
                # Get last N messages
                results = self.collection.get(
                    where={"session_id": self.session_id},
                    limit=min(n_results, self.message_counter)
                )
            
            if not results['documents']:
                return ""
            
            # Format context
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
            
            # Sort by message_id to maintain chronological order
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
            
            # Reset counter and create new session
            self.message_counter = 0
            self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        except Exception as e:
            logger.error(f"Error clearing session: {e}", exc_info=True)


# --- Core Logic Classes (Optimized) ---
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
        
        # Start workers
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
                
                # Prepare TTS arguments
                kwargs = {
                    'text': paragraph,
                    'split_sentences': True
                }
                if self.speaker:
                    kwargs['speaker'] = self.speaker
                if self.is_multilingual:
                    kwargs['language'] = self.language
                
                # Run TTS in a thread pool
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
                    logger.info(f"Available speakers: {self.tts.speakers}")
                else:
                    self.speaker = None
                    logger.warning("Model indicates it has speakers but none found")
            else:
                self.speaker = None
                logger.info("Model does not use speakers")
        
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
        
        # Add user message to RAG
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
            
            # Get conversation context from RAG
            context = await self.rag.get_context(query=prompt, n_results=5)
            
            # Build enhanced prompt with context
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
            
            # Process remaining text
            remaining_text = paragraph_buffer.strip()
            if remaining_text and len(remaining_text) >= 10:
                await self.audio_generator.add_text(remaining_text)
            elif remaining_text:
                logger.warning(f"Skipping final text fragment too short: '{remaining_text}'")
            
            # Add AI response to RAG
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
        "message": "AI Debate System with RAG",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/api/chat",
            "health": "/api/health",
            "models": "/api/models",
            "output": "/output"
        }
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
            "available_models": len(models.get('models', []))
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

@app.post("/api/chat")
async def chat_api(request: ChatRequest):
    """
    Simple chat endpoint - sends prompt to Ollama and returns complete response.
    
    Example POST request:
    ```bash
    curl -X POST http://localhost:8000/api/chat \
      -H "Content-Type: application/json" \
      -d '{"prompt": "What is AI?", "model": "llama3.2:latest"}'
    ```
    
    Or using Python requests:
    ```python
    import requests
    response = requests.post(
        "http://localhost:8000/api/chat",
        json={
            "prompt": "What is artificial intelligence?",
            "model": "llama3.2:latest",
            "temperature": 0.7,
            "max_tokens": 500
        }
    )
    print(response.json())
    ```
    """
    try:
        logger.info(f"API chat request: {request.prompt[:50]}...")
        
        response = await ollama_client.chat(
            model=request.model,
            messages=[{'role': 'user', 'content': request.prompt}],
            options={
                'temperature': request.temperature,
                'num_predict': request.max_tokens
            }
        )
        
        message_content = response['message']['content']
        logger.info(f"API response generated: {len(message_content)} characters")
        
        return {
            "response": message_content,
            "model": request.model,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"API chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

@app.post("/api/chat/simple")
async def chat_simple(prompt: str, model: str = "llama3.2:latest"):
    """
    Simplified chat endpoint - just send prompt as query parameter.
    
    Example: POST /api/chat/simple?prompt=Hello&model=llama3.2:latest
    """
    try:
        logger.info(f"Simple API chat: {prompt[:50]}...")
        
        response = await ollama_client.chat(
            model=model,
            messages=[{'role': 'user', 'content': prompt}]
        )
        
        return {
            "response": response['message']['content'],
            "model": model,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Simple chat error: {e}", exc_info=True)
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
    
    # Start TTS + AI response with RAG context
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
    
    # Clear previous session
    await assistant.rag.clear_session()
    
    # Build initial debate prompt
    prompt = (
        f"The debate topic is: '{title}'. "
        f"The user is arguing {stance} the motion. "
        "Start the debate with a confident 1-2 sentence opening argument under 25 words."
    )
    
    # Confirm start to frontend
    await sio.emit('initialize_response', {
        'status': 'success',
        'message': f"Debate started on '{title}' ({stance})"
    }, to=sid)
    
    # Process with RAG
    await assistant.process_user_message(prompt, topic=title, stance=stance)

async def estimate_emotion(text: str) -> str:
    """Simple keyword-based emotion estimation."""
    text_lower = text.lower()
    
    if any(word in text_lower for word in ["must", "should", "clearly", "certainly", "never", "undeniable"]):
        return "assertive"
    if any(word in text_lower for word in ["agree", "hope", "peace", "better", "together", "support"]):
        return "positive"
    if any(word in text_lower for word in ["wrong", "danger", "problem", "flawed", "bad", "unjust"]):
        return "negative"
    if any(word in text_lower for word in ["think", "consider", "perhaps", "maybe", "possibly"]):
        return "neutral"
    
    return "neutral"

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
        # Initialize in thread to avoid blocking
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
            'message': 'Assistant ready with RAG system'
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
    logger.info("Starting AI Debate System with RAG...")
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info(f"ChromaDB directory: {CHROMA_DIR}")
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

# --- Mount Socket.IO and Static Files AFTER all routes ---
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