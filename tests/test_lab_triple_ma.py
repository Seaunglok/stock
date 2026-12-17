"""5·25·75일선 눌림목(lab_triple_ma) + 거래소 전 종목 시세(krx_daily) — 선언한 규칙이 코드와 같은가(합성 자료만 — 측정 전).

수집기가 쓴 파일을 판정대가 그대로 읽는 길(writer → reader)을 실제 파일로 지난다(규칙 3)."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import krx_daily as KD  # noqa: E402
import lab_triple_ma as M  # noqa: E402
import lab_trials as TR  # noqa: E402


# ── 선언 숫자 ────────────────────────────────────────────────────────────────
def test_declared_numbers_match_app_code():
    assert (M.MA_FAST, M.MA_MID, M.MA_SLOW) == (5, 25, 75)
    assert M.MIN_VALUE == 10e8 and M.VOL_MULT == 3.0 and M.VOL_WINDOW == 20 and M.VALUE_WINDOW == 20
    assert M.REWARD == 3.0 and M.RES_LOOKBACK == 60 and M.RES_MIN_R == 0.5
    assert M.COMMISSION == 0.0003 and M.SLIPPAGE == 0.001
    assert list(M.MODES) == ["fixed", "half", "trail"]
    assert M.E2_T == 2.0 and M.MIN_TRADES == 30 and M.RANDOM_DRAWS == 20
    assert M.MAIN[1] < M.HOLDOUT[0] and M.HALVES[0][1] < M.HALVES[1][0]


def test_trials_row_and_hurdle():
    row = [r for r in TR.TRIALS if r[3] == M.SOURCE]
    assert len(row) == 1 and row[0][2] == len(M.MODES) == 3
    assert TR.total_through(M.SOURCE) == 142
    assert TR.hurdle_t(TR.total_through(M.SOURCE)) == pytest.approx(3.574, abs=1e-3)


@pytest.mark.parametrize("day,rate", [("2019-05-29", 0.0030), ("2019-05-30", 0.0025), ("2020-12-30", 0.0025),
                                      ("2021-01-04", 0.0023), ("2022-12-29", 0.0023), ("2023-06-01", 0.0020),
                                      ("2024-06-03", 0.0018), ("2025-06-02", 0.0015), ("2026-12-16", 0.0020)])
def test_sell_tax_by_exit_day(day, rate):
    assert M.sell_tax(day) == rate


# ── 수집기: 휴장 분류 ─────────────────────────────────────────────────────────
def _rec(code, name, mkt, close, chg, tp="1", vol=1000, opn=None, rate=None):
    opn = close if opn is None else opn
    rate = (chg / (close - chg) * 100) if rate is None and close - chg else (rate or 0.0)
    return {"ISU_SRT_CD": code, "ISU_ABBRV": name, "MKT_NM": mkt, "SECT_TP_NM": "",
            "TDD_CLSPRC": f"{close:,.0f}", "FLUC_TP_CD": tp, "CMPPREVDD_PRC": f"{chg:,.0f}", "FLUC_RT": f"{rate:.2f}",
            "TDD_OPNPRC": f"{opn:,.0f}", "TDD_HGPRC": f"{max(opn, close) * 1.01:,.0f}",
            "TDD_LWPRC": f"{min(opn, close) * 0.99:,.0f}", "ACC_TRDVOL": f"{vol:,}",
            "ACC_TRDVAL": f"{vol * close:,.0f}", "MKTCAP": "1,000,000", "LIST_SHRS": "100"}


def test_classify_holiday_trade_empty():
    assert KD.classify([]) == ("empty", [])
    hol = [_rec("000010", "가", "KOSPI", 1000, 0, tp="0", vol=0)]
    assert KD.classify(hol)[0] == "closed"                     # 휴장일 — 전 종목 등락 구분 0
    kind, rows = KD.classify([_rec("000010", "가", "KOSPI", 1010, 10)])
    assert kind == "trade" and rows[0]["close"] == "1010" and rows[0]["chg"] == "10" and rows[0]["code"] == "000010"
    neg = KD.classify([_rec("000010", "가", "KOSPI", 990, -10, tp="2")])[1][0]
    assert neg["chg"] == "-10"


# ── 실제 경계: 수집기 파일 → 판정대 읽기(수정주가·종목 거름) ─────────────────────
def test_writer_reader_split_and_universe(tmp_path):
    start = date(2020, 1, 1)
    days = []
    d = start
    while len(days) < 96:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    holiday = days[10]
    split_k = 60                                                # 이 날 2:1 액면분할
    prices = {}
    p = 10_000.0
    for k, day in enumerate(days):
        if day == holiday:
            continue
        prev = p
        p = p * 1.002
        if k == split_k:
            base = round(prev / 2)
            p = base * 1.002
            prices[day] = (round(p), round(p) - base)
        else:
            p = round(p)
            prices[day] = (p, p - round(prev))

    def fetch(day):
        if day == holiday:
            return [_rec("123450", "보통", "KOSDAQ", 0, 0, tp="0", vol=0)]
        c, chg = prices[day]
        return [_rec("123450", "보통", "KOSDAQ GLOBAL", c, chg, vol=1000),
                _rec("123455", "보통우", "KOSDAQ", c, chg),          # 우선주 — 끝 5
                _rec("234560", "하나스팩10호", "KOSDAQ", 2000, 0, tp="3"),
                _rec("345670", "코넥스사", "KONEX", 5000, 0, tp="3")]

    res = KD.backfill(days, fetch, root=tmp_path, sleep=lambda s: None)
    assert res == {"trade": 95, "closed": 1, "failed": [], "stopped": False}
    assert KD.load_closed(tmp_path / "_closed.csv") == {holiday}

    got_days, stocks = M.load_panel(root=tmp_path, start="2000-01-01", end="2100-01-01")
    assert holiday not in got_days and len(got_days) == 95
    assert set(stocks) == {"123450"}                             # 우선주·스팩·코넥스 빠짐
    s = stocks["123450"]
    k = list(s["date"]).index(days[split_k])
    assert s["c"][k] / s["c"][k - 1] == pytest.approx(1.002, abs=2e-4)   # 분할 날 반 토막이 아니다
    raw_before = prices[days[split_k - 1]][0]
    assert s["c"][k - 1] == pytest.approx(raw_before * (round(raw_before / 2) / raw_before), rel=1e-9)
    assert s["v"][0] == pytest.approx(1000 / (round(raw_before / 2) / raw_before), rel=1e-9)   # 거래량은 나눈다


def test_adjust_factor_no_event_is_one():
    c = np.array([100.0, 101, 102, 101])
    chg = np.array([0.0, 1, 1, -1])
    assert np.allclose(M.adjust_factor(c, chg), 1.0)


def test_missing_change_is_not_a_split():
    """대비가 빈 날(거래소 '-')은 기준가를 모른다 — 그날 가격이 움직여도 분할로 읽지 않는다(종목을 지날 때도)."""
    n = 90
    closes = np.array([1000.0 + 5 * k for k in range(n)])
    chg = np.r_[0.0, np.diff(closes)]
    chg[50] = np.nan
    assert np.allclose(M.adjust_factor(closes, chg), 1.0)
    days = [f"2020-{1 + k // 28:02d}-{1 + k % 28:02d}" for k in range(n)]
    raw = {"open": closes.copy(), "high": closes * 1.01, "low": closes * 0.99, "close": closes, "chg": chg,
           "rate": np.r_[0.0, np.diff(closes) / closes[:-1] * 100], "volume": np.full(n, 1000.0), "value": np.full(n, 2e9)}
    s = M.build_stock("111110", "가", "KOSPI", np.arange(n), raw, days)
    assert np.allclose(s["c"], closes)


# ── 신호 ─────────────────────────────────────────────────────────────────────
def _stock(closes, opens=None, vols=None, start="2020-01-01"):
    n = len(closes)
    closes = np.asarray(closes, float)
    opens = closes.copy() if opens is None else np.asarray(opens, float)
    d0 = date.fromisoformat(start)
    days, d = [], d0
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    prev = np.r_[closes[0], closes[:-1]]
    raw = {"open": opens, "high": np.maximum(opens, closes) * 1.005, "low": np.minimum(opens, closes) * 0.995,
           "close": closes, "chg": closes - prev, "rate": (closes / prev - 1) * 100,
           "volume": np.full(n, 1000.0) if vols is None else np.asarray(vols, float), "value": np.full(n, 2e9)}
    return M.build_stock("111110", "가", "KOSPI", np.arange(n), raw, days)


def _uptrend_pullback(entry_open_ratio=0.95, dip2=0.95):
    c = [100 * 1.01 ** k for k in range(100)]
    top = c[-1]
    c += [top * 0.96, top * dip2, top * 1.00]                   # 이틀 5일선 아래 → 사흘째 다시 위
    opens = list(c)
    opens[102] = top * entry_open_ratio
    vols = [1000.0] * len(c)
    vols[92] = 5000.0                                           # 최근 20일 안 거래량 5배
    return c, opens, vols


def test_signal_on_bullish_reclaim():
    c, o, v = _uptrend_pullback()
    s = _stock(c, o, v)
    sig = M.find_signals(s)
    assert [i for i, _ in sig] == [102]
    assert sig[0][1] == pytest.approx(min(s["l"][100:103]))      # 손절 = 눌림 시작~매수일 최저가


def test_no_signal_on_bearish_reclaim():
    c, o, v = _uptrend_pullback(entry_open_ratio=1.01)          # 종가가 시가보다 낮다 — 음봉
    assert M.find_signals(_stock(c, o, v)) == []


def test_no_signal_without_volume_surge():
    c, o, _ = _uptrend_pullback()
    assert M.find_signals(_stock(c, o, [1000.0] * len(c))) == []


def test_no_signal_when_pullback_closes_below_75():
    """완만한 상승(75일선이 가까움) — 눌림 중 하루만 75일선 아래 마감, 매수일엔 다른 조건이 다 맞는다 → 75일선 규칙만으로 빠진다."""
    c = [100 * 1.002 ** k for k in range(100)]
    top = c[-1]
    c += [top * 0.99, top * 0.92, top * 1.01]
    o = list(c)
    o[102] = top * 0.95
    v = [1000.0] * len(c)
    v[92] = 5000.0
    s = _stock(c, o, v)
    assert s["c"][101] < s["m75"][101]                          # 눌림 중 75일선 아래 마감
    assert s["m5"][102] > s["m25"][102] > s["m75"][102] and s["up25"][102] and s["up75"][102] and s["ok"][102]
    assert s["c"][101] < s["m5"][101] and s["c"][102] > s["m5"][102] and s["c"][102] > s["o"][102]
    assert M.find_signals(s) == []


# ── 청산 ─────────────────────────────────────────────────────────────────────
def _bars(rows, date0="2026-01-05"):
    """rows: [(o,h,l,c,v)] — 0번이 매수일."""
    a = np.array(rows, float)
    d0 = date.fromisoformat(date0)
    dates = np.array([(d0 + timedelta(days=k)).isoformat() for k in range(len(rows))], dtype=object)
    return {"code": "x", "name": "x", "market": "KOSPI", "di": np.arange(len(rows)), "date": dates,
            "o": a[:, 0], "h": a[:, 1], "l": a[:, 2], "c": a[:, 3], "v": a[:, 4], "down_lock": np.zeros(len(rows), bool)}


def test_fixed_target_gap_and_same_day():
    s = _bars([(100, 100, 100, 100, 1), (101, 131, 99, 120, 1)])
    assert M.simulate(s, 0, 90, "fixed") == (1, [(1.0, 130.0)], "target")
    s = _bars([(100, 100, 100, 100, 1), (85, 95, 80, 90, 1)])
    assert M.simulate(s, 0, 90, "fixed") == (1, [(1.0, 85.0)], "stop")          # 시가가 손절 아래 — 시가에
    s = _bars([(100, 100, 100, 100, 1), (100, 131, 89, 110, 1)])
    assert M.simulate(s, 0, 90, "fixed") == (1, [(1.0, 90.0)], "stop")          # 같은 날 둘 다 — 손절
    s = _bars([(100, 100, 100, 100, 1), (100, 100, 50, 60, 0), (100, 131, 99, 120, 1)])
    assert M.simulate(s, 0, 90, "fixed")[2] == "target"                         # 거래정지 날은 못 판다


def test_lower_limit_lock_cannot_sell():
    s = _bars([(100, 100, 100, 100, 1), (70, 70, 70, 70, 1), (75, 80, 72, 78, 1)])
    s["down_lock"][1] = True
    assert M.simulate(s, 0, 90, "fixed") == (2, [(1.0, 75.0)], "stop")         # 묶인 다음 날 시가에


def test_trail_moves_to_breakeven_then_follows():
    s = _bars([(100, 100, 100, 100, 1), (100, 112, 99, 111, 1), (110, 111, 101, 105, 1)])
    assert M.simulate(s, 0, 90, "trail") == (2, [(1.0, 102.0)], "stop")         # 고점 112 − R 10 = 102, 다음 날부터


def test_half_at_prior_high_then_target():
    rows = [(100, 115, 95, 100, 1)] * 5 + [(100, 100, 100, 100, 1), (101, 116, 100, 114, 1), (114, 131, 113, 125, 1)]
    s = _bars(rows)
    j, fills, why = M.simulate(s, 5, 90, "half")
    assert (j, why) == (7, "target") and fills == [(0.5, 115.0), (0.5, 130.0)]


def test_make_trade_costs_and_r():
    s = _bars([(100, 100, 100, 100, 1), (101, 131, 99, 120, 1)], date0="2025-03-03")
    t = M.make_trade(s, 0, 90.0, "fixed", last_di=1)
    exp = 130 * (1 - 0.0003 - 0.001 - 0.0015) / (100 * 1.0013) - 1
    assert t["net_pct"] == pytest.approx(exp) and t["risk"] == pytest.approx(0.10)
    assert t["net_r"] == pytest.approx(exp / 0.10) and t["reason"] == "target"


def test_open_vs_delisted():
    s = _bars([(100, 100, 100, 100, 1), (101, 105, 99, 102, 1)])
    assert M.make_trade(s, 0, 90.0, "fixed", last_di=1)["reason"] == "open"
    assert M.make_trade(s, 0, 90.0, "fixed", last_di=5)["reason"] == "delisted"   # 자료가 먼저 끝났다


# ── 전체 흐름(합성 종목 — 실행이 끝까지 가는가) ─────────────────────────────────
def test_pipeline_runs_end_to_end():
    stocks = {}
    for n, code in enumerate(["111110", "222220", "333330"]):
        c, o, v = _uptrend_pullback()
        c = c + [c[-1] * (1.02 + 0.01 * n) ** k for k in range(1, 15)]   # 매수 뒤 오른다
        o = o + c[len(o):]
        v = v + [1000.0] * (len(c) - len(v))
        s = _stock(c, o, v)
        s["code"] = code
        s["sig"] = M.find_signals(s)
        stocks[code] = s
    last_di = max(int(s["di"][-1]) for s in stocks.values())
    elig = M.eligible_by_day(stocks)
    for mode in M.MODES:
        ts = M.run_signals(stocks, mode, last_di)
        assert len(ts) == 3
        twins = M.random_twins(ts, stocks, elig, mode, last_di, draws=5)
        assert all(tw is not None for tw in twins)
        for t, tw in zip(ts, twins):
            t["twin"] = tw
        checks = M.verdict(ts, hurdle=3.574)
        assert [c for c, _, _ in checks] == ["E1", "E2", "E3", "E4"] and not any(x for _, x, _ in checks)  # 2020 표본 3건 — 통과 못 함
        pf = M.portfolio(ts, stocks, last_di + 1, paths=3)
        assert pf is not None and pf["mdd"] >= 0


# ── 통계 ─────────────────────────────────────────────────────────────────────
def test_cluster_t_singletons_equal_plain_t():
    x = np.array([0.5, -0.2, 1.1, 0.3, -0.4, 0.9])
    plain = x.mean() / (x.std(ddof=1) / len(x) ** 0.5)
    assert M.cluster_t(x, range(len(x))) == pytest.approx(plain)


def test_cluster_t_shrinks_when_trades_move_together():
    x = np.array([0.5, -0.2, 1.1, 0.3, -0.4, 0.9])
    dup = np.repeat(x, 2)
    assert M.cluster_t(dup, np.repeat(np.arange(len(x)), 2)) < M.cluster_t(dup, range(len(dup))) / 1.3
