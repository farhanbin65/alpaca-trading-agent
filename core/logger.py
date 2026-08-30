"""
Trade decision logger. Appends one JSON line per decision (executed or
rejected) to logs/trades.jsonl — this is your evidence trail for the
hackathon write-up's risk-gate section.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

LOG_PATH = Path(__file__).parent.parent / "logs" / "trades.jsonl"


def log_decision(
    ticker: str,
    contract_symbol: str,
    delta: float,
    bid: float,
    strike: float,
    account_cash: float,
    account_portfolio_value: float,
    decision: str,        # "EXECUTED" or "REJECTED"
    reason: str,
    order_id: str = None,
    sentiment_signal: str = None,
    sentiment_confidence: float = None,
    sentiment_reasoning: str = None,
):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "ticker": ticker,
        "contract_symbol": contract_symbol,
        "delta": round(delta, 4),
        "bid": bid,
        "strike": strike,
        "capital_required": round(strike * 100, 2),
        "account_cash": account_cash,
        "account_portfolio_value": account_portfolio_value,
        "decision": decision,
        "reason": reason,
        "order_id": order_id,
        "sentiment_signal": sentiment_signal,
        "sentiment_confidence": sentiment_confidence,
        "sentiment_reasoning": sentiment_reasoning,
    }

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")

    return entry