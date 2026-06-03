"""aiohttp webhook receiver for Helius enhanced transactions."""

from collections.abc import Awaitable, Callable

from aiohttp import web

from config.settings import get_settings
from schemas.helius import HeliusWebhookPayload
from utils.logging import get_logger
from utils.metrics import WEBHOOK_EVENTS

log = get_logger(__name__)

Handler = Callable[[HeliusWebhookPayload], Awaitable[None]]


def create_webhook_app(on_payload: Handler) -> web.Application:
    settings = get_settings()

    async def helius_handler(request: web.Request) -> web.Response:
        if settings.helius_webhook_secret:
            auth = request.headers.get("Authorization", "")
            if auth != settings.helius_webhook_secret:
                return web.Response(status=401, text="unauthorized")

        try:
            data = await request.json()
        except Exception:
            return web.Response(status=400, text="invalid json")

        payload = HeliusWebhookPayload.model_validate(data)
        WEBHOOK_EVENTS.labels(event_type=payload.type or "transaction").inc()

        try:
            await on_payload(payload)
        except Exception:
            log.exception("webhook_handler_error")
            return web.Response(status=500, text="handler error")

        return web.Response(status=200, text="ok")

    async def health(_: web.Request) -> web.Response:
        return web.json_response({"status": "ok"})

    app = web.Application()
    app.router.add_post("/webhooks/helius", helius_handler)
    app.router.add_get("/health", health)
    return app
