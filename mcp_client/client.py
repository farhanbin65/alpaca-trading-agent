"""
MCP client wrapper for Alpaca's official MCP server (v2).
Launches the server once per run and reuses the session across all calls.
"""

import os
import json
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

load_dotenv()

SERVER_PARAMS = StdioServerParameters(
    command="uvx",
    args=["alpaca-mcp-server"],
    env={
        "ALPACA_API_KEY": os.environ["ALPACA_API_KEY"],
        "ALPACA_SECRET_KEY": os.environ["ALPACA_SECRET_KEY"],
    },
)


@asynccontextmanager
async def mcp_session():
    """Open ONE session — use this once per script run, not once per call."""
    async with stdio_client(SERVER_PARAMS) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def call_tool(session: ClientSession, tool_name: str, arguments: dict):
    result = await session.call_tool(tool_name, arguments=arguments)
    text = result.content[0].text
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        raise RuntimeError(f"MCP tool '{tool_name}' returned non-JSON: {text}")

    if isinstance(parsed, dict) and "error" in parsed:
        raise RuntimeError(f"MCP tool '{tool_name}' error: {parsed['error']}")

    return parsed

async def get_news_mcp(session, ticker: str, limit: int = 10):
    result = await call_tool(session, "get_news", {"symbols": ticker, "limit": limit})
    data = result.get("data", {})
    return data.get("news", [])

async def get_account_info_mcp(session):
    result = await call_tool(session, "get_account_info", {})
    return result["data"]


async def get_candidate_puts_mcp(session, ticker: str, min_days: int, max_days: int):
    today = datetime.now().date()
    min_exp = (today + timedelta(days=min_days)).isoformat()
    max_exp = (today + timedelta(days=max_days)).isoformat()

    result = await call_tool(session, "get_option_contracts", {
        "underlying_symbols": [ticker],
        "expiration_date_gte": min_exp,
        "expiration_date_lte": max_exp,
        "type": "put",
        "status": "active",
    })
    return result["data"].get("option_contracts", [])


async def get_snapshots_batch_mcp(session, symbols: list[str]):
    """One call for all symbols — Alpaca accepts comma-separated symbols."""
    symbols_param = ",".join(symbols)
    result = await call_tool(session, "get_option_snapshot", {"symbols": symbols_param})
    return result["data"].get("snapshots", {})


async def select_contract_mcp(session, contracts: list, delta_low: float, delta_high: float):
    symbols = [c["symbol"] for c in contracts]
    snapshots = await get_snapshots_batch_mcp(session, symbols)

    candidates = []
    skipped_no_greeks = 0
    for c in contracts:
        symbol = c["symbol"]
        snap = snapshots.get(symbol)
        if not snap:
            continue

        greeks = snap.get("greeks")
        if not greeks or greeks.get("delta") is None:
            skipped_no_greeks += 1
            continue

        delta = abs(greeks["delta"])
        if not (delta_low <= delta <= delta_high):
            continue

        quote = snap.get("latestQuote")
        if not quote:
            continue

        bid = float(quote.get("bp", 0))
        if bid <= 0:
            continue

        candidates.append({"contract": c, "delta": delta, "bid": bid})

    print(f"{skipped_no_greeks} contracts had no greeks data (likely thin/no open interest)")

    if not candidates:
        return None

    best = max(candidates, key=lambda x: x["bid"])
    print(f"Selected {best['contract']['symbol']} — delta {best['delta']:.3f}, bid ${best['bid']:.2f}")
    return best["contract"], best["bid"], best["delta"]

async def get_open_orders_mcp(session):
    result = await call_tool(session, "get_orders", {"status": "open"})
    data = result.get("data", {})
    if isinstance(data, list):
        return data
    return data.get("result", [])

async def get_positions_mcp(session):
    result = await call_tool(session, "get_all_positions", {})
    data = result.get("data", {})
    if isinstance(data, list):
        return data
    return data.get("result", [])

async def place_option_order_mcp(session, symbol: str, qty: int, side: str, limit_price: float):
    result = await call_tool(session, "place_option_order", {
        "symbol": symbol,
        "qty": str(qty),
        "side": side,
        "type": "limit",
        "time_in_force": "day",
        "limit_price": str(limit_price),
    })
    return result["data"]
