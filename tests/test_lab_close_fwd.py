"""마감 헤지 수요 따라가기(lab_close_fwd — 11-30 선언, 앞으로만) — 시각·신호·체결·기록·판정이 선언대로.
CLOSE-H1(조건 없음)은 리그에서 뺐고(11-30 저녁) 그 길은 H2~H5 의 바탕으로 남는다. H3~H5 = H2 + 문헌 조건 하나씩."""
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
    assert W.NAME not in A.MEMBERS and W.NAME not in A.DISPLAY and W.INV in A.DAILY      # H1 — 기록 0일에 뺌(운용자)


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


def test_h2_declaration():
    assert (W.NAME_H2, W.MA_DAYS) == ("CLOSE-H2", 20)
    row = [r for r in T.TRIALS if r[3] == "scripts/lab_close_fwd.py#H2"]
    assert len(row) == 1 and row[0][2] == 1 and row[0][0] == W.DECLARED_ON
    assert T.total_through("scripts/lab_close_fwd.py") + 1 == T.total_through("scripts/lab_close_fwd.py#H2")
    assert W.NAME_H2 in A.MEMBERS and A.DISPLAY[W.NAME_H2].endswith(f"({W.NAME_H2})")


def test_h2_trend_filter_four_cases():
    """20일선 위면 롱만, 아래면 인버스만 — 어긋나면 쉰다. 20일선을 못 구하면 쉰다(H1 은 조건 없음)."""
    long_b, inv_b = _day({"1450": 102.0, "1530": 103.0}), _day({"1450": 50.0, "1530": 49.0})
    up, dn = _day({"1449": 102.0}), _day({"1449": 98.0})
    assert W.close_day(100.0, up, long_b, inv_b, ma=101.0)["side"] == "long"                  # 위 · 오른 날 → 롱
    x = W.close_day(100.0, up, long_b, inv_b, ma=103.0)
    assert x["side"] is None and x["ret"] == 0.0 and "20일선 아래" in x["why"]               # 아래 · 오른 날 → 쉼
    assert W.close_day(100.0, dn, long_b, inv_b, ma=99.0)["side"] == "inv"                    # 아래 · 내린 날 → 인버스
    x = W.close_day(100.0, dn, long_b, inv_b, ma=97.0)
    assert x["side"] is None and "20일선 위" in x["why"]                                     # 위 · 내린 날 → 쉼
    assert "계산 불가" in W.close_day(100.0, up, long_b, inv_b, ma=None)["why"]
    assert W.close_day(100.0, up, long_b, inv_b)["side"] == "long"                            # H1 — 조건 없음
    assert W.close_day(100.0, _day({"1449": 101.0}), long_b, inv_b, ma=101.0)["side"] is None  # 20일선과 같으면 위가 아니다


def test_h2_run_through_collector_files(tmp_path):
    """수집기(merge_save)가 쓴 분봉으로 20일선을 잰다.
    11-02~11-30(21일) 마감 100 → 12-01: +2%·20일선(100) 위 → 롱(H1·H2 둘 다), 마감 110.
    12-02: −1.8%(110 → 108) 이지만 20일선 (100×19 + 110)/20 = 100.5 위 → H2 쉼 · H1 인버스.
    12-03: 앞 20일(11-05~12-02) 중 11-05 를 지우면 H2 는 '20일선 계산 불가'로 쉰다."""
    md = tmp_path / "minute"
    cal = tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    before = _wdays("2026-11-02", 21)
    assert before[-1] == W.ANCHOR
    for d in before:
        CM.merge_save("069500", d, _day({"1530": 100.0}), md)
    CM.merge_save("069500", "2026-12-01", _day({"1449": 102.0, "1450": 102.0, "1530": 110.0}), md)
    CM.merge_save("069500", "2026-12-02", _day({"1449": 108.0, "1450": 108.0, "1530": 108.0}), md)
    CM.merge_save("114800", "2026-12-02", _day({"1450": 50.0, "1530": 50.5}), md)
    days = before + _wdays("2026-12-01", 3)
    px = {"069500": {d: {"open": 1.0, "close": 1.0} for d in days}}
    h2 = W.run(px, "2026-12-02", minute_dir=md, calendar=cal, ma_days=W.MA_DAYS)
    h1 = W.run(px, "2026-12-02", minute_dir=md, calendar=cal)
    assert [(t["date"], t["side"]) for t in h2["trades"]] == [("2026-12-01", "long")]
    assert h2["last"][0] == "2026-12-02" and "20일선 위" in h2["last"][1]["why"]
    assert abs(h2["last"][1]["ma"] - 100.5) < 1e-9
    assert [(t["date"], t["side"]) for t in h1["trades"]] == [("2026-12-01", "long"), ("2026-12-02", "inv")]
    (md / "069500" / "2026-11-05.json").unlink()
    CM.merge_save("069500", "2026-12-03", _day({"1449": 112.0, "1450": 112.0, "1530": 112.0}), md)
    h2 = W.run(px, "2026-12-03", minute_dir=md, calendar=cal, ma_days=W.MA_DAYS)
    assert h2["last"][0] == "2026-12-03" and "계산 불가" in h2["last"][1]["why"]


