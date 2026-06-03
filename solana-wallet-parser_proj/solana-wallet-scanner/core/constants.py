"""Solana / Pump.fun program constants."""

PUMP_FUN_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
PUMP_RESERVED_TOKENS = 206_900_000 * 1_000_000  # 6 decimals
BONDING_CURVE_SEED = b"bonding-curve"

# Known DEX program IDs for interaction profiling
RAYDIUM_AMM_V4 = "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8"
JUPITER_V6 = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
ORCA_WHIRLPOOL = "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc"

DEX_PROGRAM_IDS = frozenset({RAYDIUM_AMM_V4, JUPITER_V6, ORCA_WHIRLPOOL})

# Pump instruction discriminators (first 8 bytes of sha256("global:..."))
# Common: create, buy, sell — exact bytes depend on IDL; parser uses logs + transfers fallback
PUMP_IX_CREATE = "create"
PUMP_IX_BUY = "buy"
PUMP_IX_SELL = "sell"
