from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.conversation_service import conversation_service

router = APIRouter(prefix="/chat", tags=["Chat"])


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/history/{session_id}", response_model=List[MessageResponse])
async def get_history(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    Belirli bir oturuma ait tüm mesaj geçmişini kronolojik sırayla döner.
    """
    messages = await conversation_service.get_all_messages(db, conversation_id=session_id)
    return messages


@router.delete("/history/{session_id}")
async def clear_history(session_id: str, db: AsyncSession = Depends(get_db)):
    """
    Oturumun mesaj geçmişini sıfırlar / siler.
    """
    await conversation_service.clear_conversation(db, conversation_id=session_id)
    return {"status": "success", "message": f"'{session_id}' geçmişi temizlendi."}
