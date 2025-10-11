import asyncio
import logging
import re
import ollama
import json # <--- IMPORT JSON

from .rag import ConversationRAG
from .tts import check_gpu, initialize_tts
from .tools.web_search import search_the_web # <--- IMPORT OUR NEW TOOL

logger = logging.getLogger(__name__)

class StreamingAIAssistant:
    """Optimized assistant using the official 'ollama' library with RAG and Web Search.""" # <-- Updated docstring
    
    # ... (the __init__ method and process_user_message method remain the same) ...
    # No changes needed in __init__ or process_user_message
    
    def __init__(self, model_choice="4", use_gpu=True, socketio_instance=None):
        self.model_choice = model_choice
        self.use_gpu = use_gpu and check_gpu()
        self.socketio = socketio_instance
        self.audio_generator = None
        self.ollama_client = ollama.AsyncClient()
        self.rag = ConversationRAG(max_messages=5)
        
        # Initialize TTS
        self.tts, self.speaker, self.language, self.is_multilingual = initialize_tts(
            model_choice, self.use_gpu
        )
    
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
        
        # Import here to avoid circular dependency
        from websocket.streaming import AsyncStreamingAudioGenerator
        
        self.audio_generator = AsyncStreamingAudioGenerator(
            self.tts,
            speaker=self.speaker,
            language=self.language,
            is_multilingual=self.is_multilingual,
            socketio_instance=self.socketio
        )
        
        asyncio.create_task(self._get_streaming_ollama_response(prompt, model))

    async def _get_streaming_ollama_response(self, prompt, model="llama3.2:latest"):
        """Get streaming response from Ollama with RAG context and potential web search.""" # <-- Updated docstring
        try:
            if self.socketio:
                await self.socketio.emit('ai_status', {'status': 'thinking'})

            # ========================================================================
            #  START: NEW "ROUTER" LOGIC TO DECIDE IF A WEB SEARCH IS NEEDED
            # ========================================================================
            
            web_context = ""
            router_prompt = f"""
Given the user's query, determine if a real-time web search is necessary to provide an accurate and up-to-date answer.
The query is: "{prompt}"

Respond with ONLY a JSON object with two keys:
1. "search_needed": boolean (true if the query asks for recent events, current information, specific data, or things beyond general knowledge).
2. "search_query": string (a concise, effective search engine query if search_needed is true, otherwise an empty string).

Examples:
- Query: "What's the weather like in New York today?" -> {{"search_needed": true, "search_query": "weather in New York today"}}
- Query: "Summarize the latest AI news." -> {{"search_needed": true, "search_query": "latest AI news"}}
- Query: "Hello, how are you?" -> {{"search_needed": false, "search_query": ""}}
- Query: "Explain the theory of relativity." -> {{"search_needed": false, "search_query": ""}}
"""
            
            try:
                # Use a non-streaming call for this quick decision
                router_response = await self.ollama_client.chat(
                    model=model,
                    messages=[{'role': 'user', 'content': router_prompt}],
                    stream=False,
                    options={'temperature': 0.0},
                    format='json' # Ask Ollama to guarantee JSON output
                )
                
                decision_str = router_response['message']['content']
                decision = json.loads(decision_str)
                
                if decision.get("search_needed") and decision.get("search_query"):
                    logger.info(f"Router decided a web search is needed. Query: '{decision['search_query']}'")
                    if self.socketio:
                        await self.socketio.emit('ai_status', {'status': 'searching the web...'})
                    
                    # Run the synchronous search function in a separate thread
                    loop = asyncio.get_running_loop()
                    web_context = await loop.run_in_executor(
                        None, search_the_web, decision["search_query"]
                    )
            
            except Exception as e:
                logger.error(f"Error in router or web search logic: {e}", exc_info=True)
                # Continue without web context if this part fails
            
            # ========================================================================
            #  END: NEW "ROUTER" LOGIC
            # ========================================================================

            context = await self.rag.get_context(query=prompt, n_results=5)
            
            # --- MODIFIED PROMPT TEMPLATE ---
            enhanced_prompt = "Act as a skilled debate competitor. Respond as if you are debating to win—be concise, precise, and impactful. Provide your answer in a single paragraph, not in bullet points, and keep it under 10-20 words. Make sure to give answer like a human."

            # Prepend context in order of importance: Web > Conversation
            if web_context:
                enhanced_prompt = f"Use the following real-time web search results to answer the user's question:\n<web_results>\n{web_context}\n</web_results>\n\n" + enhanced_prompt

            if context:
                enhanced_prompt = f"Consider the previous conversation context:\n<conversation_history>\n{context}\n</conversation_history>\n\n" + enhanced_prompt
            
            enhanced_prompt += f"\nBased on all available information, answer this question: {prompt}"
            
            # ... (The rest of the function for streaming and handling the response remains IDENTICAL) ...
            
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