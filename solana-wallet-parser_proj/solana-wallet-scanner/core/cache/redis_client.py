import json
from typing import Any

import redis.asyncio as redis

from config.settings import get_settings
from utils.logging import get_logger

log = get_logger(__name__)

_client: redis.Redis | None = None


async def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        settings = get_settings()
        _client = redis.from_url(settings.redis_url, decode_responses=True)
    return _client


class CacheService:
    PREFIX = "sws"

    def __init__(self, redis_client: redis.Redis | None = None):
        self._redis = redis_client

    async def _r(self) -> redis.Redis:
        if self._redis is None:
            self._redis = await get_redis()
        return self._redis

    def _key(self, *parts: str) -> str:
        return f"{self.PREFIX}:{':'.join(parts)}"

    async def get_json(self, key: str) -> Any | None:
        r = await self._r()
        raw = await r.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        r = await self._r()
        await r.set(key, json.dumps(value), ex=ttl_seconds)

    async def incr_daily_counter(self, name: str) -> int:
        r = await self._r()
        key = self._key("daily", name)
        count = await r.incr(key)
        if count == 1:
            await r.expire(key, 86400)
        return count

    async def get_daily_counter(self, name: str) -> int:
        r = await self._r()
        key = self._key("daily", name)
        val = await r.get(key)
        return int(val) if val else 0

    async def mark_signature_seen(self, signature: str) -> bool:
        """Return True if already seen (duplicate)."""
        r = await self._r()
        key = self._key("sig", signature)
        was_set = await r.set(key, "1", nx=True, ex=3600)
        return was_set is None

    async def cache_bonding_curve(self, mint: str, data: dict, ttl: int = 60) -> None:
        await self.set_json(self._key("bc", mint), data, ttl)

    async def get_bonding_curve(self, mint: str) -> dict | None:
        return await self.get_json(self._key("bc", mint))

    async def add_smart_money_set(self, addresses: list[str]) -> None:
        r = await self._r()
        if addresses:
            await r.sadd(self._key("smart_money"), *addresses)

    async def is_smart_money(self, address: str) -> bool:
        r = await self._r()
        return bool(await r.sismember(self._key("smart_money"), address))

    async def queue_wallet_for_analysis(self, address: str, priority: int = 0) -> None:
        r = await self._r()
        await r.zadd(self._key("analyze_queue"), {address: priority})

    async def pop_wallet_for_analysis(self) -> str | None:
        r = await self._r()
        items = await r.zpopmax(self._key("analyze_queue"), count=1)
        if not items:
            return None
        return items[0][0]
