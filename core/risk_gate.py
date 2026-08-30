from config import TICKER, MAX_ACCOUNT_PCT_PER_TRADE


def passes_risk_gate_mcp(contract: dict, account_info: dict, open_positions: list, open_orders: list) -> tuple[bool, str]:
    strike = float(contract["strike_price"])
    capital_required = strike * 100

    cash = float(account_info["cash"])
    portfolio_value = float(account_info["portfolio_value"])

    if capital_required > cash:
        return False, "Insufficient cash to secure this put"

    if capital_required > portfolio_value * MAX_ACCOUNT_PCT_PER_TRADE:
        return False, f"Exceeds max {MAX_ACCOUNT_PCT_PER_TRADE:.0%} account risk per trade"

    for p in open_positions:
        symbol = p.get("symbol", "") if isinstance(p, dict) else str(p)
        if symbol.startswith(TICKER):
            return False, "Already have an open position on this ticker"

    for o in open_orders:
        symbol = o.get("symbol", "") if isinstance(o, dict) else str(o)
        if symbol.startswith(TICKER):
            return False, "Already have an open (unfilled) order on this ticker"

    return True, "OK"