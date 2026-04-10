from __future__ import annotations

import hashlib
import json
from typing import Any

from redis import Redis
from redis.exceptions import RedisError

from app.config import settings


class DiscoveryCacheService:
    def __init__(self) -> None:
        self._client: Redis | None = None
        self._available = True

    def _client_or_none(self) -> Redis | None:
        if not self._available:
            return None
        if self._client is None:
            try:
                self._client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
                self._client.ping()
            except RedisError:
                self._available = False
                self._client = None
                return None
        return self._client

    def key_for(self, mode: str, payload: dict[str, Any]) -> str:
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        return f"jobfusion:discovery:{mode}:{digest}"

    def get(self, key: str) -> dict[str, Any] | None:
        client = self._client_or_none()
        if not client:
            return None
        try:
            value = client.get(key)
        except RedisError:
            return None
        if not value:
            return None
        try:
            payload = json.loads(value)
            return payload if isinstance(payload, dict) else None
        except json.JSONDecodeError:
            return None

    def set(self, key: str, payload: dict[str, Any], ttl_seconds: int | None = None) -> None:
        client = self._client_or_none()
        if not client:
            return
        try:
            client.setex(key, ttl_seconds or settings.DISCOVERY_CACHE_TTL_SECONDS, json.dumps(payload))
        except RedisError:
            return
