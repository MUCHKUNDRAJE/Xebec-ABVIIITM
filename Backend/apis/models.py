from pydantic import BaseModel
from typing import Optional

class ChatRequest(BaseModel):
    prompt: str
    model: Optional[str] = "llama3.2:latest"
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 500
    session_id: Optional[str] = None
    use_context: Optional[bool] = True

class ChatResponse(BaseModel):
    response: str
    model: str
    timestamp: str
    session_id: str
    cached: bool = False
    context_used: bool = False