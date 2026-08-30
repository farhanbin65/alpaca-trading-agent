from alpaca.trading.requests import LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from core.account import client
from core.contracts import get_quote


def place_cash_secured_put(contract):
    quote = get_quote(contract.symbol)

    if quote["bid"] <= 0:
        raise ValueError(f"No valid bid price for {contract.symbol} — cannot place order")

    order_req = LimitOrderRequest(
        symbol=contract.symbol,
        qty=1,
        side=OrderSide.SELL,
        time_in_force=TimeInForce.DAY,
        limit_price=quote["bid"],
    )
    return client.submit_order(order_req)