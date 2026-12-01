@echo off
REM Theme leader 10:00 snapshot (read only, no orders) - run by Windows task ThemeSnapshot on weekdays 09:55.
REM Waits until session open + 60 min (scripts\market_session.py), then saves Kiwoom top turnover / institution estimate /
REM program flow to data\theme\YYYY-MM-DD.json for the THEME-S/N aggressive league members (scripts\lab_theme_fwd.py).
REM Manual test without waiting:  .venv\Scripts\python.exe scripts\theme_snapshot.py --no-wait --out <scratch folder>
cd /d D:\kiwoom_rest_study\multi_agent_kiwoom
if not exist logs\theme mkdir logs\theme
echo ==== snapshot %DATE% %TIME% >> logs\theme\snapshot.log
"D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe" scripts\theme_snapshot.py >> logs\theme\snapshot.log 2>&1
echo exit=%ERRORLEVEL% >> logs\theme\snapshot.log
