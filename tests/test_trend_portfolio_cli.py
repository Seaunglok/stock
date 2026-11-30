"""리그 '추세추종' 멤버가 쓰는 포트폴리오 하니스·그림자 기록기의 안전한 기본값 · CLI 도움말 (2026-08-28 → 11-30 분리).

11-30 종료 트랙 스크립트(`backtest_trend`·`walkforward_trend`)를 `archive/` 로 옮기면서, 그 테스트 파일(test_walkforward)에
섞여 있던 **남는 코드**의 시험만 여기로 옮겼다 — `backtest_trend_portfolio`(i3_shadow·trend_paper 가 import) · `trend_paper`.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def test_backtest_equity_default_warns():
    """★ 조용한 1억 기본값 금지 — 계좌 크기가 결과를 바꾼다(정수 주식수 제약)."""
    import backtest_trend_portfolio as P
    if P.BT_EQUITY_IS_DEFAULT:
        assert P.warn_if_default_equity(), "예탁금 미지정인데 경고 문구가 비어 있다"
    else:
        assert P.warn_if_default_equity() == ""


def test_all_cli_help_strings_are_formattable():
    """argparse 는 help 를 %% 포맷한다 — `%` 하나면 --help 전체가 터진다(2026-08-28: 세 개의 help 에 이스케이프가 빠졌었다)."""
    for script in ("backtest_trend_portfolio.py", "trend_paper.py"):
        r = subprocess.run([sys.executable, str(_ROOT / "scripts" / script), "--help"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        assert r.returncode == 0, f"{script} --help 실패:\n{r.stderr[-400:]}"