def test_h3_h5_declaration_and_members():
    assert (W.NAME_H3, W.NAME_H4, W.NAME_H5) == ("CLOSE-H3", "CLOSE-H4", "CLOSE-H5")
    assert (W.VOL_DAYS, W.LEAD_MIN, W.TREND_EDGE) == (20, 30, 0.25)
    assert W.VARIANTS == (("CLOSE-H2", None), ("CLOSE-H3", "vol"), ("CLOSE-H4", "lead"), ("CLOSE-H5", "trend"))
    row = [r for r in T.TRIALS if r[3] == "scripts/lab_close_fwd.py#H3"]
    assert len(row) == 1 and row[0][2] == 3 and row[0][0] == W.DECLARED_ON
    assert T.total_through("scripts/lab_close_fwd.py#H2") + 3 == T.total_through("scripts/lab_close_fwd.py#H3")
    assert [n for n in A.MEMBERS if n.startswith("CLOSE-")] == ["CLOSE-H2", "CLOSE-H3", "CLOSE-H4", "CLOSE-H5"]
    assert all(A.DISPLAY[n].endswith(f"({n})") for n, _ in W.VARIANTS)


def _b(t: str, o: float, h: float, lo: float, c: float, v: float = 100.0) -> dict:
    return {"t": t, "o": o, "h": h, "l": lo, "c": c, "v": v}


_LONG_B, _INV_B = _day({"1450": 102.0, "1530": 103.0}), _day({"1450": 50.0, "1530": 49.0})


def test_h3_volume_above_median_only():
    """오늘 개장 ~ 14:49 거래량 합 > 기준(직전 20일 중간값)일 때만. 같으면 쉼 · 기준 없음 · 개장 봉 없음도 쉼.
    14:49 뒤 봉(마감 동시호가)의 거래량은 세지 않는다."""
    bars = [_b("0900", 100, 100, 100, 100, 600), _b("1449", 102, 102, 102, 102, 500), _b("1530", 102, 102, 102, 102, 9e9)]
    go = lambda ref, bs=bars: W.close_day(100.0, bs, _LONG_B, _INV_B, ma=101.0, cond="vol", vol_ref=ref)  # noqa: E731
    assert go(1099.0)["side"] == "long"
    x = go(1100.0)
    assert x["side"] is None and "중간값 이하" in x["why"]                                    # 같으면 많은 게 아니다
    assert "계산 불가" in go(None)["why"]
    assert "거래량 모름" in go(1.0, bars[1:])["why"]                                           # 개장 봉 없음
    assert W.day_volume(bars, time(9, 0), time(15, 30)) == 1100.0


def test_h4_last_30min_same_direction():
    """신호 봉 종가 ÷ 30분 전(14:19) 봉 종가 − 1 이 그날 등락과 같은 부호일 때만. 14:19 봉이 없으면 그 앞 마지막 봉."""
    def bars(p1419, p1449, t_base="1419"):
        return [_b("0900", 100, 100, 100, 100), _b(t_base, p1419, p1419, p1419, p1419), _b("1449", p1449, p1449, p1449, p1449)]
    go = lambda bs, ma: W.close_day(100.0, bs, _LONG_B, _INV_B, ma=ma, cond="lead")  # noqa: E731
    assert go(bars(101.0, 102.0), 99.0)["side"] == "long"                                     # 오른 날 · 30분도 오름
    x = go(bars(103.0, 102.0), 99.0)
    assert x["side"] is None and "같은 방향 아님" in x["why"]                                  # 오른 날 · 30분은 내림
    assert go(bars(99.0, 98.0), 101.0)["side"] == "inv"                                       # 내린 날 · 30분도 내림
    assert go(bars(97.0, 98.0), 101.0)["side"] is None                                        # 내린 날 · 30분은 오름
    assert go(bars(102.0, 102.0), 99.0)["side"] is None                                       # 0 은 같은 방향 아님
    assert go(bars(101.0, 102.0, "1417"), 99.0)["side"] == "long"                             # 14:19 없음 → 14:17
    assert go(bars(103.0, 102.0, "1420"), 99.0)["side"] == "long"   # 14:20 봉은 기준이 아니다 → 09:00(100) 대비 +2%
    x = go([_b("1449", 102, 102, 102, 102)], 99.0)
    assert x["side"] is None and "기준 봉" in x["why"]


