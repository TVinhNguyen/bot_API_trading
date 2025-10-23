"""
Main Trading Bot
Tích hợp hoàn chỉnh: Thu thập data -> Hỏi LLM -> Thực thi lệnh
"""

import json
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional
import schedule
import argparse

# Import các module đã tạo
from mt5_data_collector import MT5DataCollector
from MT5_Scalping_Data_Collector import ScalpingDataCollector
from llm_trading_advisor import LLMTradingAdvisor
from llm_trading_scalping_advisor import ScalpingLLMAdvisor
from trading_executor import TradingExecutor

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TradingBot:
    """Main trading bot class"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Khởi tạo bot
        
        Args:
            config: Dictionary chứa cấu hình
        """
        self.config = config
        self.symbol = config.get('symbol', 'XAUUSDm')
        self.risk_pct = config.get('risk_pct', 1.0)
        self.min_confidence = config.get('min_confidence', 6)
        self.use_consensus = config.get('use_consensus', False)
        
        # Initialize components
        self.data_collector = MT5DataCollector(self.symbol)
        self.scalping_data_collector = ScalpingDataCollector(self.symbol)
        self.executor = TradingExecutor(self.symbol, config.get('magic_number', 123456))
        
        # API keys
        self.api_keys = config.get('api_keys', {})
        self.primary_provider = config.get('primary_provider', 'anthropic')
        
        # Tracking
        self.last_recommendation = None
        self.last_execution = None
        self.trade_history = []
    
    def load_all_recommendations(self) -> list:
        """
        Đọc tất cả recommendations từ cả trading và scalping
        
        Returns:
            List of all individual recommendations from all providers
        """
        all_recommendations = []
        
        # Đọc trading_recommendation.json
        try:
            with open('trading_recommendation.json', 'r') as f:
                trading_data = json.load(f)
                if 'individual_recommendations' in trading_data:
                    for provider, rec in trading_data['individual_recommendations'].items():
                        rec['source'] = 'trading'
                        rec['provider'] = provider
                        all_recommendations.append(rec)
                elif 'decision' in trading_data:
                    # Single recommendation
                    trading_data['source'] = 'trading'
                    all_recommendations.append(trading_data)
        except FileNotFoundError:
            logger.warning("trading_recommendation.json not found")
        except Exception as e:
            logger.error(f"Error loading trading_recommendation.json: {e}")
        
        # Đọc scalping_recommendation.json
        try:
            with open('scalping_recommendation.json', 'r') as f:
                scalping_data = json.load(f)
                if 'individual_recommendations' in scalping_data:
                    for provider, rec in scalping_data['individual_recommendations'].items():
                        rec['source'] = 'scalping'
                        rec['provider'] = provider
                        all_recommendations.append(rec)
                elif 'decision' in scalping_data:
                    # Single recommendation
                    scalping_data['source'] = 'scalping'
                    all_recommendations.append(scalping_data)
        except FileNotFoundError:
            logger.warning("scalping_recommendation.json not found")
        except Exception as e:
            logger.error(f"Error loading scalping_recommendation.json: {e}")
        
        return all_recommendations
    
    def find_best_trade_signal(self) -> Optional[Dict[str, Any]]:
        """
        Tìm tín hiệu trade tốt nhất từ TẤT CẢ recommendations
        Ưu tiên: BUY/SELL có confidence cao nhất
        
        Returns:
            Best recommendation hoặc None
        """
        all_recs = self.load_all_recommendations()
        
        if not all_recs:
            logger.warning("No recommendations found")
            return None
        
        logger.info(f"Analyzing {len(all_recs)} recommendation(s) from all sources...")
        
        # Lọc ra các recommendation BUY/SELL (bỏ WAIT)
        trade_signals = [rec for rec in all_recs if rec.get('decision') in ['BUY', 'SELL']]
        
        if not trade_signals:
            logger.info("All recommendations are WAIT. No trade signal.")
            return None
        
        logger.info(f"Found {len(trade_signals)} trade signal(s):")
        for sig in trade_signals:
            logger.info(f"  - {sig['provider']} ({sig['source']}): {sig['decision']} "
                       f"(Confidence: {sig.get('confidence', 0)})")
        
        # Lọc theo min_confidence
        valid_signals = [sig for sig in trade_signals 
                        if sig.get('confidence', 0) >= self.min_confidence]
        
        if not valid_signals:
            logger.info(f"No signals meet min_confidence requirement ({self.min_confidence})")
            return None
        
        # Chọn signal có confidence cao nhất
        best_signal = max(valid_signals, key=lambda x: x.get('confidence', 0))
        
        logger.info(f"Best signal selected: {best_signal['provider']} ({best_signal['source']}) - "
                   f"{best_signal['decision']} (Confidence: {best_signal['confidence']})")
        
        return best_signal
        
    def collect_market_data(self) -> Optional[Dict[str, Any]]:
        """Thu thập dữ liệu thị trường - cả trading và scalping"""
        logger.info("="*60)
        logger.info("COLLECTING MARKET DATA")
        logger.info("="*60)
        
        # 1. Thu thập dữ liệu trading (H4, H1, M15)
        logger.info("Step 1: Collecting trading data (H4, H1, M15)...")
        market_data = self.data_collector.collect_full_market_data()
        
        if 'error' in market_data:
            logger.error(f"Failed to collect trading data: {market_data['error']}")
            return None
        
        # Lưu market data
        with open('market_summary.json', 'w') as f:
            json.dump(market_data, f, indent=2)
        
        logger.info(f"✓ Trading data collected: {self.symbol} @ {market_data['current_price']}")
        
        # 2. Thu thập dữ liệu scalping (H1, M15, M5)
        logger.info("Step 2: Collecting scalping data (H1, M15, M5)...")
        scalping_data = self.scalping_data_collector.collect_scalping_data()
        
        if 'error' in scalping_data:
            logger.error(f"Failed to collect scalping data: {scalping_data['error']}")
            return None
        
        # Lưu scalping data
        with open('scalping_market_data.json', 'w') as f:
            json.dump(scalping_data, f, indent=2)
        
        logger.info(f"✓ Scalping data collected: {self.symbol} @ {scalping_data['current_price']}")
        
        return {
            'trading': market_data,
            'scalping': scalping_data
        }
    
    def get_llm_recommendations(self) -> bool:
        """
        Lấy recommendations từ TẤT CẢ LLM advisors (trading + scalping)
        
        Returns:
            True nếu thành công, False nếu thất bại
        """
        logger.info("="*60)
        logger.info("GETTING LLM RECOMMENDATIONS")
        logger.info("="*60)
        
        # Đọc dữ liệu đã thu thập
        try:
            with open('market_summary.json', 'r') as f:
                market_data = json.load(f)
        except FileNotFoundError:
            logger.error("market_summary.json not found. Run data collection first.")
            return False
        
        try:
            with open('scalping_market_data.json', 'r') as f:
                scalping_data = json.load(f)
        except FileNotFoundError:
            logger.error("scalping_market_data.json not found. Run data collection first.")
            return False
        
        # Lấy API keys hợp lệ
        valid_api_keys = {k: v for k, v in self.api_keys.items() if v and v.strip()}
        
        if not valid_api_keys:
            logger.error("No valid API keys found in config")
            return False
        
        # 1. Gọi Trading Advisor (cho tất cả providers)
        logger.info("Step 3: Getting trading recommendations from LLM advisors...")
        trading_advisor = LLMTradingAdvisor()
        
        if len(valid_api_keys) > 1:
            # Consensus mode - gọi tất cả providers
            trading_result = trading_advisor.get_consensus(market_data, valid_api_keys)
            
            if 'error' in trading_result:
                logger.error(f"Failed to get trading consensus: {trading_result['error']}")
            else:
                # Lưu kết quả
                with open('trading_recommendation.json', 'w') as f:
                    json.dump(trading_result, f, indent=2)
                logger.info(f"✓ Trading recommendations saved (Consensus: {trading_result.get('consensus_decision')})")
        else:
            # Single provider mode
            provider = list(valid_api_keys.keys())[0]
            api_key = valid_api_keys[provider]
            
            trading_advisor = LLMTradingAdvisor(provider=provider)
            if not trading_advisor.set_api_key(api_key):
                logger.error(f"Failed to set API key for {provider}")
                return False
            
            recommendation = trading_advisor.get_trading_advice(market_data)
            
            if recommendation:
                with open('trading_recommendation.json', 'w') as f:
                    json.dump(recommendation, f, indent=2)
                logger.info(f"✓ Trading recommendation saved ({provider}: {recommendation.get('decision')})")
            else:
                logger.error("Failed to get trading recommendation")
        
        # 2. Gọi Scalping Advisor (cho tất cả providers)
        logger.info("Step 4: Getting scalping recommendations from LLM advisors...")
        scalping_advisor = ScalpingLLMAdvisor()
        
        if len(valid_api_keys) > 1:
            # Consensus mode - gọi tất cả providers
            scalping_result = scalping_advisor.get_consensus(scalping_data, valid_api_keys)
            
            if 'error' in scalping_result:
                logger.error(f"Failed to get scalping consensus: {scalping_result['error']}")
            else:
                # Lưu kết quả
                with open('scalping_recommendation.json', 'w') as f:
                    json.dump(scalping_result, f, indent=2)
                logger.info(f"✓ Scalping recommendations saved (Consensus: {scalping_result.get('consensus_decision')})")
        else:
            # Single provider mode
            provider = list(valid_api_keys.keys())[0]
            api_key = valid_api_keys[provider]
            
            scalping_advisor = ScalpingLLMAdvisor(provider=provider)
            if not scalping_advisor.set_api_key(api_key):
                logger.error(f"Failed to set API key for {provider}")
                return False
            
            recommendation = scalping_advisor.get_trading_advice(scalping_data)
            
            if recommendation:
                with open('scalping_recommendation.json', 'w') as f:
                    json.dump(recommendation, f, indent=2)
                logger.info(f"✓ Scalping recommendation saved ({provider}: {recommendation.get('decision')})")
            else:
                logger.error("Failed to get scalping recommendation")
        
        logger.info("✓ All LLM recommendations collected successfully")
        return True
    
    def should_execute_trade(self, recommendation: Dict[str, Any]) -> bool:
        """
        Kiểm tra xem có nên thực thi trade không
        
        Args:
            recommendation: Recommendation từ LLM
            
        Returns:
            True nếu nên execute, False nếu không
        """
        decision = recommendation.get('decision')
        confidence = recommendation.get('confidence', 0)
        
        # Rule 1: WAIT thì không execute
        if decision == 'WAIT':
            logger.info("Decision is WAIT. No trade.")
            return False
        
        # Rule 2: Confidence phải đủ cao
        if confidence < self.min_confidence:
            logger.info(f"Confidence {confidence} < minimum {self.min_confidence}. No trade.")
            return False
        
        # Rule 3: Phải có đủ thông tin entry, SL, TP
        required_fields = ['entry_price', 'stop_loss', 'take_profit']
        for field in required_fields:
            if not recommendation.get(field):
                logger.warning(f"Missing {field}. No trade.")
                return False
        
        # Rule 4: Risk/Reward ratio phải >= 1.5
        rr_ratio = recommendation.get('risk_reward_ratio')
        if rr_ratio and rr_ratio < 1.5:
            logger.info(f"Risk/Reward ratio {rr_ratio} < 1.5. No trade.")
            return False
        
        # Rule 5: Không mở trade mới nếu đã có position
        positions = self.executor.get_open_positions()
        if len(positions) > 0:
            logger.info(f"Already have {len(positions)} open position(s). No new trade.")
            return False
        
        logger.info("All conditions met. Proceeding with trade execution.")
        return True
    
    def execute_trade(self, recommendation: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Thực thi trade"""
        logger.info("="*60)
        logger.info("EXECUTING TRADE")
        logger.info("="*60)
        
        result = self.executor.execute_recommendation(recommendation, self.risk_pct)
        
        if result.get('success'):
            logger.info(f"Trade executed successfully!")
            if result.get('ticket'):
                logger.info(f"Ticket: {result['ticket']}")
                logger.info(f"Type: {result['order_type']}")
                logger.info(f"Price: {result['price']}")
                logger.info(f"SL: {result['sl']}")
                logger.info(f"TP: {result['tp']}")
        else:
            logger.error(f"Trade execution failed: {result.get('error')}")
        
        # Lưu vào history
        self.trade_history.append({
            'timestamp': datetime.now().isoformat(),
            'recommendation': recommendation,
            'execution_result': result
        })
        
        # Lưu history
        with open('trade_history.json', 'w') as f:
            json.dump(self.trade_history, f, indent=2)
        
        return result
    
    def run_trading_cycle(self):
        """Chạy một chu kỳ trading hoàn chỉnh theo đúng thứ tự"""
        logger.info("\n" + "="*60)
        logger.info(f"STARTING TRADING CYCLE - {datetime.now()}")
        logger.info("="*60)
        
        try:
            # BƯỚC 1 & 2: Thu thập dữ liệu (mt5_data_collector + mt5_scalping_data_collector)
            market_data_result = self.collect_market_data()
            
            if not market_data_result:
                logger.error("Failed to collect market data. Cycle aborted.")
                return
            
            # BƯỚC 3 & 4: Gọi LLM advisors (trading + scalping)
            if not self.get_llm_recommendations():
                logger.error("Failed to get LLM recommendations. Cycle aborted.")
                return
            
            # BƯỚC 5: Tìm tín hiệu trade tốt nhất từ TẤT CẢ recommendations
            best_signal = self.find_best_trade_signal()
            
            if not best_signal:
                logger.info("No valid trade signal found. Cycle completed.")
                return
            
            self.last_recommendation = best_signal
            
            # BƯỚC 6: Kiểm tra có nên execute không
            if not self.should_execute_trade(best_signal):
                logger.info("Trade conditions not met. Cycle completed.")
                return
            
            # BƯỚC 7: Thực thi trade (trading_executor)
            result = self.execute_trade(best_signal)
            self.last_execution = result
            
            logger.info("Trading cycle completed successfully")
            
        except Exception as e:
            logger.error(f"Error in trading cycle: {e}", exc_info=True)
        
        finally:
            logger.info("="*60 + "\n")
    
    def monitor_positions(self):
        """Giám sát các position đang mở"""
        positions = self.executor.get_open_positions()
        
        if not positions:
            return
        
        logger.info(f"Monitoring {len(positions)} open position(s)")
        
        for pos in positions:
            logger.info(f"Ticket {pos['ticket']}: {pos['type']} | "
                       f"Profit: {pos['profit']:.2f} | "
                       f"Current: {pos['price_current']:.2f}")
            
            # Có thể thêm logic trailing stop hoặc partial close ở đây
    
    def generate_daily_report(self):
        """Tạo báo cáo hàng ngày"""
        logger.info("="*60)
        logger.info("DAILY REPORT")
        logger.info("="*60)
        
        # Account info
        account = self.executor.get_account_info()
        logger.info(f"Balance: {account.get('balance', 0):.2f}")
        logger.info(f"Equity: {account.get('equity', 0):.2f}")
        logger.info(f"Profit: {account.get('profit', 0):.2f}")
        
        # Open positions
        positions = self.executor.get_open_positions()
        logger.info(f"Open Positions: {len(positions)}")
        
        # Today's trades
        today = datetime.now().date()
        today_trades = [t for t in self.trade_history 
                       if datetime.fromisoformat(t['timestamp']).date() == today]
        logger.info(f"Trades Today: {len(today_trades)}")
        
        logger.info("="*60)
    
    def start(self, run_once: bool = False):
        """
        Khởi động bot
        
        Args:
            run_once: Nếu True, chỉ chạy 1 lần rồi dừng
        """
        logger.info("="*60)
        logger.info("TRADING BOT STARTED")
        logger.info("="*60)
        logger.info(f"Symbol: {self.symbol}")
        logger.info(f"Risk: {self.risk_pct}%")
        logger.info(f"Min Confidence: {self.min_confidence}")
        logger.info(f"Primary Provider: {self.primary_provider}")
        logger.info(f"Use Consensus: {self.use_consensus}")
        logger.info("="*60)
        
        # Connect to MT5
        if not self.executor.connect():
            logger.error("Failed to connect to MT5. Exiting.")
            return
        
        if not self.data_collector.connect():
            logger.error("Failed to connect data collector. Exiting.")
            return
        
        if not self.scalping_data_collector.connect():
            logger.error("Failed to connect scalping data collector. Exiting.")
            return
        
        if run_once:
            # Chạy 1 lần
            self.run_trading_cycle()
        else:
            # Chạy theo lịch
            # Chạy mỗi 15 phút
            schedule.every(15).minutes.do(self.run_trading_cycle)
            
            # Giám sát position mỗi 5 phút
            schedule.every(5).minutes.do(self.monitor_positions)
            
            # Báo cáo hàng ngày vào 00:00
            schedule.every().day.at("00:00").do(self.generate_daily_report)
            
            # Main loop
            try:
                # Chạy ngay lần đầu
                self.run_trading_cycle()
                
                while True:
                    schedule.run_pending()
                    time.sleep(60)  # Check mỗi 1 phút
                    
            except KeyboardInterrupt:
                logger.info("Bot stopped by user")
            except Exception as e:
                logger.error(f"Fatal error: {e}", exc_info=True)
            finally:
                self.stop()
    
    def stop(self):
        """Dừng bot và cleanup"""
        logger.info("Stopping bot...")
        self.data_collector.disconnect()
        self.scalping_data_collector.disconnect()
        self.executor.disconnect()
        logger.info("Bot stopped successfully")


def load_config(config_file: str = 'config.json') -> Dict[str, Any]:
    """Load cấu hình từ file JSON"""
    try:
        with open(config_file, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"Config file {config_file} not found")
        return {}


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='LLM Trading Bot')
    parser.add_argument('--config', type=str, default='config.json',
                       help='Path to config file')
    parser.add_argument('--once', action='store_true',
                       help='Run once and exit')
    parser.add_argument('--test', action='store_true',
                       help='Test mode (no real trades)')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    if not config:
        logger.error("Failed to load config. Creating default config...")
        config = {
            'symbol': 'XAUUSDm',
            'risk_pct': 1.0,
            'min_confidence': 6,
            'magic_number': 123456,
            'primary_provider': 'anthropic',
            'use_consensus': False,
            'api_keys': {
                'anthropic': 'YOUR_ANTHROPIC_API_KEY',
                'openai': 'YOUR_OPENAI_API_KEY',
                'google': 'YOUR_GOOGLE_API_KEY'
            }
        }
        
        with open('config.json', 'w') as f:
            json.dump(config, f, indent=2)
        
        logger.info("Default config created. Please update config.json with your API keys.")
        return
    
    # Check API keys
    if not config.get('api_keys'):
        logger.error("No API keys found in config")
        return
    
    # Initialize and start bot
    bot = TradingBot(config)
    bot.start(run_once=args.once)


if __name__ == "__main__":
    main()