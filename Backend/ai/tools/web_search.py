import logging
from duckduckgo_search import DDGS
from newspaper import Article, Config
from typing import List, Dict

logger = logging.getLogger(__name__)

# Configuration for newspaper3k to avoid 403 errors
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36'
NP_CONFIG = Config()
NP_CONFIG.browser_user_agent = USER_AGENT
NP_CONFIG.request_timeout = 10

def search_the_web(query: str, max_results: int = 3) -> str:
    """
    Performs a web search using DuckDuckGo and scrapes the top results.

    Args:
        query (str): The search query.
        max_results (int): The number of top results to process.

    Returns:
        str: A formatted string containing the summarized content from the web search.
    """
    logger.info(f"Performing web search for: '{query}'")
    search_context = ""
    
    try:
        with DDGS() as ddgs:
            results: List[Dict] = list(ddgs.text(query, max_results=max_results))
            
            if not results:
                logger.warning(f"No results found for query: '{query}'")
                return "No relevant information found on the web."

            for i, result in enumerate(results):
                url = result.get('href')
                if not url:
                    continue
                
                try:
                    article = Article(url, config=NP_CONFIG)
                    article.download()
                    article.parse()
                    
                    # Extract a concise summary or the first few hundred characters
                    content = article.text.strip().replace("\n", " ")
                    snippet = content[:400] + '...' if len(content) > 400 else content
                    
                    search_context += f"Source {i+1}: {result.get('title')}\nURL: {url}\nContent: {snippet}\n\n"
                    
                except Exception as e:
                    logger.error(f"Failed to download or parse article at {url}: {e}")
                    # Use the search result's body/snippet as a fallback
                    search_context += f"Source {i+1}: {result.get('title')}\nURL: {url}\nContent: {result.get('body')}\n\n"

    except Exception as e:
        logger.error(f"An error occurred during web search: {e}", exc_info=True)
        return f"Error performing web search for '{query}'."
        
    logger.info(f"Web search completed. Context length: {len(search_context)}")
    return search_context.strip()