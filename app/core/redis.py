from typing import Any

import redis.asyncio as redis

from app.core.config import get_settings


_redis_client: Any = None


async def get_redis() -> Any:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.Redis(
            host=settings.redis.host,
            port=settings.redis.port,
            password=settings.redis.password,
            db=settings.redis.db,
            decode_responses=settings.redis.decode_responses,
        )
    return _redis_client


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


class RedisCache:
    def __init__(self, client: Any) -> None:
        self._client = client
        self._settings = get_settings()

    async def get(self, key: str) -> str | None:
        result = await self._client.get(key)
        return str(result) if result else None

    async def set(
        self,
        key: str,
        value: str,
        ttl_seconds: int | None = None,
    ) -> None:
        ttl = ttl_seconds or self._settings.redis.cache_ttl_seconds
        await self._client.setex(key, ttl, value)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def exists(self, key: str) -> bool:
        return bool(await self._client.exists(key))


class RedisRateLimiter:
    def __init__(self, client: Any) -> None:
        self._client = client
        self._settings = get_settings()

    def _get_key(self, identifier: str) -> str:
        return f"rate_limit:{identifier}"

    async def check_rate_limit(self, identifier: str) -> tuple[bool, int]:
        key = self._get_key(identifier)
        current = await self._client.get(key)
        count = int(current) if current else 0

        if count >= self._settings.rate_limit.max_attempts:
            ttl = await self._client.ttl(key)
            return False, max(1, ttl)

        return True, 0

    async def record_failure(self, identifier: str) -> None:
        key = self._get_key(identifier)
        pipe = self._client.pipeline()
        pipe.incr(key)
        pipe.expire(key, self._settings.rate_limit.window_seconds)
        await pipe.execute()

    async def reset(self, identifier: str) -> None:
        key = self._get_key(identifier)
        await self._client.delete(key)
