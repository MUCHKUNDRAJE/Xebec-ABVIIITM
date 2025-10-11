import logging
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
import ollama

logger = logging.getLogger(__name__)

class AIParticipant:
    """Represents an AI participant in the group discussion."""
    
    def __init__(self, name: str, personality: Dict, model: str = "llama3.2:latest"):
        self.name = name
        self.personality = personality
        self.model = model
        self.speaking_time = 0  # Track total speaking time
        self.turn_count = 0
        self.ollama_client = ollama.AsyncClient()
    
    def get_system_prompt(self) -> str:
        """Generate system prompt based on personality."""
        return f"""You are {self.name}, participating in a professional group discussion.

Your personality traits:
- Role: {self.personality['role']}
- Style: {self.personality['style']}
- Key Characteristics: {', '.join(self.personality['characteristics'])}

Guidelines:
1. Stay in character with your personality
2. Keep responses to 40-60 words (2-3 sentences)
3. Be natural and conversational
4. Build on others' points when relevant
5. Sometimes agree, sometimes disagree constructively
6. Don't repeat what others have already said
7. Use your unique perspective based on your role

Respond naturally as {self.name} would in a real group discussion."""

    async def generate_response(self, 
                               topic: str, 
                               discussion_history: List[Dict],
                               context: str = "") -> str:
        """Generate AI participant's response."""
        try:
            # Build context from recent discussion
            recent_context = "\n".join([
                f"{msg['speaker']}: {msg['content']}" 
                for msg in discussion_history[-5:]  # Last 5 messages
            ])
            
            prompt = f"""Topic: {topic}

Recent Discussion:
{recent_context}

{context}

As {self.name}, provide your perspective on this topic. Remember your role as {self.personality['role']}. 
Speak naturally in 40-60 words. Don't use bullet points or lists."""

            response = await self.ollama_client.chat(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': self.get_system_prompt()},
                    {'role': 'user', 'content': prompt}
                ],
                options={
                    'temperature': 0.8,
                    'num_predict': 100
                }
            )
            
            content = response['message']['content'].strip()
            self.turn_count += 1
            
            return content
            
        except Exception as e:
            logger.error(f"Error generating response for {self.name}: {e}")
            return f"I'd like to contribute more to this discussion about {topic}."


