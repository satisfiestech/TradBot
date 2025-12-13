import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class MovingAverageCrossover:
    def __init__(self, short_window: int = 20, long_window: int = 50):
        self.short_window = short_window
        self.long_window = long_window
        self.name = "MA_Crossover"
    
    def generate_signals(self, data: pd.DataFrame) -> Dict:
        """
        Generate buy/sell signals based on moving average crossover
        """
        try:
            data['MA_short'] = data['close'].rolling(window=self.short_window).mean()
            data['MA_long'] = data['close'].rolling(window=self.long_window).mean()
            
            # Generate signals
            data['signal'] = 0
            data['signal'][self.short_window:] = np.where(
                data['MA_short'][self.short_window:] > data['MA_long'][self.short_window:], 1, 0
            )
            data['positions'] = data['signal'].diff()
            
            current_signal = data['signal'].iloc[-1]
            position_change = data['positions'].iloc[-1]
            
            signal_type = None
            if position_change == 1:
                signal_type = "BUY"
            elif position_change == -1:
                signal_type = "SELL"
            
            return {
                "signal": signal_type,
                "confidence": 0.7,
                "strategy": self.name,
                "price": data['close'].iloc[-1],
                "indicators": {
                    "MA_short": data['MA_short'].iloc[-1],
                    "MA_long": data['MA_long'].iloc[-1]
                }
            }
        except Exception as e:
            logger.error(f"MA Crossover signal generation failed: {e}")
            return {"signal": None, "confidence": 0}

class RSIVolumeStrategy:
    def __init__(self, rsi_period: int = 14, rsi_oversold: int = 30, rsi_overbought: int = 70):
        self.rsi_period = rsi_period
        self.rsi_oversold = rsi_oversold
        self.rsi_overbought = rsi_overbought
        self.name = "RSI_Volume"
    
    def calculate_rsi(self, prices: pd.Series) -> pd.Series:
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=self.rsi_period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    def generate_signals(self, data: pd.DataFrame) -> Dict:
        """
        Generate signals based on RSI and volume confirmation
        """
        try:
            data['RSI'] = self.calculate_rsi(data['close'])
            data['volume_ma'] = data['volume'].rolling(window=20).mean()
            data['volume_ratio'] = data['volume'] / data['volume_ma']
            
            current_rsi = data['RSI'].iloc[-1]
            current_volume_ratio = data['volume_ratio'].iloc[-1]
            current_price = data['close'].iloc[-1]
            
            signal_type = None
            confidence = 0
            
            # Buy signal: RSI oversold + high volume
            if current_rsi < self.rsi_oversold and current_volume_ratio > 1.5:
                signal_type = "BUY"
                confidence = min(0.9, (self.rsi_oversold - current_rsi) / 10 + current_volume_ratio / 3)
            
            # Sell signal: RSI overbought + high volume
            elif current_rsi > self.rsi_overbought and current_volume_ratio > 1.5:
                signal_type = "SELL"
                confidence = min(0.9, (current_rsi - self.rsi_overbought) / 10 + current_volume_ratio / 3)
            
            return {
                "signal": signal_type,
                "confidence": confidence,
                "strategy": self.name,
                "price": current_price,
                "indicators": {
                    "RSI": current_rsi,
                    "volume_ratio": current_volume_ratio
                }
            }
        except Exception as e:
            logger.error(f"RSI Volume signal generation failed: {e}")
            return {"signal": None, "confidence": 0}

class StrategyManager:
    def __init__(self):
        self.strategies = {
            "ma_crossover": MovingAverageCrossover(),
            "rsi_volume": RSIVolumeStrategy()
        }
    
    def get_combined_signals(self, symbol: str, data: pd.DataFrame) -> List[Dict]:
        """
        Get signals from all strategies and combine them
        """
        signals = []
        for strategy_name, strategy in self.strategies.items():
            signal = strategy.generate_signals(data.copy())
            if signal["signal"]:
                signals.append(signal)
        
        return signals
    
    def filter_signals(self, signals: List[Dict], min_confidence: float = 0.6) -> List[Dict]:
        """
        Filter signals based on minimum confidence threshold
        """
        return [signal for signal in signals if signal["confidence"] >= min_confidence]