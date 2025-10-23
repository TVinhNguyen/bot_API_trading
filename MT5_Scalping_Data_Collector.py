"""
MT5 Scalping Data Collector
Tối ưu cho M5 trading với Smart TP/SL dựa trên S/R và Fibonacci
"""

import MetaTrader5 as mt5
import pandas as pd
import pandas_ta as ta
from datetime import datetime
import json
from typing import Dict, Any, Optional, List, Tuple
import logging
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScalpingDataCollector:
    """Thu thập dữ liệu cho M5 scalping với S/R và Fibonacci analysis"""
    
    def __init__(self, symbol: str = "XAUUSDm"):
        self.symbol = symbol
        self.is_connected = False
        
        # Fibonacci levels cho TP
        self.fib_levels = [0.236, 0.382, 0.5, 0.618, 0.786, 1.0, 1.272, 1.618]
    
    def connect(self) -> bool:
        """Kết nối MT5"""
        if not mt5.initialize():
            logger.error(f"MT5 init failed: {mt5.last_error()}")
            return False
        self.is_connected = True
        logger.info("MT5 connected")
        return True
    
    def disconnect(self):
        if self.is_connected:
            mt5.shutdown()
            self.is_connected = False
    
    def get_timeframe_data(self, timeframe: int, count: int) -> Optional[pd.DataFrame]:
        """Lấy dữ liệu cho timeframe"""
        if not self.is_connected:
            return None
        
        rates = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, count)
        if rates is None or len(rates) == 0:
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df.set_index('time', inplace=True)
        return df
    
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính các chỉ báo cần thiết"""
        # Moving Averages
        df['EMA_9'] = ta.ema(df['close'], length=9)
        df['EMA_21'] = ta.ema(df['close'], length=21)
        df['EMA_50'] = ta.ema(df['close'], length=50)
        
        # RSI
        df['RSI'] = ta.rsi(df['close'], length=14)
        
        # MACD
        macd = ta.macd(df['close'], fast=12, slow=26, signal=9)
        df = pd.concat([df, macd], axis=1)
        
        # ATR (dùng để tham khảo volatility, KHÔNG dùng trực tiếp cho SL)
        df['ATR'] = ta.atr(df['high'], df['low'], df['close'], length=14)
        
        # Bollinger Bands
        bbands = ta.bbands(df['close'], length=20, std=2)
        df = pd.concat([df, bbands], axis=1)
        
        return df
    
    def find_swing_points(self, df: pd.DataFrame, 
                         lookback: int = 20) -> Dict[str, List[Dict]]:
        """
        Tìm các điểm Swing High/Low (quan trọng cho S/R)
        
        Returns:
            Dictionary với 'swing_highs' và 'swing_lows'
        """
        swing_highs = []
        swing_lows = []
        
        # Lấy dữ liệu gần đây
        recent_data = df.tail(lookback * 2)
        
        for i in range(2, len(recent_data) - 2):
            current_high = recent_data.iloc[i]['high']
            current_low = recent_data.iloc[i]['low']
            
            # Swing High: cao hơn 2 nến trước và 2 nến sau
            if (current_high > recent_data.iloc[i-1]['high'] and 
                current_high > recent_data.iloc[i-2]['high'] and
                current_high > recent_data.iloc[i+1]['high'] and 
                current_high > recent_data.iloc[i+2]['high']):
                
                swing_highs.append({
                    'price': current_high,
                    'time': recent_data.index[i],
                    'candles_ago': len(recent_data) - i - 1
                })
            
            # Swing Low: thấp hơn 2 nến trước và 2 nến sau
            if (current_low < recent_data.iloc[i-1]['low'] and 
                current_low < recent_data.iloc[i-2]['low'] and
                current_low < recent_data.iloc[i+1]['low'] and 
                current_low < recent_data.iloc[i+2]['low']):
                
                swing_lows.append({
                    'price': current_low,
                    'time': recent_data.index[i],
                    'candles_ago': len(recent_data) - i - 1
                })
        
        return {
            'swing_highs': sorted(swing_highs, key=lambda x: x['candles_ago'])[:5],
            'swing_lows': sorted(swing_lows, key=lambda x: x['candles_ago'])[:5]
        }
    
    def find_key_levels(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Tìm các mức giá quan trọng (S/R, Round Numbers, etc.)
        """
        current_price = df.iloc[-1]['close']
        
        # 1. Swing Points (quan trọng nhất)
        swings = self.find_swing_points(df, lookback=50)
        
        # 2. Recent High/Low (24 nến gần nhất)
        recent_high = df['high'].tail(24).max()
        recent_low = df['low'].tail(24).min()
        
        # 3. Session High/Low (nếu có đủ dữ liệu)
        session_high = df['high'].tail(96).max()  # ~8 giờ
        session_low = df['low'].tail(96).min()
        
        # 4. Round Numbers (psychological levels)
        round_numbers = self._find_round_numbers(current_price, range_pct=2.0)
        
        # 5. Tìm Resistance gần nhất
        resistances = [recent_high, session_high] + [s['price'] for s in swings['swing_highs']]
        resistances = [r for r in resistances if r > current_price]
        nearest_resistance = min(resistances) if resistances else None
        
        # 6. Tìm Support gần nhất
        supports = [recent_low, session_low] + [s['price'] for s in swings['swing_lows']]
        supports = [s for s in supports if s < current_price]
        nearest_support = max(supports) if supports else None
        
        return {
            'current_price': round(current_price, 2),
            'nearest_support': round(nearest_support, 2) if nearest_support else None,
            'nearest_resistance': round(nearest_resistance, 2) if nearest_resistance else None,
            'recent_high_24': round(recent_high, 2),
            'recent_low_24': round(recent_low, 2),
            'session_high': round(session_high, 2),
            'session_low': round(session_low, 2),
            'swing_highs': [{'price': round(s['price'], 2), 'candles_ago': s['candles_ago']} 
                           for s in swings['swing_highs'][:3]],
            'swing_lows': [{'price': round(s['price'], 2), 'candles_ago': s['candles_ago']} 
                          for s in swings['swing_lows'][:3]],
            'round_numbers': round_numbers
        }
    
    def _find_round_numbers(self, price: float, range_pct: float = 2.0) -> List[float]:
        """Tìm các số tròn (psychological levels) gần giá hiện tại"""
        # Với XAUUSD, số tròn quan trọng là 1900, 1950, 2000, 2050, etc.
        range_val = price * (range_pct / 100)
        
        round_levels = []
        
        # Tìm số tròn 50
        base_50 = round(price / 50) * 50
        for offset in [-100, -50, 0, 50, 100]:
            level = base_50 + offset
            if abs(level - price) <= range_val:
                round_levels.append(level)
        
        # Tìm số tròn 10
        base_10 = round(price / 10) * 10
        for offset in [-20, -10, 0, 10, 20]:
            level = base_10 + offset
            if abs(level - price) <= range_val and level not in round_levels:
                round_levels.append(level)
        
        return sorted(round_levels)
    
    def calculate_fibonacci_levels(self, swing_high: float, swing_low: float,
                                   trend: str = 'bullish') -> Dict[str, float]:
        """
        Tính Fibonacci retracement/extension levels
        
        Args:
            swing_high: Điểm cao
            swing_low: Điểm thấp
            trend: 'bullish' hoặc 'bearish'
        """
        diff = swing_high - swing_low
        
        if trend == 'bullish':
            # Retracement từ swing_high
            levels = {
                f'fib_{int(level*100)}': round(swing_high - (diff * level), 2)
                for level in self.fib_levels
            }
        else:
            # Retracement từ swing_low
            levels = {
                f'fib_{int(level*100)}': round(swing_low + (diff * level), 2)
                for level in self.fib_levels
            }
        
        return levels
    
    def suggest_smart_entry_sl_tp(self, df: pd.DataFrame, 
                                   key_levels: Dict[str, Any],
                                   signal_type: str) -> Dict[str, Any]:
        """
        Đề xuất Entry, SL, TP thông minh dựa trên S/R và Fibonacci
        
        Args:
            df: DataFrame với indicators
            key_levels: Các mức giá quan trọng
            signal_type: 'BUY' hoặc 'SELL'
        """
        current_price = key_levels['current_price']
        current_atr = df.iloc[-1]['ATR']
        
        if signal_type == 'BUY':
            return self._suggest_buy_levels(current_price, key_levels, current_atr, df)
        else:
            return self._suggest_sell_levels(current_price, key_levels, current_atr, df)
    
    def _suggest_buy_levels(self, current_price: float, 
                           key_levels: Dict[str, Any],
                           atr: float, df: pd.DataFrame) -> Dict[str, Any]:
        """Đề xuất levels cho BUY"""
        
        # ENTRY: Giá hiện tại (market order) hoặc gần support
        entry = current_price
        
        # STOP LOSS: Dưới support gần nhất hoặc dưới swing low gần nhất
        support = key_levels['nearest_support']
        swing_lows = key_levels['swing_lows']
        
        if support:
            # SL = Support - buffer (0.1% - 0.2%)
            sl_buffer = support * 0.001  # 0.1%
            stop_loss = support - sl_buffer
        elif swing_lows:
            # SL = Swing Low gần nhất - buffer
            nearest_swing_low = min([s['price'] for s in swing_lows])
            sl_buffer = nearest_swing_low * 0.001
            stop_loss = nearest_swing_low - sl_buffer
        else:
            # Fallback: SL = Entry - 1.5*ATR (chỉ dùng khi không có S/R rõ ràng)
            stop_loss = entry - (1.5 * atr)
        
        stop_loss = round(stop_loss, 2)
        
        # TAKE PROFIT: Ưu tiên theo thứ tự
        # 1. Resistance gần nhất
        # 2. Fibonacci 0.618 hoặc 1.0
        # 3. Round number gần nhất phía trên
        
        resistance = key_levels['nearest_resistance']
        
        tp_options = []
        
        # Option 1: Resistance gần (conservative)
        if resistance and resistance > entry:
            tp_buffer = (resistance - entry) * 0.1  # Lấy lời trước resistance 10%
            tp1 = resistance - tp_buffer
            tp_options.append({
                'price': round(tp1, 2),
                'type': 'resistance',
                'rr_ratio': round((tp1 - entry) / (entry - stop_loss), 2)
            })
        
        # Option 2: Fibonacci extension
        if support:
            # Tính Fibonacci từ swing gần nhất
            swing_high = key_levels.get('session_high', entry + 10)
            fib_levels = self.calculate_fibonacci_levels(swing_high, support, 'bullish')
            
            # Lấy fib 61.8% hoặc 100%
            for fib_name in ['fib_61', 'fib_100', 'fib_127']:
                if fib_name in fib_levels:
                    fib_price = fib_levels[fib_name]
                    if fib_price > entry:
                        tp_options.append({
                            'price': round(fib_price, 2),
                            'type': f'fibonacci_{fib_name}',
                            'rr_ratio': round((fib_price - entry) / (entry - stop_loss), 2)
                        })
                        break
        
        # Option 3: Round number phía trên
        round_nums = [r for r in key_levels['round_numbers'] if r > entry]
        if round_nums:
            nearest_round = min(round_nums)
            tp_options.append({
                'price': round(nearest_round, 2),
                'type': 'round_number',
                'rr_ratio': round((nearest_round - entry) / (entry - stop_loss), 2)
            })
        
        # Chọn TP tốt nhất: ưu tiên RR >= 1.5, gần nhất
        valid_tps = [tp for tp in tp_options if tp['rr_ratio'] >= 1.5]
        
        if valid_tps:
            # Chọn TP gần nhất (conservative)
            take_profit_info = min(valid_tps, key=lambda x: x['price'])
        elif tp_options:
            # Nếu không có TP nào RR >= 1.5, lấy TP có RR cao nhất
            take_profit_info = max(tp_options, key=lambda x: x['rr_ratio'])
        else:
            # Fallback: TP = Entry + 2*ATR
            take_profit_info = {
                'price': round(entry + (2 * atr), 2),
                'type': 'atr_based',
                'rr_ratio': 1.33
            }
        
        return {
            'entry_price': round(entry, 2),
            'stop_loss': stop_loss,
            'take_profit': take_profit_info['price'],
            'tp_reasoning': take_profit_info['type'],
            'risk_reward_ratio': take_profit_info['rr_ratio'],
            'sl_reasoning': 'support_based' if support else 'swing_low' if swing_lows else 'atr_based',
            'sl_distance_points': round(abs(entry - stop_loss), 2),
            'tp_distance_points': round(abs(take_profit_info['price'] - entry), 2),
            'alternative_tps': [{'price': tp['price'], 'type': tp['type'], 'rr': tp['rr_ratio']} 
                               for tp in tp_options if tp != take_profit_info][:2]
        }
    
    def _suggest_sell_levels(self, current_price: float,
                            key_levels: Dict[str, Any],
                            atr: float, df: pd.DataFrame) -> Dict[str, Any]:
        """Đề xuất levels cho SELL"""
        
        entry = current_price
        
        # STOP LOSS: Trên resistance gần nhất hoặc trên swing high
        resistance = key_levels['nearest_resistance']
        swing_highs = key_levels['swing_highs']
        
        if resistance:
            sl_buffer = resistance * 0.001
            stop_loss = resistance + sl_buffer
        elif swing_highs:
            nearest_swing_high = max([s['price'] for s in swing_highs])
            sl_buffer = nearest_swing_high * 0.001
            stop_loss = nearest_swing_high + sl_buffer
        else:
            stop_loss = entry + (1.5 * atr)
        
        stop_loss = round(stop_loss, 2)
        
        # TAKE PROFIT
        support = key_levels['nearest_support']
        
        tp_options = []
        
        # Option 1: Support gần
        if support and support < entry:
            tp_buffer = (entry - support) * 0.1
            tp1 = support + tp_buffer
            tp_options.append({
                'price': round(tp1, 2),
                'type': 'support',
                'rr_ratio': round((entry - tp1) / (stop_loss - entry), 2)
            })
        
        # Option 2: Fibonacci
        if resistance:
            swing_low = key_levels.get('session_low', entry - 10)
            fib_levels = self.calculate_fibonacci_levels(resistance, swing_low, 'bearish')
            
            for fib_name in ['fib_61', 'fib_100', 'fib_127']:
                if fib_name in fib_levels:
                    fib_price = fib_levels[fib_name]
                    if fib_price < entry:
                        tp_options.append({
                            'price': round(fib_price, 2),
                            'type': f'fibonacci_{fib_name}',
                            'rr_ratio': round((entry - fib_price) / (stop_loss - entry), 2)
                        })
                        break
        
        # Option 3: Round number
        round_nums = [r for r in key_levels['round_numbers'] if r < entry]
        if round_nums:
            nearest_round = max(round_nums)
            tp_options.append({
                'price': round(nearest_round, 2),
                'type': 'round_number',
                'rr_ratio': round((entry - nearest_round) / (stop_loss - entry), 2)
            })
        
        valid_tps = [tp for tp in tp_options if tp['rr_ratio'] >= 1.5]
        
        if valid_tps:
            take_profit_info = max(valid_tps, key=lambda x: x['price'])
        elif tp_options:
            take_profit_info = max(tp_options, key=lambda x: x['rr_ratio'])
        else:
            take_profit_info = {
                'price': round(entry - (2 * atr), 2),
                'type': 'atr_based',
                'rr_ratio': 1.33
            }
        
        return {
            'entry_price': round(entry, 2),
            'stop_loss': stop_loss,
            'take_profit': take_profit_info['price'],
            'tp_reasoning': take_profit_info['type'],
            'risk_reward_ratio': take_profit_info['rr_ratio'],
            'sl_reasoning': 'resistance_based' if resistance else 'swing_high' if swing_highs else 'atr_based',
            'sl_distance_points': round(abs(stop_loss - entry), 2),
            'tp_distance_points': round(abs(entry - take_profit_info['price']), 2),
            'alternative_tps': [{'price': tp['price'], 'type': tp['type'], 'rr': tp['rr_ratio']} 
                               for tp in tp_options if tp != take_profit_info][:2]
        }
    
    def collect_scalping_data(self) -> Dict[str, Any]:
        """Thu thập dữ liệu đầy đủ cho M5 scalping"""
        if not self.is_connected:
            if not self.connect():
                return {'error': 'Cannot connect'}
        
        try:
            # Lấy dữ liệu các timeframes
            logger.info("Collecting M5 data...")
            df_m5 = self.get_timeframe_data(mt5.TIMEFRAME_M5, 500)
            if df_m5 is None:
                return {'error': 'Failed to get M5 data'}
            df_m5 = self.calculate_indicators(df_m5)
            
            logger.info("Collecting M15 data for context...")
            df_m15 = self.get_timeframe_data(mt5.TIMEFRAME_M15, 300)
            if df_m15 is None:
                return {'error': 'Failed to get M15 data'}
            df_m15 = self.calculate_indicators(df_m15)
            
            logger.info("Collecting H1 data for trend...")
            df_h1 = self.get_timeframe_data(mt5.TIMEFRAME_H1, 200)
            if df_h1 is None:
                return {'error': 'Failed to get H1 data'}
            df_h1 = self.calculate_indicators(df_h1)
            
            # Lấy dữ liệu hiện tại
            current_m5 = df_m5.iloc[-1]
            current_m15 = df_m15.iloc[-1]
            current_h1 = df_h1.iloc[-1]
            current_price = current_m5['close']
            
            # Tìm key levels
            key_levels = self.find_key_levels(df_m5)
            
            # Phân tích trend
            trend_h1 = 'bullish' if current_price > current_h1['EMA_50'] else 'bearish'
            trend_m15 = 'bullish' if current_price > current_m15['EMA_21'] else 'bearish'
            trend_m5 = 'bullish' if current_m5['EMA_9'] > current_m5['EMA_21'] else 'bearish'
            
            # Tạo market summary
            market_summary = {
                'symbol': self.symbol,
                'timestamp': datetime.now().isoformat(),
                'current_price': round(current_price, 2),
                
                'trend_analysis': {
                    'h1_trend': trend_h1,
                    'h1_ema50': round(current_h1['EMA_50'], 2),
                    'm15_trend': trend_m15,
                    'm15_ema21': round(current_m15['EMA_21'], 2),
                    'm5_trend': trend_m5,
                    'm5_ema9': round(current_m5['EMA_9'], 2),
                    'm5_ema21': round(current_m5['EMA_21'], 2),
                    'trend_alignment': trend_h1 == trend_m15 == trend_m5
                },
                
                'momentum': {
                    'm5_rsi': round(current_m5['RSI'], 2),
                    'm15_rsi': round(current_m15['RSI'], 2),
                    'm5_macd_histogram': round(current_m5['MACDh_12_26_9'], 4),
                    'm5_macd_trend': 'bullish' if current_m5['MACD_12_26_9'] > 0 else 'bearish'
                },
                
                'key_levels': key_levels,
                
                'volatility': {
                    'm5_atr': round(current_m5['ATR'], 2),
                    'atr_note': 'For reference only, not used directly for SL/TP'
                },
                
                'smart_levels_buy': self.suggest_smart_entry_sl_tp(df_m5, key_levels, 'BUY'),
                'smart_levels_sell': self.suggest_smart_entry_sl_tp(df_m5, key_levels, 'SELL')
            }
            
            logger.info("Scalping data collected successfully")
            return market_summary
            
        except Exception as e:
            logger.error(f"Error collecting data: {e}", exc_info=True)
            return {'error': str(e)}


def main():
    """Test function"""
    collector = ScalpingDataCollector("XAUUSDm")
    
    try:
        data = collector.collect_scalping_data()
        
        print(json.dumps(data, indent=2))
        
        with open('scalping_market_data.json', 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info("Data saved to scalping_market_data.json")
        
    finally:
        collector.disconnect()


if __name__ == "__main__":
    main()