"""날짜별 유니버스 (2026-12-07, 운용자 "갱신해야지") — 새 스냅샷은 받은 다음 날부터, 지난 날짜는 그때 목록 그대로.

리그 「추세추종」·「저베타」·「퀄리티」는 매일 실전 시작일(10-22)부터 다시 재생한다. 최신 스냅샷을 과거에 소급하면 스냅샷을
바꿀 때마다 지난 기록이 바뀐다(10-21 소급 하니스 MAR 0.96 → 0.66). 이 시험들은 **실제 writer(universe_snapshot.write)
→ reader(get_dated_universe) 경계**를 지나고, simulate·bab_target·qmj_target 은 실제 함수를 합성 일봉으로 돌린다.
"""
from __future__ import annotations

import asyncio
import json
import math
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import backtest_dynamic as D  # noqa: E402
import backtest_trend_portfolio as P  # noqa: E402
import lab_factors as F  # noqa: E402
import universe_snapshot as U  # noqa: E402
from backtest_walkforward import Costs  # noqa: E402
from src.mcp_servers.trend_mcp.signals import TrendConfig  # noqa: E402


# ─── 스냅샷 쓰기 ──────────────────────────────────────────────────────────────
def _kiwoom_rows(top: list[str], n_kospi: int = U.MIN_KOSPI) -> list[dict]:
    """키움 ka10099 모양 — top 순서대로 시총이 크고, 나머지는 작은 코스피 종목 + 코스닥 1·ETF 1."""
    rows = [{"code": c, "name": f"이름{c}", "marketName": "거래소", "upSizeName": "대형주", "upName": "업종",
             "kind": "A", "lastPrice": str(10_000 - i), "listCount": "1000000", "state": "", "orderWarning": "0"}
            for i, c in enumerate(top)]
    rows += [{"code": f"9{i:05d}", "name": "작은", "marketName": "거래소", "lastPrice": "100", "listCount": "10"}
             for i in range(n_kospi - len(top))]
    rows += [{"code": "400000", "name": "코스닥 큰", "marketName": "코스닥", "lastPrice": "999999", "listCount": "99999999"},
             {"code": "069500", "name": "KODEX 200", "marketName": "ETF", "lastPrice": "999999", "listCount": "99999999"}]
    return [U.to_row(r) for r in rows]


def test_row_is_the_old_collectors_row():
    """옛 수집기(_universe_kiwoom, archive/)와 같은 칸·같은 계산 — 리그가 읽는 형식이 바뀌지 않게."""
    s = {"code": "005930", "name": "삼성전자", "marketName": "거래소", "upSizeName": "대형주", "upName": "전기/전자",
         "kind": "A", "lastPrice": "188800", "listCount": "5846278608", "state": "증거금20%", "orderWarning": "0"}
    assert U.to_row(s) == {"code": "005930", "name": "삼성전자", "market": "거래소", "size": "대형주",
                           "sector": "전기/전자", "kind": "A", "last_price": 188800, "list_count": 5846278608,
                           "market_cap": 188800 * 5846278608, "state": "증거금20%", "warn": "0"}
    assert U.to_row({**s, "lastPrice": "1.5"})["market_cap"] == 0                  # 정수가 아니면 둘 다 0(옛 규칙)
    assert U.to_row({**s, "lastPrice": "1.5"})["list_count"] == 0


def test_write_refuses_broken_and_never_rewrites(tmp_path):
    """★ 깨진 응답(코스피가 모자람)은 파일을 만들지 않는다 · 같은 날 파일은 고쳐 쓰지 않는다."""
    with pytest.raises(ValueError, match="코스피"):
        U.write(_kiwoom_rows(["000001"], n_kospi=U.MIN_KOSPI - 1), "2026-12-07", tmp_path)
    assert not list(tmp_path.glob("*.json"))
    p = U.write(_kiwoom_rows(["000001"]), "2026-12-07", tmp_path)
    before = p.read_bytes()
    with pytest.raises(FileExistsError):
        U.write(_kiwoom_rows(["000002"]), "2026-12-07", tmp_path)
    assert p.read_bytes() == before and U.newest_day(tmp_path) == "2026-12-07"


def _two_snapshots(tmp_path) -> None:
    U.write(_kiwoom_rows(["000001", "000002", "000003"]), "2026-10-21", tmp_path)
    U.write(_kiwoom_rows(["000001", "000004", "000002"]), "2026-12-07", tmp_path)   # 000004 가 2위로, 000003 이 밖으로


def test_new_snapshot_applies_from_the_next_day(tmp_path):
    """★ 받은 날까지는 옛 목록, 다음 날부터 새 목록 — writer 가 쓴 파일을 reader 가 읽는다."""
    _two_snapshots(tmp_path)
    sched = D.get_dated_universe(3, "2026-10-22", tmp_path)
    assert [d for d, _ in sched] == ["2026-10-21", "2026-12-07"]
    assert D.dated_on(sched, "2026-10-22") == ["000001", "000002", "000003"]
    assert D.dated_on(sched, "2026-12-07") == ["000001", "000002", "000003"]        # 받은 날은 아직 옛 목록
    assert D.dated_on(sched, "2026-12-08") == ["000001", "000004", "000002"]
    assert D.dated_on(sched, "2026-01-02") == ["000001", "000002", "000003"]        # 재생 워밍업 — 첫 목록


