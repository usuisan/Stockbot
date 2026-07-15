import asyncio
import pandas as pd
import json
import os
from datetime import datetime, timedelta, timezone
from data_feed import DataFeed
from indicator.sample_strategy import SMACrossoverStrategy
from indicator.ema_indicator import EMAIndicator
from telegram_notifier import TelegramNotifier
from nifty50 import NIFTY_50_TICKERS

STATE_FILE = os.path.join(os.path.dirname(__file__), "data", "nifty50_state.json")
TICKERS_FILE = os.path.join(os.path.dirname(__file__), "data", "tickers.json")

TIMEFRAME_SECONDS = {
    '5m': 300,
    '15m': 900,
    '1h': 3600,
    '4h': 14400,
    '1d': 86400,
    '1w': 604800,
}

TIMEFRAME_LIMITS = {
    '5m': 300,
    '15m': 300,
    '1h': 300,
    '4h': 200,
    '1d': 200,
    '1w': 200,
}

class BotManager:
    def __init__(self, timeframe: str, strategy_name: str):
        self.tracked_timeframes = ['5m', '15m', '1h', '4h', '1d', '1w']
        self.active_ui_timeframe = timeframe
        self.data_feed = DataFeed()
        self.notifier = TelegramNotifier()
        self.available_strategies = {
            "sma_crossover": "SMA Crossover",
            "ema": "EMA Indicator",
            "recon": "RECON Candle Patterns"
        }
        self.strategy_key = strategy_name.lower()
        self.strategy = self._load_strategy(self.strategy_key)
        
        self.is_running = False
        self.broadcast_func = None
        self.tickers = self._load_tickers()
        self.update_timeframes = ['5m', '15m', '1h', '4h']
        self.long_term_timeframes = ['1d', '1w']
        self.missing_data = {tf: set() for tf in self.tracked_timeframes}
        
        # Nested dicts: [timeframe][symbol] -> data
        self.historical_data_map = {tf: {} for tf in self.tracked_timeframes}
        self.last_signal_time_map = {tf: {} for tf in self.tracked_timeframes}
        
        self.active_ui_ticker = self.tickers[0] if self.tickers else "RELIANCE.NS"
        
        self.state = self._load_state()

    def _load_tickers(self) -> list:
        if os.path.exists(TICKERS_FILE):
            try:
                with open(TICKERS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading tickers from {TICKERS_FILE}: {e}")
        tickers_list = NIFTY_50_TICKERS.copy()
        self._save_tickers(tickers_list)
        return tickers_list

    def _save_tickers(self, tickers_list: list):
        try:
            with open(TICKERS_FILE, 'w') as f:
                json.dump(tickers_list, f, indent=4)
        except Exception as e:
            print(f"Error saving tickers to {TICKERS_FILE}: {e}")

    def _load_state(self):
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, 'r') as f:
                    data = json.load(f)
                    # Convert old state to new nested format if needed
                    if data and not any(tf in data for tf in self.tracked_timeframes):
                        # Migrate
                        return {tf: data.copy() for tf in self.tracked_timeframes}
                    return data
            except Exception as e:
                print(f"Error loading state: {e}")
        return {tf: {} for tf in self.tracked_timeframes}

    def _load_strategy(self, strategy_name: str):
        key = strategy_name.lower()
        if key == "sma_crossover":
            from indicator.sample_strategy import SMACrossoverStrategy
            self.strategy_key = key
            return SMACrossoverStrategy()
        if key == "ema":
            from indicator.ema_indicator import EMAIndicator
            self.strategy_key = key
            return EMAIndicator()
        if key == "recon":
            from indicator.recon import RECON
            self.strategy_key = key
            return RECON()

        from indicator.ema_indicator import EMAIndicator
        self.strategy_key = "ema"
        return EMAIndicator()

    def _save_state(self):
        try:
            with open(STATE_FILE, 'w') as f:
                json.dump(self.state, f, indent=4)
        except Exception as e:
            print(f"Error saving state: {e}")

    def _get_next_poll_delay(self, tf: str) -> float:
        ist = timezone(timedelta(hours=5, minutes=30))
        now = datetime.now(ist)
        
        market_open_time = now.replace(hour=9, minute=15, second=0, microsecond=0)
        market_close_time = now.replace(hour=15, minute=30, second=0, microsecond=0)
        
        if now.weekday() >= 5:
            days_ahead = 7 - now.weekday()
            next_open = market_open_time + timedelta(days=days_ahead)
            delay = (next_open - now).total_seconds()
            print(f"Weekend. Market closed. Sleeping until Monday {next_open.strftime('%Y-%m-%d %H:%M:%S')} IST... (tf: {tf})")
            return delay
            
        if now < market_open_time:
            delay = (market_open_time - now).total_seconds()
            print(f"Market not open yet. Sleeping until {market_open_time.strftime('%H:%M:%S')} IST... (tf: {tf})")
            return delay
            
        if now >= market_close_time:
            days_ahead = 1
            if now.weekday() == 4:
                days_ahead = 3
            next_open = market_open_time + timedelta(days=days_ahead)
            delay = (next_open - now).total_seconds()
            print(f"Market closed. Sleeping until {next_open.strftime('%Y-%m-%d %H:%M:%S')} IST... (tf: {tf})")
            return delay
            
        interval_seconds = max(TIMEFRAME_SECONDS.get(tf, 300), 60)
        seconds_since_midnight = now.hour * 3600 + now.minute * 60 + now.second
        seconds_into_interval = seconds_since_midnight % interval_seconds
        seconds_until_next = interval_seconds - seconds_into_interval
        
        buffer = 5
        target_time = now + timedelta(seconds=seconds_until_next)
        print(f"Market Open. Next fetch scheduled for {target_time.strftime('%H:%M:%S')} IST (+{buffer}s buffer). (tf: {tf})")
        
        return seconds_until_next + buffer

    def set_websocket_broadcaster(self, broadcast_func):
        self.broadcast_func = broadcast_func

    def set_active_ticker(self, symbol: str):
        if symbol in self.tickers:
            self.active_ui_ticker = symbol

    def _prepare_history_payload(self, symbol: str):
        df = self.historical_data_map[self.active_ui_timeframe].get(symbol)
        if df is None or df.empty:
            return []
        history = df.reset_index()
        history['time'] = history['timestamp'].apply(lambda x: int(x.timestamp() * 1000))
        
        cols = ['time', 'open', 'high', 'low', 'close', 'volume']
        for col in ['ema7', 'ema25', 'ema99', 'ema200', 'pattern']:
            if col in history.columns:
                cols.append(col)
                
        chart_data = history[cols].copy()
        chart_data = chart_data.where(pd.notnull(chart_data), None)
        return chart_data.to_dict(orient='records')

    async def _fetch_and_process_ticker(self, symbol: str, tf: str, limit: int, semaphore: asyncio.Semaphore):
        async with semaphore:
            try:
                df = await self.data_feed.fetch_historical_data(symbol, tf, limit=limit)
                if df is not None and not df.empty:
                    df = self.strategy.generate_signals(df)
                    self.historical_data_map[tf][symbol] = df
                    self.missing_data[tf].discard(symbol)
                    
                    last = df.iloc[-1]
                    price = float(last['close'])
                    current_signal = int(last.get('signal', 0))
                    pattern = str(last.get('pattern', '')).lower()
                    timestamp = df.index[-1]

                    if pattern == 'hammer':
                        action_str = 'HAMMER'
                    elif pattern == 'shooting_star':
                        action_str = 'SHOOTING_STAR'
                    else:
                        action_str = "BUY" if current_signal == 1 else ("SELL" if current_signal == -1 else "NONE")

                    if tf not in self.state:
                        self.state[tf] = {}

                    self.state[tf][symbol] = {
                        "price": price,
                        "change_pct": float(((price - float(last['open'])) / float(last['open'])) * 100) if float(last['open']) else 0.0,
                        "signal": action_str,
                        "missing_data": False,
                        "last_updated": datetime.utcnow().isoformat()
                    }

                    if action_str != "NONE" and self.last_signal_time_map[tf].get(symbol) != timestamp:
                        self.last_signal_time_map[tf][symbol] = timestamp
                        if pattern == 'hammer':
                            emoji = "🔹"
                            msg_title = "Hammer Pattern Detected"
                        elif pattern == 'shooting_star':
                            emoji = "🔶"
                            msg_title = "Shooting Star Pattern Detected"
                        else:
                            emoji = "🟢" if action_str == "BUY" else "🔴"
                            msg_title = f"{action_str} Signal"

                        msg = f"{emoji} <b>{msg_title}</b>\nAsset: {symbol}\nPrice: ₹{price:.2f}\nStrategy: {self.strategy.name}\nTimeframe: {tf}"
                        self.notifier.send_message(msg)
                        # Broadcast signal globally (include symbol/timeframe) so clients can react
                        if self.broadcast_func:
                            await self.broadcast_func({
                                "type": "signal",
                                "data": {
                                    "symbol": symbol,
                                    "time": int(timestamp.timestamp() * 1000),
                                    "action": action_str,
                                    "price": price,
                                    "timeframe": tf,
                                    "pattern": pattern
                                }
                            })
                else:
                    self.missing_data[tf].add(symbol)
                    if tf not in self.state:
                        self.state[tf] = {}
                    self.state[tf][symbol] = {
                        "missing_data": True,
                        "signal": "NONE",
                        "price": None,
                        "change_pct": None,
                        "last_updated": datetime.utcnow().isoformat()
                    }
            except Exception as e:
                self.missing_data[tf].add(symbol)
                if tf not in self.state:
                    self.state[tf] = {}
                self.state[tf][symbol] = {
                    "missing_data": True,
                    "signal": "NONE",
                    "price": None,
                    "change_pct": None,
                    "last_updated": datetime.utcnow().isoformat()
                }
                print(f"Error processing {symbol} on {tf}: {e}")

    async def _update_all_tickers(self, tf: str, limit: int = 200):
        print(f"Fetching data for {len(self.tickers)} Nifty 50 tickers (tf: {tf})...")
        sem = asyncio.Semaphore(10) 
        tasks = [self._fetch_and_process_ticker(sym, tf, limit, sem) for sym in self.tickers]
        await asyncio.gather(*tasks)
        
        self._save_state()
        
        if self.broadcast_func:
            if tf == self.active_ui_timeframe:
                await self.broadcast_func({
                    "type": "state_map",
                    "data": self.state[tf]
                })
                
                active_df = self.historical_data_map[tf].get(self.active_ui_ticker)
                if active_df is not None and not active_df.empty:
                    last = active_df.iloc[-1]
                    timestamp = active_df.index[-1]
                    payload = {
                        "time": int(timestamp.timestamp() * 1000),
                        "open": float(last['open']),
                        "high": float(last['high']),
                        "low": float(last['low']),
                        "close": float(last['close']),
                        "volume": float(last['volume'])
                    }
                    
                    for col in ['ema7', 'ema25', 'ema99', 'ema200']:
                        if col in last:
                            payload[col] = float(last[col]) if pd.notnull(last[col]) else None

                    if 'pattern' in last:
                        payload['pattern'] = str(last['pattern']) if pd.notnull(last['pattern']) else ''
                            
                    await self.broadcast_func({
                        "type": "update",
                        "data": payload
                    })

    async def _loop_for_timeframe(self, tf: str):
        while self.is_running:
            poll_delay = self._get_next_poll_delay(tf)
            await asyncio.sleep(poll_delay)
            if not self.is_running:
                break
            try:
                limit = TIMEFRAME_LIMITS.get(tf, 200)
                await self._update_all_tickers(tf, limit=limit)
            except Exception as e:
                print(f"Error in {tf} loop: {e}")

    async def _refresh_single_ticker(self, symbol: str, tf: str, limit: int = 200):
        if tf not in self.tracked_timeframes:
            raise ValueError(f"Unsupported timeframe: {tf}")

        sem = asyncio.Semaphore(1)
        await self._fetch_and_process_ticker(symbol, tf, limit=limit, semaphore=sem)
        self._save_state()

        if self.broadcast_func and tf == self.active_ui_timeframe:
            await self.broadcast_func({
                "type": "state_map",
                "data": self.state[tf]
            })
            if symbol == self.active_ui_ticker:
                records = self._prepare_history_payload(self.active_ui_ticker)
                await self.broadcast_func({
                    "type": "history",
                    "data": records
                })

    async def initialize(self):
        print("Starting background data loader immediately...")
        asyncio.create_task(self._startup_loader())

    async def _startup_loader(self):
        for tf in self.tracked_timeframes:
            if not self.is_running:
                break
            print(f"Startup fetch: downloading {tf} data for saved tickers...")
            try:
                await self._update_all_tickers(tf, limit=TIMEFRAME_LIMITS.get(tf, 200))
            except Exception as e:
                print(f"Error fetching {tf} on startup: {e}")
            await asyncio.sleep(2)

    async def run(self):
        self.is_running = True
        await self.initialize()

        # Spawn loops only for the active update timeframes
        for tf in self.update_timeframes:
            asyncio.create_task(self._loop_for_timeframe(tf))

        # Keep main run loop alive
        while self.is_running:
            await asyncio.sleep(1)

    def stop(self):
        self.is_running = False
        asyncio.create_task(self.data_feed.close())

    async def change_timeframe(self, new_timeframe: str):
        if new_timeframe not in self.tracked_timeframes:
            print(f"Unsupported timeframe: {new_timeframe}")
            return
            
        print(f"UI changed timeframe to {new_timeframe}")
        self.active_ui_timeframe = new_timeframe
        
        if self.broadcast_func:
            # Send the new timeframe's state map
            if self.active_ui_timeframe in self.state:
                await self.broadcast_func({
                    "type": "state_map",
                    "data": self.state[self.active_ui_timeframe]
                })
            # Send history for active ticker
            records = self._prepare_history_payload(self.active_ui_ticker)
            await self.broadcast_func({
                "type": "history",
                "data": records
            })

    async def change_active_ticker(self, new_ticker: str):
        if new_ticker in self.tickers:
            self.set_active_ticker(new_ticker)
            if self.broadcast_func:
                records = self._prepare_history_payload(self.active_ui_ticker)
                await self.broadcast_func({
                    "type": "history",
                    "data": records
                })

    async def add_ticker(self, symbol: str):
        symbol = symbol.upper().strip()
        if symbol and symbol not in self.tickers:
            self.tickers.append(symbol)
            self.tickers.sort()
            self._save_tickers(self.tickers)
            print(f"Added new ticker: {symbol}")
            
            sem = asyncio.Semaphore(1)
            await self._fetch_and_process_ticker(symbol, self.active_ui_timeframe, limit=TIMEFRAME_LIMITS.get(self.active_ui_timeframe, 200), semaphore=sem)
            self._save_state()
            # Set the newly added ticker as active in the UI and broadcast updated state + history
            self.active_ui_ticker = symbol
            if self.broadcast_func:
                await self.broadcast_func({
                    "type": "state_map",
                    "data": self.state[self.active_ui_timeframe]
                })

                # Send history for the newly active ticker so frontends refresh chart immediately
                records = self._prepare_history_payload(self.active_ui_ticker)
                await self.broadcast_func({
                    "type": "history",
                    "data": records
                })
                
            async def fetch_others():
                for tf in self.tracked_timeframes:
                    if tf == self.active_ui_timeframe: continue
                    await asyncio.sleep(1)
                    await self._fetch_and_process_ticker(symbol, tf, limit=TIMEFRAME_LIMITS.get(tf, 200), semaphore=sem)
            asyncio.create_task(fetch_others())

