@echo off
REM KOSPI advance/decline counts (KRX via pykrx, read only) - resumes from data\market_breadth\kospi.csv.
REM Windows task MarketBreadth (daily 18:30) so it survives the Claude session. First runs backfill 2001~, then 1 row a day.
REM Manual:  schtasks /run /tn MarketBreadth   (or run this file). Needs .env KRX_ID / KRX_PW.
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\market_breadth mkdir logs\market_breadth
echo ==== breadth %DATE% %TIME% >> logs\market_breadth\run.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\market_breadth.py >> logs\market_breadth\run.log 2>&1
echo exit=%ERRORLEVEL% >> logs\market_breadth\run.log
