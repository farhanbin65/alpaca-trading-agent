"""
MCP client wrapper for Alpaca's official MCP server (v2).
Launches the server as a subprocess (same way Claude Desktop / Cursor do)
and exposes simple async functions your agents can call.
"""

import os
import json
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
    """Opens a session with the Alpaca MCP server for the duration of a call."""
    async with stdio_client(SERVER_PARAMS) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def call_tool(tool_name: str, arguments: dict):
    """Call any Alpaca MCP tool by name and return parsed JSON result."""
    async with mcp_session() as session:
        result = await session.call_tool(tool_name, arguments=arguments)
        text = result.content[0].text
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text


# ── Convenience wrappers matching your existing core/ functions ──

async def get_account_info_mcp():
    return await call_tool("get_account_info", {})


async def get_option_contracts_mcp(underlying_symbol: str, expiration_date_gte: str, expiration_date_lte: str, contract_type: str = "put"):
    return await call_tool("get_option_contracts", {
        "underlying_symbols": [underlying_symbol],
        "expiration_date_gte": expiration_date_gte,
        "expiration_date_lte": expiration_date_lte,
        "type": contract_type,
        "status": "active",
    })


async def get_option_snapshot_mcp(symbol: str):
    return await call_tool("get_option_snapshot", {"symbol_or_symbols": symbol})


async def place_option_order_mcp(symbol: str, qty: int, side: str, limit_price: float):
    return await call_tool("place_option_order", {
        "symbol": symbol,
        "qty": qty,
        "side": side,           # "sell" or "buy"
        "type": "limit",
        "time_in_force": "day",
        "limit_price": limit_price,
    })