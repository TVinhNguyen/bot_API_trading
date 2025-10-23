# Trading Bot Manager Script
# Quản lý bot dễ dàng hơn

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet('start', 'stop', 'status', 'logs', 'test')]
    [string]$Action = 'start'
)

$BotPath = "d:\VS\trading"

function Start-Bot {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "STARTING TRADING BOT SCHEDULER" -ForegroundColor Cyan
    Write-Host "Bot will run every 5 minutes" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
    
    # Check if already running
    $existing = Get-Process python -ErrorAction SilentlyContinue | Where-Object {$_.CommandLine -like "*run_bot_scheduler*"}
    if ($existing) {
        Write-Host "Bot is already running (PID: $($existing.Id))" -ForegroundColor Yellow
        return
    }
    
    # Start in background
    Write-Host "Starting bot in background..." -ForegroundColor Green
    Start-Process python -ArgumentList "run_bot_scheduler.py" -WorkingDirectory $BotPath -WindowStyle Hidden
    
    Start-Sleep -Seconds 2
    $process = Get-Process python -ErrorAction SilentlyContinue | Where-Object {$_.CommandLine -like "*run_bot_scheduler*"} | Select-Object -First 1
    
    if ($process) {
        Write-Host "✓ Bot started successfully (PID: $($process.Id))" -ForegroundColor Green
        Write-Host "  Use 'bot-manager.ps1 logs' to view logs" -ForegroundColor Gray
        Write-Host "  Use 'bot-manager.ps1 stop' to stop bot" -ForegroundColor Gray
    } else {
        Write-Host "✗ Failed to start bot" -ForegroundColor Red
    }
}

function Stop-Bot {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "STOPPING TRADING BOT" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
    
    $processes = Get-Process python -ErrorAction SilentlyContinue | Where-Object {$_.CommandLine -like "*run_bot_scheduler*"}
    
    if (-not $processes) {
        Write-Host "No bot process found" -ForegroundColor Yellow
        return
    }
    
    foreach ($proc in $processes) {
        Write-Host "Stopping process PID: $($proc.Id)..." -ForegroundColor Yellow
        Stop-Process -Id $proc.Id -Force
    }
    
    Start-Sleep -Seconds 1
    Write-Host "✓ Bot stopped" -ForegroundColor Green
}

function Get-BotStatus {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "TRADING BOT STATUS" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
    
    # Check scheduler process
    $scheduler = Get-Process python -ErrorAction SilentlyContinue | Where-Object {$_.CommandLine -like "*run_bot_scheduler*"}
    
    if ($scheduler) {
        Write-Host "Scheduler Status: RUNNING ✓" -ForegroundColor Green
        Write-Host "  PID: $($scheduler.Id)" -ForegroundColor Gray
        Write-Host "  Started: $($scheduler.StartTime)" -ForegroundColor Gray
        Write-Host "  CPU Time: $($scheduler.CPU) seconds" -ForegroundColor Gray
    } else {
        Write-Host "Scheduler Status: STOPPED ✗" -ForegroundColor Red
    }
    
    Write-Host ""
    
    # Check log files
    if (Test-Path "$BotPath\scheduler.log") {
        $logSize = (Get-Item "$BotPath\scheduler.log").Length / 1KB
        Write-Host "Scheduler Log: $([math]::Round($logSize, 2)) KB" -ForegroundColor Gray
        
        # Show last line
        $lastLine = Get-Content "$BotPath\scheduler.log" -Tail 1
        Write-Host "  Last entry: $lastLine" -ForegroundColor Gray
    }
    
    Write-Host ""
    
    if (Test-Path "$BotPath\trading_bot.log") {
        $logSize = (Get-Item "$BotPath\trading_bot.log").Length / 1KB
        Write-Host "Bot Log: $([math]::Round($logSize, 2)) KB" -ForegroundColor Gray
        
        # Show last line
        $lastLine = Get-Content "$BotPath\trading_bot.log" -Tail 1
        Write-Host "  Last entry: $lastLine" -ForegroundColor Gray
    }
    
    Write-Host ""
    
    # Check recommendations
    if (Test-Path "$BotPath\trading_recommendation.json") {
        $rec = Get-Content "$BotPath\trading_recommendation.json" | ConvertFrom-Json
        Write-Host "Last Trading Recommendation:" -ForegroundColor Cyan
        if ($rec.consensus_decision) {
            Write-Host "  Decision: $($rec.consensus_decision)" -ForegroundColor Gray
            Write-Host "  Confidence: $($rec.average_confidence)" -ForegroundColor Gray
        } elseif ($rec.decision) {
            Write-Host "  Decision: $($rec.decision)" -ForegroundColor Gray
            Write-Host "  Confidence: $($rec.confidence)" -ForegroundColor Gray
        }
    }
    
    Write-Host ""
}

function Show-Logs {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "TRADING BOT LOGS (Press Ctrl+C to exit)" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
    
    if (Test-Path "$BotPath\scheduler.log") {
        Get-Content "$BotPath\scheduler.log" -Tail 50 -Wait
    } else {
        Write-Host "No log file found" -ForegroundColor Yellow
    }
}

function Test-Bot {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "RUNNING BOT TEST (ONE CYCLE)" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
    
    Set-Location $BotPath
    python bot.py --once
}

# Main execution
switch ($Action) {
    'start' { Start-Bot }
    'stop' { Stop-Bot }
    'status' { Get-BotStatus }
    'logs' { Show-Logs }
    'test' { Test-Bot }
}
