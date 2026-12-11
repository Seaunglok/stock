# Registers Windows task ExpMorning (2026-12-11) - re-run this file to re-create it.
# Weekdays 08:40 = 20 min before the open: experiment sleeve morning trade (scripts\exp_morning.cmd ->
# exp_live.py --phase morning). REAL ORDERS when .env EXP_DRY_RUN=false. Runs ~82 min (08:55 buy, 10:00 sell, 10:01 check).
# On a day with a later open (market_calendar.json) the script waits until open - 20 min itself.
# StartWhenAvailable: if the PC logs on after 08:40 the task still runs - it buys only before 08:55 (open - 5 min) and
# otherwise sends a critical "late" alert without ordering.
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 08:40
$action = New-ScheduledTaskAction -Execute "$root\scripts\exp_morning.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 4)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'ExpMorning' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'Experiment sleeve: Claude N4 morning judgment -> opening-auction buy -> 10:00 sell - scripts\exp_live.py'
