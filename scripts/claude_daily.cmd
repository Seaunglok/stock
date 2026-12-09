@echo off
REM ClaudeCliDaily launcher (12-09). Task: cmd.exe /k scripts\claude_daily.cmd at 09:00 -> interactive Claude Code
REM session with Remote Control (claude.ai/code, mobile app). Re-register: scripts\register_claude_daily.ps1
REM Why a launcher: 12-09 09:00:01 cmd printed only "Access is denied" - claude.exe never started, the window stayed
REM empty all morning. Minutes later the same exe ran fine (signature valid, ACL normal, no Windows event; the active
REM antivirus is ALYac, Defender is off - its log is encrypted, so the exact blocker is not confirmed).
REM So: probe "claude --version" up to TRIES times, WAIT seconds apart, log every try, then start the session.
REM All probes fail -> Telegram notice (not critical - no orders here) and still try once (the window shows the error).
REM Test knobs (tests\test_claude_daily.py): CLAUDE_DAILY_EXE, CLAUDE_DAILY_TRIES, CLAUDE_DAILY_WAIT,
REM CLAUDE_DAILY_LOG, CLAUDE_DAILY_NO_ALERT.
setlocal
cd /d "%~dp0.."
set "CLAUDE=%USERPROFILE%\.local\bin\claude.exe"
if defined CLAUDE_DAILY_EXE set "CLAUDE=%CLAUDE_DAILY_EXE%"
set /a TRIES=10
if defined CLAUDE_DAILY_TRIES set /a TRIES=%CLAUDE_DAILY_TRIES%
set /a WAIT=30
if defined CLAUDE_DAILY_WAIT set /a WAIT=%CLAUDE_DAILY_WAIT%
set "LOG=logs\claude_daily\launch.log"
if defined CLAUDE_DAILY_LOG set "LOG=%CLAUDE_DAILY_LOG%"
for %%D in ("%LOG%") do if not exist "%%~dpD" mkdir "%%~dpD"
set /a N=0

:probe
set /a N+=1
"%CLAUDE%" --version >nul 2>&1
set RC=%errorlevel%
if "%RC%"=="0" goto run
>>"%LOG%" echo [%date% %time%] probe %N%/%TRIES% failed rc=%RC%
if %N% geq %TRIES% goto giveup
set /a P=WAIT+1
ping -n %P% 127.0.0.1 >nul
goto probe

:giveup
>>"%LOG%" echo [%date% %time%] give up after %N% probes - Telegram notice, one last try
if not defined CLAUDE_DAILY_NO_ALERT ".venv\Scripts\python.exe" scripts\claude_daily_alert.py %N% "%LOG%"

:run
>>"%LOG%" echo [%date% %time%] start session (probe %N%)
"%CLAUDE%" --remote-control multi_agent_kiwoom --permission-mode default
>>"%LOG%" echo [%date% %time%] session ended rc=%errorlevel%
endlocal
