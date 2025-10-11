import sys
import os
import asyncio
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

# ✅ Add the Backend folder itself to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# ✅ Now import works
from ai.assistant import StreamingAIAssistant


# Before importing the class, we need to set up a mock for socketio
# This prevents errors if the test environment doesn't have the full websocket setup.
mock_socketio = MagicMock()

# We also need to mock the TTS initialization as it requires heavy dependencies
# that are not needed for testing the web search logic.
mock_tts_init = MagicMock(return_value=('tts_instance', 'speaker', 'lang', False))

# Apply patches before module import
with patch('ai.assistant.initialize_tts', mock_tts_init), \
     patch('websocket.streaming.AsyncStreamingAudioGenerator', new=AsyncMock(), create=True):
    from ai.assistant import StreamingAIAssistant

@pytest.mark.asyncio
async def test_assistant_uses_web_search_when_needed():
    """
    Tests that the assistant performs a web search for a topical question
    and includes the search results in the final prompt to the LLM.
    """
    # 1. SETUP
    # We instantiate the assistant. socketio_instance is not needed for this test.
    assistant = StreamingAIAssistant(socketio_instance=None)

    # Mock the two key external dependencies: the web search tool and the ollama client.
    with patch('ai.assistant.search_the_web') as mock_search, \
         patch('ai.assistant.ollama.AsyncClient') as mock_ollama_builder:

        # 2. MOCK CONFIGURATION
        # This is the fake data our mocked web search will return.
        mock_web_result = "WEB SEARCH RESULT: The winner of the fictional 2025 Mars Rover Race was the 'Dusty Devil'."
        mock_search.return_value = mock_web_result

        # Configure the mock Ollama client instance.
        mock_ollama_client = AsyncMock()

        # The assistant makes TWO calls to ollama.chat:
        #  - First, the "router" call to decide if a search is needed.
        #  - Second, the "responder" call to generate the final answer.
        # We use `side_effect` to provide different return values for each call.
        mock_ollama_client.chat.side_effect = [
            # First call (router): Return JSON indicating a search is needed.
            {
                "message": {
                    "content": '{"search_needed": true, "search_query": "2025 Mars Rover Race winner"}'
                }
            },
            # Second call (responder): Return a mock stream for the final answer.
            # We use an async generator to simulate the streaming response.
            (chunk for chunk in [{"message": {"content": "The Dusty Devil."}}])
        ]
        mock_ollama_builder.return_value = mock_ollama_client

        # 3. EXECUTION
        # Call the method we want to test with a question that implies a need for current info.
        user_prompt = "Who won the 2025 Mars Rover Race?"
        await assistant.process_user_message(user_prompt)
        
        # Give asyncio a moment to run the background task created by process_user_message
        await asyncio.sleep(0.01)

        # 4. ASSERTIONS
        # Check that the web search was called exactly once.
        mock_search.assert_called_once()
        # Check that it was called with the query our "router" decided on.
        mock_search.assert_called_with("2025 Mars Rover Race winner")

        # Check that the ollama client's chat method was called twice.
        assert mock_ollama_client.chat.call_count == 2
        
        # Get the arguments of the SECOND call to ollama.chat.
        final_call_args = mock_ollama_client.chat.call_args_list[1]
        
        # Extract the prompt that was sent to the LLM for the final answer.
        final_prompt = final_call_args.kwargs['messages'][0]['content']

        # This is the most important check:
        # Verify that the fake web result is present in the final prompt.
        assert mock_web_result in final_prompt
        print(f"\n✅ Test Passed: Web search was triggered and its result was found in the final prompt.")
        print(f"Final prompt included: '{mock_web_result}'")


@pytest.mark.asyncio
async def test_assistant_skips_web_search_when_not_needed():
    """
    Tests that the assistant does NOT perform a web search for a general knowledge question.
    """
    # 1. SETUP
    assistant = StreamingAIAssistant(socketio_instance=None)

    with patch('ai.assistant.search_the_web') as mock_search, \
         patch('ai.assistant.ollama.AsyncClient') as mock_ollama_builder:

        # 2. MOCK CONFIGURATION
        mock_ollama_client = AsyncMock()
        mock_ollama_client.chat.side_effect = [
            # First call (router): Return JSON indicating NO search is needed.
            {
                "message": {
                    "content": '{"search_needed": false, "search_query": ""}'
                }
            },
            # Second call (responder):
            (chunk for chunk in [{"message": {"content": "Paris is the capital."}}])
        ]
        mock_ollama_builder.return_value = mock_ollama_client

        # 3. EXECUTION
        await assistant.process_user_message("What is the capital of France?")
        await asyncio.sleep(0.01)

        # 4. ASSERTIONS
        # Verify that the web search function was NEVER called.
        mock_search.assert_not_called()

        # Verify that the prompt for the final answer does NOT contain the web results section.
        final_call_args = mock_ollama_client.chat.call_args_list[1]
        final_prompt = final_call_args.kwargs['messages'][0]['content']
        assert "<web_results>" not in final_prompt
        
        print("\n✅ Test Passed: Web search was correctly skipped for a general knowledge question.")

