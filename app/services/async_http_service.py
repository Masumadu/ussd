import asyncio
from typing import Optional

import httpx

from config import settings


class AsyncHttpClientService:
    _instance: Optional["AsyncHttpClientService"] = None
    _crm_lock: asyncio.Lock = asyncio.Lock()
    _map_lock: asyncio.Lock = asyncio.Lock()
    _crm_client: Optional[httpx.AsyncClient] = None
    _map_client: Optional[httpx.AsyncClient] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized") and self._initialized:
            return
        self._initialized = True

    async def _build_client(self, base_url, timeout, limits, transport):
        return httpx.AsyncClient(
            base_url=base_url, timeout=timeout, limits=limits, transport=transport
        )

    async def get_crm_client(self) -> httpx.AsyncClient:
        if self._crm_client is None or self._crm_client.is_closed:
            async with self._crm_lock:
                if self._crm_client is None or self._crm_client.is_closed:
                    self._crm_client = await self._build_client(
                        base_url=f"{settings.newgas_crm_base_url}/",
                        timeout=httpx.Timeout(
                            connect=5.0, read=30.0, write=15.0, pool=2.0
                        ),
                        limits=httpx.Limits(
                            max_connections=100,
                            max_keepalive_connections=50,
                            keepalive_expiry=30,
                        ),
                        transport=httpx.AsyncHTTPTransport(retries=2),
                    )
        return self._crm_client

    async def get_map_client(self) -> httpx.AsyncClient:
        if self._map_client is None or self._map_client.is_closed:
            async with self._map_lock:
                if self._map_client is None or self._map_client.is_closed:
                    self._map_client = await self._build_client(
                        base_url=f"{settings.geographix_base_url}/",
                        timeout=httpx.Timeout(
                            connect=5.0, read=30.0, write=15.0, pool=2.0
                        ),
                        limits=httpx.Limits(
                            max_connections=100,
                            max_keepalive_connections=50,
                            keepalive_expiry=30,
                        ),
                        transport=httpx.AsyncHTTPTransport(retries=2),
                    )
        return self._map_client

    async def close_crm_client(self):
        if self._crm_client:
            await self._crm_client.aclose()
            self._crm_client = None

    async def close_map_client(self):
        if self._map_client:
            await self._map_client.aclose()
            self._map_client = None

    async def close(self):
        await self.close_crm_client()
        await self.close_map_client()
