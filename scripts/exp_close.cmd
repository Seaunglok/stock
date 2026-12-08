@echo off
REM Experiment sleeve - closing-auction trade (12-08 operator: "day trade, never past one night" -> buy at today's
REM close, sell at tomorrow's open). Weekdays 14:50 (task ExpClose, 40 min before the close):
REM settle leftovers -> ask Claude N3 (intraday news, today close -> tomorrow open) -> loss limit -> first-day funding
REM (sell part of 488770) -> 15:21 limit buy in the closing auction -> 15:31 check fills -> ledger.
REM Runs about 41 minutes. Manual rerun (only before 15:20 makes sense):  scripts\exp_close.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\i3 mkdir logs\i3
echo ==== exp close %DATE% %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\exp_live.py --phase close >> logs\i3\i3_task.log 2>&1
set RC=%ERRORLEVEL%
echo exp_close_exit=%RC% >> logs\i3\i3_task.log
exit /b %RC%
