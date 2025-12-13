import asyncio
import logging
from datetime import datetime, time
from typing import Dict, List
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.services.kite_service import KiteService
from app.services.risk_manager import RiskManager
from app.strategies.rule_based import StrategyManager
from app.ml.models import MLModelManager
from app.ml.features import FeatureEngineer
from app.models.models import Trade, Signal, MarketData
from app.core.config import settings

logger = logging.getLogger(__name__)

class TradingEngine:
    def __init__(self):
        self.kite_service = KiteService()
        self.strategy_manager = StrategyManager()
        self.ml_manager = MLModelManager()
        self.feature_engineer = FeatureEngineer()
        self.is_running = False
        self.symbols = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]  # NSE symbols
        
    def is_market_open(self) -> bool:
        """Check if NSE market is open"""
        now = datetime.now()
        current_time = now.time()
        
        # NSE trading hours: 9:15 AM to 3:30 PM IST
        market_open = time(9, 15)
        market_close = time(15, 30)
        
        # Check if it's a weekday and within trading hours
        is_weekday = now.weekday() < 5  # Monday = 0, Sunday = 6
        is_trading_hours = market_open <= current_time <= market_close
        
        return is_weekday and is_trading_hours
    
    async def fetch_market_data(self, symbol: str) -> Dict:
        """Fetch current market data for a symbol"""
        try:
            # Get current quote
            quote = self.kite_service.get_quote([f"NSE:{symbol}"])
            
            if f"NSE:{symbol}" in quote:
                data = quote[f"NSE:{symbol}"]
                return {
                    "symbol": symbol,
                    "price": data["last_price"],
                    "open": data["ohlc"]["open"],
                    "high": data["ohlc"]["high"],
                    "low": data["ohlc"]["low"],
                    "close": data["ohlc"]["close"],
                    "volume": data["volume"],
                    "timestamp": datetime.now()
                }
        except Exception as e:
            logger.error(f"Failed to fetch market data for {symbol}: {e}")
        
        return None
    
    async def store_market_data(self, market_data: Dict):
        """Store market data in database"""
        try:
            db = SessionLocal()
            
            data_entry = MarketData(
                symbol=market_data["symbol"],
                timestamp=market_data["timestamp"],
                open=market_data["open"],
                high=market_data["high"],
                low=market_data["low"],
                close=market_data["price"],
                volume=market_data["volume"],
                timeframe="1m"
            )
            
            db.add(data_entry)
            db.commit()
            db.close()
            
        except Exception as e:
            logger.error(f"Failed to store market data: {e}")
    
    async def generate_signals(self, symbol: str) -> List[Dict]:
        """Generate trading signals for a symbol"""
        try:
            db = SessionLocal()
            
            # Get historical data from database
            historical_data = db.query(MarketData).filter(
                MarketData.symbol == symbol,
                MarketData.timeframe == "1m"
            ).order_by(MarketData.timestamp.desc()).limit(100).all()
            
            if len(historical_data) < 50:
                logger.warning(f"Insufficient data for {symbol}")
                return []
            
            # Convert to DataFrame
            import pandas as pd
            df = pd.DataFrame([{
                "open": data.open,
                "high": data.high,
                "low": data.low,
                "close": data.close,
                "volume": data.volume,
                "timestamp": data.timestamp
            } for data in reversed(historical_data)])
            
            df.set_index("timestamp", inplace=True)
            
            # Generate rule-based signals
            rule_signals = self.strategy_manager.get_combined_signals(symbol, df)
            filtered_signals = self.strategy_manager.filter_signals(rule_signals)
            
            # Generate ML signals if models are available
            ml_signals = []
            try:
                # Prepare features
                featured_data = self.feature_engineer.prepare_features(df)
                
                # Get ML predictions
                for model_key in self.ml_manager.models.keys():
                    if symbol in model_key:
                        prediction = self.ml_manager.predict(model_key, featured_data)
                        if prediction["prediction"] and prediction["confidence"] > 0.7:
                            ml_signals.append({
                                "signal": prediction["prediction"],
                                "confidence": prediction["confidence"],
                                "strategy": f"ML_{model_key.split('_')[0]}",
                                "price": df["close"].iloc[-1]
                            })
            except Exception as e:
                logger.error(f"ML signal generation failed for {symbol}: {e}")
            
            # Combine all signals
            all_signals = filtered_signals + ml_signals
            
            # Store signals in database
            for signal in all_signals:
                signal_entry = Signal(
                    symbol=symbol,
                    signal_type=signal["signal"],
                    strategy=signal["strategy"],
                    confidence=signal["confidence"],
                    price=signal["price"]
                )
                db.add(signal_entry)
            
            db.commit()
            db.close()
            
            return all_signals
            
        except Exception as e:
            logger.error(f"Signal generation failed for {symbol}: {e}")
            return []
    
    async def execute_trade(self, signal: Dict, symbol: str):
        """Execute a trade based on signal"""
        try:
            db = SessionLocal()
            risk_manager = RiskManager(db)
            
            # Get current capital (mock for now)
            total_capital = 100000
            
            # Validate trade
            validation = risk_manager.validate_trade(signal, total_capital)
            
            if not validation["approved"]:
                logger.warning(f"Trade rejected for {symbol}: {', '.join(validation['reasons'])}")
                return
            
            # Calculate position size
            quantity = validation["position_size"]
            
            if quantity <= 0:
                logger.warning(f"Invalid position size for {symbol}")
                return
            
            # Place order
            order_result = self.kite_service.place_order(
                symbol=symbol,
                side=signal["signal"],
                quantity=quantity,
                order_type="MARKET"
            )
            
            # Store trade
            trade = Trade(
                symbol=symbol,
                side=signal["signal"],
                quantity=quantity,
                entry_price=signal["price"],
                strategy=signal["strategy"],
                order_id=order_result.get("order_id"),
                trading_mode=settings.trading_mode
            )
            
            db.add(trade)
            db.commit()
            db.close()
            
            logger.info(f"Trade executed: {signal['signal']} {quantity} {symbol} at {signal['price']}")
            
        except Exception as e:
            logger.error(f"Trade execution failed for {symbol}: {e}")
    
    async def check_exit_conditions(self):
        """Check exit conditions for open positions"""
        try:
            db = SessionLocal()
            risk_manager = RiskManager(db)
            
            # Get open positions
            open_trades = db.query(Trade).filter(Trade.status == "OPEN").all()
            
            for trade in open_trades:
                # Get current price
                current_data = await self.fetch_market_data(trade.symbol)
                if not current_data:
                    continue
                
                current_price = current_data["price"]
                
                # Calculate PnL
                if trade.side == "BUY":
                    pnl = (current_price - trade.entry_price) * trade.quantity
                else:
                    pnl = (trade.entry_price - current_price) * trade.quantity
                
                # Check stop loss (2% loss)
                stop_loss_pct = 0.02
                max_loss = trade.entry_price * trade.quantity * stop_loss_pct
                
                # Check take profit (4% gain)
                take_profit_pct = 0.04
                target_profit = trade.entry_price * trade.quantity * take_profit_pct
                
                should_exit = False
                exit_reason = ""
                
                if pnl <= -max_loss:
                    should_exit = True
                    exit_reason = "Stop Loss"
                elif pnl >= target_profit:
                    should_exit = True
                    exit_reason = "Take Profit"
                elif risk_manager.should_square_off_positions():
                    should_exit = True
                    exit_reason = "Market Close"
                
                if should_exit:
                    # Place exit order
                    exit_side = "SELL" if trade.side == "BUY" else "BUY"
                    
                    order_result = self.kite_service.place_order(
                        symbol=trade.symbol,
                        side=exit_side,
                        quantity=trade.quantity,
                        order_type="MARKET"
                    )
                    
                    # Update trade
                    trade.exit_price = current_price
                    trade.pnl = pnl
                    trade.status = "CLOSED"
                    trade.exit_time = datetime.now()
                    
                    db.commit()
                    
                    logger.info(f"Position closed: {trade.symbol} - {exit_reason} - PnL: {pnl:.2f}")
            
            db.close()
            
        except Exception as e:
            logger.error(f"Exit condition check failed: {e}")
    
    async def trading_loop(self):
        """Main trading loop"""
        logger.info("Trading engine started")
        
        while self.is_running:
            try:
                if not self.is_market_open():
                    logger.info("Market is closed, waiting...")
                    await asyncio.sleep(60)  # Check every minute
                    continue
                
                # Process each symbol
                for symbol in self.symbols:
                    # Fetch market data
                    market_data = await self.fetch_market_data(symbol)
                    if market_data:
                        await self.store_market_data(market_data)
                    
                    # Generate signals
                    signals = await self.generate_signals(symbol)
                    
                    # Execute trades based on signals
                    for signal in signals:
                        await self.execute_trade(signal, symbol)
                
                # Check exit conditions for open positions
                await self.check_exit_conditions()
                
                # Wait before next iteration
                await asyncio.sleep(30)  # Run every 30 seconds
                
            except Exception as e:
                logger.error(f"Trading loop error: {e}")
                await asyncio.sleep(60)
    
    async def start(self):
        """Start the trading engine"""
        self.is_running = True
        await self.trading_loop()
    
    def stop(self):
        """Stop the trading engine"""
        self.is_running = False
        logger.info("Trading engine stopped")