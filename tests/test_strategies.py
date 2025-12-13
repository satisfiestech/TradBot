import pytest
import pandas as pd
import numpy as np
from app.strategies.rule_based import MovingAverageCrossover, RSIVolumeStrategy, StrategyManager

class TestMovingAverageCrossover:
    def setup_method(self):
        self.strategy = MovingAverageCrossover(short_window=5, long_window=10)
    
    def test_generate_signals_buy(self):
        # Create uptrend data
        dates = pd.date_range('2024-01-01', periods=20, freq='D')
        data = pd.DataFrame({
            'open': range(100, 120),
            'high': range(105, 125),
            'low': range(95, 115),
            'close': range(100, 120),
            'volume': [1000] * 20
        }, index=dates)
        
        signal = self.strategy.generate_signals(data)
        
        assert signal['strategy'] == 'MA_Crossover'
        assert signal['confidence'] == 0.7
        assert 'MA_short' in signal['indicators']
        assert 'MA_long' in signal['indicators']
    
    def test_insufficient_data(self):
        # Test with insufficient data
        data = pd.DataFrame({
            'open': [100, 101],
            'high': [105, 106],
            'low': [95, 96],
            'close': [100, 101],
            'volume': [1000, 1100]
        })
        
        signal = self.strategy.generate_signals(data)
        assert signal['confidence'] == 0

class TestRSIVolumeStrategy:
    def setup_method(self):
        self.strategy = RSIVolumeStrategy()
    
    def test_rsi_calculation(self):
        # Test RSI calculation
        prices = pd.Series([100, 102, 101, 103, 105, 104, 106, 108, 107, 109])
        rsi = self.strategy.calculate_rsi(prices)
        
        # RSI should be between 0 and 100
        assert all(0 <= val <= 100 for val in rsi.dropna())
    
    def test_oversold_signal(self):
        # Create oversold condition
        dates = pd.date_range('2024-01-01', periods=50, freq='D')
        
        # Declining prices for oversold RSI
        close_prices = [100 - i * 0.5 for i in range(50)]
        volumes = [2000 if i > 40 else 1000 for i in range(50)]  # High volume at end
        
        data = pd.DataFrame({
            'open': close_prices,
            'high': [p + 2 for p in close_prices],
            'low': [p - 2 for p in close_prices],
            'close': close_prices,
            'volume': volumes
        }, index=dates)
        
        signal = self.strategy.generate_signals(data)
        
        assert signal['strategy'] == 'RSI_Volume'
        # Should generate buy signal in oversold condition with high volume

class TestStrategyManager:
    def setup_method(self):
        self.manager = StrategyManager()
    
    def test_get_combined_signals(self):
        # Create test data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        data = pd.DataFrame({
            'open': np.random.randn(100).cumsum() + 100,
            'high': np.random.randn(100).cumsum() + 105,
            'low': np.random.randn(100).cumsum() + 95,
            'close': np.random.randn(100).cumsum() + 100,
            'volume': np.random.randint(1000, 5000, 100)
        }, index=dates)
        
        signals = self.manager.get_combined_signals("TEST", data)
        
        # Should return list of signals
        assert isinstance(signals, list)
        
        # Each signal should have required fields
        for signal in signals:
            if signal['signal']:
                assert 'confidence' in signal
                assert 'strategy' in signal
                assert 'price' in signal
    
    def test_filter_signals(self):
        # Test signal filtering
        signals = [
            {'signal': 'BUY', 'confidence': 0.8, 'strategy': 'test1'},
            {'signal': 'SELL', 'confidence': 0.4, 'strategy': 'test2'},
            {'signal': 'BUY', 'confidence': 0.7, 'strategy': 'test3'}
        ]
        
        filtered = self.manager.filter_signals(signals, min_confidence=0.6)
        
        # Should only return signals with confidence >= 0.6
        assert len(filtered) == 2
        assert all(s['confidence'] >= 0.6 for s in filtered)