import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import classification_report, accuracy_score
import xgboost as xgb
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
import joblib
import logging
from typing import Tuple, Dict, Any

logger = logging.getLogger(__name__)

class MLModelManager:
    def __init__(self):
        self.models = {}
        self.scalers = {}
    
    def prepare_target(self, data: pd.DataFrame, forward_periods: int = 1, threshold: float = 0.001) -> pd.DataFrame:
        """
        Create target variable for classification (price direction)
        """
        df = data.copy()
        df['future_return'] = df['close'].shift(-forward_periods) / df['close'] - 1
        
        # Create classification target: 1 for up, 0 for down
        df['target'] = np.where(df['future_return'] > threshold, 1, 0)
        
        return df.dropna()
    
    def train_random_forest(self, X: pd.DataFrame, y: pd.Series, symbol: str) -> Dict:
        """
        Train Random Forest classifier
        """
        try:
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Hyperparameter tuning
            param_grid = {
                'n_estimators': [100, 200],
                'max_depth': [10, 20, None],
                'min_samples_split': [2, 5],
                'min_samples_leaf': [1, 2]
            }
            
            rf = RandomForestClassifier(random_state=42)
            grid_search = GridSearchCV(rf, param_grid, cv=3, scoring='accuracy', n_jobs=-1)
            grid_search.fit(X_train, y_train)
            
            best_model = grid_search.best_estimator_
            
            # Evaluate
            y_pred = best_model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
            
            # Store model
            model_key = f"rf_{symbol}"
            self.models[model_key] = best_model
            
            logger.info(f"Random Forest trained for {symbol} - Accuracy: {accuracy:.4f}")
            
            return {
                "model_type": "RandomForest",
                "accuracy": accuracy,
                "best_params": grid_search.best_params_,
                "feature_importance": dict(zip(X.columns, best_model.feature_importances_))
            }
        except Exception as e:
            logger.error(f"Random Forest training failed: {e}")
            return {}
    
    def train_xgboost(self, X: pd.DataFrame, y: pd.Series, symbol: str) -> Dict:
        """
        Train XGBoost classifier
        """
        try:
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # XGBoost parameters
            params = {
                'objective': 'binary:logistic',
                'max_depth': 6,
                'learning_rate': 0.1,
                'n_estimators': 200,
                'subsample': 0.8,
                'colsample_bytree': 0.8,
                'random_state': 42
            }
            
            model = xgb.XGBClassifier(**params)
            model.fit(X_train, y_train)
            
            # Evaluate
            y_pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
            
            # Store model
            model_key = f"xgb_{symbol}"
            self.models[model_key] = model
            
            logger.info(f"XGBoost trained for {symbol} - Accuracy: {accuracy:.4f}")
            
            return {
                "model_type": "XGBoost",
                "accuracy": accuracy,
                "feature_importance": dict(zip(X.columns, model.feature_importances_))
            }
        except Exception as e:
            logger.error(f"XGBoost training failed: {e}")
            return {}
    
    def prepare_lstm_data(self, data: pd.DataFrame, sequence_length: int = 60) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare data for LSTM model
        """
        from sklearn.preprocessing import MinMaxScaler
        
        # Scale features
        scaler = MinMaxScaler()
        scaled_data = scaler.fit_transform(data.drop(['target'], axis=1))
        
        X, y = [], []
        for i in range(sequence_length, len(scaled_data)):
            X.append(scaled_data[i-sequence_length:i])
            y.append(data['target'].iloc[i])
        
        return np.array(X), np.array(y), scaler
    
    def train_lstm(self, X: pd.DataFrame, y: pd.Series, symbol: str, sequence_length: int = 60) -> Dict:
        """
        Train LSTM neural network
        """
        try:
            # Prepare LSTM data
            X_lstm, y_lstm, scaler = self.prepare_lstm_data(
                pd.concat([X, y], axis=1), sequence_length
            )
            
            # Split data
            split_idx = int(0.8 * len(X_lstm))
            X_train, X_test = X_lstm[:split_idx], X_lstm[split_idx:]
            y_train, y_test = y_lstm[:split_idx], y_lstm[split_idx:]
            
            # Build LSTM model
            model = Sequential([
                LSTM(50, return_sequences=True, input_shape=(X_train.shape[1], X_train.shape[2])),
                Dropout(0.2),
                LSTM(50, return_sequences=False),
                Dropout(0.2),
                Dense(25),
                Dense(1, activation='sigmoid')
            ])
            
            model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])
            
            # Train model
            history = model.fit(
                X_train, y_train,
                batch_size=32,
                epochs=50,
                validation_data=(X_test, y_test),
                verbose=0
            )
            
            # Evaluate
            _, accuracy = model.evaluate(X_test, y_test, verbose=0)
            
            # Store model and scaler
            model_key = f"lstm_{symbol}"
            scaler_key = f"scaler_{symbol}"
            self.models[model_key] = model
            self.scalers[scaler_key] = scaler
            
            logger.info(f"LSTM trained for {symbol} - Accuracy: {accuracy:.4f}")
            
            return {
                "model_type": "LSTM",
                "accuracy": accuracy,
                "training_history": history.history
            }
        except Exception as e:
            logger.error(f"LSTM training failed: {e}")
            return {}
    
    def predict(self, model_key: str, X: pd.DataFrame) -> Dict:
        """
        Make predictions using trained model
        """
        try:
            if model_key not in self.models:
                return {"prediction": None, "confidence": 0}
            
            model = self.models[model_key]
            
            if "lstm" in model_key:
                # Handle LSTM prediction
                scaler_key = model_key.replace("lstm", "scaler")
                if scaler_key not in self.scalers:
                    return {"prediction": None, "confidence": 0}
                
                scaler = self.scalers[scaler_key]
                scaled_X = scaler.transform(X)
                
                # Reshape for LSTM (assuming last 60 timesteps)
                if len(scaled_X) >= 60:
                    X_lstm = scaled_X[-60:].reshape(1, 60, -1)
                    prediction_prob = model.predict(X_lstm)[0][0]
                else:
                    return {"prediction": None, "confidence": 0}
            else:
                # Handle sklearn models
                prediction_prob = model.predict_proba(X.iloc[-1:])[:, 1][0]
            
            prediction = 1 if prediction_prob > 0.5 else 0
            confidence = max(prediction_prob, 1 - prediction_prob)
            
            return {
                "prediction": "BUY" if prediction == 1 else "SELL",
                "confidence": confidence,
                "probability": prediction_prob
            }
        except Exception as e:
            logger.error(f"Prediction failed for {model_key}: {e}")
            return {"prediction": None, "confidence": 0}
    
    def save_models(self, filepath: str):
        """
        Save all trained models
        """
        try:
            model_data = {
                "models": {},
                "scalers": self.scalers
            }
            
            # Save sklearn models
            for key, model in self.models.items():
                if not key.startswith("lstm"):
                    model_data["models"][key] = model
            
            joblib.dump(model_data, f"{filepath}/sklearn_models.pkl")
            
            # Save LSTM models separately
            for key, model in self.models.items():
                if key.startswith("lstm"):
                    model.save(f"{filepath}/{key}.h5")
            
            logger.info("Models saved successfully")
        except Exception as e:
            logger.error(f"Model saving failed: {e}")
    
    def load_models(self, filepath: str):
        """
        Load saved models
        """
        try:
            # Load sklearn models
            model_data = joblib.load(f"{filepath}/sklearn_models.pkl")
            self.models.update(model_data["models"])
            self.scalers = model_data["scalers"]
            
            # Load LSTM models
            import os
            for filename in os.listdir(filepath):
                if filename.endswith(".h5") and filename.startswith("lstm"):
                    model_key = filename.replace(".h5", "")
                    self.models[model_key] = tf.keras.models.load_model(f"{filepath}/{filename}")
            
            logger.info("Models loaded successfully")
        except Exception as e:
            logger.error(f"Model loading failed: {e}")