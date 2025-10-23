"""
Test Bot Signal Detection
Kiểm tra bot có thể phát hiện tín hiệu từ cả 2 file recommendation
"""

import json
from bot import TradingBot

def load_config():
    """Load config"""
    try:
        with open('config.json', 'r') as f:
            return json.load(f)
    except:
        return {
            'symbol': 'XAUUSDm',
            'risk_pct': 1.0,
            'min_confidence': 6,
            'magic_number': 123456,
            'use_consensus': True,
            'api_keys': {}
        }

def main():
    """Test signal detection"""
    config = load_config()
    bot = TradingBot(config)
    
    print("\n" + "="*60)
    print("TESTING SIGNAL DETECTION")
    print("="*60)
    
    # Load all recommendations
    all_recs = bot.load_all_recommendations()
    
    print(f"\nTotal recommendations found: {len(all_recs)}")
    print("\nAll recommendations:")
    for i, rec in enumerate(all_recs, 1):
        print(f"\n{i}. {rec.get('provider', 'unknown')} ({rec.get('source', 'unknown')})")
        print(f"   Decision: {rec.get('decision', 'N/A')}")
        print(f"   Confidence: {rec.get('confidence', 0)}/10")
        print(f"   Entry: {rec.get('entry_price', 'N/A')}")
        print(f"   SL: {rec.get('stop_loss', 'N/A')}")
        print(f"   TP: {rec.get('take_profit', 'N/A')}")
        print(f"   RR: {rec.get('risk_reward_ratio', 'N/A')}")
    
    # Find best signal
    print("\n" + "="*60)
    print("FINDING BEST SIGNAL")
    print("="*60)
    
    best_signal = bot.find_best_trade_signal()
    
    if best_signal:
        print("\n✅ BEST SIGNAL FOUND:")
        print(f"   Provider: {best_signal.get('provider', 'unknown')}")
        print(f"   Source: {best_signal.get('source', 'unknown')}")
        print(f"   Decision: {best_signal.get('decision', 'N/A')}")
        print(f"   Confidence: {best_signal.get('confidence', 0)}/10")
        print(f"   Entry: {best_signal.get('entry_price', 'N/A')}")
        print(f"   SL: {best_signal.get('stop_loss', 'N/A')}")
        print(f"   TP: {best_signal.get('take_profit', 'N/A')}")
        print(f"   RR: {best_signal.get('risk_reward_ratio', 'N/A')}")
        print(f"\n   Reasoning: {best_signal.get('reasoning', 'N/A')}")
        
        # Check if should execute
        print("\n" + "="*60)
        print("CHECKING EXECUTION CONDITIONS")
        print("="*60)
        
        should_execute = bot.should_execute_trade(best_signal)
        
        if should_execute:
            print("\n✅ ALL CONDITIONS MET - READY TO EXECUTE")
        else:
            print("\n❌ CONDITIONS NOT MET - WILL NOT EXECUTE")
    else:
        print("\n❌ NO VALID SIGNAL FOUND")
        print("   All recommendations are WAIT or below min confidence")
    
    print("\n" + "="*60)

if __name__ == "__main__":
    main()
