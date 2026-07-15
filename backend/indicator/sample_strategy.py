import pandas as pd
from .base import BaseStrategy

class SMACrossoverStrategy(BaseStrategy):
    def __init__(self, short_window: int = 10, long_window: int = 21):
        super().__init__()
        self.name = "SMA Crossover"
        self.short_window = short_window
        self.long_window = long_window

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        if len(df) < self.long_window:
            df['signal'] = 0
            return df

        # Calculate SMAs using pure pandas
        df[f'sma_{self.short_window}'] = df['close'].rolling(window=self.short_window).mean()
        df[f'sma_{self.long_window}'] = df['close'].rolling(window=self.long_window).mean()

        df['signal'] = 0

        # Crossover logic
        # 1 if short crosses above long
        # -1 if short crosses below long
        
        # We check the previous and current candle
        for i in range(1, len(df)):
            prev_short = df[f'sma_{self.short_window}'].iloc[i-1]
            prev_long = df[f'sma_{self.long_window}'].iloc[i-1]
            curr_short = df[f'sma_{self.short_window}'].iloc[i]
            curr_long = df[f'sma_{self.long_window}'].iloc[i]

            if pd.isna(prev_long) or pd.isna(curr_long):
                continue

            if prev_short <= prev_long and curr_short > curr_long:
                df.iloc[i, df.columns.get_loc('signal')] = 1
            elif prev_short >= prev_long and curr_short < curr_long:
                df.iloc[i, df.columns.get_loc('signal')] = -1

        return df
