"""단타 대상 ETF 스캐너(lab_scan_fwd — 12-01 선언, 앞으로만) — 선언 수치 · 상대 거래량 · 고르기 · 진입·손절·청산 · 기록이 선언대로.
수집기(collect_i3_minutes.merge_save)가 쓴 분봉 파일을 그대로 읽는다(실제 경계)."""
from __future__ import annotations

import datetime as dt
import json
import sys
from datetime import time
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import aggr_shadow as A  # noqa: E402
import collect_i3_minutes as CM  # noqa: E402
import lab_etf_universe as U  # noqa: E402
import lab_orb as B  # noqa: E402
import lab_scan_fwd as W  # noqa: E402
import lab_trials as T  # noqa: E402

UNIVERSE_FILE = _ROOT / "data" / "etf_universe" / "2026-12-01.json"
O, C = time(9, 0), time(15, 30)


def test_declaration_numbers_are_the_papers():
    """원 출처(Zarattini·Barbon·Aziz 2024) 수치 그대로 · 우리가 정한 값은 둘(1위 하나 · 거래대금 100억 = 거르기 기준)."""
    assert (W.OR_MIN, W.REL_DAYS, W.REL_MIN, W.ATR_DAYS, W.ATR_FRAC, W.RISK_PCT) == (5, 14, 1.0, 14, 0.10, 1.0)
    assert (W.MAX_SIZE, W.PICK_N, W.MIN_VALUE_EOK) == (1.0, 1, U.MIN_VALUE_EOK)
    assert (W.ANCHOR, W.START, W.DECLARED_ON, W.JUDGE_DAYS, W.JUDGE_MIN_TRADES, W.MAX_MDD_PCT, W.EQUITY) == \
        ("2026-12-01", "2026-12-02", "2026-12-01", 60, 20, 30.0, 500_000.0)
    assert W.SIDE_COST == B.SIDE_COST
    row = [r for r in T.TRIALS if r[3] == "scripts/lab_scan_fwd.py"]
    assert len(row) == 1 and row[0][2] == 2 and row[0][0] == W.DECLARED_ON
    assert T.total_through("scripts/lab_close_fwd.py#H3") + 2 == T.total_through("scripts/lab_scan_fwd.py")
    assert [n for n in A.MEMBERS if n.startswith("SCAN-")] == ["SCAN-S1", "SCAN-S2"]
    assert all(A.DISPLAY[n].endswith(f"({n})") for n, _ in W.VARIANTS)


def test_universe_is_tax_free_domestic_representatives_and_collected():
    """대상 14 = 거르기 결과의 비과세 대표(writer → reader) · 모두 분봉 수집 목록에 있다."""
    assert len(W.UNIVERSE) == len(set(W.UNIVERSE)) == 14 and set(W.UNIVERSE) <= set(CM.CODES)
    if not UNIVERSE_FILE.exists():
        pytest.skip("거르기 결과 파일 없음(data/ 는 git 밖)")
    groups = json.loads(UNIVERSE_FILE.read_text(encoding="utf-8"))["groups"]
    free = tuple(g["long"]["code"] for g in groups if g["long"].get("tax") == "비과세")
    assert free == W.UNIVERSE


def _bar(t: str, o, h, l, c, v=100.0) -> dict:
    return {"t": t, "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": float(v)}


def _session(or_v=2e8, up=True, base=100.0, extra=()) -> list[dict]:
    """개장 5분(첫 봉 거래량 or_v, 0901~0903 은 빠진 분 — 체결 없음) + 한낮 + 마감 봉. 기본 거래대금 ≈ 200억(기준 100억 위)."""
    c5 = base + (1 if up else -1)
    bars = [_bar("0900", base, base + 1.2, base - 0.5, base, or_v),
            _bar("0904", base, max(base, c5), min(base - 0.5, c5), c5, 0.0),
            _bar("1200", base, base + 2, base - 1, base, 1e6), _bar("1530", base, base, base, base, 1e6)]
    return sorted(bars + list(extra), key=lambda b: b["t"])