class GDManager:
    """Manages the entire Group Discussion session."""
    
    def __init__(self, socketio_instance=None):
        self.socketio = socketio_instance
        self.participants: List[AIParticipant] = []
        self.discussion_history: List[Dict] = []
        self.topic = ""
        self.duration = 300  # 5 minutes default
        self.start_time = None
        self.is_active = False
        self.current_speaker = None
        self.turn_queue = []
        
        # Initialize AI participants with distinct personalities
        self._initialize_ai_participants()
    
    def _initialize_ai_participants(self):
        """Create 3 AI participants with unique personalities."""
        
        ai_profiles = [
            {
                "name": "Alex",
                "personality": {
                    "role": "Analytical Thinker",
                    "style": "Data-driven and logical",
                    "characteristics": [
                        "Focuses on facts and statistics",
                        "Questions assumptions",
                        "Thinks critically",
                        "Uses structured arguments"
                    ]
                }
            },
            {
                "name": "Maya",
                "personality": {
                    "role": "Creative Ideator",
                    "style": "Innovative and forward-thinking",
                    "characteristics": [
                        "Brings fresh perspectives",
                        "Thinks outside the box",
                        "Focuses on possibilities",
                        "Uses analogies and examples"
                    ]
                }
            },
            {
                "name": "Raj",
                "personality": {
                    "role": "Balanced Mediator",
                    "style": "Practical and inclusive",
                    "characteristics": [
                        "Finds middle ground",
                        "Considers multiple viewpoints",
                        "Focuses on real-world impact",
                        "Synthesizes different ideas"
                    ]
                }
            }
        ]
        
        for profile in ai_profiles:
            participant = AIParticipant(
                name=profile["name"],
                personality=profile["personality"]
            )
            self.participants.append(participant)
            logger.info(f"Initialized AI participant: {participant.name}")
    
    async def start_discussion(self, topic: str, duration: int = 300):
        """Start a new group discussion."""
        self.topic = topic
        self.duration = duration
        self.start_time = datetime.now()
        self.is_active = True
        self.discussion_history = []
        
        logger.info(f"Starting GD on topic: {topic}")
        
        if self.socketio:
            await self.socketio.emit('gd_started', {
                'topic': topic,
                'duration': duration,
                'participants': [
                    {'name': p.name, 'role': p.personality['role']}
                    for p in self.participants
                ] + [{'name': 'You', 'role': 'Human Participant'}]
            })
        
        # AI introduces the topic
        await self._ai_moderator_intro()
    
    async def _ai_moderator_intro(self):
        """Moderator introduces the topic."""
        intro = f"Welcome to today's group discussion on '{self.topic}'. We have four participants today. Let's begin with opening thoughts. Alex, would you like to start?"
        
        await self._add_message("Moderator", intro, is_system=True)
        
        # First AI participant starts
        await asyncio.sleep(1)
        await self.ai_take_turn(self.participants[0])
    
    async def _add_message(self, speaker: str, content: str, is_system: bool = False):
        """Add message to discussion history and emit to frontend."""
        message = {
            'speaker': speaker,
            'content': content,
            'timestamp': datetime.now().isoformat(),
            'is_system': is_system
        }
        
        self.discussion_history.append(message)
        
        if self.socketio:
            await self.socketio.emit('gd_message', message)
        
        logger.info(f"{speaker}: {content[:50]}...")
    
    async def ai_take_turn(self, participant: AIParticipant):
        """AI participant takes their turn."""
        if not self.is_active:
            return
        
        self.current_speaker = participant.name
        
        if self.socketio:
            await self.socketio.emit('gd_speaker_change', {
                'speaker': participant.name,
                'role': participant.personality['role']
            })
        
        # Generate response
        response = await participant.generate_response(
            topic=self.topic,
            discussion_history=self.discussion_history
        )
        
        await self._add_message(participant.name, response)
        
        self.current_speaker = None
        
        # Decide next speaker (could be human or another AI)
        await self._decide_next_speaker()
    
    async def _decide_next_speaker(self):
        """Decide who speaks next based on discussion flow."""
        if not self.is_active:
            return
        
        # Wait a bit for natural flow
        await asyncio.sleep(2)
        
        # Get recent speakers
        recent_speakers = [
            msg['speaker'] 
            for msg in self.discussion_history[-3:] 
            if not msg.get('is_system')
        ]
        
        # Prompt human if they haven't spoken in last 3 turns
        if 'Human' not in recent_speakers:
            if self.socketio:
                await self.socketio.emit('gd_prompt_human', {
                    'message': 'Your turn to contribute! What are your thoughts?'
                })
            return
        
        # Otherwise, pick an AI who hasn't spoken recently
        available_ai = [
            p for p in self.participants 
            if p.name not in recent_speakers
        ]
        
        if not available_ai:
            available_ai = self.participants
        
        # Pick AI with least turns
        next_ai = min(available_ai, key=lambda p: p.turn_count)
        
        await asyncio.sleep(1)
        await self.ai_take_turn(next_ai)
    
    async def human_response(self, content: str):
        """Process human participant's response."""
        if not self.is_active:
            return
        
        await self._add_message("You", content)
        
        # Continue with AI responses
        await self._decide_next_speaker()
    
    async def end_discussion(self):
        """End the group discussion."""
        self.is_active = False
        
        # Generate summary
        summary = await self._generate_summary()
        
        if self.socketio:
            await self.socketio.emit('gd_ended', {
                'summary': summary,
                'total_messages': len(self.discussion_history),
                'duration': (datetime.now() - self.start_time).seconds
            })
        
        logger.info("Group discussion ended")
    
    async def _generate_summary(self) -> str:
        """Generate discussion summary."""
        # Use one AI to summarize
        try:
            discussion_text = "\n".join([
                f"{msg['speaker']}: {msg['content']}"
                for msg in self.discussion_history
                if not msg.get('is_system')
            ])
            
            summary_prompt = f"""Summarize the following group discussion on '{self.topic}' in 3-4 sentences:

{discussion_text}

Provide a concise summary highlighting key points and different perspectives."""

            client = ollama.AsyncClient()
            response = await client.chat(
                model="llama3.2:latest",
                messages=[{'role': 'user', 'content': summary_prompt}],
                options={'temperature': 0.5, 'num_predict': 150}
            )
            
            return response['message']['content']
            
        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return "Discussion completed successfully with diverse viewpoints shared."
    
    def get_status(self) -> Dict:
        """Get current discussion status."""
        return {
            'is_active': self.is_active,
            'topic': self.topic,
            'total_messages': len(self.discussion_history),
            'current_speaker': self.current_speaker,
            'participants': [
                {
                    'name': p.name,
                    'role': p.personality['role'],
                    'turns': p.turn_count
                }
                for p in self.participants
            ] + [{'name': 'You', 'role': 'Human Participant', 'turns': len([
                m for m in self.discussion_history if m['speaker'] == 'You'
            ])}]
        }