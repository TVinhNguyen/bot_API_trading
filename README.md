# 🤖 LLM Trading Bot - MT5 Auto Trading System

Hệ thống trading tự động sử dụng AI (LLM) để phân tích thị trường và thực thi giao dịch trên MetaTrader 5.

## 📋 Tính năng

- ✅ **Multi-LLM Consensus**: Hỗ trợ Claude, ChatGPT, Gemini, DeepSeek
- ✅ **Multi-Timeframe Analysis**: H4, H1, M15, M5
- ✅ **Smart Entry/SL/TP**: Dựa trên S/R levels, Fibonacci, Swing points
- ✅ **Dual Strategy**: Trading (H4/H1/M15) + Scalping (M5)
- ✅ **Auto Execution**: Tự động thực thi lệnh trên MT5
- ✅ **Risk Management**: Quản lý rủi ro theo % account
- ✅ **Scheduler**: Chạy tự động mỗi 5 phút

## 🚀 Cài đặt

### 1. Yêu cầu hệ thống

- Windows 10/11
- Python 3.8+
- MetaTrader 5
- API Keys từ ít nhất 1 trong các providers: Anthropic, OpenAI, Google, OpenRouter

### 2. Clone repository

```bash
git clone <your-repo-url>
cd trading
```

### 3. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

### 4. Cấu hình

```bash
# Copy template config
copy config.example.json config.json

# Mở config.json và điền API keys của bạn
notepad config.json
```

**Cấu hình quan trọng:**
```json
{
  "symbol": "XAUUSDm",          // Symbol để trade
  "risk_pct": 1.0,              // % rủi ro mỗi lệnh
  "min_confidence": 6,          // Confidence tối thiểu (1-10)
  "api_keys": {
    "google": "YOUR_KEY_HERE",  // Điền API key thật
    "deepseek": "YOUR_KEY_HERE"
  }
}
```

### 5. Kiểm tra MT5

- Mở MetaTrader 5
- Đăng nhập tài khoản
- Enable Auto Trading (Ctrl+E)
- Tools → Options → Expert Advisors:
  - ✅ Allow automated trading
  - ✅ Allow DLL imports

## 📖 Sử dụng

### Test một lần (khuyến nghị test trước)

```bash
python bot.py --once
```

### Chạy tự động mỗi 5 phút

**Cách 1: Sử dụng Bot Manager (PowerShell)**
```powershell
# Khởi động
.\bot-manager.ps1 start

# Xem trạng thái
.\bot-manager.ps1 status

# Xem logs
.\bot-manager.ps1 logs

# Dừng
.\bot-manager.ps1 stop
```

**Cách 2: Chạy trực tiếp**
```bash
python run_bot_scheduler.py
```

**Cách 3: Chạy ẩn background**
```bash
# Double-click file này
run_hidden.vbs
```

Xem chi tiết: [SCHEDULER_GUIDE.md](SCHEDULER_GUIDE.md)

## 📁 Cấu trúc Project

```
trading/
├── bot.py                              # Main bot controller
├── mt5_data_collector.py               # Thu thập dữ liệu trading (H4/H1/M15)
├── MT5_Scalping_Data_Collector.py      # Thu thập dữ liệu scalping (M5)
├── llm_trading_advisor.py              # LLM advisor cho trading
├── llm_trading_scalping_advisor.py     # LLM advisor cho scalping
├── scalping_llm_prompt.py              # Prompt template cho scalping
├── trading_executor.py                 # Thực thi lệnh trên MT5
├── run_bot_scheduler.py                # Scheduler (chạy mỗi 5 phút)
├── bot-manager.ps1                     # PowerShell manager script
├── config.json                         # Cấu hình (GIT IGNORED!)
├── config.example.json                 # Template cấu hình
├── requirements.txt                    # Python dependencies
├── .gitignore                          # Git ignore rules
└── SCHEDULER_GUIDE.md                  # Hướng dẫn scheduler

Generated files (auto-created):
├── market_summary.json                 # Dữ liệu thị trường trading
├── scalping_market_data.json           # Dữ liệu thị trường scalping
├── trading_recommendation.json         # Khuyến nghị từ LLM (trading)
├── scalping_recommendation.json        # Khuyến nghị từ LLM (scalping)
├── trade_history.json                  # Lịch sử giao dịch
├── trading_bot.log                     # Log của bot
└── scheduler.log                       # Log của scheduler
```

