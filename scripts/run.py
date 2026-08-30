import asyncio
from datetime import datetime
from mcp_client.client import (
    mcp_session,
    get_account_info_mcp,
    get_candidate_puts_mcp,
    select_contract_mcp,
    get_positions_mcp,
    get_open_orders_mcp,
    place_option_order_mcp,
)
from core.risk_gate import passes_risk_gate_mcp
from core.logger import log_decision
from config import TICKER, MIN_DAYS_TO_EXPIRY, MAX_DAYS_TO_EXPIRY, TARGET_DELTA_LOW, TARGET_DELTA_HIGH


async def run():
    async with mcp_session() as session:
        account_info = await get_account_info_mcp(session)
        print(f"[{datetime.now()}] Account (via MCP): cash={account_info['cash']}, portfolio_value={account_info['portfolio_value']}")

        contracts = await get_candidate_puts_mcp(session, TICKER, MIN_DAYS_TO_EXPIRY, MAX_DAYS_TO_EXPIRY)
        print(f"Found {len(contracts)} candidate put contracts for {TICKER} (via MCP)")

        selected = await select_contract_mcp(session, contracts, TARGET_DELTA_LOW, TARGET_DELTA_HIGH)
        if selected is None:
            print("No suitable contract found in target delta range. Exiting.")
            return

        contract, bid_price, delta = selected
        strike = float(contract["strike_price"])

        # find the delta we just matched on, for logging (select_contract_mcp already printed it)
        # re-derive from contract snapshot would be redundant, so pull from the selection step instead
        positions = await get_positions_mcp(session)
        open_orders = await get_open_orders_mcp(session)
        ok, reason = passes_risk_gate_mcp(contract, account_info, positions, open_orders)

        if not ok:
            print(f"REJECTED: {contract['symbol']} — {reason}")
            log_decision(
                ticker=TICKER,
                contract_symbol=contract["symbol"],
                delta=delta,
                bid=bid_price,
                strike=strike,
                account_cash=float(account_info["cash"]),
                account_portfolio_value=float(account_info["portfolio_value"]),
                decision="REJECTED",
                reason=reason,
            )
            return

        order = await place_option_order_mcp(
            session,
            symbol=contract["symbol"],
            qty=1,
            side="sell",
            limit_price=bid_price,
        )
        order_id = order.get("id")
        print(f"EXECUTED via MCP: {contract['symbol']} — order id {order_id}")

        log_decision(
            ticker=TICKER,
            contract_symbol=contract["symbol"],
            delta=delta,
            bid=bid_price,
            strike=strike,
            account_cash=float(account_info["cash"]),
            account_portfolio_value=float(account_info["portfolio_value"]),
            decision="EXECUTED",
            reason="Passed risk gate",
            order_id=order_id,
        )


if __name__ == "__main__":
    asyncio.run(run())  