import asyncio
import base64
import io
import logging
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)

# Thread pool for CPU-bound TTS operations
TTS_EXECUTOR = ThreadPoolExecutor(max_workers=2)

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


def shutdown_tts_executor():
    """Shutdown the TTS executor."""
    TTS_EXECUTOR.shutdown(wait=False)
