import asyncio
import logging
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import socketio
import uvicorn

from config import STATIC_DIR, OUTPUT_DIR
from apis.routes import setup_api_routes
from websocket.events import setup_socket_events
from GD.gd_events import setup_gd_events
from ai.rag import api_rag

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(title="AI Debate System with RAG and Group Discussion", version="2.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Socket.IO
sio = socketio.AsyncServer(async_mode='asgi', cors_allowed_origins="*", ping_timeout=60, ping_interval=25)
socket_app = socketio.ASGIApp(sio)

# Setup routes and events
setup_api_routes(app)
setup_socket_events(sio)  # Original debate events
setup_gd_events(sio)      # Group Discussion events

# Startup/Shutdown events
@app.on_event("startup")
async def startup_event():
    logger.info("Starting AI Debate System with RAG and Group Discussion...")
    logger.info("Using Ollama for embeddings - No Hugging Face downloads!")
    logger.info("✓ 1-on-1 Debate System: Ready")
    logger.info("✓ Group Discussion System: Ready")
    logger.info("✓ REST API with Web Search: Ready")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutdown complete")

# Mount Socket.IO and Static Files
app.mount("/socket.io", socket_app)
app.mount("/output", StaticFiles(directory=OUTPUT_DIR), name="output")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="info")