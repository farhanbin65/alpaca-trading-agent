# core/contracts.py — full updated version

from datetime import datetime, timedelta
from alpaca.trading.requests import GetOptionContractsRequest
from alpaca.trading.enums import ContractType, AssetStatus
from alpaca.data.historical.option import OptionHistoricalDataClient
from alpaca.data.requests import OptionLatestQuoteRequest, OptionSnapshotRequest
from core.account import client, API_KEY, SECRET_KEY
from config import TICKER, MIN_DAYS_TO_EXPIRY, MAX_DAYS_TO_EXPIRY, TARGET_DELTA_LOW, TARGET_DELTA_HIGH

data_client = OptionHistoricalDataClient(API_KEY, SECRET_KEY)


def get_candidate_puts(ticker: str = TICKER):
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
    return client.get_option_contracts(req).option_contracts


def get_quote(symbol: str):
    req = OptionLatestQuoteRequest(symbol_or_symbols=symbol)
    quotes = data_client.get_option_latest_quote(req)
    quote = quotes[symbol]
    return {
        "bid": float(quote.bid_price),
        "ask": float(quote.ask_price),
        "mid": round((float(quote.bid_price) + float(quote.ask_price)) / 2, 2),
    }


def get_snapshots(symbols: list[str]):
    """Fetch greeks (including delta) for a batch of option symbols."""
    if not symbols:
        return {}
    req = OptionSnapshotRequest(symbol_or_symbols=symbols)
    return data_client.get_option_snapshot(req)


def select_contract(contracts):
    """
    Real selection rule: filter to puts with abs(delta) in
    [TARGET_DELTA_LOW, TARGET_DELTA_HIGH], then pick the one with
    the highest bid (best premium) among that filtered set.

    Cash-secured puts are sold, so delta will be negative for puts —
    we compare on the absolute value.
    """
    if not contracts:
        return None

    symbols = [c.symbol for c in contracts]
    snapshots = get_snapshots(symbols)

    candidates = []
    for c in contracts:
        snap = snapshots.get(c.symbol)
        if snap is None or snap.greeks is None or snap.greeks.delta is None:
            continue

        delta = abs(snap.greeks.delta)
        if not (TARGET_DELTA_LOW <= delta <= TARGET_DELTA_HIGH):
            continue

        if snap.latest_quote is None or snap.latest_quote.bid_price is None:
            continue

        bid = float(snap.latest_quote.bid_price)
        if bid <= 0:
            continue  # no real premium, skip

        candidates.append({
            "contract": c,
            "delta": delta,
            "bid": bid,
        })

    if not candidates:
        return None

    # Pick highest bid (best premium) among delta-eligible contracts
    best = max(candidates, key=lambda x: x["bid"])
    print(f"Selected {best['contract'].symbol} — delta {best['delta']:.3f}, bid ${best['bid']:.2f}")
    return best["contract"]