from typing import Optional
import redis.asyncio as aioredis
from app.core.config import settings

redis_client: Optional[aioredis.Redis] = None


async def init_redis() -> aioredis.Redis:
    """Redis bağlantısını başlatır."""
    global redis_client
    try:
        redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        await redis_client.ping()
        print("✅ [Redis] Redis bağlantısı kuruldu.")
        return redis_client
    except Exception as e:
        print(f"⚠️ [Redis] Bağlantı uyarısı (Redis henüz hazır olmayabilir): {e}")
        return None


async def close_redis():
    """Redis bağlantısını kapatır."""
    global redis_client
    if redis_client:
        await redis_client.close()
        print("🛑 [Redis] Redis bağlantısı kapatıldı.")


async def get_redis() -> Optional[aioredis.Redis]:
    """Redis istemcisine erişim sağlar."""
    return redis_client
