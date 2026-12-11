@echo off
REM Experiment sleeve morning trade (2026-12-11 operator: "switch" - closing-auction trade -> 09:00-10:00).
REM Weekdays 08:40 (task ExpMorning): Claude N4 (overnight US + news; 09:00 open -> 10:00) -> 08:55 opening-auction
REM limit buy (TIGER 200 or KODEX inverse, limit = prev close +5%) -> 09:00:45 check, cancel unfilled -> 10:00 market sell
REM -> 10:01 settle. REAL ORDERS when .env EXP_DRY_RUN=false. Own log file (the I3 batch writes i3_task.log at 08:50).
REM Manual rerun only makes sense before 08:55:  scripts\exp_morning.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\exp mkdir logs\exp
echo ==== exp morning %DATE% %TIME% >> logs\exp\exp_morning_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\exp_live.py --phase morning >> logs\exp\exp_morning_task.log 2>&1
set RC=%ERRORLEVEL%
echo exp_morning_exit=%RC% >> logs\exp\exp_morning_task.log
exit /b %RC%
