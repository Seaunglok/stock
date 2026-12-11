# Registers Windows task ExpClose (2026-12-08) - re-run this file to re-create it.
# 2026-12-11 operator "switch": the real experiment sleeve moved to a 09:00-10:00 morning trade (task ExpMorning).
# Weekdays 14:50 = 40 min before the close: N3 SHADOW only (scripts\exp_close.cmd -> llm_news_n3.py --shadow) -
# asks Claude N3 and records data\llm_news\n3.csv, NO ORDERS. Runs ~1 min.
# On a day with a later close (market_calendar.json) the script waits until close - 40 min itself.
# Not StartWhenAvailable: a late start is not a "before the close" question (the script also refuses after 15:20).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 14:50
$action = New-ScheduledTaskAction -Execute "$root\scripts\exp_close.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 3)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'ExpClose' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'N3 shadow: Claude intraday judgment (today close -> next open) recorded, no orders - scripts\llm_news_n3.py --shadow'
