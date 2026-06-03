"""Main entry: webhook server + polling + optional background tasks."""

import asyncio
import signal

from aiohttp import web

from config.settings import get_settings
from models.database import init_db
from monitors.pumpfun_monitor import PumpFunMonitor
from monitors.smart_money_tracker import SmartMoneyTracker
from utils.logging import configure_logging, get_logger
from utils.metrics import ACTIVE_MONITORS

log = get_logger(__name__)


async def run_server() -> None:
    configure_logging()
    settings = get_settings()
    await init_db()

    monitor = PumpFunMonitor()
    tracker = SmartMoneyTracker()

    await monitor.ensure_webhook_registered()

    app = monitor.create_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        settings.webhook_server_host,
        settings.webhook_server_port,
    )
    await site.start()
    log.info(
        "webhook_server_listening",
        host=settings.webhook_server_host,
        port=settings.webhook_server_port,
    )

    poll_task = asyncio.create_task(monitor.run_polling_loop())
    tracker_task = asyncio.create_task(tracker.run())

    stop_event = asyncio.Event()

    def _stop(*_):
        monitor.stop()
        tracker.stop()
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _stop)
        except NotImplementedError:
            pass

    await stop_event.wait()
    poll_task.cancel()
    tracker_task.cancel()
    await runner.cleanup()
    ACTIVE_MONITORS.set(0)


if __name__ == "__main__":
    asyncio.run(run_server())
