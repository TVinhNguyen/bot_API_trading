"""
MT5 Trading Executor
Thực thi lệnh trading dựa trên recommendation từ LLM
"""

import MetaTrader5 as mt5
from typing import Dict, Any, Optional, Literal
import logging
from datetime import datetime
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TradingExecutor:
    """Class để thực thi lệnh trading trên MT5"""
    
    def __init__(self, symbol: str = "XAUUSDm", magic_number: int = 123456):
        """
        Khởi tạo executor
        
        Args:
            symbol: Symbol để trade
            magic_number: Magic number để nhận diện bot (unique ID)
        """
        self.symbol = symbol
        self.magic_number = magic_number
        self.is_connected = False
        self.symbol_info = None
        
    def connect(self) -> bool:
        """Kết nối đến MT5"""
        if not mt5.initialize():
            logger.error(f"MT5 initialization failed: {mt5.last_error()}")
            return False
        
        # Lấy thông tin symbol
        self.symbol_info = mt5.symbol_info(self.symbol)
        if self.symbol_info is None:
            logger.error(f"Symbol {self.symbol} not found")
            return False
        
        # Enable symbol nếu chưa active
        if not self.symbol_info.visible:
            if not mt5.symbol_select(self.symbol, True):
                logger.error(f"Failed to select {self.symbol}")
                return False
        
        self.is_connected = True
        logger.info(f"Connected to MT5. Symbol: {self.symbol}")
        return True
    
    def disconnect(self):
        """Ngắt kết nối MT5"""
        if self.is_connected:
            mt5.shutdown()
            self.is_connected = False
            logger.info("Disconnected from MT5")
    
    def get_account_info(self) -> Dict[str, Any]:
        """Lấy thông tin tài khoản"""
        if not self.is_connected:
            return {'error': 'Not connected'}
        
        account_info = mt5.account_info()
        if account_info is None:
            return {'error': 'Failed to get account info'}
        
        return {
            'balance': account_info.balance,
            'equity': account_info.equity,
            'margin': account_info.margin,
            'free_margin': account_info.margin_free,
            'profit': account_info.profit,
            'currency': account_info.currency
        }
    
    def calculate_lot_size(self, account_balance: float, 
                          risk_pct: float, 
                          stop_loss_points: float) -> float:
        """
        Tính lot size dựa trên risk management
        
        Args:
            account_balance: Số dư tài khoản
            risk_pct: Phần trăm rủi ro (ví dụ: 1.0 = 1%)
            stop_loss_points: Khoảng cách SL tính bằng points
            
        Returns:
            Lot size đã được làm tròn
        """
        # Lấy thông tin symbol
        point = self.symbol_info.point
        tick_value = self.symbol_info.trade_tick_value
        tick_size = self.symbol_info.trade_tick_size
        
        # Tính toán
        risk_amount = account_balance * (risk_pct / 100)
        
        # Giá trị mỗi point
        point_value = tick_value * (point / tick_size)
        
        # Lot size
        lot_size = risk_amount / (stop_loss_points * point_value)
        
        # Làm tròn theo lot step
        lot_step = self.symbol_info.volume_step
        lot_size = round(lot_size / lot_step) * lot_step
        
        # Kiểm tra min/max
        lot_min = self.symbol_info.volume_min
        lot_max = self.symbol_info.volume_max
        
        lot_size = max(lot_min, min(lot_size, lot_max))
        
        logger.info(f"Calculated lot size: {lot_size}")
        return lot_size
    
    def place_order(self, 
                   order_type: Literal['BUY', 'SELL'],
                   entry_price: Optional[float] = None,
                   stop_loss: Optional[float] = None,
                   take_profit: Optional[float] = None,
                   lot_size: Optional[float] = None,
                   comment: str = "LLM Bot") -> Dict[str, Any]:
        """
        Đặt lệnh market hoặc pending
        
        Args:
            order_type: 'BUY' hoặc 'SELL'
            entry_price: Giá vào lệnh (None = market order)
            stop_loss: Giá stop loss
            take_profit: Giá take profit
            lot_size: Lot size (None = tự tính dựa trên risk)
            comment: Comment cho lệnh
            
        Returns:
            Dictionary chứa thông tin kết quả
        """
        if not self.is_connected:
            return {'success': False, 'error': 'Not connected'}
        
        # Lấy giá hiện tại
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return {'success': False, 'error': 'Failed to get tick data'}
        
        current_price = tick.ask if order_type == 'BUY' else tick.bid
        
        # Nếu không có entry price, dùng market order
        is_market_order = entry_price is None
        if is_market_order:
            entry_price = current_price
        
        # Tính lot size nếu chưa có
        if lot_size is None:
            account_info = self.get_account_info()
            if 'error' in account_info:
                return {'success': False, 'error': account_info['error']}
            
            # Giả sử risk 1% và SL distance = 0.5%
            if stop_loss:
                sl_points = abs(entry_price - stop_loss) / self.symbol_info.point
            else:
                # Default SL = 0.5% giá
                sl_points = (entry_price * 0.005) / self.symbol_info.point
                stop_loss = entry_price - (sl_points * self.symbol_info.point) if order_type == 'BUY' else entry_price + (sl_points * self.symbol_info.point)
            
            lot_size = self.calculate_lot_size(account_info['balance'], 1.0, sl_points)
        
        # Chuẩn bị request
        if order_type == 'BUY':
            trade_type = mt5.ORDER_TYPE_BUY if is_market_order else mt5.ORDER_TYPE_BUY_LIMIT
            price = tick.ask if is_market_order else entry_price
        else:
            trade_type = mt5.ORDER_TYPE_SELL if is_market_order else mt5.ORDER_TYPE_SELL_LIMIT
            price = tick.bid if is_market_order else entry_price
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL if is_market_order else mt5.TRADE_ACTION_PENDING,
            "symbol": self.symbol,
            "volume": lot_size,
            "type": trade_type,
            "price": price,
            "sl": stop_loss if stop_loss else 0.0,
            "tp": take_profit if take_profit else 0.0,
            "deviation": 20,
            "magic": self.magic_number,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        # Gửi order
        result = mt5.order_send(request)
        
        if result is None:
            return {
                'success': False,
                'error': 'order_send returned None'
            }
        
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return {
                'success': False,
                'error': f"Order failed: {result.retcode}",
                'comment': result.comment
            }
        
        logger.info(f"Order placed successfully. Ticket: {result.order}")
        
        return {
            'success': True,
            'ticket': result.order,
            'order_type': order_type,
            'price': result.price,
            'volume': result.volume,
            'sl': stop_loss,
            'tp': take_profit,
            'comment': result.comment
        }
    
    def execute_recommendation(self, recommendation: Dict[str, Any], 
                              risk_pct: float = 1.0) -> Dict[str, Any]:
        """
        Thực thi recommendation từ LLM
        
        Args:
            recommendation: Dictionary từ LLM advisor
            risk_pct: % risk cho mỗi trade (mặc định 1%)
            
        Returns:
            Kết quả execution
        """
        if not self.is_connected:
            if not self.connect():
                return {'success': False, 'error': 'Cannot connect to MT5'}
        
        decision = recommendation.get('decision')
        
        if decision == 'WAIT':
            logger.info("LLM recommends WAIT. No action taken.")
            return {
                'success': True,
                'action': 'WAIT',
                'reasoning': recommendation.get('reasoning')
            }
        
        if decision not in ['BUY', 'SELL']:
            return {
                'success': False,
                'error': f"Invalid decision: {decision}"
            }
        
        # Lấy thông tin từ recommendation
        entry = recommendation.get('entry_price')
        sl = recommendation.get('stop_loss')
        tp = recommendation.get('take_profit')
        
        # Tính lot size dựa trên risk
        account_info = self.get_account_info()
        if 'error' in account_info:
            return {'success': False, 'error': account_info['error']}
        
        if sl and entry:
            sl_points = abs(entry - sl) / self.symbol_info.point
            lot_size = self.calculate_lot_size(account_info['balance'], risk_pct, sl_points)
        else:
            # Nếu không có SL, dùng lot size tối thiểu
            lot_size = self.symbol_info.volume_min
        
        # Đặt lệnh
        result = self.place_order(
            order_type=decision,
            entry_price=entry,
            stop_loss=sl,
            take_profit=tp,
            lot_size=lot_size,
            comment=f"LLM_{recommendation.get('provider', 'unknown')}"
        )
        
        if result['success']:
            logger.info(f"Successfully executed {decision} order")
            result['recommendation'] = recommendation
        
        return result
    
    def get_open_positions(self) -> list:
        """Lấy danh sách các position đang mở"""
        if not self.is_connected:
            return []
        
        positions = mt5.positions_get(symbol=self.symbol)
        
        if positions is None:
            return []
        
        result = []
        for pos in positions:
            if pos.magic == self.magic_number:
                result.append({
                    'ticket': pos.ticket,
                    'type': 'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL',
                    'volume': pos.volume,
                    'price_open': pos.price_open,
                    'price_current': pos.price_current,
                    'sl': pos.sl,
                    'tp': pos.tp,
                    'profit': pos.profit,
                    'comment': pos.comment
                })
        
        return result
    
    def close_position(self, ticket: int) -> Dict[str, Any]:
        """
        Đóng một position
        
        Args:
            ticket: Ticket number của position
            
        Returns:
            Kết quả đóng lệnh
        """
        if not self.is_connected:
            return {'success': False, 'error': 'Not connected'}
        
        position = mt5.positions_get(ticket=ticket)
        if not position:
            return {'success': False, 'error': 'Position not found'}
        
        position = position[0]
        
        # Chuẩn bị request đóng lệnh
        tick = mt5.symbol_info_tick(self.symbol)
        
        if position.type == mt5.ORDER_TYPE_BUY:
            trade_type = mt5.ORDER_TYPE_SELL
            price = tick.bid
        else:
            trade_type = mt5.ORDER_TYPE_BUY
            price = tick.ask
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": position.volume,
            "type": trade_type,
            "position": ticket,
            "price": price,
            "deviation": 20,
            "magic": self.magic_number,
            "comment": "Close by bot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            return {
                'success': False,
                'error': f"Failed to close position: {result.comment if result else 'Unknown'}"
            }
        
        logger.info(f"Position {ticket} closed successfully")
        
        return {
            'success': True,
            'ticket': ticket,
            'profit': position.profit
        }
    
    def close_all_positions(self) -> Dict[str, Any]:
        """Đóng tất cả position của bot"""
        positions = self.get_open_positions()
        
        results = []
        for pos in positions:
            result = self.close_position(pos['ticket'])
            results.append(result)
        
        success_count = sum(1 for r in results if r.get('success'))
        total_profit = sum(r.get('profit', 0) for r in results if r.get('success'))
        
        return {
            'total_positions': len(positions),
            'closed_successfully': success_count,
            'total_profit': total_profit,
            'details': results
        }


def main():
    """Hàm main để test"""
    import json
    
    executor = TradingExecutor("XAUUSDm")
    
    try:
        # Kết nối
        if not executor.connect():
            return
        
        # Hiển thị thông tin tài khoản
        account = executor.get_account_info()
        print("\n" + "="*60)
        print("ACCOUNT INFO")
        print("="*60)
        print(json.dumps(account, indent=2))
        
        # Hiển thị position đang mở
        positions = executor.get_open_positions()
        print("\n" + "="*60)
        print(f"OPEN POSITIONS: {len(positions)}")
        print("="*60)
        for pos in positions:
            print(json.dumps(pos, indent=2))
        
        # Load recommendation và execute (nếu có)
        try:
            with open('trading_recommendation.json', 'r') as f:
                recommendation = json.load(f)
            
            print("\n" + "="*60)
            print("EXECUTING RECOMMENDATION")
            print("="*60)
            
            result = executor.execute_recommendation(recommendation, risk_pct=1.0)
            print(json.dumps(result, indent=2))
            
        except FileNotFoundError:
            logger.info("No recommendation file found. Skipping execution.")
        
    finally:
        executor.disconnect()


if __name__ == "__main__":
    main()