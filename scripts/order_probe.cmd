@echo off
REM Order-path probe (2026-12-10 operator OK) - places a 1-share limit buy far below the price (cannot fill) for the
REM experiment-sleeve ETF and cancels it at once, keeping Kiwoom's exact answer. Why: the 12-10 15:21 closing buy was
REM rejected and the reason was thrown away. Task OrderProbe (one-shot 12-11 10:30). REAL ORDER (then cancel).
REM Result: logs\order_probe\<date>.json + Telegram. Manual:  scripts\order_probe.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\order_probe mkdir logs\order_probe
echo ==== order probe %DATE% %TIME% >> logs\order_probe\task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\order_probe.py >> logs\order_probe\task.log 2>&1
set RC=%ERRORLEVEL%
echo order_probe_exit=%RC% >> logs\order_probe\task.log
exit /b %RC%
