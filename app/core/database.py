from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from app.core.config import settings

# Async Engine (PostgreSQL asyncpg sürücüsü ile bağlantı havuzu)
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    pool_pre_ping=True,
)

# Async Session Factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

Base = declarative_base()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI endpoint'leri ve servisler için asenkron veritabanı oturumu (session) dependency'si.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """
    Uygulama açılışında tabloların otomatik oluşturulmasını sağlar (veya Alembic ile yönetilir).
    """
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        print("✅ [Database] PostgreSQL tabloları hazırlandı.")
    except Exception as e:
        print(f"⚠️ [Database] Tablo oluşturma uyarısı (PostgreSQL henüz hazır olmayabilir): {e}")
