"""Pump.fun bonding curve PDA derivation and progress calculation."""

import base64
import struct

from solders.pubkey import Pubkey

from core.constants import BONDING_CURVE_SEED, PUMP_FUN_PROGRAM_ID, PUMP_RESERVED_TOKENS
from schemas.pump import BondingCurveState


def derive_bonding_curve_pda(mint: str, program_id: str | None = None) -> str:
    program = Pubkey.from_string(program_id or PUMP_FUN_PROGRAM_ID)
    mint_pk = Pubkey.from_string(mint)
    pda, _ = Pubkey.find_program_address([BONDING_CURVE_SEED, bytes(mint_pk)], program)
    return str(pda)


def decode_bonding_curve_account(data_b64: str, mint: str) -> BondingCurveState | None:
    """
    Decode Pump.fun bonding curve account layout (Anchor discriminator + fields).
    Layout approximation: 8 byte disc + u64 fields; adjust when IDL pinned.
    """
    try:
        raw = base64.b64decode(data_b64)
        if len(raw) < 8 + 8 * 5 + 1:
            return None
        offset = 8  # skip anchor discriminator
        virtual_token = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        virtual_sol = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        real_token = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        real_sol = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        token_total_supply = struct.unpack_from("<Q", raw, offset)[0]
        offset += 8
        complete = bool(raw[offset]) if offset < len(raw) else False

        reserved = PUMP_RESERVED_TOKENS
        initial_real = max(token_total_supply - reserved, 1)
        if initial_real <= 0:
            progress = 0.0
        else:
            progress = 100.0 - (real_token * 100.0 / initial_real)
            progress = max(0.0, min(100.0, progress))

        bc = derive_bonding_curve_pda(mint)
        return BondingCurveState(
            mint=mint,
            bonding_curve=bc,
            virtual_token_reserves=float(virtual_token),
            virtual_sol_reserves=float(virtual_sol),
            real_token_reserves=float(real_token),
            real_sol_reserves=float(real_sol),
            token_total_supply=float(token_total_supply),
            complete=complete,
            progress_pct=progress,
        )
    except Exception:
        return None
