"""Programmatic Helius webhook registration for Pump.fun program monitoring."""

import aiohttp

from config.settings import get_settings
from core.constants import PUMP_FUN_PROGRAM_ID
from utils.logging import get_logger

log = get_logger(__name__)

HELIUS_WEBHOOK_API = "https://api.helius.xyz/v0/webhooks"


class HeliusWebhookManager:
    def __init__(self, session: aiohttp.ClientSession | None = None):
        self._session = session
        self._settings = get_settings()

    async def _session_or_create(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict[str, str]:
        return {"Content-Type": "application/json"}

    def _url_with_key(self, path: str = "") -> str:
        base = HELIUS_WEBHOOK_API if not path else f"{HELIUS_WEBHOOK_API}/{path}"
        return f"{base}?api-key={self._settings.helius_api_key}"

    async def list_webhooks(self) -> list[dict]:
        session = await self._session_or_create()
        async with session.get(self._url_with_key(), headers=self._headers()) as resp:
            if resp.status != 200:
                log.error("list_webhooks_failed", status=resp.status)
                return []
            return await resp.json()

    async def create_pump_fun_webhook(self, callback_url: str | None = None) -> dict | None:
        """Register enhanced webhook for Pump.fun program transactions."""
        url = callback_url or self._settings.helius_webhook_callback_url
        if not url:
            log.error("webhook_callback_url_missing")
            return None

        program_id = self._settings.pump_fun_program_id or PUMP_FUN_PROGRAM_ID
        payload = {
            "webhookURL": url,
            "transactionTypes": ["ANY"],
            "accountAddresses": [program_id],
            "webhookType": "enhanced",
            "txnStatus": "all",
            "encoding": "jsonParsed",
            "authHeader": self._settings.helius_webhook_secret or None,
        }
        payload = {k: v for k, v in payload.items() if v is not None}

        session = await self._session_or_create()
        async with session.post(
            self._url_with_key(),
            json=payload,
            headers=self._headers(),
        ) as resp:
            body = await resp.json() if resp.content_type == "application/json" else {}
            if resp.status not in (200, 201):
                log.error("create_webhook_failed", status=resp.status, body=body)
                return None
            log.info("pump_webhook_created", webhook_id=body.get("webhookID"))
            return body

    async def delete_webhook(self, webhook_id: str) -> bool:
        session = await self._session_or_create()
        async with session.delete(self._url_with_key(webhook_id)) as resp:
            return resp.status == 200
