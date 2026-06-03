"""Parse Pump.fun creates and swaps from Helius enhanced txs and raw RPC."""

from datetime import UTC, datetime

from config.settings import get_settings
from core.constants import PUMP_FUN_PROGRAM_ID
from core.parsers.bonding_curve import derive_bonding_curve_pda
from schemas.helius import HeliusEnhancedTransaction
from schemas.pump import PumpSwapEvent, PumpTokenCreate
from utils.logging import get_logger

log = get_logger(__name__)

LAMPORTS_PER_SOL = 1_000_000_000


class PumpFunParser:
    def __init__(self):
        self._program_id = get_settings().pump_fun_program_id or PUMP_FUN_PROGRAM_ID

    def _is_pump_tx(self, tx: HeliusEnhancedTransaction) -> bool:
        for ix in tx.instructions:
            prog = ix.get("programId") or ix.get("program_id")
            if prog == self._program_id:
                return True
        if tx.account_data:
            for acc in tx.account_data:
                if acc.get("account") == self._program_id:
                    return True
        return bool(tx.source and "PUMP" in tx.source.upper())

    def parse_token_create(self, tx: HeliusEnhancedTransaction) -> PumpTokenCreate | None:
        if not self._is_pump_tx(tx):
            return None
        if tx.type and "CREATE" not in tx.type.upper() and tx.type.upper() != "UNKNOWN":
            if "SWAP" in tx.type.upper() or "TRANSFER" in tx.type.upper():
                return None

        mint = self._extract_mint_from_transfers(tx)
        creator = tx.fee_payer
        if not mint or not creator:
            return None

        launched = tx.block_time or datetime.now(UTC)
        bonding_curve = derive_bonding_curve_pda(mint)
        initial_sol = self._sol_delta_for_wallet(tx, creator)

        return PumpTokenCreate(
            mint=mint,
            creator=creator,
            bonding_curve=bonding_curve,
            signature=tx.signature,
            launched_at=launched,
            initial_sol=initial_sol,
        )

    def parse_swaps(self, tx: HeliusEnhancedTransaction) -> list[PumpSwapEvent]:
        if not self._is_pump_tx(tx):
            return []
        wallet = tx.fee_payer
        if not wallet:
            return []

        mint = self._extract_mint_from_transfers(tx)
        if not mint:
            return []

        sol_delta = self._sol_delta_for_wallet(tx, wallet)
        if sol_delta is None or abs(sol_delta) < 1e-9:
            return []

        side = "buy" if sol_delta < 0 else "sell"
        sol_amount = abs(sol_delta)
        token_amount = self._token_amount_for_wallet(tx, wallet, mint)

        return [
            PumpSwapEvent(
                mint=mint,
                wallet=wallet,
                side=side,
                sol_amount=sol_amount,
                token_amount=token_amount,
                signature=tx.signature,
                slot=tx.slot,
                block_time=tx.block_time,
            )
        ]

    def _extract_mint_from_transfers(self, tx: HeliusEnhancedTransaction) -> str | None:
        for t in tx.token_transfers:
            if t.mint and t.mint != "So11111111111111111111111111111111111111112":
                return t.mint
        return None

    def _sol_delta_for_wallet(self, tx: HeliusEnhancedTransaction, wallet: str) -> float | None:
        lamports = 0
        for nt in tx.native_transfers:
            if nt.from_user_account == wallet and nt.amount:
                lamports -= nt.amount
            if nt.to_user_account == wallet and nt.amount:
                lamports += nt.amount
        if lamports == 0:
            return None
        return lamports / LAMPORTS_PER_SOL

    def _token_amount_for_wallet(
        self, tx: HeliusEnhancedTransaction, wallet: str, mint: str
    ) -> float | None:
        total = 0.0
        for t in tx.token_transfers:
            if t.mint != mint:
                continue
            if t.to_user_account == wallet and t.token_amount:
                total += t.token_amount
            if t.from_user_account == wallet and t.token_amount:
                total -= t.token_amount
        return abs(total) if total else None
