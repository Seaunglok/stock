@echo off
REM N3 shadow (2026-12-11 operator: "switch" - the real experiment sleeve moves to a 09:00-10:00 morning trade, the
REM closing-auction trade becomes a shadow). Weekdays 14:50 (task ExpClose): waits for 40 min before the close, checks
REM Kiwoom has today's KODEX200 bar (holiday -> no ask), asks Claude N3 (intraday news, today close -> tomorrow open)
REM and records data\llm_news\n3.csv + one Telegram line. NO ORDERS. The old closing-trade code (phase close) is
REM kept in code but not scheduled. Manual rerun (only before 15:20 makes sense):  scripts\exp_close.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\i3 mkdir logs\i3
echo ==== n3 shadow %DATE% %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\llm_news_n3.py --shadow >> logs\i3\i3_task.log 2>&1
set RC=%ERRORLEVEL%
echo n3_shadow_exit=%RC% >> logs\i3\i3_task.log
exit /b %RC%
