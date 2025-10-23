"""
MT5 Market Data Collector
Thu thập và xử lý dữ liệu từ MetaTrader 5 cho LLM Trading System
"""

import MetaTrader5 as mt5
import pandas as pd
import pandas_ta as ta
from datetime import datetime
import json
from typing import Dict, Any, Optional
import logging

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MT5DataCollector:
    """Class chính để thu thập và xử lý dữ liệu từ MT5"""
    
    def __init__(self, symbol: str = "XAUUSDm"):
        """
        Khởi tạo collector
        
        Args:
            symbol: Symbol cần trade (mặc định: XAUUSD)
        """
        self.symbol = symbol
        self.is_connected = False
        
    def connect(self) -> bool:
        """Kết nối đến MT5"""
        if not mt5.initialize():
            logger.error(f"MT5 initialization failed: {mt5.last_error()}")
            return False
            
        self.is_connected = True
        logger.info("MT5 connected successfully")
        return True
    
    def disconnect(self):
        """Ngắt kết nối MT5"""
        if self.is_connected:
            mt5.shutdown()
            self.is_connected = False
            logger.info("MT5 disconnected")
    
    def get_timeframe_data(self, timeframe: int, count: int) -> Optional[pd.DataFrame]:
        """
        Lấy dữ liệu cho một timeframe cụ thể
        
        Args:
            timeframe: MT5 timeframe constant (vd: mt5.TIMEFRAME_H1)
            count: Số lượng nến cần lấy
            
        Returns:
            DataFrame chứa OHLCV data hoặc None nếu lỗi
        """
        if not self.is_connected:
            logger.error("MT5 not connected")
            return None
        
        # Lấy dữ liệu từ MT5
        rates = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, count)
        
        if rates is None or len(rates) == 0:
            logger.error(f"Failed to get data for timeframe {timeframe}")
            # Thêm dòng này để xem lỗi cụ thể từ MT5:
            logger.error(f"MT5 last_error(): {mt5.last_error()}") 
            return None
        
        # Chuyển sang DataFrame
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df.set_index('time', inplace=True)
        
        return df
    
    def calculate_indicators(self, df: pd.DataFrame, timeframe_name: str) -> pd.DataFrame:
        """
        Tính toán các chỉ báo kỹ thuật
        
        Args:
            df: DataFrame chứa OHLCV
            timeframe_name: Tên timeframe để log (vd: "H1", "M15")
            
        Returns:
            DataFrame với các chỉ báo đã tính
        """
        try:
            # Moving Averages
            df['SMA_50'] = ta.sma(df['close'], length=50)
            df['SMA_200'] = ta.sma(df['close'], length=200)
            
            # RSI
            df['RSI'] = ta.rsi(df['close'], length=14)
            
            # MACD
            macd = ta.macd(df['close'], fast=12, slow=26, signal=9)
            df = pd.concat([df, macd], axis=1)
            
            # ATR
            df['ATR'] = ta.atr(df['high'], df['low'], df['close'], length=14)
            
            # Bollinger Bands - Manual calculation for reliability
            df['BB_Middle'] = df['close'].rolling(window=20).mean()
            bb_std = df['close'].rolling(window=20).std()
            df['BB_Upper'] = df['BB_Middle'] + (2 * bb_std)
            df['BB_Lower'] = df['BB_Middle'] - (2 * bb_std)
            
            logger.info(f"Indicators calculated for {timeframe_name}")
            return df
            
        except Exception as e:
            logger.error(f"Error calculating indicators for {timeframe_name}: {e}")
            return df
    
    def find_support_resistance(self, df: pd.DataFrame, lookback: int = 24) -> Dict[str, float]:
        """
        Tìm mức hỗ trợ và kháng cự
        
        Args:
            df: DataFrame chứa price data
            lookback: Số nến để tìm S/R
            
        Returns:
            Dictionary chứa support và resistance
        """
        recent_data = df.tail(lookback)
        
        support = recent_data['low'].min()
        resistance = recent_data['high'].max()
        
        return {
            'support': round(support, 2),
            'resistance': round(resistance, 2)
        }
    
    def detect_golden_death_cross(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Phát hiện Golden Cross hoặc Death Cross
        
        Args:
            df: DataFrame với SMA_50 và SMA_200
            
        Returns:
            Dictionary với thông tin về cross
        """
        if len(df) < 2:
            return {'status': 'Unknown', 'candles_ago': None}
        
        current = df.iloc[-1]
        previous = df.iloc[-2]
        
        # Check hiện tại
        is_golden = current['SMA_50'] > current['SMA_200']
        was_golden = previous['SMA_50'] > previous['SMA_200']
        
        # Tìm số nến từ lúc cross
        candles_ago = 0
        for i in range(len(df) - 1, max(0, len(df) - 50), -1):
            if i > 0:
                curr_row = df.iloc[i]
                prev_row = df.iloc[i-1]
                
                curr_golden = curr_row['SMA_50'] > curr_row['SMA_200']
                prev_golden = prev_row['SMA_50'] > prev_row['SMA_200']
                
                if curr_golden != prev_golden:
                    candles_ago = len(df) - 1 - i
                    break
        
        if is_golden:
            status = 'Golden_Cross'
        else:
            status = 'Death_Cross'
            
        return {
            'status': status,
            'candles_ago': candles_ago if candles_ago < 50 else None
        }
    
    def analyze_volatility(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Phân tích độ biến động (volatility)
        
        Args:
            df: DataFrame với ATR
            
        Returns:
            Dictionary với phân tích volatility
        """
        current_atr = df.iloc[-1]['ATR']
        avg_atr = df['ATR'].tail(20).mean()
        
        # Xác định regime
        if current_atr > avg_atr * 1.3:
            regime = 'Very_High'
        elif current_atr > avg_atr * 1.1:
            regime = 'High'
        elif current_atr < avg_atr * 0.8:
            regime = 'Low'
        else:
            regime = 'Normal'
        
        return {
            'current_atr': round(current_atr, 2),
            'average_atr_20': round(avg_atr, 2),
            'regime': regime,
            'ratio': round(current_atr / avg_atr, 2)
        }
    
    def analyze_macd(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Phân tích MACD chi tiết
        
        Args:
            df: DataFrame với MACD indicators
            
        Returns:
            Dictionary với phân tích MACD
        """
        current = df.iloc[-1]
        
        macd_line = current['MACD_12_26_9']
        signal_line = current['MACDs_12_26_9']
        histogram = current['MACDh_12_26_9']
        
        # Xác định position
        position = 'Above_Signal' if macd_line > signal_line else 'Below_Signal'
        
        # Xác định trend
        trend = 'Bullish' if macd_line > 0 else 'Bearish'
        
        # Phát hiện crossover (nếu có dữ liệu trước đó)
        crossover = 'None'
        if len(df) >= 2:
            prev = df.iloc[-2]
            prev_macd = prev['MACD_12_26_9']
            prev_signal = prev['MACDs_12_26_9']
            
            if macd_line > signal_line and prev_macd <= prev_signal:
                crossover = 'Bullish_Cross'
            elif macd_line < signal_line and prev_macd >= prev_signal:
                crossover = 'Bearish_Cross'
        
        return {
            'histogram': round(histogram, 4),
            'position': position,
            'trend': trend,
            'crossover': crossover,
            'strength': abs(round(histogram, 4))
        }
    
    def collect_full_market_data(self) -> Dict[str, Any]:
        """
        Thu thập toàn bộ dữ liệu thị trường và tạo market summary
        
        Returns:
            Dictionary chứa market summary hoàn chỉnh
        """
        if not self.is_connected:
            if not self.connect():
                return {'error': 'Cannot connect to MT5'}
        
        try:
            # Lấy dữ liệu cho các timeframes
            logger.info("Collecting H4 data...")
            df_h4 = self.get_timeframe_data(mt5.TIMEFRAME_H4, 300)
            if df_h4 is None:
                return {'error': 'Failed to get H4 data'}
            df_h4 = self.calculate_indicators(df_h4, 'H4')
            
            logger.info("Collecting H1 data...")
            df_h1 = self.get_timeframe_data(mt5.TIMEFRAME_H1, 500)
            if df_h1 is None:
                return {'error': 'Failed to get H1 data'}
            df_h1 = self.calculate_indicators(df_h1, 'H1')
            
            logger.info("Collecting M15 data...")
            df_m15 = self.get_timeframe_data(mt5.TIMEFRAME_M15, 500)
            if df_m15 is None:
                return {'error': 'Failed to get M15 data'}
            df_m15 = self.calculate_indicators(df_m15, 'M15')
            
            # Lấy giá hiện tại
            current_price = df_m15.iloc[-1]['close']
            
            # Lấy dữ liệu cuối cùng của mỗi timeframe
            current_h4 = df_h4.iloc[-1]
            current_h1 = df_h1.iloc[-1]
            current_m15 = df_m15.iloc[-1]
            
            # Tìm S/R
            sr_levels = self.find_support_resistance(df_h1, lookback=24)
            
            # Phát hiện Golden/Death Cross
            ma_cross = self.detect_golden_death_cross(df_h4)
            
            # Phân tích volatility
            volatility = self.analyze_volatility(df_h1)
            
            # Phân tích MACD
            macd_analysis = self.analyze_macd(df_m15)
            
            # Xây dựng market summary
            market_summary = {
                'symbol': self.symbol,
                'timestamp': datetime.now().isoformat(),
                'current_price': round(current_price, 2),
                
                'trend_context': {
                    'h4': {
                        'price_vs_sma50': 'Above' if current_price > current_h4['SMA_50'] else 'Below',
                        'price_vs_sma200': 'Above' if current_price > current_h4['SMA_200'] else 'Below',
                        'ma_cross': ma_cross,
                        'distance_from_sma50_pct': round(((current_price - current_h4['SMA_50']) / current_h4['SMA_50']) * 100, 2),
                        'sma50_value': round(current_h4['SMA_50'], 2),
                        'sma200_value': round(current_h4['SMA_200'], 2)
                    },
                    'h1': {
                        'price_vs_sma50': 'Above' if current_price > current_h1['SMA_50'] else 'Below',
                        'sma50_value': round(current_h1['SMA_50'], 2)
                    }
                },
                
                'momentum_signals': {
                    'h1_rsi': {
                        'value': round(current_h1['RSI'], 2),
                        'state': self._get_rsi_state(current_h1['RSI'])
                    },
                    'm15_rsi': {
                        'value': round(current_m15['RSI'], 2),
                        'state': self._get_rsi_state(current_m15['RSI'])
                    },
                    'm15_macd': macd_analysis
                },
                
                'volatility_risk': volatility,
                
                'key_levels': {
                    'h1_support': sr_levels['support'],
                    'h1_resistance': sr_levels['resistance'],
                    'distance_to_support': round(current_price - sr_levels['support'], 2),
                    'distance_to_resistance': round(sr_levels['resistance'] - current_price, 2),
                    'position_in_range_pct': round(
                        ((current_price - sr_levels['support']) / 
                         (sr_levels['resistance'] - sr_levels['support'])) * 100, 2
                    )
                },
                
                'bollinger_bands': {
                    'h1': self._get_bb_data(current_price, current_h1)
                }
            }
            
            logger.info("Market data collected successfully")
            return market_summary
            
        except Exception as e:
            logger.error(f"Error collecting market data: {e}")
            return {'error': str(e)}
    
    def _get_rsi_state(self, rsi_value: float) -> str:
        """Xác định trạng thái RSI"""
        if rsi_value >= 70:
            return 'Overbought'
        elif rsi_value <= 30:
            return 'Oversold'
        elif rsi_value >= 60:
            return 'Strong'
        elif rsi_value <= 40:
            return 'Weak'
        else:
            return 'Neutral'
    
    def _get_bb_position(self, price: float, row: pd.Series) -> str:
        """Xác định vị trí giá so với Bollinger Bands"""
        try:
            upper = row['BB_Upper']
            middle = row['BB_Middle']
            lower = row['BB_Lower']
            
            if pd.isna(upper) or pd.isna(middle) or pd.isna(lower):
                return 'Unknown'
            
            if price >= upper:
                return 'Above_Upper'
            elif price <= lower:
                return 'Below_Lower'
            elif price > middle:
                return 'Above_Middle'
            else:
                return 'Below_Middle'
        except Exception as e:
            logger.error(f"Error in BB position calculation: {e}")
            return 'Unknown'
    
    def _get_bb_data(self, price: float, row: pd.Series) -> Dict[str, Any]:
        """Safely extract Bollinger Bands data"""
        try:
            # Use our manual calculation column names
            upper = row['BB_Upper']
            middle = row['BB_Middle']
            lower = row['BB_Lower']
            
            if pd.isna(upper) or pd.isna(middle) or pd.isna(lower):
                return {
                    'upper': None,
                    'middle': None,
                    'lower': None,
                    'position': 'Unknown'
                }
            
            return {
                'upper': round(upper, 2),
                'middle': round(middle, 2),
                'lower': round(lower, 2),
                'position': self._get_bb_position(price, row)
            }
        except Exception as e:
            logger.error(f"Error extracting BB data: {e}")
            return {
                'upper': None,
                'middle': None,
                'lower': None,
                'position': 'Unknown'
            }
    

def main():
    """Hàm main để test"""
    collector = MT5DataCollector("XAUUSDm")
    
    try:
        # Kết nối và thu thập dữ liệu
        market_data = collector.collect_full_market_data()
        
        # In ra JSON đẹp
        print(json.dumps(market_data, indent=2))
        
        # Lưu vào file (optional)
        with open('market_summary.json', 'w') as f:
            json.dump(market_data, f, indent=2)
        
        logger.info("Market summary saved to market_summary.json")
        
    finally:
        collector.disconnect()


if __name__ == "__main__":
    main()