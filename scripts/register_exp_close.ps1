# Registers Windows task ExpClose (2026-12-08) - re-run this file to re-create it.
# Weekdays 14:50 = 40 min before the close: experiment sleeve closing-auction trade (scripts\exp_close.cmd ->
# exp_live.py --phase close). REAL ORDERS when .env EXP_DRY_RUN=false. Runs ~41 min (waits for 15:21 buy, 15:31 check).
# On a day with a later close (market_calendar.json) the script waits until close - 40 min itself.
# Not StartWhenAvailable: a late start must not buy outside the closing auction (the script also refuses outside its window).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 14:50
$action = New-ScheduledTaskAction -Execute "$root\scripts\exp_close.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'ExpClose' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'Experiment sleeve: Claude N3 intraday judgment -> closing-auction buy (sold at next open) - scripts\exp_live.py'
