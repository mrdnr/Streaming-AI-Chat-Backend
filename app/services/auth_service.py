from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.models.user import User
from app.schemas.auth import UserRegister, UserLogin
from app.core.security import get_password_hash, verify_password, create_access_token
from app.core.config import settings


class AuthService:
    """Kullanıcı kayıt, giriş ve kimlik doğrulama işlemleri servisi."""

    async def register_user(self, db: AsyncSession, data: UserRegister) -> User:
        # Email veya Username var mı kontrol et
        stmt = select(User).where(or_(User.email == data.email, User.username == data.username))
        result = await db.execute(stmt)
        existing_user = result.scalars().first()
        if existing_user:
            raise ValueError("Bu email veya kullanıcı adı zaten kullanımda.")

        new_user = User(
            email=data.email,
            username=data.username,
            hashed_password=get_password_hash(data.password),
        )
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        return new_user

    async def authenticate_user(self, db: AsyncSession, data: UserLogin) -> Optional[dict]:
        # Email veya Username ile kullanıcıyı bul
        stmt = select(User).where(
            or_(User.email == data.username_or_email, User.username == data.username_or_email)
        )
        result = await db.execute(stmt)
        user = result.scalars().first()

        if not user or not verify_password(data.password, user.hashed_password):
            return None

        # Token üret
        token = create_access_token(subject=user.id)
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": user,
        }

    async def get_user_by_id(self, db: AsyncSession, user_id: str) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await db.execute(stmt)
        return result.scalars().first()


auth_service = AuthService()
