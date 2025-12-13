# NSE Automated Trading Bot

A production-grade automated equity trading bot for Indian stock markets (NSE) using Zerodha Kite API with AI/ML-based signal generation.

## 🚀 Features

### Core Trading Features
- **Multi-Strategy Trading**: Rule-based (MA Crossover, RSI+Volume) + AI/ML strategies
- **Risk Management**: Position sizing, stop-loss, daily loss limits, max drawdown control
- **Order Management**: Market, Limit, SL orders with auto square-off
- **Paper & Live Trading**: Safe testing environment before live deployment
- **Real-time Market Data**: WebSocket integration for live price feeds

### AI/ML Capabilities
- **Feature Engineering**: 50+ technical indicators and time-based features
- **Multiple Models**: Random Forest, XGBoost, LSTM neural networks
- **Backtesting Engine**: Comprehensive strategy testing with performance metrics
- **Model Management**: Training, evaluation, and drift detection

### Infrastructure
- **FastAPI Backend**: High-performance async API
- **PostgreSQL Database**: Reliable data storage
- **Redis Cache**: Fast data access and session management
- **Docker Deployment**: Containerized for easy deployment
- **WebSocket Support**: Real-time updates and monitoring

## 📋 System Requirements

- Python 3.11+
- PostgreSQL 13+
- Redis 6+
- Docker & Docker Compose (for containerized deployment)
- Zerodha Kite Connect API credentials

## 🛠 Installation

### 1. Clone Repository
```bash
git clone <repository-url>
cd TradingBot
```

### 2. Environment Setup
```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
# - Zerodha API keys
# - Database URLs
# - Security keys
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Database Setup
```bash
# Start PostgreSQL and Redis
# Create database 'tradingbot'

# Run migrations (if using Alembic)
alembic upgrade head
```

## 🚀 Quick Start

### Development Mode
```bash
# Start the API server
uvicorn app.api.main:app --reload --host 0.0.0.0 --port 8000

# Access API documentation
# http://localhost:8000/docs
```

### Docker Deployment
```bash
# Build and start all services
cd docker
docker-compose up -d

# View logs
docker-compose logs -f app
```

## 📊 API Endpoints

### Authentication
- `GET /auth/login-url` - Get Zerodha login URL
- `POST /auth/session` - Generate session with request token

### Trading
- `POST /orders` - Place new order
- `GET /positions` - Get current positions
- `GET /trades` - Get trade history

### Signals & ML
- `GET /signals/{symbol}` - Get trading signals
- `POST /ml/train/{symbol}` - Train ML model
- `GET /ml/predict/{symbol}` - Get ML predictions

### Monitoring
- `GET /portfolio/metrics` - Portfolio performance
- `WebSocket /ws` - Real-time updates

## 🧠 Trading Strategies

### Rule-Based Strategies

#### 1. Moving Average Crossover
```python
# Buy when short MA crosses above long MA
# Sell when short MA crosses below long MA
short_window = 20
long_window = 50
```

#### 2. RSI + Volume Confirmation
```python
# Buy: RSI < 30 + Volume > 1.5x average
# Sell: RSI > 70 + Volume > 1.5x average
rsi_oversold = 30
rsi_overbought = 70
```

### AI/ML Strategies

#### Features Used
- **Price Features**: OHLC, returns, price ranges
- **Technical Indicators**: RSI, MACD, Bollinger Bands, VWAP
- **Volume Indicators**: OBV, volume ratios
- **Time Features**: Hour, day of week, market session

#### Models
1. **Random Forest**: Ensemble method for robust predictions
2. **XGBoost**: Gradient boosting for high accuracy
3. **LSTM**: Neural network for time series patterns

## ⚠️ Risk Management

### Position Sizing
- Maximum 2% of capital per trade
- Maximum 5 open positions
- Daily loss limit: ₹10,000

### Stop Loss & Take Profit
- Stop Loss: 2% of entry price
- Take Profit: 4% of entry price (2:1 risk-reward)
- Auto square-off 10 minutes before market close

### Volatility Control
- Halt trading during high volatility periods
- Monitor ATR for position sizing adjustments

## 📈 Backtesting

```python
from app.services.backtesting import Backtester
from app.strategies.rule_based import MovingAverageCrossover

