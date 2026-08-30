import asyncio
from datetime import datetime
from mcp_client.client import (
    mcp_session,
    get_account_info_mcp,
    get_candidate_puts_mcp,
    select_contract_mcp,
    get_positions_mcp,
    place_option_order_mcp,
)
from core.risk_gate import passes_risk_gate_mcp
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

        contract, bid_price = selected

        positions = await get_positions_mcp(session)
        ok, reason = passes_risk_gate_mcp(contract, account_info, positions)
        if not ok:
            print(f"REJECTED: {contract['symbol']} — {reason}")
            return

        order = await place_option_order_mcp(
            session,
            symbol=contract["symbol"],
            qty=1,
            side="sell",
            limit_price=bid_price,
        )
        print(f"EXECUTED via MCP: {contract['symbol']} — order id {order.get('id')}")


if __name__ == "__main__":
    asyncio.run(run())