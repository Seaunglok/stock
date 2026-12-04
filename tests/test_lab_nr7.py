"""좁은 날 돌파(NR7) — 선언한 정의가 코드와 같은가(합성 자료만 — 측정 전)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_classics as C  # noqa: E402
import lab_nr7 as N  # noqa: E402


def _bars(ranges: list[float], opens: list[float] | None = None, highs_add: dict[int, float] | None = None) -> dict:
    """날 k: 시가 100(또는 opens[k]), 고가 = 시가 + 폭/2, 저가 = 시가 − 폭/2, 종가 = 시가."""
    out = {}
    for k, r in enumerate(ranges):
        o = opens[k] if opens else 100.0
        h = o + r / 2 + (highs_add or {}).get(k, 0.0)
        out[f"2020-01-{k + 1:02d}"] = {"open": o, "high": h, "low": o - r / 2, "close": o}
    return out


def test_declared_numbers():
    assert N.NR_N == 7 and N.K == C.VB_K == 0.5 and N.MIN_TRADES == 30
    assert N.S1[2] < N.S2[1] and N.S2[2] == C.END                       # 두 구간이 겹치지 않는다


def test_nr7_is_strictly_narrowest_of_seven():
    b = _bars([5, 6, 7, 8, 9, 10, 4, 4])
    days = sorted(b)
    assert N.is_nr(b, days, 6) is True                                   # 4 < 5..10
    assert N.is_nr(b, days, 7) is False                                  # 4 = 4 — 같으면 아님
    assert N.is_nr(b, days, 5) is False                                  # 앞 7일이 안 됨


def test_trade_after_nr7_breakout_buys_at_level_and_sells_next_open():
    # 날 6 이 NR7(폭 2) → 날 7: 기준 = 100 + 0.5 × 2 = 101, 고가 103 ≥ 101 → 101 에 사서 날 8 시가 110 에 판다
    b = _bars([5, 6, 7, 8, 9, 10, 2, 4, 4], opens=[100] * 8 + [110], highs_add={7: 1.0})
    got = N.trades(b, "2020-01-01", "2020-01-31", costs=False)
    assert [d for d, _ in got] == ["2020-01-08"]
    assert abs(got[0][1] - (110 / 101 - 1)) < 1e-12
    net = N.trades(b, "2020-01-01", "2020-01-31")
    assert net[0][1] < got[0][1]                                         # 비용이 빠진다


def test_no_breakout_no_trade_and_window_stays_inside_the_span():
    b = _bars([5, 6, 7, 8, 9, 10, 2, 0.5, 4])                            # 날 7 고가 100.25 < 기준 101
    assert N.trades(b, "2020-01-01", "2020-01-31", costs=False) == []
    assert N.trades(b, "2020-01-03", "2020-01-31", costs=False) == []    # 구간 안 자료만 — 앞 7일이 모자람


def test_verdict_needs_all_three():
    pos = [0.01, 0.012, 0.008] * 20
    assert all(x for _, x in N.verdict(pos, pos, 3.0))
    assert dict(N.verdict(pos, [-x for x in pos], 3.0))["T2"] is False
    assert dict(N.verdict(pos[:10], pos, 3.0))["T3"] is False
