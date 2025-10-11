
import asyncio
import logging

logger = logging.getLogger(__name__)

# Global assistant instance
assistant = None

def setup_socket_events(sio):
    """Setup all Socket.IO event handlers"""
    
    @sio.event
    async def connect(sid, environ):
        logger.info(f'Client connected: {sid}')
        await sio.emit('connection_response', {'status': 'connected'}, to=sid)

    @sio.event
    async def disconnect(sid):
        logger.info(f'Client disconnected: {sid}')

    @sio.event
    async def user_message(sid, data):
        """Handle incoming user message."""
        print("=" * 100)
        print("#" * 100)
        
        title = data.get('topic')
        side = data.get('stance')
        model = data.get('model', 'llama3.2:latest')
        
        print(f"Title: {title} ,, Side: {side} ,, Model: {model}")
        logger.info(f"Message from {sid}")
        
        if not assistant:
            await sio.emit('error', {'message': 'Assistant not initialized'}, to=sid)
            return
        
        await assistant.process_user_message(title, model, topic=title, stance=side)

    @sio.event
    async def debate_topic(sid, data):
        """Start the debate based on topic and stance"""
        title = data.get('topic')
        stance = data.get('stance')
        
        if not title or not stance:
            await sio.emit('error', {'message': 'Missing topic or stance'}, to=sid)
            return
        
        logger.info(f"Debate initialized: '{title}' | User stance: {stance}")
        
        if not assistant:
            await sio.emit('error', {'message': 'Assistant not initialized'}, to=sid)
            return
        
        await assistant.rag.clear_session()
        
        prompt = (
            f"The debate topic is: '{title}'. "
            f"The user is arguing {stance} the motion. "
            "Start the debate with a confident 1-2 sentence opening argument under 25 words."
        )
        
        await sio.emit('initialize_response', {
            'status': 'success',
            'message': f"Debate started on '{title}' ({stance})"
        }, to=sid)
        
        await assistant.process_user_message(prompt, topic=title, stance=stance)

    @sio.event
    async def clear_history(sid, data):
        """Clear conversation history."""
        if assistant and assistant.rag:
            await assistant.rag.clear_session()
            await sio.emit('history_cleared', {'status': 'success'}, to=sid)
            logger.info(f"Cleared history for {sid}")

    @sio.event
    async def initialize(sid, data):
        """Initialize assistant with selected model."""
        global assistant
        
        model_choice = data.get('model_choice', '4')
        use_gpu = data.get('use_gpu', True)
        
        try:
            from ai.assistant import StreamingAIAssistant
            
            loop = asyncio.get_event_loop()
            assistant = await loop.run_in_executor(
                None,
                StreamingAIAssistant,
                model_choice,
                use_gpu,
                sio
            )
            
            await sio.emit('initialize_response', {
                'status': 'success',
                'message': 'Assistant ready with RAG system (Ollama embeddings)'
            }, to=sid)
        
        except Exception as e:
            logger.error(f"Init error: {e}", exc_info=True)
            await sio.emit('initialize_response', {
                'status': 'error',
                'message': str(e)
            }, to=sid)
