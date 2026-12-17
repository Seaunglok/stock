@echo off
REM KRX all-stock daily prices for research (pykrx, read only, incl. later-delisted stocks) - resumes from docs_cache\lab\krx_daily.
REM One-time Windows task KrxDailyBackfill (2026-12-17) so it survives the Claude session. Needs .env KRX_ID / KRX_PW.
REM Do not run at the same time as MarketBreadth (18:30) - same KRX login.
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\lab mkdir logs\lab
echo ==== krx_daily %DATE% %TIME% >> logs\lab\krx_daily.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\krx_daily.py >> logs\lab\krx_daily.log 2>&1
echo exit=%ERRORLEVEL% >> logs\lab\krx_daily.log
