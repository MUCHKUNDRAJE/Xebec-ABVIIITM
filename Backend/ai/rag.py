
import logging
import hashlib
from datetime import datetime
from typing import List, Dict, Optional
import chromadb
from chromadb.config import Settings

from config import CHROMA_DIR, MAX_MESSAGES, CACHE_SIMILARITY_THRESHOLD, OLLAMA_EMBEDDING_MODEL
from .embeddings import OllamaEmbeddings

logger = logging.getLogger(__name__)

class ConversationRAG:
    """Enhanced RAG system using Ollama for embeddings."""
    
    def __init__(self, max_messages=MAX_MESSAGES):
        self.max_messages = max_messages
        
        # Use Ollama for embeddings
        try:
            self.embedding_model = OllamaEmbeddings(OLLAMA_EMBEDDING_MODEL)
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
    
    async def check_cache(self, prompt: str, model: str, similarity_threshold: float = CACHE_SIMILARITY_THRESHOLD) -> Optional[Dict]:
        """Check if a similar prompt exists in cache."""
        try:
            results = self.cache_collection.query(
                query_embeddings=[self._generate_embedding(prompt)],
                n_results=1
            )
            
            if results['documents'] and len(results['documents'][0]) > 0:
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
        """Retrieve conversation context, optionally based on a query."""
        try:
            # Handle case where there are no messages
            if self.message_counter == 0:
                return ""
            
            # Ensure n_results is at least 1 and at most message_counter
            n_results = max(1, min(n_results, self.message_counter))
            
            if query:
                results = self.collection.query(
                    query_embeddings=[self._generate_embedding(query)],
                    n_results=n_results,
                    where={"session_id": self.session_id}
                )
            else:
                results = self.collection.get(
                    where={"session_id": self.session_id},
                    limit=n_results
                )
            
            if not results['documents']:
                return ""
            
            # Handle both query and get response formats
            if query:
                documents = results['documents'][0]
                metadatas = results['metadatas'][0]
            else:
                documents = results['documents']
                metadatas = results['metadatas']
            
            # Create context parts with metadata pairs
            context_items = []
            for doc, meta in zip(documents, metadatas):
                role = meta.get('role', 'unknown')
                message_id = meta.get('message_id', 0)
                context_items.append({
                    'text': f"{role.upper()}: {doc}",
                    'message_id': message_id
                })
            
            # Sort by message_id to maintain chronological order
            context_items.sort(key=lambda x: x['message_id'])
            
            # Extract just the text in order
            context_parts = [item['text'] for item in context_items]
            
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
