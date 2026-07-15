from abc import ABC, abstractmethod
import pandas as pd

class BaseStrategy(ABC):
    def __init__(self):
        self.name = "Base Strategy"

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Analyze the DataFrame and append signal columns.
        Must return the dataframe with an added 'signal' column.
        1 for Buy, -1 for Sell, 0 for Hold.
        """
        pass
