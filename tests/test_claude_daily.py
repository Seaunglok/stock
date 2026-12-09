"""09:00 원격 제어 세션 런처 `scripts/claude_daily.cmd` — 12-09 09:00 cmd 창에 '액세스가 거부되었습니다.' 한 줄만 남고
claude.exe 가 안 떴다(몇 분 뒤엔 같은 파일이 잘 돌았다). 시험은 실제 cmd 로 런처를 돌리고, 실행 거부 권한을 건 exe 로
같은 '액세스 거부'를 만든다(목 아님 — 실제 CreateProcess 가 거부한다)."""
from __future__ import annotations

import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
CMD = _ROOT / "scripts" / "claude_daily.cmd"
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows cmd 배치")


def _run(tmp_path: Path, exe: Path, tries: int = 3) -> str:
    log = tmp_path / "logs" / "launch.log"
    env = {**os.environ, "CLAUDE_DAILY_EXE": str(exe), "CLAUDE_DAILY_TRIES": str(tries), "CLAUDE_DAILY_WAIT": "0",
           "CLAUDE_DAILY_LOG": str(log), "CLAUDE_DAILY_NO_ALERT": "1"}
    subprocess.run(["cmd", "/c", str(CMD)], env=env, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    return log.read_text(encoding="ascii", errors="replace")


@pytest.fixture
def denied_exe(tmp_path):
    """실행 권한을 뺀 exe — 12-09 아침처럼 cmd 가 'Access is denied.'(rc 1)를 낸다."""
    exe = tmp_path / "denied.exe"
    shutil.copy(r"C:\Windows\System32\whoami.exe", exe)
    user = getpass.getuser()
    subprocess.run(["icacls", str(exe), "/deny", f"{user}:(X)"], check=True, capture_output=True)
    yield exe
    subprocess.run(["icacls", str(exe), "/remove:d", user], capture_output=True)


def test_access_denied_is_retried_logged_and_given_up(tmp_path, denied_exe):
    log = _run(tmp_path, denied_exe, tries=3)
    fails = [ln for ln in log.splitlines() if "failed rc=" in ln]
    assert [f.split("probe ")[1].split(" ")[0] for f in fails] == ["1/3", "2/3", "3/3"]
    assert all(f.endswith("rc=5") for f in fails)                 # 5 = ERROR_ACCESS_DENIED (없는 파일이면 9009)
    assert "give up after 3 probes" in log
    assert log.index("give up") < log.index("start session (probe 3)") < log.index("session ended")   # 마지막 한 번은 해 본다


def test_working_exe_starts_session_on_first_probe(tmp_path):
    log = _run(tmp_path, Path(sys.executable))     # python --version 은 0 — 세션 줄의 인자는 python 이 거부(rc 2)
    assert "failed" not in log and "give up" not in log
    assert "start session (probe 1)" in log and "session ended rc=2" in log


def test_launcher_is_wired_into_task_and_alert():
    raw = CMD.read_bytes()
    assert raw.isascii() and raw.count(b"\r\n") == raw.count(b"\n")                 # cmd 는 ASCII · CRLF
    text = raw.decode()
    assert '"%CLAUDE%" --remote-control multi_agent_kiwoom --permission-mode default' in text
    assert r'scripts\claude_daily_alert.py %N% "%LOG%"' in text and "set /a TRIES=10" in text and "set /a WAIT=30" in text
    reg = (_ROOT / "scripts" / "register_claude_daily.ps1").read_text(encoding="utf-8")
    assert r'$launcher = "$root\scripts\claude_daily.cmd"' in reg and '"/k `"$launcher`""' in reg
    import claude_daily_alert as A
    msg = A.message(10, r"logs\claude_daily\launch.log")
    assert "10번" in msg and "ClaudeCliDaily" in msg and "launch.log" in msg