def test_schedule_starts_at_the_list_in_use_and_needs_one(tmp_path):
    _two_snapshots(tmp_path)
    assert [d for d, _ in D.get_dated_universe(3, "2026-12-08", tmp_path)] == ["2026-12-07"]
    assert [d for d, _ in D.get_dated_universe(3, "2026-12-07", tmp_path)] == ["2026-10-21", "2026-12-07"]
    with pytest.raises(RuntimeError, match="전에 받은"):                             # 그날 쓰던 목록을 모른다
        D.get_dated_universe(3, "2026-10-21", tmp_path)


def test_schedule_uses_the_same_rule_as_the_live_list(tmp_path):
    """고르는 규칙 = `_broad_codes`(코스피만·시총 순 — 코스닥·ETF 는 아무리 커도 빠진다)."""
    from src.mcp_servers.trend_mcp.market_data import top_codes
    _two_snapshots(tmp_path)
    raw = json.loads(U.path_for("2026-12-07", tmp_path).read_text(encoding="utf-8"))
    assert D.get_dated_universe(3, "2026-12-08", tmp_path)[0][1] == top_codes(raw)[:3] == ["000001", "000004", "000002"]


# ─── 추세추종 simulate — 실제 함수, 합성 일봉 ──────────────────────────────────
def _dates(n: int = 200) -> list[str]:
    d0 = date(2020, 1, 1)
    return [(d0 + timedelta(days=i)).isoformat() for i in range(n)]


def _series(dates: list[str], start: float, end: float) -> dict:
    out, n = {}, len(dates)
    for i, d in enumerate(dates):
        c = start + (end - start) * i / (n - 1)
        o = c * 0.995
        out[d] = {"date": d, "open": o, "high": c * 1.001, "low": o * 0.999, "close": c, "volume": 1000, "value": 2e11}
    return out


@pytest.fixture
def trend(monkeypatch):
    P._SIG_MEMO.clear()
    monkeypatch.setattr(P, "_kospi_upto", lambda s, e, d: [100.0] * 300)
    ds = _dates()
    bars = {"A": _series(ds, 100, 200), "B": _series(ds, 100, 190), "C": _series(ds, 100, 210), "D": _series(ds, 100, 205)}
    ordered = {c: list(ds) for c in bars}
    closes = {c: [bars[c][d]["close"] for d in ds] for c in bars}
    since = ds[0]

    def run(sched):
        monkeypatch.setattr(P, "dated_schedule", lambda top_n, s: sched)
        P._CACHE[P._key(since, ds[-1], 2, 0, "", since)] = (ds, bars, closes, ordered)
        P._SIG_MEMO.clear()
        return P.simulate(since, ds[-1], 2, TrendConfig(mode="largecap", pullback_pct=12.0), Costs(0, 0, 0),
                          P.Sizing(mode="notional", position_pct=10), 10, 0, False, {}, hard_stop_pct=10.0,
                          exits=("ma",), dated_since=since)
    yield ds, run
    P._CACHE.pop(P._key(since, ds[-1], 2, 0, "", since), None)


def test_trend_buys_only_from_the_list_in_use_and_keeps_holdings(trend):
    """★ 새 목록(C·D)은 받은 다음 날부터만 후보 · 목록에서 빠진 보유(A·B)는 계속 관리(라이브와 같다)."""
    ds, run = trend
    snap = ds[150]
    res = run([("2019-12-31", ["A", "B"]), (snap, ["C", "D"])])
    held = {p["code"]: p["entry_date"] for p in res.open_positions}
    assert set(held) == {"A", "B", "C", "D"}
    assert held["A"] < snap and held["B"] < snap
    assert held["C"] > ds[151] and held["D"] > ds[151]          # 다음 날(151) 종가 신호 → 그다음 날 시가


def test_new_snapshot_does_not_rewrite_past_days(trend):
    """★ 새 스냅샷이 생겨도 받은 날 다음 날 종가까지의 자산 곡선은 한 자리도 바뀌지 않는다."""
    ds, run = trend
    snap = ds[150]
    old = run([("2019-12-31", ["A", "B"])]).equity_curve
    new = run([("2019-12-31", ["A", "B"]), (snap, ["C", "D"])]).equity_curve
    assert new[:152] == old[:152]
    assert new != old                                            # 새 목록이 실제로 쓰였다


def test_dated_and_pit_do_not_mix():
    with pytest.raises(ValueError, match="같이 쓰지 않는다"):
        P.load_ohlcv("2020-01-01", "2020-12-31", 2, pit_pool=50, dated_since="2020-01-01")


