import pandas as pd
from .base import BaseStrategy

class EMAIndicator(BaseStrategy):
    def __init__(self):
        super().__init__()
        self.name = "EMA Indicator"

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df
            
        df = df.copy()
        
        # Calculate EMAs for the chart
        df['ema7'] = df['close'].ewm(span=7, adjust=False).mean()
        df['ema25'] = df['close'].ewm(span=25, adjust=False).mean()
        df['ema99'] = df['close'].ewm(span=99, adjust=False).mean()
        df['ema200'] = df['close'].ewm(span=200, adjust=False).mean()
        
        # Generate basic crossover signals using EMA7 and EMA25
        df['signal'] = 0
        df['prev_ema7'] = df['ema7'].shift(1)
        df['prev_ema25'] = df['ema25'].shift(1)
        
        buy_cond = (df['ema7'] > df['ema25']) & (df['prev_ema7'] <= df['prev_ema25'])
        sell_cond = (df['ema7'] < df['ema25']) & (df['prev_ema7'] >= df['prev_ema25'])
        
        df.loc[buy_cond, 'signal'] = 1
        df.loc[sell_cond, 'signal'] = -1
        
        df.drop(columns=['prev_ema7', 'prev_ema25'], inplace=True)
        
        return df
