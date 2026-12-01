# Registers Windows task ThemeSnapshot (2026-12-01) - re-run this file to re-create it.
# Weekdays 09:55; the script itself waits until session open + 60 min (10:00, or 11:00 on a 10:00-open day).
# Read only (Kiwoom queries, no orders). Same principal style as the other tasks (current user, interactive).
# Not StartWhenAvailable: a late start would snapshot a different time than declared (the script marks it 'late' anyway).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 09:55
$action = New-ScheduledTaskAction -Execute "$root\scripts\theme_snapshot.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'ThemeSnapshot' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'Theme leader 10:00 snapshot for THEME-S/N shadow members (read only) - scripts\theme_snapshot.py'
