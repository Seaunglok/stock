# Registers Windows task MarketBreadth (2026-12-03) - re-run this file to re-create it.
# Daily 18:30: KOSPI advance/decline counts from KRX (pykrx, read only, .env KRX_ID/KRX_PW).
# First runs backfill 2001~ (about 6,400 days, ~1 s each, resumable); afterwards 1 row a day.
# Same principal style as the other tasks (current user, interactive - runs only while logged on).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Daily -At 18:30
$action = New-ScheduledTaskAction -Execute "$root\scripts\market_breadth.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'MarketBreadth' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'KOSPI advance/decline counts history (KRX, read only) for breadth-thrust research - scripts\market_breadth.py'
