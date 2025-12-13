from typing import Dict, List, Optional
import logging
from datetime import datetime, date
from sqlalchemy.orm import Session
from app.models.models import Trade, Portfolio
from app.core.config import settings

logger = logging.getLogger(__name__)

class RiskManager:
    def __init__(self, db: Session):
        self.db = db
        self.max_daily_loss = settings.max_daily_loss
        self.capital_per_trade_percent = settings.capital_per_trade_percent
        self.max_positions = settings.max_positions
    
    def get_daily_pnl(self) -> float:
        """
        Calculate today's PnL
        """
        today = date.today()
        trades = self.db.query(Trade).filter(
            Trade.entry_time >= today,
            Trade.status.in_(["CLOSED", "OPEN"])
        ).all()
        
        return sum(trade.pnl for trade in trades)
    
    def get_open_positions_count(self) -> int:
        """
        Get count of open positions
        """
        return self.db.query(Trade).filter(Trade.status == "OPEN").count()
    
    def calculate_position_size(self, price: float, total_capital: float) -> int:
        """
        Calculate position size based on risk management rules
        """
        trade_capital = total_capital * (self.capital_per_trade_percent / 100)
        return int(trade_capital / price)
    
    def check_daily_loss_limit(self) -> bool:
        """
        Check if daily loss limit is exceeded
        """
        daily_pnl = self.get_daily_pnl()
        if daily_pnl <= -self.max_daily_loss:
            logger.warning(f"Daily loss limit exceeded: {daily_pnl}")
            return False
        return True
    
    def check_max_positions(self) -> bool:
        """
        Check if maximum positions limit is reached
        """
        open_positions = self.get_open_positions_count()
        if open_positions >= self.max_positions:
            logger.warning(f"Maximum positions limit reached: {open_positions}")
            return False
        return True
    
    def validate_trade(self, signal: Dict, total_capital: float) -> Dict:
        """
        Validate if trade should be executed based on risk rules
        """
        validation_result = {
            "approved": True,
            "reasons": [],
            "position_size": 0
        }
        
        # Check daily loss limit
        if not self.check_daily_loss_limit():
            validation_result["approved"] = False
            validation_result["reasons"].append("Daily loss limit exceeded")
        
        # Check maximum positions
        if not self.check_max_positions():
            validation_result["approved"] = False
            validation_result["reasons"].append("Maximum positions limit reached")
        
        # Check signal confidence
        min_confidence = 0.6
        if signal.get("confidence", 0) < min_confidence:
            validation_result["approved"] = False
            validation_result["reasons"].append(f"Signal confidence too low: {signal.get('confidence', 0)}")
        
        # Calculate position size
        if validation_result["approved"]:
            price = signal.get("price", 0)
            if price > 0:
                validation_result["position_size"] = self.calculate_position_size(price, total_capital)
            else:
                validation_result["approved"] = False
                validation_result["reasons"].append("Invalid price")
        
        return validation_result
    
    def check_market_volatility(self, symbol: str, current_price: float, historical_data: List[float]) -> bool:
        """
        Check if market volatility is within acceptable limits
        """
        if len(historical_data) < 20:
            return True
        
        # Calculate volatility (standard deviation of returns)
        returns = [(historical_data[i] / historical_data[i-1] - 1) for i in range(1, len(historical_data))]
        volatility = np.std(returns)
        
        # Define volatility threshold (e.g., 5% daily volatility)
        volatility_threshold = 0.05
        
        if volatility > volatility_threshold:
            logger.warning(f"High volatility detected for {symbol}: {volatility:.4f}")
            return False
        
        return True
    
    def calculate_stop_loss(self, entry_price: float, side: str, atr: float = None) -> float:
        """
        Calculate stop loss price based on ATR or fixed percentage
        """
        stop_loss_percent = 0.02  # 2% stop loss
        
        if atr:
            # Use ATR-based stop loss (2x ATR)
            stop_loss_distance = 2 * atr
        else:
            # Use percentage-based stop loss
            stop_loss_distance = entry_price * stop_loss_percent
        
        if side == "BUY":
            return entry_price - stop_loss_distance
        else:  # SELL
            return entry_price + stop_loss_distance
    
    def calculate_take_profit(self, entry_price: float, side: str, risk_reward_ratio: float = 2.0) -> float:
        """
        Calculate take profit price based on risk-reward ratio
        """
        stop_loss_percent = 0.02
        take_profit_distance = entry_price * stop_loss_percent * risk_reward_ratio
        
        if side == "BUY":
            return entry_price + take_profit_distance
        else:  # SELL
            return entry_price - take_profit_distance
    
    def should_square_off_positions(self) -> bool:
        """
        Check if positions should be squared off (e.g., near market close)
        """
        now = datetime.now()
        market_close_time = now.replace(hour=15, minute=20, second=0, microsecond=0)  # 10 minutes before close
        
        return now >= market_close_time
    
    def get_portfolio_metrics(self) -> Dict:
        """
        Calculate portfolio risk metrics
        """
        trades = self.db.query(Trade).filter(Trade.status == "CLOSED").all()
        
        if not trades:
            return {}
        
        pnls = [trade.pnl for trade in trades]
        winning_trades = [pnl for pnl in pnls if pnl > 0]
        losing_trades = [pnl for pnl in pnls if pnl < 0]
        
        total_pnl = sum(pnls)
        win_rate = len(winning_trades) / len(trades) if trades else 0
        avg_win = sum(winning_trades) / len(winning_trades) if winning_trades else 0
        avg_loss = sum(losing_trades) / len(losing_trades) if losing_trades else 0
        
        # Calculate maximum drawdown
        cumulative_pnl = []
        running_total = 0
        for pnl in pnls:
            running_total += pnl
            cumulative_pnl.append(running_total)
        
        peak = cumulative_pnl[0]
        max_drawdown = 0
        for value in cumulative_pnl:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak if peak != 0 else 0
            max_drawdown = max(max_drawdown, drawdown)
        
        return {
            "total_trades": len(trades),
            "total_pnl": total_pnl,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": abs(avg_win / avg_loss) if avg_loss != 0 else 0,
            "max_drawdown": max_drawdown
        }