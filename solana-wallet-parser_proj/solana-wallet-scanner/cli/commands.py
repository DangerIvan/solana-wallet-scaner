"""CLI for manual control and testing."""

import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

# Ensure project root on path
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config.settings import get_settings
from core.helius.webhook_manager import HeliusWebhookManager
from core.rpc.client import HeliusRpcClient
from models.database import init_db
from monitors.pumpfun_monitor import PumpFunMonitor
from services.ingestion import IngestionService
from services.scoring import ScoringService
from services.smart_money import SmartMoneyService
from utils.logging import configure_logging, get_logger

console = Console()
log = get_logger(__name__)


@click.group()
def cli():
    """Solana Wallet Scanner CLI."""
    configure_logging()


@cli.command("init-db")
def init_db_cmd():
    """Create database tables."""
    asyncio.run(_init_db())


async def _init_db():
    await init_db()
    console.print("[green]Database initialized.[/green]")


@cli.command("register-webhook")
@click.option("--url", default=None, help="Webhook callback URL")
def register_webhook(url):
    """Register Helius Pump.fun webhook."""
    asyncio.run(_register_webhook(url))


async def _register_webhook(url):
    manager = HeliusWebhookManager()
    result = await manager.create_pump_fun_webhook(url)
    if result:
        console.print(f"[green]Webhook created:[/green] {result.get('webhookID')}")
    else:
        console.print("[red]Failed to create webhook. Check HELIUS_API_KEY and callback URL.[/red]")


@cli.command("score-wallet")
@click.argument("address")
def score_wallet(address):
    """Score a single wallet."""
    asyncio.run(_score_wallet(address))


async def _score_wallet(address):
    await init_db()
    svc = ScoringService()
    result = await svc.score_wallet(address)
    table = Table(title=f"Wallet Score: {address[:8]}...")
    table.add_column("Component")
    table.add_column("Score", justify="right")
    b = result.breakdown
    for name, val in b.model_dump().items():
        table.add_row(name, f"{val:.1f}")
    table.add_row("[bold]composite[/bold]", f"[bold]{result.composite_score:.1f}[/bold]")
    console.print(table)
    if result.notes:
        console.print(f"Notes: {result.notes}")


@cli.command("add-smart-money")
@click.argument("address")
@click.option("--tier", default="smart_money")
@click.option("--label", default=None)
def add_smart_money(address, tier, label):
    """Register a smart money / whale wallet."""
    asyncio.run(_add_smart_money(address, tier, label))


async def _add_smart_money(address, tier, label):
    await init_db()
    svc = SmartMoneyService()
    await svc.register_smart_money(address, tier=tier, label=label)
    console.print(f"[green]Registered {address} as {tier}[/green]")


@cli.command("poll-pump")
def poll_pump():
    """Run one bonding-curve poll cycle."""
    asyncio.run(_poll_pump())


async def _poll_pump():
    await init_db()
    monitor = PumpFunMonitor()
    n = await monitor.poll_recent_tokens()
    console.print(f"[green]Updated {n} token bonding curves.[/green]")


@cli.command("status")
def status():
    """Show pipeline status from Redis counters."""
    asyncio.run(_show_status())


async def _show_status():
    from core.cache.redis_client import CacheService

    cache = CacheService()
    ingested = await cache.get_daily_counter("ingested_swaps")
    scored = await cache.get_daily_counter("wallets_scored")
    settings = get_settings()
    console.print(f"Environment: {settings.environment}")
    console.print(f"Daily target: {settings.daily_wallet_target} wallets")
    console.print(f"Ingested swaps today (approx): {ingested or 0}")
    console.print(f"Wallets scored today (approx): {scored or 0}")
    console.print(f"RPC: {settings.rpc_url[:50]}...")


@cli.command("test-rpc")
@click.argument("pubkey")
def test_rpc(pubkey):
    """Test RPC getAccountInfo."""
    asyncio.run(_test_rpc(pubkey))


async def _test_rpc(pubkey):
    rpc = HeliusRpcClient()
    info = await rpc.get_account_info(pubkey)
    console.print(info)
    await rpc.close()


if __name__ == "__main__":
    cli()
