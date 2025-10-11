# SKILLSIM

![alt text](<11 (2).png>)

_AI Debate System with RAG_

An intelligent debate platform powered by Ollama language models, text-to-speech synthesis, and retrieval-augmented generation (RAG) for maintaining contextual conversations. Real-time audio streaming and multi-model support make this a comprehensive AI conversation and debate application.

## Features

- **Real-time Debate Conversations**: Engage in structured debates with an AI assistant using streaming responses
- **Retrieval-Augmented Generation (RAG)**: Maintains conversation context across interactions using ChromaDB for semantic search and memory
- **Multi-Language TTS**: High-quality text-to-speech with support for multiple languages and speaker selection
- **Semantic Caching**: Intelligent caching system that recognizes similar prompts and returns cached responses
- **Session Management**: Maintain separate conversation sessions with unique identifiers
- **GPU Acceleration**: Optional CUDA GPU support for faster TTS generation
- **REST API**: Comprehensive API endpoints for programmatic access
- **Real-time Streaming**: Socket.IO integration for live text and audio streaming
- **Persistent Storage**: ChromaDB-backed conversation history and cache management

## Aplication Screenshot

### Select the Simulation

![alt text](4.png) ![alt text](2.png)

### Choose topic for debet

![alt text](1.png)
![alt text](7.png)

### Suzie Debet Simulation

![alt text](11.png)

![alt text](5.png)

### History of the Conversation

![alt text](8.png)

## Architecture

The system consists of three main components:

1. **Language Model Integration**: Uses Ollama for LLM inference with streaming support
2. **Text-to-Speech Engine**: TTS library with GPU optimization and multi-speaker support
3. **RAG System**: ChromaDB-based vector database for semantic search and context retrieval

## Prerequisites

- Python 3.8+
- Ollama installed and running on your system (default: localhost:11434)
- PyTorch with CUDA support (optional, for GPU acceleration)
- 4GB+ RAM minimum (8GB+ recommended)
- GPU with CUDA support (optional but recommended for TTS)

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ai-debate-system
```

### 2. Create Virtual Environment

```bash
python -m venv venv

# On Linux/macOS
source venv/bin/activate

# On Windows
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Ensure Ollama is Running

Download and install Ollama from [ollama.ai](https://ollama.ai), then start the Ollama service:

```bash
ollama serve
```

In another terminal, pull a model (e.g., llama3.2):

```bash
ollama pull llama3.2
```

## Configuration

### Environment Variables (Optional)

Create a `.env` file in the project root:

```env
OLLAMA_HOST=http://localhost:11434
LOG_LEVEL=INFO
TTS_GPU=true
```

### TTS Model Selection

The system supports two TTS models:

- **Model 1**: English Tacotron2 (fast, English-only)
- **Model 4**: XTTS v2 (multi-language, high quality)

Selected during initialization via Socket.IO or API parameter.

## Usage

### Running the Server

```bash
python main.py
```

The server will start on `http://localhost:8000`

### Web Interface

Navigate to `http://localhost:8000` in your browser to access the debate interface.

### REST API

#### 1. Health Check

```bash
curl http://localhost:8000/api/health
```

#### 2. List Available Models

```bash
curl http://localhost:8000/api/models
```

#### 3. Chat with Context Memory

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "What is quantum computing?",
    "model": "llama3.2:latest",
    "session_id": "user123",
    "use_context": true,
    "temperature": 0.7,
    "max_tokens": 500
  }'
```

#### 4. Simple Chat (Auto Context)

```bash
curl "http://localhost:8000/api/chat/simple?prompt=Hello&session_id=user123"
```

#### 5. Clear Session History

```bash
curl -X DELETE http://localhost:8000/api/chat/clear/user123
```

#### 6. Get Chat History

```bash
curl "http://localhost:8000/api/chat/history/user123?limit=10"
```

### Python Example

```python
import requests
import json

BASE_URL = "http://localhost:8000"

# Start a conversation
response1 = requests.post(
    f"{BASE_URL}/api/chat",
    json={
        "prompt": "Tell me about artificial intelligence",
        "model": "llama3.2:latest",
        "session_id": "session_001",
        "use_context": True
    }
)

print("Response 1:", response1.json()["response"])

# Follow-up with context
response2 = requests.post(
    f"{BASE_URL}/api/chat",
    json={
        "prompt": "How does machine learning differ from deep learning?",
        "session_id": "session_001",  # Same session maintains context
        "use_context": True
    }
)

print("Response 2:", response2.json()["response"])
```

## Project Structure

```
Frontend/
├── node_modules/           # Installed frontend dependencies (auto-generated)
├── public/                 # Public assets (favicon, icons, etc.)
├── src/                    # Main source code for frontend components
├── .gitignore              # Git ignore rules
├── components.json         # Component configuration for build tools
├── eslint.config.js        # ESLint configuration for code quality
├── index.html              # Root HTML file for the web app
├── jsconfig.app.json       # JS app configuration for imports and paths
├── jsconfig.json           # JavaScript project configuration
├── package-lock.json       # Dependency lock file (auto-generated)
├── package.json            # Project metadata and dependencies
├── README.md               # Frontend documentation
└── vite.config.js          # Vite configuration for building and running the app

