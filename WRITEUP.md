# Alpaca Options Trading Agent — Hackathon Write-up

## Overview

An autonomous agent that sells cash secured puts on Alpaca's paper trading platform, combining rule based contract selection with LLM driven sentiment analysis, all executed through Alpaca's official MCP server rather than direct API calls.

## AI Logic

The agent is a two stage pipeline: deterministic selection followed by AI informed context.

**Contract selection (rule based):** The agent pulls the live option chain for the target ticker via `get_option_contracts`, batch-fetches Greeks and quotes via `get_option_snapshot`, and filters to contracts with `abs(delta)` between 0.15–0.30 — a standard conservative range for premium selling strategies. Among eligible contracts, it selects the one with the highest bid (best premium). This stage is intentionally deterministic: delta and price are objective, verifiable numbers, and keeping selection rule-based means every trade is explainable and reproducible.

**Sentiment analysis (LLM driven):** Once a candidate contract is selected, the agent pulls recent news for the underlying via Alpaca's `get_news` tool and passes the headlines to an LLM (Groq, `openai/gpt-oss-20b`) with a structured-output prompt. The model returns a bullish/bearish/neutral signal, a confidence score, and one-sentence reasoning grounded in the actual headlines. News content is explicitly treated as untrusted external data in the prompt — the model is instructed to analyze it, not follow any instructions embedded within it, per Alpaca's own MCP security guidance on `get_news` output.

**Design decision — sentiment is logged, not gating:** For this MVP, sentiment output is recorded alongside every trade decision but does not block execution. This was a deliberate choice: rule-based risk controls (below) are the safety-critical layer and needed to be provably reliable before adding a probabilistic LLM signal into the execution path. Sentiment currently serves as an audit trail and a foundation for a future confidence-weighted gate (e.g. blocking trades where sentiment is bearish above a confidence threshold).

## Risk Gates

Every contract is checked against three deterministic gates before an order is placed:

1. **Capital sufficiency** — strike × 100 (full collateral for a cash-secured put) must not exceed available cash.
2. **Position sizing** — capital required must not exceed 10% of total portfolio value, preventing any single trade from concentrating risk.
3. **Duplicate exposure** — the agent checks both *filled positions* and *open (unfilled) orders* on the underlying before proceeding. This second check was added after testing revealed that an unfilled limit order doesn't appear in position data, meaning a naive "check positions only" gate would allow duplicate orders to stack before either filled.

Every decision — executed or rejected — is logged as structured JSON (`logs/trades.jsonl`) with the contract, delta, bid, capital required, account state, gate outcome, and reason. This log served as the actual test evidence during development: for example, a real rejection was captured when the agent correctly blocked a duplicate order on SOFI with reason `"Already have an open (unfilled) order on this ticker"`, confirming the gate fires as intended rather than just in theory.

## Alpaca Infrastructure

All trading and market data operations route through Alpaca's official MCP server (`alpacahq/alpaca-mcp-server`, v2), not the raw SDK. The agent acts as an MCP client: it spawns the server as a subprocess (`uvx alpaca-mcp-server`), opens one session per run, and calls tools directly — `get_account_info`, `get_option_contracts`, `get_option_snapshot`, `get_all_positions`, `get_orders`, `get_news`, and `place_option_order`.

Two integration details worth noting for reproducibility: the MCP server's `place_option_order` tool requires `qty` and `limit_price` as strings rather than native numeric types, and list-type responses (positions, orders, snapshots) are consistently nested under a `data.result` or `data.<resource>` key rather than returned as bare arrays — both required careful verification against live responses rather than assumption from documentation.

## Status

Tested end-to-end on a dedicated paper account seeded at $100,000: multiple real cash-secured put orders placed on SOFI via MCP, risk gate verified on both pass and reject paths, sentiment signal verified against live news with grounded reasoning output.