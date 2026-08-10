from typing import Optional, Literal
from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class WSClientMessage(BaseModel):
    """
    İstemciden (Client) WebSocket üzerinden gelen mesaj şeması.
    """
    type: Literal["chat", "stop", "ping"] = Field(..., description="Mesaj tipi")
    prompt: Optional[str] = Field(None, description="Kullanıcının yazdığı metin")
    conversation_id: Optional[str] = Field(None, description="Konuşma / Session ID")


class WSServerMessage(BaseModel):
    """
    Backend'den İstemciye giden WebSocket frame şeması.
    """
    type: Literal["token", "start", "end", "error", "pong", "status"]
    content: Optional[str] = None
    role: Optional[str] = "assistant"
    metadata: Optional[dict] = None