def test_h5_trend_day_open_and_now_at_opposite_ends():
    """오른 날: 시가가 범위 아래 25% 안 · 신호 가격이 위 25% 안. 내린 날은 거꾸로. 갭 뒤 되돌림 날은 거른다."""
    go = lambda bs, ma: W.close_day(100.0, bs, _LONG_B, _INV_B, ma=ma, cond="trend")  # noqa: E731
    up = [_b("0900", 100.0, 100.5, 99.8, 100.4), _b("1200", 100.4, 101.5, 100.3, 101.4), _b("1449", 101.8, 102.1, 101.7, 102.0)]
    assert go(up, 99.0)["side"] == "long"                         # 범위 99.8~102.1: 시가 9% · 지금 96%
    fade = [_b("0900", 101.8, 102.2, 101.5, 102.1), _b("1200", 102.0, 102.1, 100.0, 100.2), _b("1449", 101.0, 101.3, 100.9, 101.2)]
    x = go(fade, 99.0)                                            # +1.2% 지만 시가가 위쪽(갭 뒤 되돌림)
    assert x["side"] is None and "추세일 아님" in x["why"]
    dn = [_b("0900", 100.0, 100.2, 99.5, 99.6), _b("1200", 99.6, 99.7, 98.5, 98.6), _b("1449", 98.3, 98.4, 97.9, 98.0)]
    assert go(dn, 101.0)["side"] == "inv"                         # 범위 97.9~100.2: 시가 91% · 지금 4%
    late = [_b("0900", 100.0, 100.5, 99.8, 100.4), _b("1449", 101.0, 103.0, 101.0, 101.5)]
    assert go(late, 99.0)["side"] is None                         # 지금 55% — 위 끝이 아니다
    assert "판단 불가" in go(up[1:], 99.0)["why"]                   # 개장 봉 없음
    assert "20일선 아래" in go(up, 103.0)["why"]                    # 20일선 조건이 먼저


def test_h3_run_through_collector_files(tmp_path):
    """수집기가 쓴 분봉으로 거래량 기준(직전 20일 '09:00~14:49' 합의 중간값)을 잰다. 과거 날의 마감 동시호가 거래량(9e9)을
    세면 기준이 터무니없이 커져 12-01 이 쉬게 된다. 기준 20일 중 개장 봉이 빠진 날이 있으면 '거래량 기준 계산 불가'."""
    md = tmp_path / "minute"
    cal = tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    before = _wdays("2026-11-02", 21)                                        # 11-02 ~ 11-30, 합 1000 + 10·i
    for i, d in enumerate(before):
        CM.merge_save("069500", d, [_b("0900", 100, 100, 100, 100, 500), _b("1449", 100, 100, 100, 100, 500 + 10 * i),
                                    _b("1530", 100, 100, 100, 100, 9e9)], md)
    CM.merge_save("069500", "2026-12-01", [_b("0900", 100, 100, 100, 100, 600), _b("1449", 102, 102, 102, 102, 510),
                                           _b("1450", 102, 102, 102, 102), _b("1530", 104, 104, 104, 104, 0)], md)
    px = {"069500": {d: {"open": 1.0, "close": 1.0} for d in before + ["2026-12-01"]}}
    r = W.run(px, "2026-12-01", minute_dir=md, calendar=cal, ma_days=W.MA_DAYS, cond="vol")
    assert [(t["date"], t["side"]) for t in r["trades"]] == [("2026-12-01", "long")]   # 1110 > 중간값 (1100+1110)/2 = 1105
    p12 = md / "069500" / "2026-12-01.json"                                  # merge_save 는 있던 봉을 안 바꾼다 → 직접
    p12.write_text(json.dumps([{**b, "v": 500} if b["t"] == "1449" else b
                               for b in json.loads(p12.read_text(encoding="utf-8"))]), encoding="utf-8")   # 합 1100 → 기준 이하
    assert "중간값 이하" in W.run(px, "2026-12-01", minute_dir=md, calendar=cal, ma_days=W.MA_DAYS, cond="vol")["last"][1]["why"]
    p = md / "069500" / "2026-11-05.json"
    p.write_text(json.dumps([b for b in json.loads(p.read_text(encoding="utf-8")) if b["t"] != "0900"]), encoding="utf-8")
    x = W.run(px, "2026-12-01", minute_dir=md, calendar=cal, ma_days=W.MA_DAYS, cond="vol")["last"][1]
    assert "거래량 기준 계산 불가" in x["why"]


def test_league_runs_each_variant_with_its_condition(monkeypatch):
    """공격형 리그가 멤버마다 자기 조건으로 돌린다 — 조건을 안 넘기면 H3~H5 가 조용히 H2 와 같아진다."""
    seen = []

    def spy(px, upto, equity=W.EQUITY, minute_dir=None, calendar=None, ma_days=None, cond=None):
        seen.append((ma_days, cond))
        return {"curve": [], "trades": [], "missing": [], "last": None, "days": 0}
    monkeypatch.setattr(W, "run", spy)
    px = {"069500": {d: {"open": 1.0, "close": 1.0} for d in _wdays("2026-10-28", 3)}}
    out = A.run_members(px, "2026-10-30", replay=lambda *a: [])
    assert seen == [(20, None), (20, "vol"), (20, "lead"), (20, "trend")]
    assert all("error" not in out[n] for n, _ in W.VARIANTS) and W.NAME not in out


def test_run_without_anchor_is_empty_not_error():
    """기존 공격형 시험 자료(11-30 없음)로 리그를 돌려도 멈추지 않는다 — 빈 기록."""
    flat = {d: {"open": 100.0, "close": 100.0} for d in _wdays("2026-10-28", 5)}
    assert W.run({"069500": flat}, "2026-11-03")["curve"] == []
