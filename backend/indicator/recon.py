import pandas as pd
import numpy as np
from .base import BaseStrategy


class RECON(BaseStrategy):
    """Detect simple candlestick patterns: Hammer and Shooting Star.

    Adds two columns to the dataframe:
    - 'pattern': one of 'hammer', 'shooting_star', or ''
    - 'signal': 1 for hammer (bullish), -1 for shooting star (bearish), 0 otherwise
    """

    def __init__(self):
        super().__init__()
        self.name = "RECON"

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        # Ensure required columns exist
        required = {'open', 'high', 'low', 'close'}
        if not required.issubset(set(df.columns)):
            df['pattern'] = ''
            df['signal'] = 0
            return df

        o = df['open'].astype(float)
        h = df['high'].astype(float)
        l = df['low'].astype(float)
        c = df['close'].astype(float)

        body = (c - o).abs()
        upper_shadow = h - np.maximum(o, c)
        lower_shadow = np.minimum(o, c) - l
        candle_range = h - l

        # Avoid division by zero
        small = 1e-8
        body_frac = body / (candle_range + small)

        # Heuristics for patterns
        is_small_body = body_frac <= 0.35

        hammer_cond = (
            lower_shadow >= 2 * body
        ) & (upper_shadow <= body * 0.25) & is_small_body

        shooting_star_cond = (
            upper_shadow >= 2 * body
        ) & (lower_shadow <= body * 0.25) & is_small_body

        # Prepare output columns
        df['pattern'] = ''
        df['signal'] = 0

        df.loc[hammer_cond, 'pattern'] = 'hammer'
        df.loc[hammer_cond, 'signal'] = 1

        df.loc[shooting_star_cond, 'pattern'] = 'shooting_star'
        df.loc[shooting_star_cond, 'signal'] = -1

        return df
