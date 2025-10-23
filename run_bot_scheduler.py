"""
Bot Scheduler - Tự động chạy trading bot mỗi 5 phút
"""

import time
import subprocess
import logging
from datetime import datetime
import sys

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scheduler.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def run_bot():
    """Chạy bot một lần"""
    logger.info("="*60)
    logger.info(f"Starting bot cycle at {datetime.now()}")
    logger.info("="*60)
    
    try:
        # Chạy bot.py với --once flag
        result = subprocess.run(
            [sys.executable, "bot.py", "--once"],
            capture_output=True,
            text=True,
            timeout=300  # Timeout 5 phút
        )
        
        # Log output
        if result.stdout:
            logger.info(f"Bot output:\n{result.stdout}")
        
        if result.stderr:
            logger.error(f"Bot errors:\n{result.stderr}")
        
        if result.returncode == 0:
            logger.info("✓ Bot cycle completed successfully")
        else:
            logger.error(f"✗ Bot cycle failed with code {result.returncode}")
            
    except subprocess.TimeoutExpired:
        logger.error("✗ Bot cycle timeout after 5 minutes")
    except Exception as e:
        logger.error(f"✗ Error running bot: {e}", exc_info=True)
    
    logger.info("="*60 + "\n")


def main():
    """Main scheduler loop"""
    logger.info("="*60)
    logger.info("TRADING BOT SCHEDULER STARTED")
    logger.info("Running bot every 5 minutes")
    logger.info("Press Ctrl+C to stop")
    logger.info("="*60)
    
    try:
        while True:
            run_bot()
            
            # Chờ 5 phút (300 giây)
            logger.info(f"Waiting 5 minutes until next cycle...")
            logger.info(f"Next run at: {datetime.fromtimestamp(time.time() + 300).strftime('%Y-%m-%d %H:%M:%S')}\n")
            time.sleep(300)
            
    except KeyboardInterrupt:
        logger.info("\n" + "="*60)
        logger.info("Scheduler stopped by user")
        logger.info("="*60)
    except Exception as e:
        logger.error(f"Fatal error in scheduler: {e}", exc_info=True)


if __name__ == "__main__":
    main()
