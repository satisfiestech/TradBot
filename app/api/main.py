from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import asyncio
import json
from typing import List, Dict
import logging

from app.core.database import get_db
from app.services.kite_service import KiteService
from app.services.risk_manager import RiskManager
from app.strategies.rule_based import StrategyManager
from app.ml.models import MLModelManager
from app.ml.features import FeatureEngineer
from app.models.models import Trade, Signal, Portfolio
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Trading Bot API", version="1.0.0")
security = HTTPBearer()

# Global instances
kite_service = KiteService()
strategy_manager = StrategyManager()
ml_manager = MLModelManager()
feature_engineer = FeatureEngineer()

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    
    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except:
                pass

manager = ConnectionManager()

@app.get("/")
async def root():
    return {"message": "Trading Bot API", "status": "running"}

@app.get("/auth/login-url")
async def get_login_url():
    """Get Zerodha login URL"""
    return {"login_url": kite_service.get_login_url()}

@app.post("/auth/session")
async def create_session(request_token: str):
    """Generate session using request token"""
    try:
        session_data = kite_service.generate_session(request_token)
        return {"message": "Session created successfully", "data": session_data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/profile")
async def get_profile():
    """Get user profile"""
    try:
        profile = kite_service.get_profile()
        return profile
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/positions")
async def get_positions():
    """Get current positions"""
    try:
        positions = kite_service.get_positions()
        return positions
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/orders")
async def place_order(
    symbol: str,
    side: str,
    quantity: int,
    order_type: str = "MARKET",
    price: float = None,
    db: Session = Depends(get_db)
):
    """Place a new order"""
    try:
        # Risk management check
        risk_manager = RiskManager(db)
        
        # Create mock signal for validation
        signal = {
            "signal": side,
            "confidence": 0.8,
            "price": price or 0,
            "strategy": "manual"
        }
        
        # Get total capital (mock value for now)
        total_capital = 100000
        
        validation = risk_manager.validate_trade(signal, total_capital)
        
        if not validation["approved"]:
            raise HTTPException(status_code=400, detail=f"Trade rejected: {', '.join(validation['reasons'])}")
        
        # Place order
        order_result = kite_service.place_order(symbol, side, quantity, order_type, price)
        
        # Save trade to database
        trade = Trade(
            symbol=symbol,
            side=side,
            quantity=quantity,
            entry_price=price or 0,
            strategy="manual",
            order_id=order_result.get("order_id"),
            trading_mode=settings.trading_mode
        )
        db.add(trade)
        db.commit()
        
        return {"message": "Order placed successfully", "order": order_result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/trades")
async def get_trades(db: Session = Depends(get_db)):
    """Get all trades"""
    trades = db.query(Trade).all()
    return trades

@app.get("/signals/{symbol}")
async def get_signals(symbol: str, db: Session = Depends(get_db)):
    """Get latest signals for a symbol"""
    try:
        # Get historical data (mock for now)
        # In production, this would fetch real data
        import pandas as pd
        import numpy as np
        
        # Generate mock data
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        data = pd.DataFrame({
            'open': np.random.randn(100).cumsum() + 100,
            'high': np.random.randn(100).cumsum() + 105,
            'low': np.random.randn(100).cumsum() + 95,
            'close': np.random.randn(100).cumsum() + 100,
            'volume': np.random.randint(1000, 10000, 100)
        }, index=dates)
        
        # Generate signals
        signals = strategy_manager.get_combined_signals(symbol, data)
        filtered_signals = strategy_manager.filter_signals(signals)
        
        return {"symbol": symbol, "signals": filtered_signals}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/ml/train/{symbol}")
async def train_ml_model(symbol: str, db: Session = Depends(get_db)):
    """Train ML model for a symbol"""
    try:
        # Mock training data
        import pandas as pd
        import numpy as np
        
        # Generate mock historical data
        dates = pd.date_range(start='2023-01-01', periods=1000, freq='D')
        data = pd.DataFrame({
            'open': np.random.randn(1000).cumsum() + 100,
            'high': np.random.randn(1000).cumsum() + 105,
            'low': np.random.randn(1000).cumsum() + 95,
            'close': np.random.randn(1000).cumsum() + 100,
            'volume': np.random.randint(1000, 10000, 1000)
        }, index=dates)
        
        # Feature engineering
        featured_data = feature_engineer.prepare_features(data)
        
        # Prepare target
        target_data = ml_manager.prepare_target(featured_data)
        
        # Split features and target
        feature_cols = feature_engineer.feature_columns
        X = target_data[feature_cols].dropna()
        y = target_data['target'].loc[X.index]
        
        # Train models
        rf_results = ml_manager.train_random_forest(X, y, symbol)
        xgb_results = ml_manager.train_xgboost(X, y, symbol)
        
        return {
            "message": f"Models trained for {symbol}",
            "random_forest": rf_results,
            "xgboost": xgb_results
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/ml/predict/{symbol}")
async def get_ml_prediction(symbol: str):
    """Get ML prediction for a symbol"""
    try:
        # Mock current data
        import pandas as pd
        import numpy as np
        
        current_data = pd.DataFrame({
            'open': [100],
            'high': [105],
            'low': [95],
            'close': [102],
            'volume': [5000]
        })
        
        # Feature engineering
        featured_data = feature_engineer.prepare_features(current_data)
        
        # Get predictions from all models
        predictions = {}
        for model_key in ml_manager.models.keys():
            if symbol in model_key:
                pred = ml_manager.predict(model_key, featured_data)
                model_type = model_key.split('_')[0]
                predictions[model_type] = pred
        
        return {"symbol": symbol, "predictions": predictions}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/portfolio/metrics")
async def get_portfolio_metrics(db: Session = Depends(get_db)):
    """Get portfolio performance metrics"""
    try:
        risk_manager = RiskManager(db)
        metrics = risk_manager.get_portfolio_metrics()
        return metrics
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await manager.connect(websocket)
    try:
        while True:
            # Send periodic updates
            await asyncio.sleep(5)
            
            # Mock real-time data
            update = {
                "type": "market_update",
                "timestamp": str(pd.Timestamp.now()),
                "data": {
                    "RELIANCE": {"price": 2500 + np.random.randn() * 10, "change": np.random.randn()},
                    "TCS": {"price": 3500 + np.random.randn() * 15, "change": np.random.randn()},
                    "INFY": {"price": 1500 + np.random.randn() * 8, "change": np.random.randn()}
                }
            }
            
            await manager.broadcast(update)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)