import logging
import asyncio
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import ollama
from apis.models import ChatRequest, ChatResponse
from ai.rag import api_rag
from ai.tools.web_search import search_the_web

logger = logging.getLogger(__name__)
ollama_client = ollama.AsyncClient()

def setup_api_routes(app: FastAPI):
    """Setup all REST API routes"""

    @app.get("/")
    async def root():
        """Root endpoint with API information."""
        return {
            "message": "AI Debate System with RAG and Web Search (Using Ollama Embeddings)",
            "version": "2.1.0",
            "endpoints": {
                "chat": "/api/chat",
                "health": "/api/health",
                "models": "/api/models",
                "clear_session": "/api/chat/clear/{session_id}",
                "history": "/api/chat/history/{session_id}",
                "output": "/output"
            },
            "embedding_model": "mahonzhan/all-MiniLM-L6-v2:latest (Ollama)",
            "features": ["RAG", "Web Search", "Context Memory", "Response Caching"]
        }

    @app.get("/api/health")
    async def health_check():
        """Health check endpoint."""
        try:
            models = await ollama_client.list()
            return {
                "status": "healthy",
                "ollama_connected": True,
                "available_models": len(models.get('models', [])),
                "rag_initialized": api_rag is not None,
                "embedding_model": "mahonzhan/all-MiniLM-L6-v2:latest",
                "web_search": "enabled"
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

    async def decide_web_search(prompt: str, model: str) -> dict:
        """
        Use LLM to decide if web search is needed for the given prompt.
        Returns dict with 'search_needed' (bool) and 'search_query' (str).
        """
        router_prompt = f"""
Given the user's query, determine if a real-time web search is necessary to provide an accurate and up-to-date answer.
The query is: "{prompt}"

Respond with ONLY a JSON object with two keys:
1. "search_needed": boolean (true if the query asks for recent events, current information, specific data, or things beyond general knowledge).
2. "search_query": string (a concise, effective search engine query if search_needed is true, otherwise an empty string).

Examples:
- Query: "What's the weather like in New York today?" -> {{"search_needed": true, "search_query": "weather in New York today"}}
- Query: "Summarize the latest AI news." -> {{"search_needed": true, "search_query": "latest AI news"}}
- Query: "Who won IPL 2025?" -> {{"search_needed": true, "search_query": "IPL 2025 winner"}}
- Query: "What happened in 2025?" -> {{"search_needed": true, "search_query": "major events 2025"}}
- Query: "Hello, how are you?" -> {{"search_needed": false, "search_query": ""}}
- Query: "Explain the theory of relativity." -> {{"search_needed": false, "search_query": ""}}
"""
        
        try:
            router_response = await ollama_client.chat(
                model=model,
                messages=[{'role': 'user', 'content': router_prompt}],
                stream=False,
                options={'temperature': 0.0},
                format='json'
            )
            
            decision_str = router_response['message']['content']
            decision = json.loads(decision_str)
            
            logger.info(f"Router decision: search_needed={decision.get('search_needed')}, query='{decision.get('search_query')}'")
            return decision
            
        except Exception as e:
            logger.error(f"Error in router logic: {e}", exc_info=True)
            return {"search_needed": False, "search_query": ""}

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat_api(request: ChatRequest):
        """
        Enhanced chat endpoint with web search, caching, and context memory using ChromaDB and Ollama embeddings.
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

            # ============================================================
            # WEB SEARCH LOGIC
            # ============================================================
            web_context = ""
            decision = await decide_web_search(request.prompt, request.model)
            
            if decision.get("search_needed") and decision.get("search_query"):
                logger.info(f"Performing web search with query: '{decision['search_query']}'")
                try:
                    # Run synchronous search in thread pool
                    loop = asyncio.get_running_loop()
                    web_context = await loop.run_in_executor(
                        None, 
                        search_the_web, 
                        decision["search_query"],
                        3  # max_results
                    )
                    logger.info(f"Web search completed. Context length: {len(web_context)} chars")
                except Exception as e:
                    logger.error(f"Web search failed: {e}", exc_info=True)
                    web_context = ""

            # Get conversation context if enabled
            conversation_context = ""
            if request.use_context:
                conversation_context = await api_rag.get_api_context(request.session_id, n_results=5)
                logger.info(f"Using conversation context: {len(conversation_context)} characters")

            # Build enhanced prompt with all contexts
            enhanced_prompt = "Respond in 30–50 words only—concise, complete, and human-like. No bullet points, no markdown, just a single clear paragraph."

            # Add web search results first (highest priority)
            if web_context:
                enhanced_prompt = f"Use the following real-time web search results to answer the user's question:\n<web_results>\n{web_context}\n</web_results>\n\n" + enhanced_prompt

            # Add conversation context second
            if conversation_context and request.use_context:
                enhanced_prompt = f"Consider the previous conversation context:\n<conversation_history>\n{conversation_context}\n</conversation_history>\n\n" + enhanced_prompt
            
            # Add the actual user query
            enhanced_prompt += f"\n\nBased on all available information, answer this question: {request.prompt} Respond in 30–50 words only"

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
                context_used=(request.use_context and bool(conversation_context)) or bool(web_context)
            )
        except Exception as e:
            logger.error(f"API chat error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

    @app.post("/api/chat/simple")
    async def chat_simple(prompt: str, model: str = "llama3.2:latest", session_id: str = None):
        """
        Simplified chat endpoint with automatic context memory and web search.
        """
        try:
            logger.info(f"Simple API chat: {prompt[:50]}... (session: {session_id})")

            if not session_id:
                session_id = f"api_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            # Decide if web search is needed
            web_context = ""
            decision = await decide_web_search(prompt, model)
            
            if decision.get("search_needed") and decision.get("search_query"):
                logger.info(f"Web search triggered: '{decision['search_query']}'")
                try:
                    loop = asyncio.get_running_loop()
                    web_context = await loop.run_in_executor(
                        None, 
                        search_the_web, 
                        decision["search_query"],
                        3
                    )
                except Exception as e:
                    logger.error(f"Web search error: {e}")

            # Get conversation context
            context = await api_rag.get_api_context(session_id, n_results=5)

            # Build prompt
            enhanced_prompt = "Respond naturally and conversationally."
            
            if web_context:
                enhanced_prompt = f"Web search results:\n{web_context}\n\n" + enhanced_prompt
            
            if context:
                enhanced_prompt = f"Previous conversation:\n{context}\n\n" + enhanced_prompt

            enhanced_prompt += f"\nCurrent question: {prompt}"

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
                "context_used": bool(context) or bool(web_context),
                "web_search_used": bool(web_context)
            }
        except Exception as e:
            logger.error(f"Simple chat error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail=str(e))

    @app.delete("/api/chat/clear/{session_id}")
    async def clear_chat_session(session_id: str):
        """
        Clear conversation history for a specific session.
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