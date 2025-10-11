import logging
import numpy as np
import ollama

logger = logging.getLogger(__name__)

class OllamaEmbeddings:
    """Generate embeddings using Ollama instead of Hugging Face."""
    
    def __init__(self, model_name="mahonzhan/all-MiniLM-L6-v2:latest"):
        self.model_name = model_name
        self.ollama_client = ollama.Client()
        logger.info(f"Using Ollama embeddings model: {model_name}")
        
        # Verify model is available
        try:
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
