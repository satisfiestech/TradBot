from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Zerodha Kite API
    kite_api_key: str
    kite_api_secret: str
    kite_access_token: Optional[str] = None
    
    # Database
    database_url: str
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # Security
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Trading
    trading_mode: str = "paper"  # paper or live
    max_daily_loss: float = 10000
    capital_per_trade_percent: float = 2
    max_positions: int = 5
    
    # NSE Market Hours (IST)
    market_open_hour: int = 9
    market_open_minute: int = 15
    market_close_hour: int = 15
    market_close_minute: int = 30
    
    class Config:
        env_file = ".env"

settings = Settings()