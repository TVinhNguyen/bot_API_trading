# HƯỚNG DẪN CHẠY BOT TỰ ĐỘNG

## Cách 1: Chạy Scheduler Python (Đơn giản nhất)

### Chạy trong terminal:
```bash
python run_bot_scheduler.py
```

### Hoặc double-click file:
```
start_scheduler.bat
```

Bot sẽ chạy tự động mỗi 5 phút.
Nhấn Ctrl+C để dừng.

---

## Cách 2: Windows Task Scheduler (Chạy khi khởi động máy)

### Bước 1: Mở Task Scheduler
- Nhấn `Win + R`
- Gõ `taskschd.msc`
- Enter

### Bước 2: Tạo Task mới
1. Click "Create Basic Task..."
2. Name: `Trading Bot Auto Run`
3. Description: `Run trading bot every 5 minutes`

### Bước 3: Trigger (Kích hoạt)
1. Chọn "When I log on" (khi đăng nhập)
2. Hoặc "At startup" (khi khởi động máy)

### Bước 4: Action (Hành động)
1. Chọn "Start a program"
2. Program/script: 
   ```
   C:\Path\To\Python\python.exe
   ```
   (Tìm đường dẫn bằng lệnh: `where python`)
   
3. Add arguments:
   ```
   run_bot_scheduler.py
   ```
   
4. Start in:
   ```
   d:\VS\trading
   ```

### Bước 5: Hoàn tất
- Click "Finish"
- Tick "Open the Properties dialog..."

### Bước 6: Cấu hình nâng cao
1. Tab "General":
   - ✓ Run whether user is logged on or not
   - ✓ Run with highest privileges
   
2. Tab "Conditions":
   - ✗ Start the task only if the computer is on AC power
   
3. Tab "Settings":
   - ✓ Allow task to be run on demand
   - ✓ Run task as soon as possible after a scheduled start is missed
   - If the task fails, restart every: 1 minute
   - Attempt to restart up to: 3 times

---

## Cách 3: Chạy Background với nohup (Linux-style trên Windows)

### Sử dụng PowerShell:
```powershell
Start-Process python -ArgumentList "run_bot_scheduler.py" -WindowStyle Hidden
```

### Hoặc tạo VBS script để chạy ẩn:
```vbs
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "python run_bot_scheduler.py", 0, False
```
Lưu thành `run_hidden.vbs` và double-click để chạy.

---

## Kiểm tra Bot đang chạy

### Xem log:
```bash
# Xem log scheduler
Get-Content scheduler.log -Tail 50 -Wait

# Xem log bot
Get-Content trading_bot.log -Tail 50 -Wait
```

### Dừng bot:
- Nếu chạy trong terminal: Nhấn `Ctrl+C`
- Nếu chạy background: Tìm process và kill
  ```powershell
  Get-Process python | Where-Object {$_.CommandLine -like "*run_bot_scheduler*"} | Stop-Process
  ```

---

## Lưu ý quan trọng

1. **MT5 phải luôn mở** khi bot chạy
2. **Kiểm tra API keys** trong config.json
3. **Kiểm tra log files** thường xuyên:
   - `scheduler.log` - Log của scheduler
   - `trading_bot.log` - Log của bot
   - `trade_history.json` - Lịch sử giao dịch
4. **Đảm bảo kết nối internet** ổn định
5. **Backup config.json** và các file quan trọng

---

## Troubleshooting

### Bot không chạy:
1. Kiểm tra MT5 đã mở chưa
2. Kiểm tra API keys trong config.json
3. Xem log lỗi trong scheduler.log

### Bot chạy nhưng không trade:
1. Kiểm tra điều kiện min_confidence trong config.json
2. Xem recommendations trong trading_recommendation.json
3. Kiểm tra account balance và positions hiện tại

### Bot bị timeout:
- Tăng timeout trong run_bot_scheduler.py (dòng timeout=300)
- Kiểm tra kết nối API có bị chậm không
