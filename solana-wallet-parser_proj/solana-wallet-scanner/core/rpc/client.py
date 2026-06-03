"""High-throughput Helius RPC client with batching and rate awareness."""

import asyncio
from typing import Any

import aiohttp
import orjson

from config.settings import get_settings
from utils.logging import get_logger
from utils.metrics import RPC_ERRORS
from utils.retry import async_retry

log = get_logger(__name__)


class HeliusRpcClient:
    def __init__(self, session: aiohttp.ClientSession | None = None):
        self._session = session
        self._settings = get_settings()
        self._semaphore = asyncio.Semaphore(self._settings.ingestion_max_concurrent)
        self._request_id = 0

    @property
    def rpc_url(self) -> str:
        return self._settings.rpc_url

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=60, connect=10)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    @async_retry(max_attempts=5, base_delay=0.5, exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
    async def _rpc_call(self, method: str, params: list[Any] | None = None) -> Any:
        async with self._semaphore:
            session = await self._get_session()
            payload = {
                "jsonrpc": "2.0",
                "id": self._next_id(),
                "method": method,
                "params": params or [],
            }
            try:
                async with session.post(
                    self.rpc_url,
                    data=orjson.dumps(payload),
                    headers={"Content-Type": "application/json"},
                ) as resp:
                    body = await resp.read()
                    data = orjson.loads(body)
                    if "error" in data:
                        RPC_ERRORS.labels(method=method).inc()
                        raise RuntimeError(f"RPC error {method}: {data['error']}")
                    return data.get("result")
            except Exception:
                RPC_ERRORS.labels(method=method).inc()
                raise

    async def get_account_info(self, pubkey: str, encoding: str = "base64") -> dict | None:
        result = await self._rpc_call(
            "getAccountInfo",
            [pubkey, {"encoding": encoding, "commitment": "confirmed"}],
        )
        if not result or result.get("value") is None:
            return None
        return result["value"]

    async def get_signatures_for_address(
        self,
        address: str,
        limit: int = 100,
        before: str | None = None,
    ) -> list[dict]:
        opts: dict[str, Any] = {"limit": limit}
        if before:
            opts["before"] = before
        result = await self._rpc_call("getSignaturesForAddress", [address, opts])
        return result or []

    async def get_transaction(self, signature: str) -> dict | None:
        result = await self._rpc_call(
            "getTransaction",
            [
                signature,
                {
                    "encoding": "jsonParsed",
                    "commitment": "confirmed",
                    "maxSupportedTransactionVersion": 0,
                },
            ],
        )
        return result

    async def get_enhanced_transactions(self, signatures: list[str]) -> list[dict]:
        """Helius enhanced transaction API (REST)."""
        if not self._settings.helius_api_key:
            return []
        session = await self._get_session()
        url = f"https://api.helius.xyz/v0/transactions/?api-key={self._settings.helius_api_key}"
        async with self._semaphore:
            async with session.post(url, json={"transactions": signatures}) as resp:
                if resp.status != 200:
                    log.warning("enhanced_tx_failed", status=resp.status)
                    return []
                return await resp.json()

    async def batch_get_transactions(self, signatures: list[str]) -> list[dict | None]:
        tasks = [self.get_transaction(sig) for sig in signatures]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
