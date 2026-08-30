"""
MVP: Cash-secured put seller on Alpaca paper trading.
No AI reasoning yet — pure rule-based, deterministic.
Run this manually or on a schedule (cron) once it works.
"""

import os
from datetime import datetime, timedelta
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetOptionContractsRequest, LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce, ContractType, AssetStatus

# ── Config ────────────────────────────────────────────────
TICKER = "SOFI"
MAX_ACCOUNT_PCT_PER_TRADE = 0.10   
TARGET_DELTA_LOW = 0.15
TARGET_DELTA_HIGH = 0.30
MIN_DAYS_TO_EXPIRY = 25
MAX_DAYS_TO_EXPIRY = 40

API_KEY = os.environ["ALPACA_API_KEY"]
SECRET_KEY = os.environ["ALPACA_SECRET_KEY"]

client = TradingClient(API_KEY, SECRET_KEY, paper=True)


# ── Step 1: Get account state ────────────────────────────
def get_account_info():
    account = client.get_account()
    return {
        "cash": float(account.cash),
        "portfolio_value": float(account.portfolio_value),
        "buying_power": float(account.buying_power),
    }


# ── Step 2: Get eligible put contracts ───────────────────
def get_candidate_puts(ticker: str):
    today = datetime.now().date()
    min_exp = today + timedelta(days=MIN_DAYS_TO_EXPIRY)
    max_exp = today + timedelta(days=MAX_DAYS_TO_EXPIRY)

    req = GetOptionContractsRequest(
        underlying_symbols=[ticker],
        status=AssetStatus.ACTIVE,
        expiration_date_gte=min_exp,
        expiration_date_lte=max_exp,
        type=ContractType.PUT,
    )
    contracts = client.get_option_contracts(req).option_contracts
    return contracts


# ── Step 3: Risk gate — the part that matters most ───────
def passes_risk_gate(contract, account_info) -> tuple[bool, str]:
    strike = float(contract.strike_price)
    capital_required = strike * 100  # cash-secured = full collateral

    if capital_required > account_info["cash"]:
        return False, "Insufficient cash to secure this put"

    if capital_required > account_info["portfolio_value"] * MAX_ACCOUNT_PCT_PER_TRADE:
        return False, f"Exceeds max {MAX_ACCOUNT_PCT_PER_TRADE:.0%} account risk per trade"

    # check no existing position already open on this underlying
    positions = client.get_all_positions()
    if any(p.symbol.startswith(TICKER) for p in positions):
        return False, "Already have an open position on this ticker"

    return True, "OK"


# ── Step 4: Pick the contract (simple rule for now) ──────
def select_contract(contracts):
    # MVP rule: just pick the contract closest to the middle of our
    # expiry window with the lowest available strike (most conservative).
    # Delta-based selection comes later once we wire in the greeks feed.
    if not contracts:
        return None
    return min(contracts, key=lambda c: float(c.strike_price))


# ── Step 5: Execute ───────────────────────────────────────
def place_cash_secured_put(contract):
    order_req = LimitOrderRequest(
        symbol=contract.symbol,
        qty=1,
        side=OrderSide.SELL,
        time_in_force=TimeInForce.DAY,
        limit_price=None,  # MVP: use market-ish limit once you check the quote
    )
    order = client.submit_order(order_req)
    return order


# ── Main flow ─────────────────────────────────────────────
def run():
    account_info = get_account_info()
    print(f"[{datetime.now()}] Account: {account_info}")

    contracts = get_candidate_puts(TICKER)
    print(f"Found {len(contracts)} candidate put contracts for {TICKER}")

    contract = select_contract(contracts)
    if contract is None:
        print("No suitable contract found. Exiting.")
        return

    ok, reason = passes_risk_gate(contract, account_info)
    if not ok:
        print(f"REJECTED: {contract.symbol} — {reason}")
        return

    order = place_cash_secured_put(contract)
    print(f"EXECUTED: {contract.symbol} — order id {order.id}")


if __name__ == "__main__":
    run()