OR_UP = [_bar("0900", 100, 101.2, 99.5, 100), _bar("0904", 100, 101, 99.5, 101)]      # 범위 (100, 101.2, 99.5, 101) — 오름


def test_day_stat_and_partial_day():
    s = W.day_stat(_session(or_v=50.0), O, C)
    assert s["complete"] and s["or_v"] == 50.0 and s["or_ohlc"] == (100.0, 101.2, 99.5, 101.0)
    assert (s["hi"], s["lo"], s["cl"]) == (102.0, 99.0, 100.0)
    late = W.day_stat([_bar("1315", 100, 101, 99, 100), _bar("1530", 100, 100, 100, 98.0)], O, C)
    assert not late["complete"] and late["cl"] == 98.0 and late["or_ohlc"] is None     # 11-27 처럼 앞이 잘린 날
    assert W.day_stat([], O, C) is None
    assert W.window(time(10, 0), time(16, 30)) == ("1000", "1004", "1619", "1630")      # 장 시간이 바뀌는 날


def test_features_relative_volume_and_atr():
    prev = [W.day_stat(_session(or_v=100.0), O, C) for _ in range(15)]
    f = W.features(W.day_stat(_session(or_v=250.0), O, C), prev)
    assert abs(f["rel"] - 2.5) < 1e-12 and f["dir"] == "up"
    assert abs(f["atr"] - 3.0) < 1e-12                                   # 고가 102 − 저가 99 (전일 종가 100 안)
    assert f["value"] == W.day_stat(_session(or_v=100.0), O, C)["value"]
    short = W.features(W.day_stat(_session(), O, C), prev[:13])
    assert short["rel"] is None and "부족" in short["why"]
    gap = W.features(W.day_stat(_session(), O, C), prev[:7] + [None] + prev[8:])   # 수집 실패한 날 — 0 이 아니라 모름
    assert gap["rel"] is None
    cut = W.features(W.day_stat(_session(), O, C),
                     [W.day_stat([_bar("1315", 1, 1, 1, 100)], O, C)] + prev[1:])   # 15일째(전일 종가만 쓰는 날)는 잘려도 된다
    assert cut["atr"] is not None and cut["rel"] is not None
    down = W.features(W.day_stat(_session(up=False), O, C), prev)
    assert down["dir"] == "down" and down["or"] == (100.0, 101.2, 99.0, 99.0)
    assert W.features(W.day_stat([_bar("1315", 1, 1, 1, 100)], O, C), prev)["why"].startswith("오늘 분봉 없음")


def _feat(rel, d="up", value=2e10, atr=3.0, rng=(100.0, 101.2, 99.5, 101.0)):
    return {"rel": rel, "dir": d, "value": value, "atr": atr, "or": rng, "why": None}


def test_pick_ranks_by_relative_volume_long_only():
    u = W.UNIVERSE
    feats = {u[0]: _feat(3.0, "down"), u[1]: _feat(2.0), u[2]: _feat(2.0), u[3]: _feat(0.9), u[4]: _feat(5.0, value=5e9),
             u[5]: _feat(None), u[6]: _feat(4.0, "doji")}
    cands, why = W.pick(feats)
    assert [c for _, c in cands] == [u[1], u[2]] and why is None       # 내린 범위·도지·1배 미만·거래대금 미달 빠짐, 같으면 묶음 순
    none, why = W.pick({u[0]: _feat(0.5)})
    assert none == [] and "아는 종목 1/14" in why


