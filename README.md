# Stockbot

A local stock trading dashboard and bot built with FastAPI, WebSockets, and a lightweight TradingView-style frontend.

## What it is

`Stockbot` is a trading bot project that fetches historical market data for Nifty 50 symbols, calculates signals using selectable strategies, and serves a live dashboard with real-time state updates.

The backend runs a FastAPI service with a WebSocket connection to broadcast state updates and chart data. The frontend is a simple static dashboard served from `/dashboard` using Lightweight Charts.

## Key features

- Automatic historical data fetch for Nifty 50 tickers
- Multi-timeframe data support: `5m`, `15m`, `1h`, `4h`, `1d`, `1w`
- Strategy engine with built-in `RECON` candlestick pattern detection
- EMA-based indicator overlays on the chart
- Real-time signal broadcasting via WebSocket
- Local ticker search and global symbol search using Yahoo Finance
- Telegram notification support via environment variables
- Built-in `backend/data/tickers.json` and state persistence in `backend/data/nifty50_state.json`

## Repo structure

- `backend/`
  - `main.py` — FastAPI server and WebSocket endpoint
  - `bot.py` — bot manager, data loading, refresh loop, strategy integration
  - `data_feed.py` — data fetcher using Yahoo Finance and ccxt fallback
  - `telegram_notifier.py` — Telegram message sender / simulator
  - `nifty50.py` — list of Nifty 50 tickers
  - `indicator/` — strategy modules and base classes
  - `data/` — local runtime state and saved tickers
- `frontend/`
  - `index.html` — browser dashboard UI
  - `app.js` — frontend logic, WebSocket client, chart rendering
  - `style.css` — dashboard styling
- `requirements.txt` — Python dependencies
- `README.md` — project overview and usage

## Requirements

- Python 3.11+ (workspace uses a virtual environment)
- `pip` package manager
- Internet access to fetch market data

## Setup and run

From the repository root:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cd backend
python3 main.py
```

Alternatively, run with Uvicorn from the backend folder:

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Then open the dashboard at:

- `http://127.0.0.1:8000/dashboard`

## API endpoints

- `GET /api/search?q=<query>` — search global symbols via Yahoo Finance
- `GET /api/tickers` — return current tracked tickers, selected strategy, timeframe, and missing data
- `POST /api/refresh` — manually refresh a single ticker
- `GET /dashboard` — serve the frontend dashboard
- `WS /ws` — WebSocket endpoint for live updates and commands

## Frontend behavior

The frontend connects to the backend WebSocket and:

- renders OHLC candle data on a chart
- shows EMA indicator lines
- updates price and signals in real time
- allows switching active ticker and timeframe
- supports symbol search and ticker addition

## Telegram notifications

The bot includes Telegram notification support. Set these environment variables if you want live Telegram alerts:

```bash
export TELEGRAM_BOT_TOKEN="your_bot_token"
export TELEGRAM_CHAT_ID="your_chat_id"
```

If not configured, the project prints simulated Telegram messages to the console.

## Notes

- The bot uses Yahoo Finance as the primary data source for stock symbols.
- The `RECON` strategy detects `hammer` and `shooting_star` candlestick patterns.
- The dashboard is served from `/dashboard` and does not require a separate frontend build.
- The backend begins with a startup data fetch and then schedules data polling.

## Troubleshooting

- If the server fails to start, ensure the virtual environment is active and dependencies are installed.
- If market data cannot be fetched, check your internet connection and symbol availability.
- If a ticker is missing, the dashboard will show it under "Missing Data".

## License

This repository does not include a license file. Add one if you want to share or open-source it publicly.
