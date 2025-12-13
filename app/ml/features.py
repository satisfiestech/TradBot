import pandas as pd
import numpy as np
import ta
from typing import Dict, List

class FeatureEngineer:
    def __init__(self):
        self.feature_columns = []
    
    def create_technical_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Create comprehensive technical analysis features
        """
        df = data.copy()
        
        # Price-based features
        df['returns'] = df['close'].pct_change()
        df['log_returns'] = np.log(df['close'] / df['close'].shift(1))
        df['price_change'] = df['close'] - df['open']
        df['price_range'] = df['high'] - df['low']
        df['body_size'] = abs(df['close'] - df['open'])
        df['upper_shadow'] = df['high'] - np.maximum(df['open'], df['close'])
        df['lower_shadow'] = np.minimum(df['open'], df['close']) - df['low']
        
        # Moving averages
        for period in [5, 10, 20, 50]:
            df[f'sma_{period}'] = ta.trend.sma_indicator(df['close'], window=period)
            df[f'ema_{period}'] = ta.trend.ema_indicator(df['close'], window=period)
            df[f'price_to_sma_{period}'] = df['close'] / df[f'sma_{period}']
        
        # Momentum indicators
        df['rsi'] = ta.momentum.rsi(df['close'], window=14)
        df['stoch_k'] = ta.momentum.stoch(df['high'], df['low'], df['close'])
        df['stoch_d'] = ta.momentum.stoch_signal(df['high'], df['low'], df['close'])
        df['williams_r'] = ta.momentum.williams_r(df['high'], df['low'], df['close'])
        
        # MACD
        df['macd'] = ta.trend.macd(df['close'])
        df['macd_signal'] = ta.trend.macd_signal(df['close'])
        df['macd_histogram'] = ta.trend.macd_diff(df['close'])
        
        # Bollinger Bands
        df['bb_upper'] = ta.volatility.bollinger_hband(df['close'])
        df['bb_middle'] = ta.volatility.bollinger_mavg(df['close'])
        df['bb_lower'] = ta.volatility.bollinger_lband(df['close'])
        df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_middle']
        df['bb_position'] = (df['close'] - df['bb_lower']) / (df['bb_upper'] - df['bb_lower'])
        
        # Volume indicators
        df['volume_sma'] = ta.volume.volume_sma(df['close'], df['volume'])
        df['volume_ratio'] = df['volume'] / df['volume_sma']
        df['obv'] = ta.volume.on_balance_volume(df['close'], df['volume'])
        df['vwap'] = ta.volume.volume_weighted_average_price(df['high'], df['low'], df['close'], df['volume'])
        df['price_to_vwap'] = df['close'] / df['vwap']
        
        # Volatility indicators
        df['atr'] = ta.volatility.average_true_range(df['high'], df['low'], df['close'])
        df['volatility'] = df['returns'].rolling(window=20).std()
        
        # Trend indicators
        df['adx'] = ta.trend.adx(df['high'], df['low'], df['close'])
        df['cci'] = ta.trend.cci(df['high'], df['low'], df['close'])
        
        return df
    
    def create_time_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Create time-based features
        """
        df = data.copy()
        df['hour'] = df.index.hour
        df['minute'] = df.index.minute
        df['day_of_week'] = df.index.dayofweek
        df['is_market_open'] = ((df['hour'] == 9) & (df['minute'] >= 15)) | \
                              ((df['hour'] > 9) & (df['hour'] < 15)) | \
                              ((df['hour'] == 15) & (df['minute'] <= 30))
        return df
    
    def create_lag_features(self, data: pd.DataFrame, columns: List[str], lags: List[int]) -> pd.DataFrame:
        """
        Create lagged features for time series
        """
        df = data.copy()
        for col in columns:
            for lag in lags:
                df[f'{col}_lag_{lag}'] = df[col].shift(lag)
        return df
    
    def create_rolling_features(self, data: pd.DataFrame, columns: List[str], windows: List[int]) -> pd.DataFrame:
        """
        Create rolling statistical features
        """
        df = data.copy()
        for col in columns:
            for window in windows:
                df[f'{col}_mean_{window}'] = df[col].rolling(window=window).mean()
                df[f'{col}_std_{window}'] = df[col].rolling(window=window).std()
                df[f'{col}_min_{window}'] = df[col].rolling(window=window).min()
                df[f'{col}_max_{window}'] = df[col].rolling(window=window).max()
        return df
    
    def prepare_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Main feature preparation pipeline
        """
        # Create all features
        df = self.create_technical_features(data)
        df = self.create_time_features(df)
        
        # Create lag features for key indicators
        lag_columns = ['returns', 'rsi', 'macd', 'volume_ratio']
        df = self.create_lag_features(df, lag_columns, [1, 2, 3, 5])
        
        # Create rolling features
        rolling_columns = ['returns', 'volatility']
        df = self.create_rolling_features(df, rolling_columns, [5, 10, 20])
        
        # Store feature columns (excluding OHLCV and target)
        exclude_cols = ['open', 'high', 'low', 'close', 'volume', 'target']
        self.feature_columns = [col for col in df.columns if col not in exclude_cols]
        
        return df
    
    def get_feature_importance(self, model, feature_names: List[str]) -> Dict:
        """
        Get feature importance from trained model
        """
        if hasattr(model, 'feature_importances_'):
            importance = model.feature_importances_
        elif hasattr(model, 'coef_'):
            importance = abs(model.coef_[0])
        else:
            return {}
        
        return dict(zip(feature_names, importance))