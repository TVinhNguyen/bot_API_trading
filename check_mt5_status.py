"""
Check MT5 Status and Settings
"""

import MetaTrader5 as mt5

def check_mt5():
    """Check MT5 settings"""
    
    if not mt5.initialize():
        print(f"❌ Failed to initialize MT5: {mt5.last_error()}")
        return
    
    print("\n" + "="*60)
    print("MT5 STATUS CHECK")
    print("="*60)
    
    # Account info
    account = mt5.account_info()
    if account:
        print(f"\n📊 Account Info:")
        print(f"   Login: {account.login}")
        print(f"   Balance: ${account.balance:.2f}")
        print(f"   Equity: ${account.equity:.2f}")
        print(f"   Leverage: 1:{account.leverage}")
        print(f"   Trade Mode: {account.trade_mode}")
        print(f"   Trade Allowed: {account.trade_allowed}")
        print(f"   Trade Expert: {account.trade_expert}")
    
    # Terminal info
    terminal = mt5.terminal_info()
    if terminal:
        print(f"\n💻 Terminal Info:")
        print(f"   Connected: {terminal.connected}")
        print(f"   Trade Allowed: {terminal.trade_allowed}")
        print(f"   Algo Trading: {terminal.trade_allowed}")
        print(f"   Expert Enabled: {terminal.trade_allowed}")
    
    # Symbol info
    symbol = "XAUUSDm"
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info:
        print(f"\n📈 Symbol Info ({symbol}):")
        print(f"   Visible: {symbol_info.visible}")
        print(f"   Trade Mode: {symbol_info.trade_mode}")
        print(f"   Trade Stops Level: {symbol_info.trade_stops_level}")
        print(f"   Volume Min: {symbol_info.volume_min}")
        print(f"   Volume Max: {symbol_info.volume_max}")
        print(f"   Volume Step: {symbol_info.volume_step}")
        print(f"   Point: {symbol_info.point}")
        print(f"   Digits: {symbol_info.digits}")
    
    # Check if auto trading is enabled
    print(f"\n⚙️  Trading Settings:")
    if terminal and not terminal.trade_allowed:
        print("   ❌ AUTO TRADING IS DISABLED!")
        print("   👉 Please enable 'Algo Trading' button in MT5 toolbar")
    else:
        print("   ✅ Auto trading is enabled")
    
    if account and not account.trade_expert:
        print("   ❌ EXPERT ADVISORS DISABLED!")
        print("   👉 Please enable Expert Advisors in Tools > Options > Expert Advisors")
    else:
        print("   ✅ Expert Advisors allowed")
    
    print("\n" + "="*60)
    
    mt5.shutdown()

if __name__ == "__main__":
    check_mt5()
