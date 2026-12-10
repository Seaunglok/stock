# Registers Windows task OrderProbe (2026-12-10) - ONE run at 2026-12-11 10:30 (operator OK on 12-10).
# scripts\order_probe.cmd -> order_probe.py: 1-share limit buy at price -10% for KODEX Inverse (114800), cancel at once,
# keep Kiwoom's exact answer; if rejected, the same with TIGER 200 (102110). REAL ORDER then cancel.
# 10:30 = after ThemeSnapshot's 10:00 burst of Kiwoom calls (HTTP 429 risk) and well before ExpClose 14:50.
# Not StartWhenAvailable: the script refuses outside 09:30-14:30 anyway. Re-run this file to re-create (edit the date).
$ErrorActionPreference = 'Stop'
$root = 'D:\kiwoom_rest_study\multi_agent_kiwoom'
$trigger = New-ScheduledTaskTrigger -Once -At ([datetime]'2026-12-11T10:30:00')
$action = New-ScheduledTaskAction -Execute "$root\scripts\order_probe.cmd" -WorkingDirectory $root
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask -TaskName 'OrderProbe' -Force -Action $action -Settings $settings -Principal $principal `
    -Trigger $trigger `
    -Description 'One-shot order-path probe: 1-share far-below limit buy of the experiment-sleeve ETF, cancel, record Kiwoom answer - scripts\order_probe.py'