## 🔄 Quy trình hoạt động

```
1. Thu thập dữ liệu MT5
   ├── mt5_data_collector.py (H4, H1, M15)
   └── MT5_Scalping_Data_Collector.py (H1, M15, M5)
   
2. Gọi LLM Advisors
   ├── llm_trading_advisor.py → trading_recommendation.json
   └── llm_trading_scalping_advisor.py → scalping_recommendation.json
   
3. Chọn tín hiệu tốt nhất
   └── So sánh TẤT CẢ recommendations từ mọi provider
   
4. Kiểm tra điều kiện
   ├── Confidence >= min_confidence
   ├── Risk/Reward >= 1.5
   └── Chưa có position đang mở
   
5. Thực thi giao dịch
   └── trading_executor.py → MT5
```

## ⚙️ Cấu hình nâng cao

### Thay đổi tần suất chạy

Sửa file `run_bot_scheduler.py`:
```python
# Thay đổi từ 300 (5 phút) sang giá trị khác
time.sleep(300)  # Đơn vị: giây
```

### Thay đổi min_confidence

Sửa `config.json`:
```json
{
  "min_confidence": 7  // Càng cao càng ít trade, càng thấp càng nhiều trade
}
```

### Thay đổi risk per trade

Sửa `config.json`:
```json
{
  "risk_pct": 0.5  // Giảm xuống 0.5% cho an toàn hơn
}
```

## 🔍 Monitoring

### Xem logs realtime

```powershell
# Scheduler logs
Get-Content scheduler.log -Tail 50 -Wait

# Bot logs
Get-Content trading_bot.log -Tail 50 -Wait
```

### Kiểm tra recommendations

```bash
# Trading recommendation
type trading_recommendation.json

# Scalping recommendation
type scalping_recommendation.json

# Trade history
type trade_history.json
```

## ⚠️ Lưu ý quan trọng

1. **KHÔNG commit file `config.json`** vào Git (chứa API keys)
2. **Luôn test với `--once`** trước khi chạy tự động
3. **MT5 phải luôn mở** khi bot chạy
4. **Kiểm tra Auto Trading enabled** trong MT5
5. **Backup `trade_history.json`** thường xuyên
6. **Monitor logs** để phát hiện lỗi sớm
7. **Bắt đầu với risk_pct nhỏ** (0.5-1.0%)

## 🐛 Troubleshooting

### Bot không chạy
- Kiểm tra MT5 đã mở chưa
- Kiểm tra API keys trong `config.json`
- Xem logs: `scheduler.log`, `trading_bot.log`

### Bot không trade
- Kiểm tra `min_confidence` có quá cao không
- Xem recommendations: có BUY/SELL nào không?
- Kiểm tra đã có position đang mở chưa

### API timeout
- Tăng timeout trong các file `*_advisor.py`
- Kiểm tra kết nối internet

## 📊 Logs & History

- `scheduler.log` - Log của scheduler
- `trading_bot.log` - Log chi tiết của bot
- `trade_history.json` - Lịch sử tất cả giao dịch
- `market_summary.json` - Dữ liệu thị trường mới nhất
- `*_recommendation.json` - Khuyến nghị từ LLM

## 🛡️ Security

- ✅ File `config.json` đã được ignore trong Git
- ✅ Không bao giờ commit API keys
- ✅ Sử dụng `config.example.json` làm template
- ✅ Backup config nhưng KHÔNG share công khai

## 📝 License

Private project - All rights reserved

## 🤝 Support

Nếu gặp vấn đề, kiểm tra:
1. Logs files
2. MT5 connection status
3. API quotas/limits
4. Network connection

---

**Happy Trading! 🚀📈**