def test_trade_entry_stop_and_exit():
    cost2 = 2 * W.SIDE_COST
    f = _feat(2.0)                                                       # 범위 고가 101.2 · 저가 99.5 · ATR 3.0
    hold = _session(extra=[_bar("0930", 101.0, 101.5, 101.0, 101.4)])   # 09:30 에 101.2 돌파 → 12:00 에 99 까지
    s1 = W.trade(hold, f, "atr", O, C)
    assert s1["entry"] == 101.2 and abs(s1["stop"] - (101.2 - 0.3)) < 1e-12 and s1["t_entry"] == "0930"
    # 12:00 봉 저가 99 ≤ 손절 100.9 → 그 봉 시가 100(손절보다 낮음)에 청산
    assert s1["how"] == "손절 1200" and s1["exit"] == 100.0
    size = min(1.0, 0.01 / (0.3 / 101.2))
    assert abs(s1["size"] - size) < 1e-12 and abs(s1["ret"] - size * (100.0 / 101.2 - 1 - cost2)) < 1e-12
    s2 = W.trade(hold, f, "range", O, C)
    assert s2["stop"] == 99.5 and s2["how"] == "손절 1200" and s2["exit"] == 99.5
    g = W.trade(OR_UP + [_bar("0905", 101.5, 102, 101.4, 102), _bar("1530", 103, 103, 103, 103)], f, "range", O, C)
    assert g["entry"] == 101.5 and g["how"] == "마감 동시호가" and g["exit"] == 103.0    # 갭 → 시가 체결
    same = W.trade(OR_UP + [_bar("0910", 101, 101.3, 99.0, 99.2), _bar("1530", 105, 105, 105, 105)], f, "range", O, C)
    assert same["how"] == "손절 0910" and same["exit"] == 99.5                       # 같은 봉 진입·손절 → 손절(보수적)
    tail = W.trade(OR_UP + [_bar("1000", 101, 101.3, 101, 101.3), _bar("1519", 101.6, 101.6, 101.6, 101.6)], f, "atr", O, C)
    assert tail["how"] == "마감 봉 없음 → 1519 종가" and tail["exit"] == 101.6
    never = W.trade(OR_UP + [_bar("1200", 100, 101.0, 99.8, 100), _bar("1530", 100, 100, 100, 100)], f, "atr", O, C)
    assert never["ret"] == 0.0 and "안 닿음" in never["why"]
    late = W.trade(OR_UP + [_bar("1525", 101, 102, 101, 102), _bar("1530", 102, 102, 102, 102)], f, "atr", O, C)
    assert "안 닿음" in late["why"]                                                   # 마감 동시호가 시간엔 진입 안 함
    no_atr = W.trade(hold, _feat(2.0, atr=None), "atr", O, C)
    assert no_atr["ret"] == 0.0 and "ATR14 모름" in no_atr["why"]


def _wdays(start: str, n: int) -> list[str]:
    d, out = dt.date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def test_run_through_collector_files_waits_for_all_fourteen(tmp_path):
    """수집기가 쓴 분봉 → run. KODEX200 만 오래된 이력이 있어도 14 종목이 다 준비될 때까지는 '준비 중'(곡선 밖)."""
    md, cal = tmp_path / "minute", tmp_path / "cal.json"
    cal.write_text(json.dumps([]), encoding="utf-8")
    old = _wdays("2026-11-02", 20)                                       # KODEX200 만 있는 지난 날
    days = _wdays("2026-11-30", 18)                                      # 11-30 ~ 12-23
    hot = W.UNIVERSE[3]
    for d in old:
        CM.merge_save(W.BASE, d, _session(up=False), md)
    for d in days:                                                       # 평소엔 모두 내린 범위(후보 없음), 마지막 날 hot 만
        for c in W.UNIVERSE:                                             # 거래량 4배 · 오른 범위 · 09:30 돌파
            big = c == hot and d == days[-1]
            CM.merge_save(c, d, _session(or_v=8e8 if big else 2e8, up=big,
                                         extra=[_bar("0930", 101.0, 101.5, 101.0, 101.4)] if big else ()), md)
    px = {W.BASE: {d: {"open": 1.0, "close": 1.0} for d in old + days}}
    upto = days[-1]
    r = W.run(px, upto, "range", minute_dir=md, calendar=cal)
    first = days[W.REL_DAYS]                                             # 11-30 부터 14일 쌓인 다음 날
    assert r["warm"] == [d for d in days if W.START <= d < first] and r["curve"][0] == (W.ANCHOR, W.EQUITY)
    assert [d for d, _ in r["curve"][1:]] == [d for d in days if d >= first] and r["missing"] == []
    assert len(r["trades"]) == 1 and r["trades"][0]["code"] == hot and abs(r["trades"][0]["rel"] - 4.0) < 1e-12
    assert r["last"][0] == upto and r["last"][1]["how"] == "손절 1200"
    assert W.verdict(r["curve"], r["trades"])["why"] == f"기록 {len(days) - W.REL_DAYS}/60영업일 · 완료 거래 1/20"
    early = W.run(px, days[5], "range", minute_dir=md, calendar=cal)
    assert early["curve"] == [(W.ANCHOR, W.EQUITY)] and early["last"][1]["why"] == "준비 중 1/14종목"   # KODEX200 만 먼저
    s1 = W.run(px, upto, "atr", minute_dir=md, calendar=cal)              # ATR 3(고가 102 − 저가 99) → 손절 101.2 − 0.3
    assert len(s1["trades"]) == 1 and abs(s1["last"][1]["stop"] - 100.9) < 1e-9 and s1["last"][1]["exit"] == 100.0


