"""Transaction enrichment: normalize Helius payloads into internal events."""

from schemas.helius import HeliusEnhancedTransaction, HeliusWebhookPayload
from schemas.pump import PumpSwapEvent, PumpTokenCreate
from schemas.wallet import WalletTradeEvent
from core.parsers.pump_fun import PumpFunParser
from utils.logging import get_logger
from utils.metrics import TX_PARSED

log = get_logger(__name__)


class EnrichedBatch:
    def __init__(self):
        self.creates: list[PumpTokenCreate] = []
        self.swaps: list[PumpSwapEvent] = []
        self.trade_events: list[WalletTradeEvent] = []
        self.signatures: list[str] = []


class TransactionEnricher:
    def __init__(self, pump_parser: PumpFunParser | None = None):
        self._pump = pump_parser or PumpFunParser()

    def enrich_webhook(self, payload: HeliusWebhookPayload) -> EnrichedBatch:
        batch = EnrichedBatch()
        for tx in payload.transactions:
            self._enrich_one(tx, batch)
        if batch.signatures:
            TX_PARSED.inc(len(batch.signatures))
        return batch

    def enrich_transactions(self, transactions: list[HeliusEnhancedTransaction]) -> EnrichedBatch:
        batch = EnrichedBatch()
        for tx in transactions:
            self._enrich_one(tx, batch)
        if batch.signatures:
            TX_PARSED.inc(len(batch.signatures))
        return batch

    def _enrich_one(self, tx: HeliusEnhancedTransaction, batch: EnrichedBatch) -> None:
        if not tx.signature:
            return
        batch.signatures.append(tx.signature)

        create = self._pump.parse_token_create(tx)
        if create:
            batch.creates.append(create)

        for swap in self._pump.parse_swaps(tx):
            batch.swaps.append(swap)
            if swap.block_time:
                batch.trade_events.append(
                    WalletTradeEvent(
                        wallet=swap.wallet,
                        mint=swap.mint,
                        side=swap.side,
                        sol_amount=swap.sol_amount,
                        token_amount=swap.token_amount,
                        signature=swap.signature,
                        traded_at=swap.block_time,
                        bonding_progress=swap.bonding_progress,
                    )
                )