# Initialize backtester
backtester = Backtester(initial_capital=100000)

# Run backtest
strategy = MovingAverageCrossover()
results = backtester.run_backtest(historical_data, strategy, symbols)

# Performance metrics
print(f"Total Return: {results['total_return_pct']:.2f}%")
print(f"Win Rate: {results['win_rate_pct']:.2f}%")
print(f"Sharpe Ratio: {results['sharpe_ratio']:.2f}")
```

## 🔒 Security Features

- **API Key Encryption**: Secure storage of credentials
- **JWT Authentication**: Token-based API access
- **Rate Limiting**: Zerodha API compliance
- **Input Validation**: Prevent injection attacks
- **Audit Logging**: Complete trade audit trail

## 📊 Monitoring & Alerts

### Key Metrics
- Real-time PnL tracking
- Win rate and profit factor
- Maximum drawdown monitoring
- Daily/weekly performance reports

### Alerts
- Daily loss limit breached
- High volatility detected
- Model prediction confidence drops
- System errors and failures

## 🏗 System Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   FastAPI       │    │   PostgreSQL    │
│   (Optional)    │◄──►│   Backend       │◄──►│   Database      │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   Trading       │    │   Zerodha       │
                       │   Engine        │◄──►│   Kite API      │
                       └─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │   ML Models     │    │   Redis         │
                       │   & Strategies  │    │   Cache         │
                       └─────────────────┘    └─────────────────┘
```

## 🔧 Configuration

### Trading Configuration
```python
# app/core/config.py
TRADING_MODE = "paper"  # or "live"
MAX_DAILY_LOSS = 10000
CAPITAL_PER_TRADE_PERCENT = 2
MAX_POSITIONS = 5
```

### Model Configuration
```python
# ML model parameters
RF_N_ESTIMATORS = 200
XGB_MAX_DEPTH = 6
LSTM_SEQUENCE_LENGTH = 60
MIN_CONFIDENCE_THRESHOLD = 0.6
```

## 📝 Pros and Cons of AI-Based Trading

### ✅ Pros
1. **Pattern Recognition**: AI can identify complex market patterns
2. **Emotion-Free Trading**: Removes human psychological biases
3. **24/7 Monitoring**: Continuous market surveillance
4. **Backtesting**: Validate strategies on historical data
5. **Scalability**: Handle multiple symbols simultaneously
6. **Speed**: Execute trades in milliseconds
7. **Risk Management**: Systematic position sizing and stop-losses

### ❌ Cons
1. **Market Regime Changes**: Models may fail in new market conditions
2. **Overfitting Risk**: Models may not generalize to unseen data
3. **Technical Failures**: System outages can cause losses
4. **Regulatory Risk**: Algorithm trading regulations may change
5. **High Frequency Competition**: Competing against sophisticated HFT firms
6. **Data Quality**: Poor data can lead to bad decisions
7. **Model Drift**: Performance degrades over time without retraining

### 🎯 Best Practices
1. **Diversify Strategies**: Use multiple uncorrelated strategies
2. **Regular Retraining**: Update models with fresh data
3. **Paper Trading First**: Test thoroughly before live deployment
4. **Monitor Performance**: Track key metrics continuously
5. **Risk Controls**: Implement multiple layers of risk management
6. **Gradual Scaling**: Start small and scale up gradually

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## ⚠️ Disclaimer

This software is for educational and research purposes only. Trading in financial markets involves substantial risk of loss. The authors are not responsible for any financial losses incurred through the use of this software. Always consult with a qualified financial advisor before making investment decisions.

## 📞 Support

For support and questions:
- Create an issue on GitHub
- Check the documentation
- Review the API docs at `/docs` endpoint

---

**Happy Trading! 🚀📈**