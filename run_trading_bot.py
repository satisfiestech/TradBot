#!/usr/bin/env python3
"""
NSE Automated Trading Bot
Main entry point for running the trading bot
"""

import asyncio
import logging
import signal
import sys
from datetime import datetime

from app.services.trading_engine import TradingEngine
from app.core.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/trading_bot.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class TradingBotRunner:
    def __init__(self):
        self.trading_engine = TradingEngine()
        self.running = False
    
    async def start(self):
        """Start the trading bot"""
        logger.info("=" * 50)
        logger.info("NSE Automated Trading Bot Starting...")
        logger.info(f"Trading Mode: {settings.trading_mode.upper()}")
        logger.info(f"Max Daily Loss: ₹{settings.max_daily_loss:,}")
        logger.info(f"Capital per Trade: {settings.capital_per_trade_percent}%")
        logger.info(f"Max Positions: {settings.max_positions}")
        logger.info("=" * 50)
        
        self.running = True
        
        try:
            # Start the trading engine
            await self.trading_engine.start()
        except KeyboardInterrupt:
            logger.info("Received interrupt signal, shutting down...")
        except Exception as e:
            logger.error(f"Trading bot error: {e}")
        finally:
            await self.stop()
    
    async def stop(self):
        """Stop the trading bot gracefully"""
        if self.running:
            logger.info("Stopping trading bot...")
            self.trading_engine.stop()
            self.running = False
            logger.info("Trading bot stopped successfully")
    
    def signal_handler(self, signum, frame):
        """Handle system signals for graceful shutdown"""
        logger.info(f"Received signal {signum}, initiating shutdown...")
        asyncio.create_task(self.stop())

async def main():
    """Main function"""
    # Create logs directory if it doesn't exist
    import os
    os.makedirs('logs', exist_ok=True)
    os.makedirs('models', exist_ok=True)
    
    # Initialize trading bot
    bot = TradingBotRunner()
    
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, bot.signal_handler)
    signal.signal(signal.SIGTERM, bot.signal_handler)
    
    # Start the bot
    await bot.start()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Trading bot interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)