def test_union_load_keeps_the_old_list_order(monkeypatch):
    """받는 종목 = 목록들의 합, 앞 목록 순서 먼저 — 옛 날짜의 후보 순서가 소급 로드 때와 같게(동점 처리까지)."""
    monkeypatch.setattr(P, "dated_schedule", lambda top_n, s: [("2026-10-21", ["X", "A", "B"]), ("2026-12-07", ["C", "A", "X"])])
    monkeypatch.setattr(P, "get_market_series", lambda s, e: (["2026-12-07"], [1.0]))
    monkeypatch.setattr(P, "get_ohlcv", lambda code, end, days: [{"date": "2026-12-07", "close": 1.0}])
    key = P._key("2026-01-01", "2026-12-07", 3, 0, "", "2026-10-22")
    P._CACHE.pop(key, None)
    try:
        _d, bars, _c, _o = P.load_ohlcv("2026-01-01", "2026-12-07", 3, dated_since="2026-10-22")
        assert list(bars) == ["X", "A", "B", "C"]
    finally:
        P._CACHE.pop(key, None)


# ─── 저베타·퀄리티 — 그 월말에 쓰던 목록에서만 고른다 ──────────────────────────
def _days(n):
    return [f"{2010 + i // 336}-{1 + (i % 336) // 28:02d}-{1 + i % 28:02d}" for i in range(n)]


def test_bab_picks_only_from_the_list_in_use():
    n = 300
    days = _days(n)
    mret = [0.01 * math.sin(i) for i in range(n)]
    kospi, lev = {}, 1000.0
    stocks = {"LOW": [100.0], "MID": [100.0], "HIGH": [100.0]}
    for i, d in enumerate(days):
        lev *= 1 + mret[i]
        kospi[d] = {"open": lev, "close": lev}
        if i:
            for name, b in (("LOW", 0.3), ("MID", 1.0), ("HIGH", 2.0)):
                stocks[name].append(stocks[name][-1] * (1 + b * mret[i]))
    bars = {c: {d: {"open": p, "close": p} for d, p in zip(days, px)} for c, px in stocks.items()}
    assert F.bab_target(bars, kospi, {days[-1]}, n_pick=1)(n - 1, days[-1]) == {"LOW": 1.0}
    t = F.bab_target(bars, kospi, {days[-1]}, n_pick=1, universe_on=lambda d: ["MID", "HIGH"])
    assert t(n - 1, days[-1]) == {"MID": 1.0}                    # 베타가 가장 낮아도 목록 밖이면 못 고른다


def test_qmj_ranks_only_within_the_list_in_use():
    d0, d1 = "2016-03-31", "2016-04-01"
    bars = {c: {d0: {"close": 1.0}, d1: {"close": 1.0}} for c in ("A", "B", "C")}
    good = {"equity": 100, "net_income": 30, "assets": 200, "op_income": 40, "liabilities": 50}
    mid = {"equity": 100, "net_income": 10, "assets": 200, "op_income": 15, "liabilities": 100}
    bad = {"equity": 100, "net_income": 1, "assets": 200, "op_income": 2, "liabilities": 300}
    fund = {c: {"2015": {**f, "avail": "2016-03-01"}} for c, f in (("A", good), ("B", mid), ("C", bad))}
    assert F.qmj_target(bars, fund, {d1}, n_pick=1)(1, d1) == {"A": 1.0}
    t = F.qmj_target(bars, fund, {d1}, n_pick=1, universe_on=lambda d: {"B", "C"})
    assert t(1, d1) == {"B": 1.0}
    assert set(F.quality_scores(bars, fund, d1, {"B", "C"})) == {"B", "C"}


# ─── 리그의 매달 받기 ─────────────────────────────────────────────────────────
def test_league_fetches_once_a_month_and_reports(tmp_path, monkeypatch):
    """★ 그 달 스냅샷이 없으면 받아서 바뀐 종목을 알린다 · 있으면 키움을 부르지 않는다 · 실패하면 파일 없이 알림(다음 실행이 다시)."""
    import i3_shadow as S
    U.write(_kiwoom_rows(["000001", "000002"] + [f"1{i:05d}" for i in range(98)]), "2026-11-03", tmp_path)
    calls = []

    async def ok():
        calls.append(1)
        return _kiwoom_rows(["000009", "000001"] + [f"1{i:05d}" for i in range(98)]), ""
    monkeypatch.setattr(U, "fetch", ok)
    msg = asyncio.run(S.refresh_universe(datetime(2026, 12, 7, 16, 0), tmp_path))
    assert "교체" in msg and "이름000009" in msg and "이름000002" in msg and U.newest_day(tmp_path) == "2026-12-07"
    assert asyncio.run(S.refresh_universe(datetime(2026, 12, 8, 16, 0), tmp_path)) is None and len(calls) == 1

    async def bad():
        return None, "종목 목록 0: 8050 IP 미등록"
    monkeypatch.setattr(U, "fetch", bad)
    msg = asyncio.run(S.refresh_universe(datetime(2027, 1, 4, 16, 0), tmp_path))
    assert "못 받음" in msg and "8050" in msg and U.newest_day(tmp_path) == "2026-12-07"
