"""
LLM Trading Advisor API Client
Gửi market data đến LLM APIs (Claude, ChatGPT, Gemini) để nhận tư vấn trading
"""

import json
import requests
from typing import Dict, Any, Optional, Literal
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMTradingAdvisor:
    """Class để giao tiếp với các LLM APIs"""
    
    # System prompt cho trading
    TRADING_SYSTEM_PROMPT = """You are a professional Forex trading advisor specializing in XAUUSD (Gold).

Your task is to analyze the provided market data and give clear trading recommendations.

IMPORTANT RULES:
1. Always provide a clear decision: BUY, SELL, or WAIT
2. If recommending BUY or SELL, you MUST provide:
   - Entry price
   - Stop Loss (SL)
   - Take Profit (TP)
   - Position size suggestion (as % of account)
3. Explain your reasoning based on:
   - Trend alignment across timeframes (H4, H1, M15)
   - Momentum indicators (RSI, MACD)
   - Key support/resistance levels
   - Risk/reward ratio
4. Be conservative - only recommend trades with minimum 1:2 risk/reward ratio
5. Keep your response concise and actionable

Response format:
{
  "decision": "BUY" | "SELL" | "WAIT",
  "confidence": 1-10,
  "entry_price": float or null,
  "stop_loss": float or null,
  "take_profit": float or null,
  "position_size_pct": float or null,
  "reasoning": "Brief explanation",
  "risk_reward_ratio": float or null
}"""
    
    def __init__(self, provider: Literal['anthropic', 'openai', 'google', 'deepseek'] = 'anthropic'):
        """
        Khởi tạo LLM client
        
        Args:
            provider: Nhà cung cấp LLM ('anthropic', 'openai', 'google', 'deepseek')
        """
        self.provider = provider
        self.api_key = None
        
    def set_api_key(self, api_key: str):
        """Set API key cho provider"""
        if api_key and api_key.strip() and api_key != "YOUR_ANTHROPIC_API_KEY":
            self.api_key = api_key
            logger.info(f"API key set for {self.provider}")
            return True
        else:
            logger.warning(f"Invalid or empty API key for {self.provider}")
            self.api_key = None
            return False
    
    def _call_anthropic(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Gọi Claude API (Anthropic)
        
        Args:
            market_data: Dictionary chứa market summary
            
        Returns:
            Trading recommendation từ Claude
        """
        if not self.api_key:
            logger.error("API key not set for Anthropic")
            return None
        
        url = "https://api.anthropic.com/v1/messages"
        
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        # Tạo user message
        user_message = f"""Analyze this market data and provide a trading recommendation:

{json.dumps(market_data, indent=2)}

Respond ONLY with valid JSON matching the specified format."""
        
        payload = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1024,
            "system": self.TRADING_SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": user_message
                }
            ]
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            content = result['content'][0]['text']
            
            # Parse JSON từ response
            # Claude có thể wrap JSON trong markdown code blocks
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'claude'
            recommendation['timestamp'] = datetime.now().isoformat()
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Anthropic API error: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Claude response as JSON: {e}")
            logger.error(f"Raw content: {content}")
            return None
    
    def _call_openai(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Gọi ChatGPT API (OpenAI)
        
        Args:
            market_data: Dictionary chứa market summary
            
        Returns:
            Trading recommendation từ ChatGPT
        """
        if not self.api_key:
            logger.error("API key not set for OpenAI")
            return None
        
        url = "https://api.openai.com/v1/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        user_message = f"""Analyze this market data and provide a trading recommendation:

{json.dumps(market_data, indent=2)}

Respond ONLY with valid JSON matching the specified format."""
        
        payload = {
            "model": "gpt-4-turbo-preview",
            "messages": [
                {
                    "role": "system",
                    "content": self.TRADING_SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": user_message
                }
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
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"OpenAI API error: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse ChatGPT response as JSON: {e}")
            return None
    
    def _call_google(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Gọi Gemini API (Google)
        
        Args:
            market_data: Dictionary chứa market summary
            
        Returns:
            Trading recommendation từ Gemini
        """
        if not self.api_key:
            logger.error("API key not set for Google")
            return None
        
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent"
        
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": self.api_key
        }
        
        user_message = f"""{self.TRADING_SYSTEM_PROMPT}

Now analyze this market data and provide a trading recommendation:

{json.dumps(market_data, indent=2)}

Respond ONLY with valid JSON matching the specified format."""
        
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": user_message
                        }
                    ]
                }
            ],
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
            
            # Parse JSON từ response
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'gemini'
            recommendation['timestamp'] = datetime.now().isoformat()
            
            return recommendation
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Google API error: {e}")
            if hasattr(e.response, 'text'):
                logger.error(f"Response text: {e.response.text}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            logger.error(f"Raw content: {content}")
            return None
    
    def _call_deepseek(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Gọi DeepSeek API (via OpenRouter)
        
        Args:
            market_data: Dictionary chứa market summary
            
        Returns:
            Trading recommendation từ DeepSeek
        """
        if not self.api_key:
            logger.error("API key not set for DeepSeek")
            return None
        
        url = "https://openrouter.ai/api/v1/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://trading-system.local",
            "X-Title": "LLM Trading System"
        }
        
        user_message = f"""Analyze this market data and provide a trading recommendation:

{json.dumps(market_data, indent=2)}

Respond ONLY with valid JSON matching the specified format."""
        
        payload = {
            "model": "deepseek/deepseek-r1-0528-qwen3-8b:free",
            "messages": [
                {
                    "role": "system",
                    "content": self.TRADING_SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": user_message
                }
            ],
            "temperature": 0.3,
            "response_format": {"type": "json_object"}
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            # Parse JSON từ response
            if '```json' in content:
                content = content.split('```json')[1].split('```')[0].strip()
            elif '```' in content:
                content = content.split('```')[1].split('```')[0].strip()
            
            recommendation = json.loads(content)
            recommendation['provider'] = 'deepseek'
            recommendation['timestamp'] = datetime.now().isoformat()
            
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
    
    def get_trading_advice(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Lấy lời khuyên trading từ LLM
        
        Args:
            market_data: Dictionary chứa market summary
            
        Returns:
            Trading recommendation hoặc None nếu lỗi
        """
        logger.info(f"Getting trading advice from {self.provider}...")
        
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
                     Ví dụ: {'anthropic': 'sk-...', 'openai': 'sk-...'}
        
        Returns:
            Dictionary chứa recommendations từ tất cả providers và consensus
        """
        recommendations = {}
        
        for provider, key in api_keys.items():
            # Chỉ gọi API nếu key hợp lệ (không rỗng)
            if not key or not key.strip():
                logger.info(f"Skipping {provider}: API key is empty")
                continue
                
            advisor = LLMTradingAdvisor(provider)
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
    """Hàm main để test"""
    # Load market data từ file
    try:
        with open('market_summary.json', 'r') as f:
            market_data = json.load(f)
    except FileNotFoundError:
        logger.error("market_summary.json not found. Run mt5_data_collector.py first.")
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
        advisor = LLMTradingAdvisor()
        result = advisor.get_consensus(market_data, api_keys)
        
        if 'error' not in result:
            print("\n" + "="*60)
            print("TRADING CONSENSUS")
            print("="*60)
            print(json.dumps(result, indent=2))
            
            with open('trading_recommendation.json', 'w') as f:
                json.dump(result, f, indent=2)
            
            logger.info("Consensus saved to trading_recommendation.json")
        else:
            logger.error(result['error'])
    else:
        # Chỉ có 1 provider, dùng single mode
        primary_provider = list(valid_providers.keys())[0]
        api_key = valid_providers[primary_provider]
        
        logger.info(f"Single provider mode: {primary_provider}")
        advisor = LLMTradingAdvisor(provider=primary_provider)
        if not advisor.set_api_key(api_key):
            logger.error(f"Invalid API key for {primary_provider}")
            return
        
        recommendation = advisor.get_trading_advice(market_data)
        
        if recommendation:
            print("\n" + "="*60)
            print("TRADING RECOMMENDATION")
            print("="*60)
            print(json.dumps(recommendation, indent=2))
            
            # Lưu recommendation
            with open('trading_recommendation.json', 'w') as f:
                json.dump(recommendation, f, indent=2)
            
            logger.info("Recommendation saved to trading_recommendation.json")
        else:
            logger.error("Failed to get recommendation")


if __name__ == "__main__":
    main()