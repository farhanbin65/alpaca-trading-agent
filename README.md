# Alpaca Options Trading Agent

An autonomous agent that sells cash secured puts on Alpaca's paper trading platform. Contract selection is rule based, sentiment analysis is LLM driven, and every trading operation is executed through Alpaca's official MCP server.

## What it does

1. Fetches the live option chain for a target ticker
2. Filters contracts by delta and premium to select a cash secured put
3. Pulls recent news for the ticker and asks an LLM to score sentiment
4. Runs the selected contract through a set of risk gates
5. Places the order through Alpaca's MCP server if all gates pass
6. Logs every decision, executed or rejected, with full context

## Pipeline

```mermaid
flowchart TD
    A[Fetch option chain via MCP] --> B[Filter by delta and premium]
    B --> C[Select best candidate contract]
    C --> D[Fetch recent news via MCP]
    D --> E[LLM sentiment analysis]
    C --> F[Risk gate checks]
    F -->|Pass| G[Place order via MCP]
    F -->|Reject| H[Log rejection with reason]
    G --> I[Log execution with order id]
    E --> I
    E --> H
```

## Risk gates

Three checks run before any order is placed.

1. Capital sufficiency: strike times 100 must not exceed available cash
2. Position sizing: capital required must not exceed 10 percent of portfolio value
3. Duplicate exposure: checks both filled positions and open unfilled orders on the underlying

Sentiment is logged alongside each decision but does not block execution in this version.

## Project structure

```
config.py              trading parameters, delta range, expiry window
core/
    account.py          direct SDK account access, used for local testing
    contracts.py         direct SDK contract and quote helpers
    execution.py          direct SDK order placement, used for local testing
    risk_gate.py            risk gate logic used by the live MCP flow
    logger.py                 structured JSON trade logging
mcp_client/
    client.py                    MCP client wrapper, all live trading goes through here
agents/
    sentiment_agent.py                news sentiment scoring via Groq
scripts/
    run.py                              main entrypoint, full pipeline
logs/
    trades.jsonl                          one JSON line per decision
```

## Setup

1. Clone the repo and create a virtual environment
2. Install dependencies with `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill in ALPACA_API_KEY, ALPACA_SECRET_KEY, and GROQ_API_KEY
4. Confirm `uv` and `uvx` are installed, since the MCP server is launched with `uvx alpaca-mcp-server`
5. Run `python3 -m scripts.run`

## Notes on the Alpaca MCP integration

`place_option_order` expects `qty` and `limit_price` as strings rather than numeric types. List type responses such as positions, orders, and snapshots are nested under a `data.result` or `data.<resource>` key rather than returned as a bare array. Both were confirmed against live responses during development rather than assumed from documentation.

## Status

Tested end to end on a dedicated paper account seeded at 100,000 dollars. Multiple real cash secured put orders placed on SOFI through MCP, risk gate verified on both the pass and reject path, sentiment signal verified against live news with grounded reasoning output.