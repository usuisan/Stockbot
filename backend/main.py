import asyncio
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import os
import aiohttp
from contextlib import asynccontextmanager
import uvicorn

from bot import BotManager

@asynccontextmanager
async def lifespan(app: FastAPI):
    global bot_instance
    print("Starting Multi-Ticker Trading Bot...")
    bot_instance = BotManager(
        timeframe="5m",
        strategy_name="recon",
    )
    
    # Pass the broadcast method to the bot so it can push data
    bot_instance.set_websocket_broadcaster(manager.broadcast)
    
    # Start bot loop in background
    asyncio.create_task(bot_instance.run())
    
    yield
    
    print("Shutting down Trading Bot...")
    if bot_instance:
        bot_instance.stop()

app = FastAPI(title="Trading Bot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except WebSocketDisconnect:
                self.disconnect(connection)
            except Exception as e:
                print(f"Error sending message to websocket: {e}")
                self.disconnect(connection)

manager = ConnectionManager()

bot_instance = None


@app.get("/api/search")
async def search_symbols(q: str):
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={q}&quotesCount=5"
    headers = {'User-Agent': 'Mozilla/5.0'}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as resp:
                data = await resp.json()
                quotes = data.get('quotes', [])
                return {"results": quotes}
    except Exception as e:
        print(f"Error searching symbols: {e}")
        return {"results": []}

@app.get("/api/tickers")
async def get_tickers():
    if not bot_instance:
        raise HTTPException(status_code=503, detail="Bot not ready")
    return {
        "tickers": bot_instance.tickers,
        "active_timeframe": bot_instance.active_ui_timeframe,
        "update_timeframes": bot_instance.update_timeframes,
        "strategy": {
            "key": bot_instance.strategy_key,
            "label": bot_instance.strategy.name,
            "available": bot_instance.available_strategies
        },
        "missing_data": {tf: sorted(list(symbols)) for tf, symbols in bot_instance.missing_data.items()}
    }

@app.post("/api/refresh")
async def refresh_data(request: Request):
    if not bot_instance:
        raise HTTPException(status_code=503, detail="Bot not ready")

    payload = await request.json()
    symbol = payload.get("symbol")
    timeframe = payload.get("timeframe", bot_instance.active_ui_timeframe)

    if not symbol or timeframe not in bot_instance.tracked_timeframes:
        raise HTTPException(status_code=400, detail="Invalid symbol or timeframe")

    try:
        await bot_instance._refresh_single_ticker(symbol, timeframe, limit=200)
        return {"ok": True, "symbol": symbol, "timeframe": timeframe}
    except Exception as e:
        print(f"Error refreshing data for {symbol} {timeframe}: {e}")
        raise HTTPException(status_code=500, detail="Refresh failed")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    print(f"WebSocket client connected. Total: {len(manager.active_connections)}")
    try:
        # On connect, send state map to initialize the sidebar
        if bot_instance:
            if bot_instance.active_ui_timeframe in bot_instance.state:
                await websocket.send_json({
                    "type": "state_map",
                    "data": bot_instance.state[bot_instance.active_ui_timeframe]
                })
            
            # Send history for the active ticker
            active_ticker = bot_instance.active_ui_ticker
            records = bot_instance._prepare_history_payload(active_ticker)
            if records:
                print(f"Sending {len(records)} historical candles to new client for {active_ticker}.")
                await websocket.send_json({
                    "type": "history",
                    "data": records
                })
            else:
                print(f"WARNING: No historical data available yet for {active_ticker}.")
        
        while True:
            # Keep connection alive and listen for commands
            data = await websocket.receive_json()
            if data.get("type") == "change_timeframe":
                new_tf = data.get("timeframe")
                if bot_instance and new_tf:
                    await bot_instance.change_timeframe(new_tf)
            elif data.get("type") == "change_ticker":
                new_ticker = data.get("ticker")
                if bot_instance and new_ticker:
                    await bot_instance.change_active_ticker(new_ticker)
            elif data.get("type") == "add_ticker":
                new_ticker = data.get("ticker")
                if bot_instance and new_ticker:
                    await bot_instance.add_ticker(new_ticker)
                    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        print(f"WebSocket client disconnected. Total: {len(manager.active_connections)}")

# Mount frontend static files LAST so it doesn't intercept /ws
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/dashboard", StaticFiles(directory=frontend_dir, html=True), name="frontend")

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
