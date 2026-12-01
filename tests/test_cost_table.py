"""날짜별 비용표(cost_table, 12-01) — 표가 없으면 옛 값과 부동소수까지 같다 · 적용일 **뒤** 매매만 · I3 방식만 종목 값 ·
1월 점검 writer(review) → 리그 reader(side_cost) 실제 파일 경계 · 깨진 표에선 리그가 멈춘다."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import collect_i3_minutes as CM  # noqa: E402
import cost_table as CT  # noqa: E402
import i3_shadow as SH  # noqa: E402
import lab_aggr_gen3 as G3  # noqa: E402
import lab_close_fwd as W  # noqa: E402
import lab_cost_calib as X  # noqa: E402
import lab_gen11 as G11  # noqa: E402
import lab_orb as B  # noqa: E402
import strategy_lab as L  # noqa: E402

ROW = {"069500:buy": 13.65, "069500:sell": 3.65, "488770:buy": 3.57, "488770:sell": 3.47, "기타": 13.0}


def _use(monkeypatch, path: Path, entries: list[dict], checked=()) -> None:
    path.write_text(json.dumps({"entries": entries, "checked": list(checked)}, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(CT, "TABLE_FILE", path)
    CT.reset()


def test_no_table_is_old_assumption_exactly():
    """표가 없으면(2027-01 점검 전) 어느 경로든 옛 값 그대로 — 지난 리그 기록이 한 푼도 안 바뀐다(실데이터 대조 차이 0 과 같은 뜻)."""
    assert CT.entries() == [] and CT.FIRST_REVIEW == X.FIRST_REVIEW
    for day in ("2015-07-28", "2026-12-01", "2030-06-30"):
        for taxed in (False, True):
            for sell in (False, True):
                for i3 in (False, True):
                    assert L.side_cost(taxed, sell, day, "069500", i3) == L.side_cost(taxed, sell)
        assert CT.other_rate(day) == B.SIDE_COST == G3.SIDE_COST == G11.SIDE_COST == W.SIDE_COST
        assert SH.trend_cost_fn(day) is None                                     # 추세추종은 옛 Costs 그대로


def test_applies_only_after_from_and_only_i3_style(tmp_path, monkeypatch):
    _use(monkeypatch, tmp_path / "t.json", [{"from": "2027-01-04", "bp": ROW},
                                           {"from": "2027-02-01", "bp": {**ROW, "069500:buy": 12.0}}])
    bp = CT.side_bp
    assert bp("2027-01-04", "069500", False, False, True) == CT.legacy_bp(False, False) == 11.5   # 점검일 당일 = 옛 값
    assert bp("2027-01-05", "069500", False, False, True) == 13.65
    assert bp("2027-01-05", "069500", True, False, True) == 3.65
    assert bp("2027-01-05", "488770", False, False, True) == 3.57
    assert bp("2027-01-05", "069500", False, False, False) == 13.0                # I3 방식 아님 → 기타
    assert bp("2027-01-05", "133690", False, False, True) == 13.0                 # 표에 없는 종목 → 기타
    assert bp("2027-01-05", "005930", True, True, False) == 13.0 + 20.0           # 주식 매도세는 그대로
    assert bp("2027-02-01", "069500", False, False, True) == 13.65                # 다음 항목도 '뒤'부터
    assert bp("2027-02-02", "069500", False, False, True) == 12.0
    assert CT.other_rate("2027-01-05") == 13.0 / 1e4
    buy, sell = SH.trend_cost_fn("2027-01-05")
    assert buy == 1 + 13.0 / 1e4 and sell == 1 - 33.0 / 1e4


def _const_bars(dates: list[str], px: float = 100.0) -> dict:
    return {d: {"open": px, "high": px, "low": px, "close": px} for d in dates}


def test_simulate_charges_by_trade_date_and_style(tmp_path, monkeypatch):
    """체결일 기준: 적용일 당일 매수는 옛 11.5bp, 뒤 매도는 표 값. i3_style=False 면 같은 종목도 '기타'."""
    _use(monkeypatch, tmp_path / "t.json", [{"from": "2027-01-02", "bp": ROW}])
    dates = [f"2027-01-0{i}" for i in range(1, 8)]
    assets = {"069500": L.Asset("069500", _const_bars(dates))}

    def target(i, d):
        return {"069500": 1.0} if i == 0 else ({} if i == 3 else None)
    for style, sell_bp in ((True, 3.65), (False, 13.0)):
        r = L.simulate(assets, dates, target, i3_style=style)
        assert r.trades == 2
        assert abs(r.curve[-1] - (1 - sell_bp / 1e4) / (1 + 11.5 / 1e4)) < 1e-12


def test_std_run_same_close_fill_is_other(tmp_path, monkeypatch):
    """리그 실행기: 다음 날 시가 체결 멤버는 표의 069500 값, 종가 체결(RSI2)·공격형(i3_style=False)은 '기타'."""
    _use(monkeypatch, tmp_path / "t.json", [{"from": "2026-12-31", "bp": ROW}])
    dates = [f"2027-01-{i:02d}" for i in range(4, 12)]
    data = {"069500": _const_bars(dates), "488770": _const_bars(dates, 50.0)}

    def build(fill):
        def b(d, ds):
            return ("069500", "488770"), (lambda i, day: {"069500": 1.0} if i == 0 else None), False, fill
        return b
    ends = {}
    for name, fn in (("i3", SH.std_run(build(None))), ("close", SH.std_run(build("SAME_CLOSE"))),
                     ("aggr", SH.std_run(build(None), i3_style=False))):
        ends[name] = fn(data, dates[0], 1_000_000.0, dates[-1])["curve"][-1][1]
    q = lambda bp: int(1_000_000 // (100 * (1 + bp / 1e4)))          # noqa: E731 — 정수 주식수
    assert ends["i3"] == round(q(13.65) * 100 + (1_000_000 - q(13.65) * 100 * (1 + 13.65 / 1e4)))
    assert ends["close"] == ends["aggr"] == round(q(13.0) * 100 + (1_000_000 - q(13.0) * 100 * (1 + 13.0 / 1e4)))


def test_rebalance_cost_fn():
    a = L.SimResult(dates=["2026-12-30", "2027-01-04"], curve=[100.0, 150.0])
    b = L.SimResult(dates=["2026-12-30", "2027-01-04"], curve=[100.0, 50.0])
    assert G3.combine(a, b).curve == G3.combine(a, b, cost_fn=lambda d: G3.SIDE_COST).curve
    assert G3.combine(a, b, cost_fn=lambda d: 0.0).curve[-1] == 200.0
    assert G3.combine(a, b, cost_fn=lambda d: 13.0 / 1e4).curve[-1] == 200.0 - 2 * 13.0 / 1e4 * 50.0
    curves = [(a.dates, a.curve), (b.dates, b.curve)]
    assert G11.combine_n(curves).curve == G11.combine_n(curves, cost_fn=lambda d: G11.SIDE_COST).curve
    assert G11.combine_n(curves, cost_fn=lambda d: 0.0).curve[-1] == 200.0


def _bars(o: float, o5: float) -> list[dict]:
    out = []
    for k in range(10):
        oo = o5 if k == 5 else o
        out.append({"t": f"09{k:02d}", "o": oo, "h": oo, "l": oo, "c": oo, "v": 1.0})
    return out


def test_review_writer_to_league_reader(tmp_path, monkeypatch):
    """1월 점검(review) 이 실제 파일에 쓴 표 → 새로 읽은 리그(side_cost)가 그 값을 쓴다. 분봉 없는 종목은 '기타'.
    같은 달 두 번 안 한다 · 값이 같으면 항목을 더하지 않는다 · 바뀌면 더한다 · 직전 본은 .bak."""
    cal = tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    md = tmp_path / "minute"
    for i in range(1, 23):
        CM.merge_save("069500", f"2026-12-{i:02d}", _bars(80_000.0, 80_000.0 + (800 if i % 2 else -800)), md)
    CM.merge_save("069500", "2027-01-04", _bars(80_000.0, 99_999.0), md)      # 점검 당일 분봉 — 표본에 안 들어간다

    def table_fn(upto):
        return X.table(upto=upto, minute_dir=md, fills_path=tmp_path / "none.jsonl", calendar=cal)
    p = tmp_path / "cost_table.json"
    assert CT.review("2026-12-31", path=p, table_fn=table_fn) is None and not p.exists()     # 1월 전 — 아무것도 안 한다
    row = CT.review("2027-01-04", path=p, table_fn=table_fn)
    assert row["from"] == "2027-01-04" and row["sample_upto"] == "2027-01-03"
    assert row["bp"]["069500:sell"] == round(3.0 + X.tick_bp(80_000.0), 3)
    assert row["bp"]["069500:buy"] == round(3.0 + X.tick_bp(80_000.0) + 10.0, 3)   # 표준오차 > 3bp → 판정 전 10bp
    assert "488770:buy" not in row["bp"] and "기타" in row["how"]["488770:buy"]
    assert row["bp"]["기타"] == 13.0
    monkeypatch.setattr(CT, "TABLE_FILE", p)
    CT.reset()                                                                  # 새 프로세스처럼 파일에서 읽는다
    assert L.side_cost(False, True, "2027-01-05", "069500", True) == row["bp"]["069500:sell"] / 1e4
    assert L.side_cost(False, False, "2027-01-05", "488770", True) == 13.0 / 1e4
    assert L.side_cost(False, True, "2027-01-04", "069500", True) == L.side_cost(False, True)
    assert CT.review("2027-01-05", path=p, table_fn=table_fn) is None                       # 같은 달 — 다시 안 한다
    assert CT.review("2027-02-01", path=p, table_fn=table_fn) is None                       # 값이 같다 — 항목 안 더함
    doc = json.loads(p.read_text(encoding="utf-8"))
    assert len(doc["entries"]) == 1 and doc["checked"] == ["2027-01", "2027-02"]
    assert (tmp_path / "cost_table.bak").exists()

    def changed(upto):
        t = table_fn(upto)
        t[("069500", "buy")] = {**t[("069500", "buy")], "bp": 9.0}
        return t
    row3 = CT.review("2027-03-02", path=p, table_fn=changed)
    assert row3["bp"]["069500:buy"] == 9.0 and len(CT.entries(p)) == 2
    assert CT.side_bp("2027-03-03", "069500", False, False, True, path=p) == 9.0
    assert CT.side_bp("2027-03-02", "069500", False, False, True, path=p) == row["bp"]["069500:buy"]


@pytest.mark.parametrize("text", [
    "{깨짐",
    json.dumps({"entries": {}, "checked": []}),
    json.dumps({"entries": [{"from": "2027-01-04", "bp": {"069500:buy": 13.0}}], "checked": []}),     # 기타 없음
    json.dumps({"entries": [{"from": "2027-02-01", "bp": ROW}, {"from": "2027-01-04", "bp": ROW}], "checked": []}),
])
def test_broken_table_raises(tmp_path, monkeypatch, text):
    p = tmp_path / "cost_table.json"
    p.write_text(text, encoding="utf-8")
    monkeypatch.setattr(CT, "TABLE_FILE", p)
    CT.reset()
    with pytest.raises(CT.CostTableError):
        CT.entries()
    with pytest.raises(CT.CostTableError):
        L.side_cost(False, False, "2027-01-05")


def test_missing_table_with_bak_raises(tmp_path, monkeypatch):
    p = tmp_path / "cost_table.json"
    (tmp_path / "cost_table.bak").write_text(json.dumps({"entries": [], "checked": []}), encoding="utf-8")
    monkeypatch.setattr(CT, "TABLE_FILE", p)
    CT.reset()
    with pytest.raises(CT.CostTableError, match="bak"):
        CT.entries()


def test_league_cost_review_messages_and_stop(tmp_path, monkeypatch):
    """리그 시작: 표를 못 읽으면 None(그날 기록 안 함) + critical · 점검 계산 실패는 critical 하나 남기고 계속 · 새 항목은 알림."""
    sent = []

    async def notify(text, critical=False):
        sent.append((text, critical))
    p = tmp_path / "cost_table.json"
    p.write_text("{깨짐", encoding="utf-8")
    monkeypatch.setattr(CT, "TABLE_FILE", p)
    CT.reset()
    assert asyncio.run(SH.cost_review("2027-01-04", notify=notify)) is None
    assert sent and sent[-1][1] and "기록 안 함" in sent[-1][0]

    _use(monkeypatch, p, [])

    def boom(day):
        raise RuntimeError("분봉 폴더 못 읽음")
    msgs = asyncio.run(SH.cost_review("2027-01-04", notify=notify, review=boom))
    assert len(msgs) == 1 and msgs[0][1] and "점검 실패" in msgs[0][0]
    msgs = asyncio.run(SH.cost_review("2027-01-04", notify=notify,
                                      review=lambda day: {"from": day, "bp": ROW}))
    assert len(msgs) == 1 and not msgs[0][1] and "069500 매수 13.65" in msgs[0][0] and "기타 13.00bp" in msgs[0][0]
    assert asyncio.run(SH.cost_review("2026-12-01", notify=notify)) == []      # 1월 전 — 조용히