```

```
Backend/
├── app.py                 # Main application file
├── chroma_db/              # ChromaDB persistent storage
```

```
ML/
├── .gitignore              # Git ignore rules for ML folder
├── enhanced_data.py        # Data enhancement and preprocessing scripts
├── grammer_detector.py     # Grammar detection and correction module
├── main.py                 # Entry point for ML backend
├── marking_enhance.py      # Script for improving answer marking or evaluation
├── marking.py              # Core logic for evaluating or scoring responses
├── middleware.py           # Middleware for integrating ML with APIs or frontend
├── model.py                # ML model loading and prediction logic
├── README.md               # ML module documentation
├── requirements.txt        # Python dependencies for ML module
├── test.py                 # Unit tests and model validation
└── tone_detector.py        # Detects tone, sentiment, or emotion in responses

```

## API Response Format

### ChatResponse Model

```json
{
  "response": "AI generated response text",
  "model": "llama3.2:latest",
  "timestamp": "2025-10-11T10:30:00.000000",
  "session_id": "user123",
  "cached": false,
  "context_used": true
}
```

## Core Classes

### ConversationRAG

Manages conversation context and caching using ChromaDB.

**Methods**:

- `add_message()`: Store user/assistant messages
- `get_context()`: Retrieve relevant conversation history
- `check_cache()`: Look up cached responses
- `add_to_cache()`: Store prompt-response pairs
- `clear_session()`: Clear conversation history

### StreamingAIAssistant

Handles AI response generation with TTS integration.

**Methods**:

- `process_user_message()`: Generate and stream response
- `_get_streaming_ollama_response()`: Get streaming response from Ollama

### AsyncStreamingAudioGenerator

Generates and streams audio chunks via Socket.IO.

**Methods**:

- `add_text()`: Queue text for audio generation
- `finish_generation()`: Signal completion
- `stop()`: Gracefully stop audio generation

## Performance Optimization

- **Batch Processing**: TTS operations use thread pooling for efficiency
- **Memory Management**: Automatic cleanup of old conversation messages
- **GPU Utilization**: CUDA support for faster inference and TTS
- **Semantic Caching**: Reduce redundant LLM calls for similar queries
- **Streaming**: Real-time response and audio delivery

## Troubleshooting

### Ollama Connection Issues

```bash
# Verify Ollama is running
curl http://localhost:11434/api/tags

# If not running, start Ollama service
ollama serve
```

### TTS Model Loading Fails

Ensure sufficient disk space and internet connection for model download:

```bash
# Download TTS model manually
python -c "from TTS.api import TTS; TTS(model_name='tts_models/multilingual/multi-dataset/xtts_v2')"
```

### Out of Memory Errors

Reduce `max_workers` in TTS_EXECUTOR or disable GPU:

```python
# In main.py
TTS_EXECUTOR = ThreadPoolExecutor(max_workers=1)  # Reduce from 2
```

### Audio Quality Issues

- Switch TTS model from Tacotron2 to XTTS v2
- Adjust sample rate or normalization parameters
- Check GPU memory availability

## Dependencies

- **fastapi**: Web framework
- **uvicorn**: ASGI server
- **ollama**: LLM integration
- **TTS**: Text-to-speech synthesis
- **torch**: Deep learning framework
- **chromadb**: Vector database
- **sentence-transformers**: Embeddings
- **python-socketio**: Real-time communication
- **soundfile**: Audio file handling
- **numpy**: Numerical computing

## Configuration Parameters

### Chat Request

| Parameter   | Type  | Default           | Description                 |
| ----------- | ----- | ----------------- | --------------------------- |
| prompt      | str   | required          | User input text             |
| model       | str   | "llama3.2:latest" | Ollama model name           |
| temperature | float | 0.7               | Response randomness (0-1)   |
| max_tokens  | int   | 500               | Maximum response length     |
| session_id  | str   | auto-generated    | Session identifier          |
| use_context | bool  | true              | Enable conversation context |

### TTS Configuration

| Parameter    | Type | Default       | Description               |
| ------------ | ---- | ------------- | ------------------------- |
| model_choice | str  | "4"           | TTS model (1 or 4)        |
| use_gpu      | bool | true          | Enable GPU acceleration   |
| speaker      | str  | auto-selected | Female speaker preference |
| language     | str  | "en"          | Speech language           |

## Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see LICENSE file for details.

## Support

For issues, questions, or suggestions, please open an GitHub issue or contact the maintainers.

## Acknowledgments

- Ollama for LLM infrastructure
- TTS library for speech synthesis
- ChromaDB for vector database capabilities
- FastAPI for web framework
- Socket.IO for real-time communication

## Version History

- **1.0.0** (Current): Initial release with full RAG, caching, and streaming support

---

**Last Updated**: October 2025
