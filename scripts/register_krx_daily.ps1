# Registers one-time Windows task KrxDailyBackfill (2026-12-17) - re-run this file to re-create it (resumes where it stopped).
# KRX all-stock daily prices 2014-08~ for research (pykrx, read only, .env KRX_ID/KRX_PW) -> docs_cache\lab\krx_daily.
# About 3,200 weekdays x ~1.5 s = ~80 min. Must not overlap MarketBreadth (18:30, same KRX login).
# Same principal style as the other tasks (current user, interactive - runs only while logged on).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1)
$action = New-ScheduledTaskAction -Execute "$root\scripts\krx_daily.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'KrxDailyBackfill' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'KRX all-stock daily prices incl. delisted (read only) for research - scripts\krx_daily.py (lab_triple_ma)'
