from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, delete
from app.models.conversation import Conversation
from app.models.message import Message


class ConversationService:
    """PostgreSQL üzerinde konuşma geçmişi (Chat Memory) yönetimi."""

    async def get_or_create_conversation(
        self, db: AsyncSession, conversation_id: str, user_id: Optional[str] = None
    ) -> Conversation:
        stmt = select(Conversation).where(Conversation.id == conversation_id)
        result = await db.execute(stmt)
        conversation = result.scalars().first()

        if not conversation:
            conversation = Conversation(id=conversation_id, user_id=user_id, title="Yeni Sohbet")
            db.add(conversation)
            await db.commit()
            await db.refresh(conversation)

        return conversation

    async def save_message(
        self, db: AsyncSession, conversation_id: str, role: str, content: str
    ) -> Message:
        """Kullanıcı veya AI asistan mesajını kalıcı olarak veritabanına kaydeder."""
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
        )
        db.add(message)
        await db.commit()
        await db.refresh(message)
        return message

    async def get_conversation_context(
        self, db: AsyncSession, conversation_id: str, limit: int = 15
    ) -> List[Dict[str, str]]:
        """
        LLM'e verilecek son N adet mesaj geçmişini sıralı olarak çeker (Chat Memory).
        """
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
        )
        result = await db.execute(stmt)
        messages = list(result.scalars().all())
        messages.reverse()
        return [{"role": msg.role, "content": msg.content} for msg in messages]

    async def get_all_messages(
        self, db: AsyncSession, conversation_id: str
    ) -> List[Message]:
        """Bir oturumdaki tüm mesajları kronolojik sırayla getirir."""
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    async def clear_conversation(
        self, db: AsyncSession, conversation_id: str
    ):
        """Bir oturuma ait tüm mesaj geçmişini siler."""
        stmt = delete(Message).where(Message.conversation_id == conversation_id)
        await db.execute(stmt)
        await db.commit()


conversation_service = ConversationService()
