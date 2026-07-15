import asyncio
import ccxt.async_support as ccxt
import pandas as pd
import yfinance as yf

class DataFeed:
    def __init__(self, exchange_id: str = 'binance'):
        self.exchange_class = getattr(ccxt, exchange_id)
        self.exchange = self.exchange_class({
            'enableRateLimit': True,
        })

    def _map_tf_to_yf(self, timeframe: str) -> str:
        mapping = {
            '1m': '1m', '5m': '5m', '15m': '15m',
            '1h': '1h', '4h': '1h',
            '1d': '1d', '1w': '1wk'
        }
        return mapping.get(timeframe, timeframe)

    async def fetch_historical_data(self, symbol: str, timeframe: str, limit: int = 200) -> pd.DataFrame:
        """Fetch historical OHLCV data."""
        # Prefer yfinance for ticker-like symbols (stocks), but fallback to exchange (ccxt)
        try_yf_first = '/' not in symbol

        if try_yf_first:
            df = await self._fetch_yf_historical(symbol, timeframe, limit)
            if df is not None and not df.empty:
                return df

        try:
            ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            return df
        except Exception as e:
            print(f"Error fetching ccxt historical data: {e}")

        # Final attempt: try yfinance as a last resort
        try:
            df = await self._fetch_yf_historical(symbol, timeframe, limit)
            if df is not None and not df.empty:
                return df
        except Exception:
            pass

        return pd.DataFrame()

    async def _fetch_yf_historical(self, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
        try:
            yf_tf = self._map_tf_to_yf(timeframe)
            period = 'max'
            if yf_tf in ['1m', '5m', '15m']:
                period = '60d'
            elif yf_tf == '1h':
                period = '730d'

            df = await asyncio.to_thread(yf.download, symbol, interval=yf_tf, period=period, progress=False)
            
            if df.empty:
                return pd.DataFrame()

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel(1)
            
            df = df.rename(columns={
                'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close', 'Volume': 'volume'
            })
            df.index.name = 'timestamp'
            
            if df.index.tz is not None:
                df.index = df.index.tz_convert('UTC').tz_localize(None)

            if timeframe == '4h':
                df = df.resample('4h').agg({
                    'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
                }).dropna()

            return df.tail(limit)
        except Exception as e:
            print(f"Error fetching yfinance historical data: {e}")
            return pd.DataFrame()

    async def fetch_latest_candle(self, symbol: str, timeframe: str) -> dict:
        """Fetch the most recent candle."""
        try_yf_first = '/' not in symbol

        if try_yf_first:
            df = await self._fetch_yf_historical(symbol, timeframe, limit=2)
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                return {
                    'timestamp': df.index[-1],
                    'open': float(latest['open']),
                    'high': float(latest['high']),
                    'low': float(latest['low']),
                    'close': float(latest['close']),
                    'volume': float(latest['volume'])
                }

        try:
            ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=2)
            candle = ohlcv[-1]
            return {
                'timestamp': pd.to_datetime(candle[0], unit='ms'),
                'open': candle[1],
                'high': candle[2],
                'low': candle[3],
                'close': candle[4],
                'volume': candle[5]
            }
        except Exception as e:
            print(f"Error fetching latest candle from exchange: {e}")

        # Last resort: try yfinance
        try:
            df = await self._fetch_yf_historical(symbol, timeframe, limit=2)
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                return {
                    'timestamp': df.index[-1],
                    'open': float(latest['open']),
                    'high': float(latest['high']),
                    'low': float(latest['low']),
                    'close': float(latest['close']),
                    'volume': float(latest['volume'])
                }
        except Exception:
            pass

        return None

    async def close(self):
        await self.exchange.close()
