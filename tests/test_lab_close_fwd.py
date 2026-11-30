"""마감 헤지 수요 따라가기(lab_close_fwd, CLOSE-H1 — 11-30 선언, 앞으로만) — 시각·신호·체결·기록·판정이 선언대로."""
from __future__ import annotations

import datetime as dt
import json
import sys
from datetime import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import aggr_shadow as A  # noqa: E402
import collect_i3_minutes as CM  # noqa: E402
import lab_close_fwd as W  # noqa: E402
import lab_orb as B  # noqa: E402
import lab_trials as T  # noqa: E402


def test_declaration_and_forward_only():
    assert (W.NAME, W.SIGNAL, W.LONG, W.INV) == ("CLOSE-H1", "069500", "069500", "114800")
    assert (W.THRESH_PCT, W.WINDOW_MIN, W.AUCTION_MIN, W.ENTRY_GRACE) == (1.0, 30, 10, 5)
    assert (W.ANCHOR, W.START, W.JUDGE_DAYS, W.JUDGE_MIN_TRADES, W.MAX_MDD_PCT, W.EQUITY) == \
        ("2026-11-30", "2026-12-01", 60, 20, 30.0, 500_000.0)
    assert W.SIDE_COST == B.SIDE_COST                                   # 공격형 리그 공통 비용
    row = [r for r in T.TRIALS if r[3] == "scripts/lab_close_fwd.py"]
    assert len(row) == 1 and row[0][2] == 1 and row[0][0] == W.DECLARED_ON
    assert T.total_through("scripts/lab_llm_fwd.py") + 1 == T.total_through("scripts/lab_close_fwd.py")
    assert W.NAME in A.MEMBERS and A.DISPLAY[W.NAME].endswith(f"({W.NAME})") and W.INV in A.DAILY


def test_times_follow_session_close():
    assert W.times(time(15, 30)) == ("1449", "1450", "1454", "1530")
    assert W.times(time(16, 30)) == ("1549", "1550", "1554", "1630")    # 수능처럼 마감이 늦은 날


def _day(price_by_t: dict[str, float]) -> list[dict]:
    return [{"t": t, "o": p, "h": p, "l": p, "c": p, "v": 1.0} for t, p in sorted(price_by_t.items())]


def test_close_day_long_short_and_skip():
    cost2 = 2 * W.SIDE_COST
    up = W.close_day(100.0, _day({"1449": 101.5}), _day({"1450": 101.6, "1530": 102.0}), _day({"1450": 50.0}))
    assert up["side"] == "long" and up["entry"] == 101.6 and up["exit"] == 102.0
    assert abs(up["ret"] - (102.0 / 101.6 - 1 - cost2)) < 1e-12 and abs(up["r"] - 0.015) < 1e-12
    dn = W.close_day(100.0, _day({"1449": 98.0}), _day({"1450": 98.0}), _day({"1451": 50.0, "1530": 49.0}))
    assert dn["side"] == "inv" and dn["t_entry"] == "1451" and abs(dn["ret"] - (49 / 50 - 1 - cost2)) < 1e-12
    flat = W.close_day(100.0, _day({"1449": 100.9}), _day({"1450": 100.9, "1530": 101.0}), [])
    assert flat["side"] is None and flat["ret"] == 0.0 and "1% 미만" in flat["why"]
    assert W.close_day(None, _day({"1449": 105.0}), [], [])["why"].startswith("전 거래일")
    assert "신호 봉" in W.close_day(100.0, _day({"1448": 105.0}), [], [])["why"]
    late = W.close_day(100.0, _day({"1449": 102.0}), _day({"1455": 102.0, "1530": 103.0}), [])
    assert late["ret"] == 0.0 and "진입 봉 없음" in late["why"]                # 유예 5분(14:50~14:54) 밖
    no_close = W.close_day(100.0, _day({"1449": 102.0}), _day({"1450": 102.0, "1519": 102.5, "1535": 110.0}), [])
    assert no_close["exit"] == 102.5 and "1519" in no_close["how"]             # 마감 뒤 시간외 봉은 쓰지 않는다


def _wdays(start: str, n: int) -> list[str]:
    d, out = dt.date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def test_run_through_collector_files(tmp_path):
    """수집기(merge_save)가 쓴 분봉 → run. 선언 전 날(11-27)은 성적이 아니고, 분봉 없는 날은 '분봉 없음'."""
    md = tmp_path / "minute"
    cal = tmp_path / "cal.json"
    cal.write_text(json.dumps([]), encoding="utf-8")
    days = ["2026-11-27", W.ANCHOR] + _wdays("2026-12-01", 4)               # 12-01 · 12-02 · 12-03 · 12-04
    for d in ("2026-11-27", W.ANCHOR):
        CM.merge_save("069500", d, _day({"1530": 100.0}), md)
    CM.merge_save("069500", "2026-12-01", _day({"1449": 102.0, "1450": 102.0, "1530": 104.04}), md)   # +2% → 롱 +2%
    CM.merge_save("069500", "2026-12-02", _day({"1449": 104.5, "1450": 104.5, "1530": 104.5}), md)    # +0.4% → 쉼
    CM.merge_save("069500", "2026-12-04", _day({"1449": 100.0, "1530": 100.0}), md)                   # 전날(12-03) 분봉 없음
    CM.merge_save("114800", "2026-12-01", _day({"1450": 50.0, "1530": 49.0}), md)
    px = {"069500": {d: {"open": 1.0, "close": 1.0} for d in days}}
    r = W.run(px, "2026-12-04", minute_dir=md, calendar=cal)
    assert r["curve"][0] == (W.ANCHOR, W.EQUITY) and [d for d, _ in r["curve"][1:]] == ["2026-12-01", "2026-12-02", "2026-12-04"]
    assert r["missing"] == ["2026-12-03"] and len(r["trades"]) == 1 and r["trades"][0]["side"] == "long"
    assert abs(r["curve"][1][1] - W.EQUITY * (1 + 104.04 / 102.0 - 1 - 2 * W.SIDE_COST)) < 1e-6
    assert r["last"][0] == "2026-12-04" and r["last"][1]["why"].startswith("전 거래일")
    assert W.verdict(r["curve"], r["trades"]) == {"judged": False, "why": "기록 3/60영업일 · 완료 거래 1/20"}


def test_verdict_after_enough_days_and_trades():
    curve = [("a", 100.0)] + [(f"d{k}", 100.0 + k) for k in range(60)]
    v = W.verdict(curve, [{"ret": 0.001}] * 20)
    assert v["judged"] and v["pass"]
    v = W.verdict(curve, [{"ret": -0.001}] * 20)
    assert v["judged"] and not v["pass"] and not v["checks"]["거래당>0"]
    assert not W.verdict(curve, [{"ret": 0.01}] * 19)["judged"]


def test_run_without_anchor_is_empty_not_error():
    """기존 공격형 시험 자료(11-30 없음)로 리그를 돌려도 멈추지 않는다 — 빈 기록."""
    flat = {d: {"open": 100.0, "close": 100.0} for d in _wdays("2026-10-28", 5)}
    assert W.run({"069500": flat}, "2026-11-03")["curve"] == []
