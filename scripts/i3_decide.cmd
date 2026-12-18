@echo off
REM I3 live - decide target weight from today's close. Weekdays 15:50 (after 15:35 guard).
REM I3_DRY_RUN (default true in code) controls whether the next trade phase sends real orders.
REM Manual test:  scripts\i3_decide.cmd
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\i3 mkdir logs\i3
echo ==== decide %DATE% %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\i3_live.py --phase decide >> logs\i3\i3_task.log 2>&1
set RC=%ERRORLEVEL%
echo exit=%RC% >> logs\i3\i3_task.log
REM I3 challenger league (shadow, no orders) - runs after decide; its failure does not change RC.
echo ---- league %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\i3_shadow.py >> logs\i3\i3_task.log 2>&1
echo league_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Minute bars (Kiwoom keeps only ~900 recent bars - collect daily or lose them). Does not change RC.
echo ---- minutes %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\collect_i3_minutes.py >> logs\i3\i3_task.log 2>&1
echo minutes_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Aggressive league (shadow, no orders: ORB + fear buy) - after minutes, since ORB needs today's minute bars.
REM Does not change RC.
echo ---- aggr %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\aggr_shadow.py >> logs\i3\i3_task.log 2>&1
echo aggr_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Market journal close (market-wide flows, news, DART - read only). Before notion, which adds its Notion row.
REM Does not change RC.
echo ---- journal %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\market_journal.py --phase close >> logs\i3\i3_task.log 2>&1
echo journal_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM News/macro feature log (one row per day from the journal - forward-only research, judged at 120 days). Does not change RC.
echo ---- features %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\market_features.py >> logs\i3\i3_task.log 2>&1
echo features_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Notion daily records (DB rows only - see docs\notion-guide.md). Last, so it sees decide+league. Does not change RC;
REM its own check step sends a Telegram alert when the sync did not finish.
echo ---- notion %TIME% >> logs\i3\i3_task.log
call scripts\i3_notion.cmd
echo notion_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Claude news judgment (forward-only research since 11-25, judged at 120 records - scripts\llm_news.py).
REM Asks headless claude once per trading day with no tools/MCP/settings, outside the project folder. Last, so a
REM slow or failed call cannot delay anything above. Does not change RC; a failure sends a Telegram warning.
echo ---- llm_news %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\llm_news.py >> logs\i3\i3_task.log 2>&1
echo llm_news_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM Claude news judgment N2 (12-03 - same text, question without a 'flat/unsure' answer: up or down + confidence).
REM Separate clean call after N1, so N2 never sees N1's answer - scripts\llm_news_n2.py. Does not change RC.
echo ---- llm_news_n2 %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\llm_news_n2.py >> logs\i3\i3_task.log 2>&1
echo llm_news_n2_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM N4 tags (12-18, report only): where each morning N4 call stood - open gap (prev 15:30 close -> 09:00 open) and the
REM overnight S&P500, follow vs fade. No outcome is written (L5 is judged at 120 days). Needs today's minute bars (above).
REM Reads files only, no network. Does not change RC.
echo ---- n4_tags %TIME% >> logs\i3\i3_task.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\llm_news_n4.py --tag >> logs\i3\i3_task.log 2>&1
echo n4_tags_exit=%ERRORLEVEL% >> logs\i3\i3_task.log
REM (The experiment sleeve no longer runs here - 12-08 it moved to the closing auction: scripts\exp_close.cmd at 14:50.)
exit /b %RC%