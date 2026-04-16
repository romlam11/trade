# XAUUSD Trading Analyzer

On-demand LLM-driven probability analysis for XAUUSD, running against a local
MetaTrader 5 terminal. Phase 1 MVP: web UI shows the last 48 hours of M5
candles, and an "Analyze now" button runs a Claude API call that returns an
up/down probability estimate with reasoning and key levels.

## Requirements

- Windows VPS (MT5 Python API is Windows-only)
- MetaTrader 5 terminal installed, logged into your broker account, and running
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) for dependency management
- Anthropic API key

## Setup

1. Install dependencies:
   ```
   uv sync
   ```
2. Copy the env template and fill in your API key:
   ```
   cp .env.example .env
   ```
3. Make sure your MT5 terminal is open, logged in, and `XAUUSD` (or your
   broker's equivalent) is visible in Market Watch.
4. Start the server:
   ```
   uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
5. Open `http://127.0.0.1:8000/` in your browser.

## Architecture

```
Browser UI (Lightweight Charts)
    |
    | HTTP / JSON
    v
FastAPI (app/main.py)
    |
    +-- app/mt5_client.py  -> MetaTrader5 terminal (local IPC)
    +-- app/indicators.py  -> pandas-ta feature summary
    +-- app/analyzer.py    -> Anthropic Claude API (Sonnet 4.6)
```

## Endpoints

- `GET /api/candles?bars=576` — OHLCV for the last N M5 bars
- `GET /api/tick` — current bid/ask/spread
- `POST /api/analyze` — runs LLM analysis, returns `{up_prob, down_prob, reasoning, key_levels}`

## Out of scope for this phase

Scheduler, Telegram alerts, backtesting harness, decision log, multi-timeframe
context, auth on the web UI. See the plan file for the roadmap.
