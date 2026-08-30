from core.account import client
from config import TICKER, MAX_ACCOUNT_PCT_PER_TRADE


def passes_risk_gate(contract, account_info) -> tuple[bool, str]:
    strike = float(contract.strike_price)
    capital_required = strike * 100

    if capital_required > account_info["cash"]:
        return False, "Insufficient cash to secure this put"

    if capital_required > account_info["portfolio_value"] * MAX_ACCOUNT_PCT_PER_TRADE:
        return False, f"Exceeds max {MAX_ACCOUNT_PCT_PER_TRADE:.0%} account risk per trade"

    positions = client.get_all_positions()
    if any(p.symbol.startswith(TICKER) for p in positions):
        return False, "Already have an open position on this ticker"

    return True, "OK"