from kiteconnect import KiteConnect
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class KiteService:
    def __init__(self):
        self.kite = KiteConnect(api_key=settings.kite_api_key)
        if settings.kite_access_token:
            self.kite.set_access_token(settings.kite_access_token)
    
    def get_login_url(self):
        return self.kite.login_url()
    
    def generate_session(self, request_token: str):
        try:
            data = self.kite.generate_session(request_token, api_secret=settings.kite_api_secret)
            self.kite.set_access_token(data["access_token"])
            return data
        except Exception as e:
            logger.error(f"Session generation failed: {e}")
            raise
    
    def get_profile(self):
        return self.kite.profile()
    
    def get_positions(self):
        return self.kite.positions()
    
    def get_holdings(self):
        return self.kite.holdings()
    
    def place_order(self, symbol: str, side: str, quantity: int, order_type: str = "MARKET", price: float = None):
        try:
            if settings.trading_mode == "paper":
                logger.info(f"PAPER TRADE: {side} {quantity} {symbol} at {price or 'MARKET'}")
                return {"order_id": f"paper_{symbol}_{side}_{quantity}"}
            
            order_params = {
                "exchange": "NSE",
                "tradingsymbol": symbol,
                "transaction_type": side,
                "quantity": quantity,
                "order_type": order_type,
                "product": "MIS"  # Intraday
            }
            
            if price and order_type == "LIMIT":
                order_params["price"] = price
                
            return self.kite.place_order(**order_params)
        except Exception as e:
            logger.error(f"Order placement failed: {e}")
            raise
    
    def modify_order(self, order_id: str, quantity: int = None, price: float = None):
        try:
            params = {}
            if quantity:
                params["quantity"] = quantity
            if price:
                params["price"] = price
            return self.kite.modify_order(order_id, **params)
        except Exception as e:
            logger.error(f"Order modification failed: {e}")
            raise
    
    def cancel_order(self, order_id: str):
        try:
            return self.kite.cancel_order(order_id)
        except Exception as e:
            logger.error(f"Order cancellation failed: {e}")
            raise
    
    def get_historical_data(self, instrument_token: int, from_date: str, to_date: str, interval: str):
        return self.kite.historical_data(instrument_token, from_date, to_date, interval)
    
    def get_quote(self, symbols: list):
        return self.kite.quote(symbols)
    
    def get_ltp(self, symbols: list):
        return self.kite.ltp(symbols)