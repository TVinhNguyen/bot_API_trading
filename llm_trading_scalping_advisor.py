"""
Scalping LLM Advisor
Updated version for M5 scalping with smart TP/SL
"""

import json
import requests
from typing import Dict, Any, Optional
import logging
from datetime import datetime
from scalping_llm_prompt import get_system_prompt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScalpingLLMAdvisor:
    """LLM Advisor cho M5 scalping strategy"""
    
    def __init__(self, provider: str = 'anthropic', prompt_mode: str = 'detailed'):
        """
        Args:
            provider: 'anthropic', 'openai', 'google', hoặc 'deepseek'
            prompt_mode: 'detailed' hoặc 'simple'
        """
        self.provider = provider
        self.api_key = None
        self.system_prompt = get_system_prompt(prompt_mode)
        
    def set_api_key(self, api_key: str):
        """Set API key"""
        if api_key and api_key.strip() and api_key != "YOUR_ANTHROPIC_API_KEY":
            self.api_key = api_key
            logger.info(f"API key set for {self.provider}")
            return True
        else:
            logger.warning(f"Invalid or empty API key for {self.provider}")
            self.api_key = None
            return False
    
    def _prepare_market_message(self, market_data: Dict[str, Any]) -> str:
        """
        Chuẩn bị message từ market data, highlight các thông tin quan trọng
        """
        # Extract key info
        price = market_data.get('current_price')
        trend = market_data.get('trend_analysis', {})
        momentum = market_data.get('momentum', {})
        levels = market_data.get('key_levels', {})
        smart_buy = market_data.get('smart_levels_buy', {})
        smart_sell = market_data.get('smart_levels_sell', {})
        
        message = f"""# MARKET DATA ANALYSIS - {market_data.get('symbol')}

## CURRENT SITUATION
**Price:** {price}
**Time:** {market_data.get('timestamp')}

## TREND ANALYSIS (Multi-Timeframe)
- **H1 Trend:** {trend.get('h1_trend', 'N/A').upper()} (EMA50: {trend.get('h1_ema50')})
- **M15 Trend:** {trend.get('m15_trend', 'N/A').upper()} (EMA21: {trend.get('m15_ema21')})
- **M5 Trend:** {trend.get('m5_trend', 'N/A').upper()} (EMA9: {trend.get('m5_ema9')}, EMA21: {trend.get('m5_ema21')})
- **Trend Alignment:** {'✅ YES - All timeframes aligned!' if trend.get('trend_alignment') else '❌ NO - Conflicting trends'}

## MOMENTUM INDICATORS (M5 Focus)
- **M5 RSI:** {momentum.get('m5_rsi')} {'(Overbought)' if momentum.get('m5_rsi', 0) > 70 else '(Oversold)' if momentum.get('m5_rsi', 0) < 30 else '(Neutral)'}
- **M15 RSI:** {momentum.get('m15_rsi')}
- **M5 MACD Histogram:** {momentum.get('m5_macd_histogram')}
- **M5 MACD Trend:** {momentum.get('m5_macd_trend', 'N/A').upper()}

## KEY PRICE LEVELS
**Support & Resistance:**
- Nearest Support: {levels.get('nearest_support', 'N/A')}
- Nearest Resistance: {levels.get('nearest_resistance', 'N/A')}
- Recent 24-candle High: {levels.get('recent_high_24')}
- Recent 24-candle Low: {levels.get('recent_low_24')}

**Swing Points (Recent):**
"""
        
        # Add swing highs
        swing_highs = levels.get('swing_highs', [])
        if swing_highs:
            message += "- Swing Highs:\n"
            for sh in swing_highs[:3]:
                message += f"  - {sh.get('price')} ({sh.get('candles_ago')} candles ago)\n"
        
        # Add swing lows
        swing_lows = levels.get('swing_lows', [])
        if swing_lows:
            message += "- Swing Lows:\n"
            for sl in swing_lows[:3]:
                message += f"  - {sl.get('price')} ({sl.get('candles_ago')} candles ago)\n"
        
        # Add round numbers
        round_nums = levels.get('round_numbers', [])
        if round_nums:
            message += f"\n**Psychological Levels (Round Numbers):** {', '.join(map(str, round_nums))}\n"
        
        # Smart levels suggestions
        message += f"""
## PRE-CALCULATED SMART LEVELS

### IF YOU DECIDE TO BUY:
- **Suggested Entry:** {smart_buy.get('entry_price')}
- **Suggested Stop Loss:** {smart_buy.get('stop_loss')} 
  - Reasoning: {smart_buy.get('sl_reasoning')}
  - Distance: {smart_buy.get('sl_distance_points')} points
- **Suggested Take Profit:** {smart_buy.get('take_profit')}
  - Reasoning: {smart_buy.get('tp_reasoning')}
  - Distance: {smart_buy.get('tp_distance_points')} points
- **Risk/Reward Ratio:** {smart_buy.get('risk_reward_ratio')}:1
"""
        
        # Alternative TPs for BUY
        alt_tps_buy = smart_buy.get('alternative_tps', [])
        if alt_tps_buy:
            message += "- **Alternative TP Options:**\n"
            for alt in alt_tps_buy:
                message += f"  - {alt.get('price')} ({alt.get('type')}, RR: {alt.get('rr')}:1)\n"
        
        message += f"""
### IF YOU DECIDE TO SELL:
- **Suggested Entry:** {smart_sell.get('entry_price')}
- **Suggested Stop Loss:** {smart_sell.get('stop_loss')}
  - Reasoning: {smart_sell.get('sl_reasoning')}
  - Distance: {smart_sell.get('sl_distance_points')} points
- **Suggested Take Profit:** {smart_sell.get('take_profit')}
  - Reasoning: {smart_sell.get('tp_reasoning')}
  - Distance: {smart_sell.get('tp_distance_points')} points
- **Risk/Reward Ratio:** {smart_sell.get('risk_reward_ratio')}:1
"""
        
        # Alternative TPs for SELL
        alt_tps_sell = smart_sell.get('alternative_tps', [])
        if alt_tps_sell:
            message += "- **Alternative TP Options:**\n"
            for alt in alt_tps_sell:
                message += f"  - {alt.get('price')} ({alt.get('type')}, RR: {alt.get('rr')}:1)\n"
        
        message += f"""
## VOLATILITY REFERENCE
- **M5 ATR:** {market_data.get('volatility', {}).get('m5_atr')} 
- **Note:** {market_data.get('volatility', {}).get('atr_note')}

---

**YOUR TASK:** 
Analyze this data and decide: BUY, SELL, or WAIT.

**IMPORTANT:** 
- You can use the suggested levels above OR propose your own based on the S/R levels
- Always explain WHY you chose those specific SL/TP levels
- Ensure RR ratio >= 1.5:1
- If you modify suggested levels, explain your reasoning

Respond with valid JSON only."""
        
        return message
    
    def _call_anthropic(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Call Claude API"""
        if not self.api_key:
            logger.error("API key not set")
            return None
        
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        user_message = self._prepare_market_message(market_data)
        
        payload = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 2048,
            "system": self.system_prompt,
            "messages": [{"role": "user", "content": user_message}]
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            content = result['content'][0]['text']
            
            # Parse JSON
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'claude'
            recommendation['timestamp'] = datetime.now().isoformat()
            recommendation['model'] = 'claude-sonnet-4'
            
            # Validate recommendation
            if not self._validate_recommendation(recommendation):
                logger.warning("Recommendation failed validation")
                return None
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"API error: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Raw content: {content}")
            return None
    
    def _call_openai(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Call OpenAI API"""
        if not self.api_key:
            logger.error("API key not set")
            return None
        
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        user_message = self._prepare_market_message(market_data)
        
        payload = {
            "model": "gpt-4-turbo-preview",
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object"}
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'chatgpt'
            recommendation['timestamp'] = datetime.now().isoformat()
            recommendation['model'] = 'gpt-4-turbo'
            
            if not self._validate_recommendation(recommendation):
                return None
            
            return recommendation
            
        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            return None
    
    def _call_google(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Call Google Gemini API"""
        if not self.api_key:
            logger.error("API key not set")
            return None
        
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": self.api_key
        }
        
        user_message = f"{self.system_prompt}\n\n{self._prepare_market_message(market_data)}"
        
        payload = {
            "contents": [{"parts": [{"text": user_message}]}],
            "generationConfig": {
                "temperature": 0.3,
                "topP": 0.95,
                "topK": 40,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json"
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            
            # Log response structure để debug
            logger.debug(f"Google API response: {json.dumps(result, indent=2)}")
            
            # Try to extract content with error handling
            try:
                content = result['candidates'][0]['content']['parts'][0]['text']
            except (KeyError, IndexError) as e:
                logger.error(f"Unexpected response structure: {e}")
                logger.error(f"Full response: {json.dumps(result, indent=2)}")
                return None
            
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'gemini'
            recommendation['timestamp'] = datetime.now().isoformat()
            recommendation['model'] = 'gemini-2.0-flash'
            
            if not self._validate_recommendation(recommendation):
                return None
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Google API error: {e}")
            if hasattr(e, 'response') and hasattr(e.response, 'text'):
                logger.error(f"Response text: {e.response.text}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            logger.error(f"Raw content: {content}")
            return None
    
    def _call_deepseek(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Call DeepSeek API (via OpenRouter)"""
        if not self.api_key:
            logger.error("API key not set")
            return None
        
        url = "https://openrouter.ai/api/v1/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://trading-system.local",
            "X-Title": "LLM Scalping Trading System"
        }
        
        user_message = self._prepare_market_message(market_data)
        
        payload = {
            "model": "deepseek/deepseek-r1-0528-qwen3-8b:free",
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_message}
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object"}
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            # Parse JSON
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'deepseek'
            recommendation['timestamp'] = datetime.now().isoformat()
            recommendation['model'] = 'deepseek-r1-qwen3-8b'
            
            if not self._validate_recommendation(recommendation):
                return None
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"DeepSeek API error: {e}")
            if hasattr(e, 'response') and hasattr(e.response, 'text'):
                logger.error(f"Response text: {e.response.text}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse DeepSeek response as JSON: {e}")
            logger.error(f"Raw content: {content}")
            return None
    
    def _validate_recommendation(self, rec: Dict[str, Any]) -> bool:
        """Validate recommendation structure and logic"""
        # Check required fields
        required_fields = ['decision', 'confidence', 'reasoning']
        for field in required_fields:
            if field not in rec:
                logger.error(f"Missing required field: {field}")
                return False
        
        # Check decision value
        if rec['decision'] not in ['BUY', 'SELL', 'WAIT']:
            logger.error(f"Invalid decision: {rec['decision']}")
            return False
        
        # If BUY/SELL, check trading fields
        if rec['decision'] in ['BUY', 'SELL']:
            trading_fields = ['entry_price', 'stop_loss', 'take_profit', 'risk_reward_ratio']
            for field in trading_fields:
                if field not in rec or rec[field] is None:
                    logger.error(f"Missing trading field for {rec['decision']}: {field}")
                    return False
            
            # Validate RR ratio
            if rec['risk_reward_ratio'] < 1.0:
                logger.warning(f"Low RR ratio: {rec['risk_reward_ratio']}")
                # Don't reject, just warn
        
        # Check confidence range
        if not (1 <= rec['confidence'] <= 10):
            logger.error(f"Invalid confidence: {rec['confidence']}")
            return False
        
        return True
    
    def get_trading_advice(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Get trading advice from LLM"""
        logger.info(f"Getting scalping advice from {self.provider}...")
        
        if self.provider == 'anthropic':
            return self._call_anthropic(market_data)
        elif self.provider == 'openai':
            return self._call_openai(market_data)
        elif self.provider == 'google':
            return self._call_google(market_data)
        elif self.provider == 'deepseek':
            return self._call_deepseek(market_data)
        else:
            logger.error(f"Unknown provider: {self.provider}")
            return None
    
    def get_consensus(self, market_data: Dict[str, Any], 
                     api_keys: Dict[str, str]) -> Dict[str, Any]:
        """
        Lấy consensus từ nhiều LLM providers
        
        Args:
            market_data: Dictionary chứa market summary
            api_keys: Dict với keys là provider names và values là API keys
        
        Returns:
            Dictionary chứa recommendations từ tất cả providers và consensus
        """
        recommendations = {}
        
        for provider, key in api_keys.items():
            # Chỉ gọi API nếu key hợp lệ (không rỗng)
            if not key or not key.strip():
                logger.info(f"Skipping {provider}: API key is empty")
                continue
            
            # Tạo advisor mới cho mỗi provider
            advisor = ScalpingLLMAdvisor(provider=provider, prompt_mode='detailed')
            if not advisor.set_api_key(key):
                logger.info(f"Skipping {provider}: Invalid API key")
                continue
            
            rec = advisor.get_trading_advice(market_data)
            if rec:
                recommendations[provider] = rec
        
        # Tính consensus
        if recommendations:
            decisions = [r['decision'] for r in recommendations.values()]
            confidence_avg = sum(r['confidence'] for r in recommendations.values()) / len(recommendations)
            
            # Quyết định consensus
            buy_count = decisions.count('BUY')
            sell_count = decisions.count('SELL')
            wait_count = decisions.count('WAIT')
            
            if buy_count > len(decisions) / 2:
                consensus_decision = 'BUY'
            elif sell_count > len(decisions) / 2:
                consensus_decision = 'SELL'
            else:
                consensus_decision = 'WAIT'
            
            consensus = {
                'consensus_decision': consensus_decision,
                'votes': {'BUY': buy_count, 'SELL': sell_count, 'WAIT': wait_count},
                'average_confidence': round(confidence_avg, 2),
                'providers_count': len(recommendations),
                'individual_recommendations': recommendations
            }
            
            return consensus
        
        return {'error': 'No recommendations received from any provider'}


def main():
    """Test function"""
    try:
        with open('scalping_market_data.json', 'r') as f:
            market_data = json.load(f)
    except FileNotFoundError:
        logger.error("scalping_market_data.json not found. Run mt5_scalping_collector.py first.")
        return
    
    # Load config để lấy API keys
    try:
        with open('config.json', 'r') as f:
            config = json.load(f)
    except FileNotFoundError:
        logger.error("config.json not found.")
        return
    
    api_keys = config.get('api_keys', {})
    use_consensus = config.get('use_consensus', True)  # Default to True
    
    # Đếm số providers có API key hợp lệ
    valid_providers = {k: v for k, v in api_keys.items() if v and v.strip()}
    
    if not valid_providers:
        logger.error("No valid API keys found in config.json")
        return
    
    # Nếu có nhiều hơn 1 provider, luôn dùng consensus
    if len(valid_providers) > 1 or use_consensus:
        # Sử dụng consensus từ nhiều providers
        logger.info(f"Using consensus mode with {len(valid_providers)} provider(s)...")
        advisor = ScalpingLLMAdvisor()
        result = advisor.get_consensus(market_data, api_keys)
        
        if 'error' not in result:
            print("\n" + "="*60)
            print("SCALPING TRADING CONSENSUS")
            print("="*60)
            print(json.dumps(result, indent=2))
            
            with open('scalping_recommendation.json', 'w') as f:
                json.dump(result, f, indent=2)
            
            logger.info("Consensus saved to scalping_recommendation.json")
        else:
            logger.error(result['error'])
    else:
        # Chỉ có 1 provider, dùng single mode
        primary_provider = list(valid_providers.keys())[0]
        api_key = valid_providers[primary_provider]
        
        logger.info(f"Single provider mode: {primary_provider}")
        advisor = ScalpingLLMAdvisor(provider=primary_provider, prompt_mode='detailed')
        if not advisor.set_api_key(api_key):
            logger.error(f"Invalid API key for {primary_provider}")
            return
        
        recommendation = advisor.get_trading_advice(market_data)
        
        if recommendation:
            print("\n" + "="*60)
            print("SCALPING TRADING RECOMMENDATION")
            print("="*60)
            print(json.dumps(recommendation, indent=2))
            
            with open('scalping_recommendation.json', 'w') as f:
                json.dump(recommendation, f, indent=2)
            
            logger.info("Recommendation saved to scalping_recommendation.json")
        else:
            logger.error("Failed to get recommendation")


if __name__ == "__main__":
    main()