import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class Backtester:
    def __init__(self, initial_capital: float = 100000):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.positions = {}
        self.trades = []
        self.equity_curve = []
        
    def reset(self):
        """Reset backtester state"""
        self.capital = self.initial_capital
        self.positions = {}
        self.trades = []
        self.equity_curve = []
    
    def execute_trade(self, timestamp: datetime, symbol: str, side: str, quantity: int, price: float, strategy: str):
        """Execute a trade in the backtest"""
        trade_value = quantity * price
        
        if side == "BUY":
            if self.capital >= trade_value:
                self.capital -= trade_value
                if symbol in self.positions:
                    # Add to existing position
                    old_qty = self.positions[symbol]["quantity"]
                    old_price = self.positions[symbol]["avg_price"]
                    new_qty = old_qty + quantity
                    new_avg_price = ((old_qty * old_price) + (quantity * price)) / new_qty
                    self.positions[symbol] = {
                        "quantity": new_qty,
                        "avg_price": new_avg_price,
                        "side": "LONG"
                    }
                else:
                    self.positions[symbol] = {
                        "quantity": quantity,
                        "avg_price": price,
                        "side": "LONG"
                    }
                
                self.trades.append({
                    "timestamp": timestamp,
                    "symbol": symbol,
                    "side": side,
                    "quantity": quantity,
                    "price": price,
                    "strategy": strategy,
                    "type": "ENTRY"
                })
        
        elif side == "SELL":
            if symbol in self.positions and self.positions[symbol]["quantity"] >= quantity:
                # Close position
                avg_price = self.positions[symbol]["avg_price"]
                pnl = (price - avg_price) * quantity
                self.capital += trade_value
                
                self.positions[symbol]["quantity"] -= quantity
                if self.positions[symbol]["quantity"] == 0:
                    del self.positions[symbol]
                
                self.trades.append({
                    "timestamp": timestamp,
                    "symbol": symbol,
                    "side": side,
                    "quantity": quantity,
                    "price": price,
                    "strategy": strategy,
                    "type": "EXIT",
                    "pnl": pnl
                })
    
    def update_equity_curve(self, timestamp: datetime, market_data: Dict[str, float]):
        """Update equity curve with current market prices"""
        portfolio_value = self.capital
        
        # Add unrealized PnL from open positions
        for symbol, position in self.positions.items():
            if symbol in market_data:
                current_price = market_data[symbol]
                unrealized_pnl = (current_price - position["avg_price"]) * position["quantity"]
                portfolio_value += unrealized_pnl
        
        self.equity_curve.append({
            "timestamp": timestamp,
            "portfolio_value": portfolio_value,
            "cash": self.capital,
            "unrealized_pnl": portfolio_value - self.capital
        })
    
    def run_backtest(self, data: pd.DataFrame, strategy, symbols: List[str]) -> Dict:
        """Run backtest on historical data"""
        self.reset()
        
        for idx, row in data.iterrows():
            timestamp = idx
            
            # Update equity curve
            market_prices = {symbol: row[f"{symbol}_close"] for symbol in symbols if f"{symbol}_close" in row}
            self.update_equity_curve(timestamp, market_prices)
            
            # Generate signals for each symbol
            for symbol in symbols:
                symbol_data = data[[col for col in data.columns if col.startswith(symbol)]].iloc[:idx+1]
                if len(symbol_data) < 50:  # Need minimum data for indicators
                    continue
                
                # Rename columns for strategy (remove symbol prefix)
                symbol_data.columns = [col.replace(f"{symbol}_", "") for col in symbol_data.columns]
                
                # Generate signal
                signal = strategy.generate_signals(symbol_data)
                
                if signal["signal"] and signal["confidence"] > 0.6:
                    current_price = row[f"{symbol}_close"]
                    
                    if signal["signal"] == "BUY" and symbol not in self.positions:
                        # Calculate position size (2% of capital)
                        position_value = self.capital * 0.02
                        quantity = int(position_value / current_price)
                        if quantity > 0:
                            self.execute_trade(timestamp, symbol, "BUY", quantity, current_price, strategy.name)
                    
                    elif signal["signal"] == "SELL" and symbol in self.positions:
                        quantity = self.positions[symbol]["quantity"]
                        self.execute_trade(timestamp, symbol, "SELL", quantity, current_price, strategy.name)
        
        return self.calculate_performance_metrics()
    
    def calculate_performance_metrics(self) -> Dict:
        """Calculate comprehensive performance metrics"""
        if not self.equity_curve:
            return {}
        
        # Convert equity curve to DataFrame
        equity_df = pd.DataFrame(self.equity_curve)
        equity_df.set_index("timestamp", inplace=True)
        
        # Calculate returns
        equity_df["returns"] = equity_df["portfolio_value"].pct_change()
        
        # Basic metrics
        total_return = (equity_df["portfolio_value"].iloc[-1] / self.initial_capital - 1) * 100
        
        # Trade-based metrics
        closed_trades = [trade for trade in self.trades if trade.get("pnl") is not None]
        
        if closed_trades:
            pnls = [trade["pnl"] for trade in closed_trades]
            winning_trades = [pnl for pnl in pnls if pnl > 0]
            losing_trades = [pnl for pnl in pnls if pnl < 0]
            
            win_rate = len(winning_trades) / len(closed_trades) * 100
            avg_win = np.mean(winning_trades) if winning_trades else 0
            avg_loss = np.mean(losing_trades) if losing_trades else 0
            profit_factor = abs(sum(winning_trades) / sum(losing_trades)) if losing_trades else float('inf')
        else:
            win_rate = avg_win = avg_loss = profit_factor = 0
        
        # Risk metrics
        returns = equity_df["returns"].dropna()
        if len(returns) > 0:
            volatility = returns.std() * np.sqrt(252) * 100  # Annualized
            sharpe_ratio = (returns.mean() * 252) / (returns.std() * np.sqrt(252)) if returns.std() != 0 else 0
            
            # Maximum drawdown
            rolling_max = equity_df["portfolio_value"].expanding().max()
            drawdown = (equity_df["portfolio_value"] - rolling_max) / rolling_max
            max_drawdown = drawdown.min() * 100
        else:
            volatility = sharpe_ratio = max_drawdown = 0
        
        return {
            "initial_capital": self.initial_capital,
            "final_capital": equity_df["portfolio_value"].iloc[-1],
            "total_return_pct": total_return,
            "total_trades": len(closed_trades),
            "winning_trades": len(winning_trades) if closed_trades else 0,
            "losing_trades": len(losing_trades) if closed_trades else 0,
            "win_rate_pct": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "max_drawdown_pct": max_drawdown,
            "volatility_pct": volatility,
            "sharpe_ratio": sharpe_ratio,
            "equity_curve": equity_df.to_dict("records"),
            "trades": self.trades
        }
    
    def plot_results(self, results: Dict):
        """Plot backtest results (requires matplotlib)"""
        try:
            import matplotlib.pyplot as plt
            
            equity_curve = pd.DataFrame(results["equity_curve"])
            
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
            
            # Equity curve
            ax1.plot(equity_curve.index, equity_curve["portfolio_value"])
            ax1.set_title("Portfolio Value Over Time")
            ax1.set_ylabel("Portfolio Value")
            ax1.grid(True)
            
            # Drawdown
            rolling_max = equity_curve["portfolio_value"].expanding().max()
            drawdown = (equity_curve["portfolio_value"] - rolling_max) / rolling_max * 100
            ax2.fill_between(drawdown.index, drawdown, 0, alpha=0.3, color='red')
            ax2.set_title("Drawdown")
            ax2.set_ylabel("Drawdown %")
            ax2.set_xlabel("Time")
            ax2.grid(True)
            
            plt.tight_layout()
            plt.show()
            
        except ImportError:
            logger.warning("Matplotlib not available for plotting")
    
    def compare_strategies(self, data: pd.DataFrame, strategies: List, symbols: List[str]) -> Dict:
        """Compare multiple strategies"""
        results = {}
        
        for strategy in strategies:
            logger.info(f"Backtesting strategy: {strategy.name}")
            strategy_results = self.run_backtest(data, strategy, symbols)
            results[strategy.name] = strategy_results
        
        # Create comparison summary
        comparison = pd.DataFrame({
            name: {
                "Total Return %": results[name]["total_return_pct"],
                "Win Rate %": results[name]["win_rate_pct"],
                "Max Drawdown %": results[name]["max_drawdown_pct"],
                "Sharpe Ratio": results[name]["sharpe_ratio"],
                "Total Trades": results[name]["total_trades"]
            }
            for name in results.keys()
        }).T
        
        return {
            "individual_results": results,
            "comparison": comparison.to_dict()
        }