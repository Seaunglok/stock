@echo off
REM I3 live - trade at the opening auction (sells first, buys after 09:00 fill). Weekdays 08:50.
REM Manual test:  scripts\i3_trade.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\i3 mkdir logs\i3
REM Experiment sleeve first (12-08 operator: closing-auction buy, sell at the next opening auction - never held past
REM one night, scripts\exp_live.py). It only places market sell orders and exits, so I3 still orders in the same
REM opening auction right after. Quiet when nothing is held. Does not change RC.
echo ==== exp open %DATE% %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\exp_live.py --phase open >> logs\i3\i3_task.log 2>&1
echo exp_open_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
echo ==== trade %DATE% %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\i3_live.py --phase trade >> logs\i3\i3_task.log 2>&1
set RC=%ERRORLEVEL%
echo exit=%RC% >> logs\i3\i3_task.log
REM Experiment sleeve settle - after the 09:00 fill, books the morning sale into the sleeve ledger (I3 decide stops
REM while a sleeve order is unsettled). Sells at market now if the morning order could not be placed. Does not change RC.
echo ---- exp settle %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\exp_live.py --phase settle >> logs\i3\i3_task.log 2>&1
echo exp_settle_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
exit /b %RC%
