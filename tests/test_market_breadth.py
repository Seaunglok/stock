"""코스피 상승·하락 종목 수 이력(market_breadth, 12-03) — 세기·이어 받기·실패 멈춤. 실제 경계: backfill 이 쓴 파일을 load 가 읽는다."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import market_breadth as B  # noqa: E402


def test_count_row_splits_up_down_flat_and_empty_is_failure():
    assert B.count_row("2026-12-03", [1.2, -0.5, 0.0, 0, 3]) == {"date": "2026-12-03", "n": 5, "up": 2, "down": 1, "flat": 2}
    assert B.count_row("2026-12-03", []) is None


def test_backfill_writes_resumes_and_skips_existing(tmp_path):
    out = tmp_path / "kospi.csv"
    days = ["2026-12-01", "2026-12-02", "2026-12-03"]
    calls = []

    def fetch(d):
        calls.append(d)
        return B.count_row(d, [1, -1, 0])
    r = B.backfill(days[:2], fetch, out, sleep=lambda s: None)
    assert r == {"added": 2, "failed": [], "stopped": False}
    have = B.load(out)
    assert list(have) == days[:2] and have["2026-12-01"]["up"] == "1" and list(have["2026-12-01"]) == B.COLS
    todo = B.missing_days(days, have, "2026-12-01")
    assert todo == ["2026-12-03"]                                                  # 있는 날은 다시 받지 않는다
    B.backfill(todo, fetch, out, sleep=lambda s: None)
    assert list(B.load(out)) == days and calls == days
    assert B.missing_days(days, B.load(out), "2026-12-01", upto="2026-12-02") == []


def test_backfill_stops_after_consecutive_failures_and_keeps_what_it_got(tmp_path):
    """★ 일부러 깨뜨림 — 빈 응답·오류가 MAX_FAIL 번 이어지면 멈추고, 그 전에 받은 날은 저장돼 있다. 한 번 실패는 건너뛴다."""
    out = tmp_path / "kospi.csv"
    days = [f"2026-11-{d:02d}" for d in range(2, 12)]
    bad = {days[1]}                                                                # 하루 실패 → 건너뜀

    def fetch(d):
        if d in bad:
            return None
        if d >= days[5]:
            raise RuntimeError("KRX 로그인 만료")
        return B.count_row(d, [1])
    r = B.backfill(days, fetch, out, sleep=lambda s: None)
    assert r["stopped"] and r["added"] == 4 and len(r["failed"]) == B.MAX_FAIL and "RuntimeError" in r["failed"][0]
    assert sorted(B.load(out)) == [days[0], days[2], days[3], days[4]]
    assert days[1] in B.missing_days(days, B.load(out), days[0])                   # 다음 실행이 다시 받는다
