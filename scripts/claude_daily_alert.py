"""09:00 원격 제어 세션 런처(`scripts/claude_daily.cmd`)가 claude.exe 를 끝내 못 띄웠을 때 텔레그램 한 줄.

12-09 09:00 cmd 창에 '액세스가 거부되었습니다.' 한 줄만 남고 세션이 안 열렸다 — 운용자가 오후에야 알았다. 런처가 30초 간격으로
다시 해 보고, 그래도 안 되면 이 알림. 원격 세션은 주문과 무관해 critical 이 아니다.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def message(tries: int, log: str) -> str:
    return (f"⚠️ [Claude 창] 09:00 원격 제어 세션을 못 열었다 — claude.exe 실행 확인 {tries}번 모두 실패(액세스 거부 등). "
            f"기록 `{log}` · 다시 열기: 그 cmd 창을 닫고 예약작업 ClaudeCliDaily 실행")


def main(argv: list[str]) -> None:
    import ops_base
    asyncio.run(ops_base.notify(message(int(argv[1]), argv[2])))


if __name__ == "__main__":
    main(sys.argv)
