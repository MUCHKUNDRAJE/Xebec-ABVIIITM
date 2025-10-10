from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import socketio
import uvicorn
import os 

load_dotenv()


# Create FastAPI app
app = FastAPI(title="FastAPI Socket.IO Server")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Change to specific origins in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create Socket.IO server
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*'  # Change to specific origins in production
)

# Wrap with ASGI app
socket_app = socketio.ASGIApp(
    socketio_server=sio,
    other_asgi_app=app
)

# Store connected clients
connected_clients = {}

# Socket.IO event handlers
@sio.event
async def connect(sid, environ):
    """Handle client connection"""
    print(f"Client connected: {sid}")
    connected_clients[sid] = {"connected_at": environ.get("HTTP_USER_AGENT", "Unknown")}
    await sio.emit('connection_response', {'status': 'connected', 'sid': sid}, room=sid)

@sio.event
async def disconnect(sid):
    """Handle client disconnection"""
    print(f"Client disconnected: {sid}")
    if sid in connected_clients:
        del connected_clients[sid]

@sio.event
async def message(sid, data):
    """Handle incoming messages"""
    print(f"Message from {sid}: {data}")
    # Echo message back to sender
    await sio.emit('message_response', {
        'message': data,
        'from': sid,
        'type': 'echo'
    }, room=sid)

@sio.event
async def broadcast(sid, data):
    """Broadcast message to all clients"""
    print(f"Broadcasting from {sid}: {data}")
    await sio.emit('broadcast_message', {
        'message': data,
        'from': sid
    })

@sio.event
async def join_room(sid, room_name):
    """Join a specific room"""
    sio.enter_room(sid, room_name)
    print(f"Client {sid} joined room: {room_name}")
    await sio.emit('room_joined', {
        'room': room_name,
        'sid': sid
    }, room=sid)
    # Notify others in the room
    await sio.emit('user_joined', {
        'sid': sid,
        'room': room_name
    }, room=room_name, skip_sid=sid)

@sio.event
async def leave_room(sid, room_name):
    """Leave a specific room"""
    sio.leave_room(sid, room_name)
    print(f"Client {sid} left room: {room_name}")
    await sio.emit('room_left', {
        'room': room_name,
        'sid': sid
    }, room=sid)
    # Notify others in the room
    await sio.emit('user_left', {
        'sid': sid,
        'room': room_name
    }, room=room_name)

@sio.event
async def room_message(sid, data):
    """Send message to specific room"""
    room_name = data.get('room')
    message = data.get('message')
    if room_name and message:
        print(f"Room message from {sid} to {room_name}: {message}")
        await sio.emit('room_message', {
            'message': message,
            'from': sid,
            'room': room_name
        }, room=room_name)

# FastAPI REST endpoints
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "FastAPI Socket.IO Server",
        "endpoints": {
            "websocket": "/socket.io",
            "health": "/health",
            "clients": "/clients"
        }
    }

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "connected_clients": len(connected_clients)
    }

@app.get("/clients")
async def get_clients():
    """Get list of connected clients"""
    return {
        "count": len(connected_clients),
        "clients": list(connected_clients.keys())
    }

@app.post("/broadcast")
async def broadcast_endpoint(message: dict):
    """Broadcast message via REST API"""
    await sio.emit('server_broadcast', message)
    return {"status": "broadcasted", "message": message}

if __name__ == "__main__":
    # Run the server

    PORT = int(os.getenv("SERVER_PORT", 8000))
    uvicorn.run(
        socket_app,
        host="0.0.0.0", 
        port=PORT,
        log_level="info"
    )