# ── 같은 날 비교(보고만, 12-17 — 유튜브 판정 lab_triple_ma 의 E2 셈) ─────────────────────────────
def test_twin_is_the_same_rule_on_other_up_etfs_regardless_of_volume():
    u = W.UNIVERSE
    brk = _session(extra=[_bar("0930", 101.0, 101.5, 101.0, 101.4)])                 # 돌파 → 12:00 손절
    flat = [_bar("0900", 100, 101.2, 99.5, 100), _bar("0904", 100, 101, 99.5, 101), _bar("1530", 100, 100, 100, 100)]
    feats = {u[0]: _feat(3.0, "down"), u[1]: _feat(4.0), u[2]: _feat(0.4), u[3]: _feat(1.2),
             u[4]: _feat(2.0, value=5e9), u[5]: _feat(2.0), u[6]: _feat(None, value=None)}
    bars = {u[1]: brk, u[2]: brk, u[3]: flat, u[4]: brk}                              # u[5] 분봉 없음 → 뺀다
    tw = W.twin(feats, u[1], bars.get, "range", O, C)
    want = [W.trade(brk, feats[u[2]], "range", O, C)["ret"], 0.0]                    # 상대 거래량 0.4 도 넣는다 · 안 닿음 = 0
    assert tw["n"] == 2 and tw["mean"] == pytest.approx(sum(want) / 2)               # 내린 범위·거래대금 미달·모름·고른 것 뺌
    assert W.twin(feats, u[1], lambda c: None, "range", O, C) == {"n": 0, "mean": None}


