import sys
import os
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock, Mock

# ✅ Add the Backend folder itself to sys.path FIRST
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import the module (but don't instantiate the class yet)
from ai.assistant import StreamingAIAssistant


# Configure pytest to only use asyncio backend (not trio)
@pytest.fixture(params=['asyncio'])
def anyio_backend(request):
    return request.param


@pytest.mark.anyio
async def test_assistant_uses_web_search_when_needed(anyio_backend):
    """
    Tests that the assistant performs a web search for a topical question
    and includes the search results in the final prompt to the LLM.
    """
    # Mock TTS initialization to avoid loading heavy models
    mock_tts_init = MagicMock(return_value=('tts_instance', 'speaker', 'lang', False))
    
    # Create a properly configured AsyncMock for the Ollama client
    mock_ollama_client = AsyncMock()
    
    # This is the fake data our mocked web search will return
    mock_web_result = "WEB SEARCH RESULT: The winner of the fictional 2025 Mars Rover Race was the 'Dusty Devil'."
    
    # ✅ Create mock responses that return the actual values
    router_response = {
        "message": {
            "content": '{"search_needed": true, "search_query": "2025 Mars Rover Race winner"}'
        }
    }
    
    async def mock_streaming_response(*args, **kwargs):
        """Mock async generator for the streaming response."""
        yield {"message": {"content": "The Dusty Devil won the race."}}
    
    # Apply all necessary patches
    with patch('ai.assistant.initialize_tts', mock_tts_init), \
         patch('ai.assistant.search_the_web') as mock_search, \
         patch('ai.assistant.ollama.AsyncClient') as mock_ollama_builder, \
         patch('websocket.streaming.AsyncStreamingAudioGenerator') as mock_audio_gen:

        # Configure audio generator mock
        mock_audio_instance = AsyncMock()
        mock_audio_gen.return_value = mock_audio_instance
        mock_audio_instance.add_text = AsyncMock()
        mock_audio_instance.finish_generation = AsyncMock()
        mock_audio_instance.stop = AsyncMock()

        # Configure mocks BEFORE instantiation
        mock_ollama_builder.return_value = mock_ollama_client
        mock_search.return_value = mock_web_result
        
        # ✅ Configure chat to return values directly
        # First call: router (non-streaming) - return the dict directly
        # Second call: streaming response - return the async generator
        async def first_call(*args, **kwargs):
            if kwargs.get('stream') is False:
                return router_response
            return mock_streaming_response()
        
        mock_ollama_client.chat = AsyncMock(side_effect=first_call)

        # 1. SETUP - Now it's safe to instantiate the assistant
        assistant = StreamingAIAssistant(socketio_instance=None)

        # 2. EXECUTION
        user_prompt = "Who won the 2025 Mars Rover Race?"
        await assistant.process_user_message(user_prompt)
        
        # Give asyncio more time to run the background task
        await asyncio.sleep(2.0)

        # 3. ASSERTIONS
        # Check that the web search was called exactly once
        assert mock_search.call_count == 1, f"Expected search_the_web to be called once, but was called {mock_search.call_count} times"
        
        # Check that it was called with the query our "router" decided on
        call_args = mock_search.call_args
        assert call_args is not None, "search_the_web was not called"
        search_query = call_args[0][0] if call_args[0] else call_args.kwargs.get('query')
        assert search_query == "2025 Mars Rover Race winner", f"Expected search query '2025 Mars Rover Race winner', got '{search_query}'"

        # Check that the ollama client's chat method was called twice
        assert mock_ollama_client.chat.call_count == 2, f"Expected ollama.chat to be called twice, got {mock_ollama_client.chat.call_count} calls"
        
        # Get the arguments of the SECOND call to ollama.chat
        assert len(mock_ollama_client.chat.call_args_list) >= 2, "Not enough ollama.chat calls recorded"
        final_call_args = mock_ollama_client.chat.call_args_list[1]
        
        # Extract the prompt that was sent to the LLM for the final answer
        messages = final_call_args.kwargs.get('messages', [])
        assert len(messages) > 0, "No messages found in final ollama.chat call"
        final_prompt = messages[0]['content']

        # This is the most important check:
        # Verify that the fake web result is present in the final prompt
        assert mock_web_result in final_prompt, f"Expected web result '{mock_web_result}' in final prompt, but got: {final_prompt[:200]}..."
        assert "<web_results>" in final_prompt, "Expected <web_results> tags in final prompt"
        
        print(f"\n✅ Test Passed: Web search was triggered and its result was found in the final prompt.")
        print(f"   - Web search called with: '2025 Mars Rover Race winner'")
        print(f"   - Web result included in prompt: '{mock_web_result[:50]}...'")


@pytest.mark.anyio
async def test_assistant_skips_web_search_when_not_needed(anyio_backend):
    """
    Tests that the assistant does NOT perform a web search for a general knowledge question.
    """
    # Mock TTS initialization to avoid loading heavy models
    mock_tts_init = MagicMock(return_value=('tts_instance', 'speaker', 'lang', False))
    
    # Create a properly configured AsyncMock for the Ollama client
    mock_ollama_client = AsyncMock()
    
    # ✅ Create mock responses
    router_response = {
        "message": {
            "content": '{"search_needed": false, "search_query": ""}'
        }
    }
    
    async def mock_streaming_answer(*args, **kwargs):
        """Mock async generator for the streaming response."""
        yield {"message": {"content": "Paris is the capital of France."}}
    
    with patch('ai.assistant.initialize_tts', mock_tts_init), \
         patch('ai.assistant.search_the_web') as mock_search, \
         patch('ai.assistant.ollama.AsyncClient') as mock_ollama_builder, \
         patch('websocket.streaming.AsyncStreamingAudioGenerator') as mock_audio_gen:

        # Configure audio generator mock
        mock_audio_instance = AsyncMock()
        mock_audio_gen.return_value = mock_audio_instance
        mock_audio_instance.add_text = AsyncMock()
        mock_audio_instance.finish_generation = AsyncMock()
        mock_audio_instance.stop = AsyncMock()

        # Configure mocks BEFORE instantiation
        mock_ollama_builder.return_value = mock_ollama_client
        
        # ✅ Configure chat with proper async handling
        async def chat_handler(*args, **kwargs):
            if kwargs.get('stream') is False:
                return router_response
            return mock_streaming_answer()
        
        mock_ollama_client.chat = AsyncMock(side_effect=chat_handler)

        # 1. SETUP
        assistant = StreamingAIAssistant(socketio_instance=None)

        # 2. EXECUTION
        await assistant.process_user_message("What is the capital of France?")
        await asyncio.sleep(2.0)

        # 3. ASSERTIONS
        # Verify that the web search function was NEVER called
        assert mock_search.call_count == 0, f"Expected search_the_web to not be called, but was called {mock_search.call_count} times"

        # Check that ollama.chat was called twice (router + responder)
        assert mock_ollama_client.chat.call_count == 2, f"Expected ollama.chat to be called twice, got {mock_ollama_client.chat.call_count} calls"
        
        # Verify that the prompt for the final answer does NOT contain the web results section
        assert len(mock_ollama_client.chat.call_args_list) >= 2, "Not enough ollama.chat calls recorded"
        final_call_args = mock_ollama_client.chat.call_args_list[1]
        messages = final_call_args.kwargs.get('messages', [])
        assert len(messages) > 0, "No messages found in final ollama.chat call"
        final_prompt = messages[0]['content']
        
        assert "<web_results>" not in final_prompt, f"Unexpected <web_results> tag found in prompt: {final_prompt[:200]}..."
        
        print("\n✅ Test Passed: Web search was correctly skipped for a general knowledge question.")
        print("   - search_the_web was not called")
        print("   - No <web_results> tag in final prompt")


@pytest.mark.anyio
async def test_web_search_error_handling(anyio_backend):
    """
    Tests that the assistant gracefully handles web search errors.
    """
    mock_tts_init = MagicMock(return_value=('tts_instance', 'speaker', 'lang', False))
    mock_ollama_client = AsyncMock()
    
    # ✅ Create mock responses
    router_response = {
        "message": {
            "content": '{"search_needed": true, "search_query": "test query"}'
        }
    }
    
    async def mock_streaming_final(*args, **kwargs):
        yield {"message": {"content": "Response without web context."}}
    
    with patch('ai.assistant.initialize_tts', mock_tts_init), \
         patch('ai.assistant.search_the_web') as mock_search, \
         patch('ai.assistant.ollama.AsyncClient') as mock_ollama_builder, \
         patch('websocket.streaming.AsyncStreamingAudioGenerator') as mock_audio_gen:

        # Configure audio generator mock
        mock_audio_instance = AsyncMock()
        mock_audio_gen.return_value = mock_audio_instance
        mock_audio_instance.add_text = AsyncMock()
        mock_audio_instance.finish_generation = AsyncMock()
        mock_audio_instance.stop = AsyncMock()

        mock_ollama_builder.return_value = mock_ollama_client
        
        # Make web search raise an exception
        mock_search.side_effect = Exception("Network error during web search")
        
        # ✅ Configure chat with proper async handling
        async def chat_handler(*args, **kwargs):
            if kwargs.get('stream') is False:
                return router_response
            return mock_streaming_final()
        
        mock_ollama_client.chat = AsyncMock(side_effect=chat_handler)

        assistant = StreamingAIAssistant(socketio_instance=None)
        
        # This should not crash even though web search fails
        await assistant.process_user_message("What's the latest news?")
        await asyncio.sleep(2.0)

        # The assistant should have tried to search
        assert mock_search.call_count == 1, "Web search should have been attempted"
        
        # The response should still be generated (without web context)
        assert mock_ollama_client.chat.call_count == 2, "Assistant should still generate response despite search error"
        
        print("\n✅ Test Passed: Assistant gracefully handled web search error.")


if __name__ == "__main__":
    # Allow running the tests directly with: python web-testing.py
    pytest.main([__file__, "-v", "-s"])