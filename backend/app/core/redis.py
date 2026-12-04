from functools import lru_cache
import redis

from app.core.config import get_settings


@lru_cache
def get_redis_client() -> redis.Redis:
    settings = get_settings()
    return redis.Redis.from_url(settings.redis_url, decode_responses=True)


def tenant_cache_key(tenant_id: str, namespace: str, key: str) -> str:
    """Enforce strict tenant key prefixing in Redis (MT013 / MTCT18)."""
    return f"tenant:{tenant_id}:{namespace}:{key}"


def public_cache_key(namespace: str, key: str) -> str:
    return f"public:{namespace}:{key}"
