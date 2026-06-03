"""Prometheus metrics registry — ready for instrumentation without forcing scrape."""

from prometheus_client import Counter, Gauge, Histogram

# Ingestion
WEBHOOK_EVENTS = Counter(
    "scanner_webhook_events_total",
    "Helius webhook events received",
    ["event_type"],
)
TX_PARSED = Counter("scanner_transactions_parsed_total", "Transactions parsed")
WALLETS_PROCESSED = Counter(
    "scanner_wallets_processed_total",
    "Wallets fully profiled",
)
INGESTION_LATENCY = Histogram(
    "scanner_ingestion_latency_seconds",
    "Time to process one transaction batch",
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Scoring
WALLET_SCORE_HIST = Histogram(
    "scanner_wallet_score",
    "Final wallet scores",
    buckets=(10, 20, 30, 40, 50, 60, 70, 80, 90, 100),
)

# Pipeline health
ACTIVE_MONITORS = Gauge("scanner_active_monitors", "Running monitor tasks")
DAILY_WALLET_GAUGE = Gauge(
    "scanner_wallets_processed_today",
    "Wallets processed in current UTC day",
)
RPC_ERRORS = Counter("scanner_rpc_errors_total", "RPC call failures", ["method"])