def test_run_records_same_day_comparison_through_collector_files(tmp_path):
    """수집기 분봉 → run → 리그 요약(A.vs_summary). 고른 날마다 한 행 — 고른 것 · 같은 날 다른 오른 범위 ETF."""
    md, cal = tmp_path / "minute", tmp_path / "cal.json"
    cal.write_text(json.dumps([]), encoding="utf-8")
    days = _wdays("2026-11-30", 18)
    hot, cold = W.UNIVERSE[3], W.UNIVERSE[7]
    cold_day = [_bar("0900", 100, 101.2, 99.5, 100, 1e8), _bar("0904", 100, 101, 99.5, 101, 0.0),   # 0.5배 · 오른 범위
                _bar("0930", 101.0, 101.5, 101.0, 101.4), _bar("1530", 103, 103, 103, 103, 1e6)]   # 돌파 → 손절 없이 103
    for d in days:
        last = d == days[-1]
        for c in W.UNIVERSE:
            if last and c == cold:
                CM.merge_save(c, d, cold_day, md)
                continue
            up = last and c == hot                                                   # 마지막 날 hot(4배) 돌파 → 12:00 손절
            CM.merge_save(c, d, _session(or_v=8e8 if up else 2e8, up=up,
                                         extra=[_bar("0930", 101.0, 101.5, 101.0, 101.4)] if up else ()), md)
    px = {W.BASE: {d: {"open": 1.0, "close": 1.0} for d in days}}
    r = W.run(px, days[-1], "range", minute_dir=md, calendar=cal)
    assert len(r["trades"]) == 1 and r["trades"][0]["code"] == hot and r["trades"][0]["how"] == "손절 1200"
    size = min(1.0, 0.01 / ((101.2 - 99.5) / 101.2))
    want = size * (103 / 101.2 - 1) - size * 2 * W.CT.other_rate(days[-1])        # cold — 같은 규칙, 마감 동시호가
    assert r["vs"] == [{"date": days[-1], "code": hot, "pick": r["trades"][0]["ret"], "twin": pytest.approx(want), "n": 1}]
    s = A.vs_summary(r["vs"], A.VS_WHAT_SCAN)
    assert (s["n"], s["t"], s["no_close"]) == (1, None, 0) and s["diff"] == pytest.approx(r["trades"][0]["ret"] - want)


def test_league_record_carries_the_same_day_comparison(monkeypatch):
    """리그 기록(shadow.json 의 멤버 행)에 vs_random — SCAN 두 변형 · THEME 두 변형 모두."""
    base = {"curve": [(W.ANCHOR, W.EQUITY)], "trades": [], "missing": [], "warm": [], "last": None, "days": 0}
    monkeypatch.setattr(A.SC, "run", lambda *a, **k: {**base, "vs": [{"pick": 0.01, "twin": 0.0, "n": 3}]})
    monkeypatch.setattr(A.TH, "run", lambda *a, **k: {**base, "vs": [{"pick": None, "twin": None, "n": 0, "no_close": True}]})
    days = _wdays("2026-12-01", 3)
    out = A.run_members({W.BASE: {d: {"open": 1.0, "close": 1.0} for d in days}}, days[-1], replay=lambda *a: [])
    for n, _ in W.VARIANTS:
        assert out[n]["vs_random"]["n"] == 1 and out[n]["vs_random"]["what"] == A.VS_WHAT_SCAN
    for n, _ in A.TH.VARIANTS:
        assert out[n]["vs_random"]["no_close"] == 1 and out[n]["vs_random"]["what"] == A.VS_WHAT_THEME


def test_vs_summary_skips_unknown_and_counts_missing_closes():
    rows = [{"pick": 0.02, "twin": 0.01}, {"pick": 0.03, "twin": 0.01}, {"pick": 0.01, "twin": 0.0},
            {"pick": None, "twin": None, "no_close": True}, {"pick": 0.05, "twin": None}]
    s = A.vs_summary(rows, "x")
    d = [0.01, 0.02, 0.01]
    import statistics as st
    assert (s["n"], s["no_close"], s["what"]) == (3, 1, "x")
    assert s["pick"] == pytest.approx(0.02) and s["twin"] == pytest.approx(0.02 / 3)
    assert s["diff"] == pytest.approx(st.fmean(d)) and s["t"] == pytest.approx(st.fmean(d) / (st.stdev(d) / 3 ** 0.5))
    assert A.vs_summary([], "x") == {"what": "x", "n": 0, "pick": None, "twin": None, "diff": None, "t": None, "no_close": 0}


def test_verdict_after_enough_days_and_trades():
    curve = [("a", 100.0)] + [(f"d{k}", 100.0 + k) for k in range(60)]
    assert W.verdict(curve, [{"ret": 0.001}] * 20)["pass"]
    v = W.verdict(curve, [{"ret": -0.001}] * 20)
    assert v["judged"] and not v["pass"] and not v["checks"]["거래당>0"]
    assert not W.verdict(curve, [{"ret": 0.01}] * 19)["judged"]
