"""실험 몫(exp_live, 12-08) — 그림자 LLM-N2 와 같은 보유 · 몫 마련과 I3 장부 · 갈아타기 · 손실 한도 · 일부러 깨뜨리기."""
from __future__ import annotations

import asyncio
import csv
import json
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import exp_ledger as XL  # noqa: E402
import exp_live as X  # noqa: E402
import i3_core as K  # noqa: E402
import i3_flows as F  # noqa: E402
import i3_live as IL  # noqa: E402
import lab_llm_fwd as LW  # noqa: E402
from test_i3_live import FakeMarket, _days  # noqa: E402  — I3 판단과 실제로 맞물리는지 보려고 같은 가짜 시장을 쓴다

PX = {K.CASH: 106_430.0, X.LONG: 82_985.0, X.INV: 1_239.0, "096770": 99_200.0, K.BASE: 83_250.0}
AMOUNT = 366_000.0


def run(c):
    return asyncio.run(c)


class Notes:
    def __init__(self):
        self.msgs = []

    async def __call__(self, msg, critical=False):
        self.msgs.append((critical, msg))

    def crit(self):
        return [m for c, m in self.msgs if c]


class Broker:
    """주문이 바로 체결되는 계좌 — 매도는 현재가, 매수는 지정가 −5원. 현금·수수료(`i3_flows.fee_won`)까지 따라간다."""

    def __init__(self, hold, cash=45_577.0, px=None, reject=(), unknown=(), no_fill=(), mid_none=False):
        self.q = dict(hold)
        self.cash = cash
        self.px = dict(PX if px is None else px)
        self.reject, self.unknown, self.no_fill = set(reject), set(unknown), set(no_fill)
        self.mid_none = mid_none
        self.placed, self.events = [], []
        self.exec_fail = False

    async def holdings(self):
        self.events.append(("holdings",))
        if self.mid_none and self.placed:
            return None
        return [{"symbol": c, "qty": q, "cur": self.px[c], "name": c, "avg": 0} for c, q in self.q.items() if q > 0]

    async def equity(self):
        return self.cash + sum(q * self.px[c] for c, q in self.q.items()), self.cash

    async def price(self, code):
        return self.px.get(code)

    async def orderable(self, code, price):
        return self.cash

    async def place(self, side, code, qty, price=None):
        self.events.append(("place", side, code, qty, price))
        if (side, code) in self.reject:
            return {"success": True, "data": {"return_code": 1, "return_msg": "거부"}}
        if (side, code) not in self.no_fill:
            fp = (price - 5) if price else self.px[code]
            amt = qty * fp
            self.q[code] = self.q.get(code, 0) + (qty if side == "buy" else -qty)
            self.cash += (-amt - F.fee_won(amt)) if side == "buy" else (amt - F.fee_won(amt))
            self.placed.append((side, code, qty, fp))
        if (side, code) in self.unknown:
            return {"success": False, "unknown": True}
        return {"success": True, "data": {"return_code": 0}}

    async def executions(self, day):
        if self.exec_fail:
            raise RuntimeError("체결내역 조회 실패")
        rows = [{"stk_cd": f"A{c}", "io_tp_nm": "+매수" if s == "buy" else "-매도", "ord_stt": "체결", "ord_tm": "090600",
                 "ord_qty": str(q), "cntr_qty": str(q), "cntr_pric": str(p)} for s, c, q, p in self.placed]
        return {"success": True, "data": {"return_code": 0, "cntr": rows}}


@pytest.fixture
def p(tmp_path):
    class P:
        state = tmp_path / "exp" / "state.json"
        events = tmp_path / "exp" / "events.jsonl"
        hist = tmp_path / "exp" / "history.csv"
        fills = tmp_path / "exp" / "fills.jsonl"
        i3 = tmp_path / "i3" / "state.json"
        i3_events = tmp_path / "i3" / "events.jsonl"
        n2 = tmp_path / "n2.csv"
        shadow = tmp_path / "shadow.json"
    P.state.parent.mkdir(parents=True)
    P.i3.parent.mkdir(parents=True)
    return P


def _n2(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "direction", "confidence"])
        w.writeheader()
        for d, s in rows:
            w.writerow({"date": d, "direction": s, "confidence": 55})


def _weekdays(start, n):
    d, out = date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _seed(p, **kw):
    st = {"name": X.NAME, "created": "2026-12-08", "capital": 0.0, "cash": 0.0, "funded": []} | kw
    p.state.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")


def _st(p):
    return json.loads(p.state.read_text(encoding="utf-8"))


def _trade(p, broker, now, **kw):
    calls = []

    async def mark(name):
        calls.append(name)

    r = run(X.phase_trade(broker, kw.pop("notes", Notes()), now, p.state, p.events, p.fills, p.i3, dry_run=False,
                          wait_settle=lambda: mark("settle"), wait_buy=lambda: mark("buy"),
                          before_check=lambda: mark("check"), **kw))
    return r, calls


class Mkt:
    """실험 판단용 시장 — KODEX200 거래일만 있으면 된다."""

    def __init__(self, days, recent_days=None):
        self.days = days
        self.rdays = days if recent_days is None else recent_days

    async def base_bars(self):
        return {d: {"open": 1.0, "close": 1.0} for d in self.days}

    async def recent(self, code):
        return {d: {"open": 1.0, "close": 1.0} for d in self.rdays}


# ─── 그림자와 같은 보유 ─────────────────────────────────────────────────────────
def test_plan_side_matches_shadow_run_every_day():
    """★ 실계좌가 따르는 방향 == 그림자 LLM-N2(`lab_llm_fwd.run`)가 그날 든 방향 — 날마다(보유 이어 가기·바꿔 타기·첫 진입).
    run 은 시뮬레이터까지 지나는 실제 그림자 경로다."""
    days = _weekdays(LW.ANCHOR_N2, 45)
    rnd = random.Random(7)
    sig_all = {d: rnd.choice((1, -1)) for d in days}
    px = {c: {d: {"open": 100.0 + i, "close": 100.5 + i} for i, d in enumerate(days)} for c in (LW.LONG, LW.INV, LW.CASH)}
    switches = 0
    for k, d in enumerate(days):
        sig = {x: s for x, s in sig_all.items() if x <= d}
        shadow = LW.run(px, d, sig=sig, anchor=LW.ANCHOR_N2)["on_today"]
        mine = X.plan_side(days[:k + 1], sig, k)
        assert mine == shadow, d
        switches += k > 0 and mine != X.plan_side(days[:k], {x: s for x, s in sig.items() if x < d}, k - 1)
    assert switches >= 2                     # 바꿔 타기가 실제로 섞인 순서였다


def test_plan_side_holds_five_days_then_follows_signal():
    days = _weekdays("2026-12-03", 12)
    sig = {d: (1 if i < 5 else -1) for i, d in enumerate(days)}
    sides = [X.plan_side(days, sig, k) for k in range(len(days))]
    assert sides[:5] == [1] * 5               # 12-03 판단 → 5거래일 보유, 그사이 신호는 건너뛴다
    assert sides[5] == -1                     # 청산 판단일(진입 뒤 5번째 거래일) 신호가 반대 → 바꿔 탄다


# ─── 판단 ────────────────────────────────────────────────────────────────────
def test_fund_then_decide_sets_first_entry(p):
    days = _weekdays("2026-12-03", 4)
    today = days[-1]
    _n2(p.n2, [(d, 1) for d in days])
    X.request_fund(AMOUNT, "운용자 12-07", datetime(2026, 12, 8, 17, 0), p.state, p.i3)
    notes = Notes()
    r = run(X.phase_decide(Mkt(days), Broker({K.CASH: 34, "096770": 1}), notes,
                           datetime.fromisoformat(today + "T15:56:00"), p.state, p.events, p.hist, p.n2, p.shadow))
    st = _st(p)
    assert st["pending"]["side"] == 1 and st["pending"]["decided_on"] == today and r["trade"] is True
    assert st["funding"]["status"] == "pending" and st["cash"] == 0
    assert "TIGER 200" in notes.msgs[-1][1] and "366,000원 마련 예정" in notes.msgs[-1][1]
    assert not p.i3.exists()                  # 넣기 예약은 I3 장부를 건드리지 않는다(마련이 체결돼야 출금)


def test_decide_without_today_n2_is_critical_and_keeps_position(p):
    days = _weekdays("2026-12-03", 6)
    _n2(p.n2, [(d, 1) for d in days[:-1]])
    _seed(p, capital=AMOUNT, cash=30_000.0)
    notes = Notes()
    r = run(X.phase_decide(Mkt(days), Broker({X.LONG: 4}), notes, datetime.fromisoformat(days[-1] + "T15:56:00"),
                           p.state, p.events, p.hist, p.n2, p.shadow))
    assert r["trade"] is False and "pending" not in _st(p)
    assert any("N2 판단이 없다" in m for m in notes.crit())


def test_decide_skips_when_kiwoom_has_no_bar_today(p):
    days = _weekdays("2026-12-03", 6)
    _n2(p.n2, [(d, 1) for d in days])
    _seed(p, capital=AMOUNT, cash=30_000.0)
    notes = Notes()
    r = run(X.phase_decide(Mkt(days, recent_days=days[:-1]), Broker({X.LONG: 4}), notes,
                           datetime.fromisoformat(days[-1] + "T15:56:00"), p.state, p.events, p.hist, p.n2, p.shadow))
    assert "skip" in r and notes.crit()      # FDR 엔 있는데 키움엔 없다 → 조회 실패 쪽(critical)


def test_decide_aborts_when_account_unknown(p):
    _seed(p, capital=AMOUNT)
    b = Broker({})

    async def none():
        return None
    b.holdings = none
    notes = Notes()
    r = run(X.phase_decide(Mkt(["2026-12-08"]), b, notes, datetime(2026, 12, 8, 15, 56), p.state, p.events, p.hist,
                           p.n2, p.shadow))
    assert "abort" in r and notes.crit()


def test_loss_limit_liquidates_then_halts(p):
    """★ 일부러 깨뜨리기 — 몫 평가가 넣은 돈의 85% 이하: 다음 아침 전부 팔고 멈춘다. 멈춘 뒤엔 신호가 와도 사지 않는다."""
    days = _weekdays("2026-12-03", 6)
    _n2(p.n2, [(d, 1) for d in days])
    _seed(p, capital=AMOUNT, cash=30_000.0)
    px = dict(PX, **{X.LONG: 69_000.0})                 # 4주 × 69,000 + 30,000 = 306,000 ≤ 311,100
    notes = Notes()
    r = run(X.phase_decide(Mkt(days), Broker({X.LONG: 4}, px=px), notes, datetime.fromisoformat(days[-1] + "T15:56:00"),
                           p.state, p.events, p.hist, p.n2, p.shadow))
    assert r["target"] == 0 and _st(p)["pending"]["stop"] is True
    assert any("손실 한도" in m for m in notes.crit())
    nxt = (date.fromisoformat(days[-1]) + timedelta(days=1)).isoformat()
    b = Broker({X.LONG: 4, K.CASH: 30}, px=px)
    _trade(p, b, datetime.fromisoformat(nxt + "T08:50:00"))
    st = _st(p)
    assert b.q[X.LONG] == 0 and st["halted"]["date"] == nxt
    assert not any(e[0] == "place" and e[1] == "buy" for e in b.events)
    assert st["cash"] == pytest.approx(30_000 + 4 * 69_000 - F.fee_won(4 * 69_000))
    notes = Notes()
    r = run(X.phase_decide(Mkt(days + [nxt]), b, notes, datetime.fromisoformat(nxt + "T15:56:00"),
                           p.state, p.events, p.hist, p.n2, p.shadow))
    assert "halted" in r and "pending" not in _st(p) and "멈춤 중" in notes.msgs[-1][1]


# ─── 매매 ────────────────────────────────────────────────────────────────────
def test_first_trade_funds_from_i3_and_i3_sees_declared_outflow_not_loss(p):
    """★ 실제 경계: I3 판단(전날) → 몫 마련 매매(488770 매도 → TIGER 200 매수, I3 장부 출금) → I3 판단(오늘, 실험 몫 장부를
    읽는다). I3 는 366,000원을 '기록된 출금'으로 보고 성과 지수가 그대로여야 한다 — 장부를 빼지 않으면 손실·자동 출금으로 보였다."""
    days = _days()
    d1, d2 = days[-2], days[-1]
    b = Broker({K.CASH: 34, "096770": 1})
    i3_notes = Notes()
    run(IL.phase_decide(FakeMarket(days[:-1], d1), b, i3_notes, datetime.fromisoformat(d1 + "T15:50:00"),
                        p.i3, p.i3_events, reserved_path=p.state))
    i3 = json.loads(p.i3.read_text(encoding="utf-8"))
    nav1 = i3["last_decision"]["nav"]
    i3.pop("pending", None)                    # 실제 12-08 처럼 I3 대기 판단 없음('첫 판단'이 남긴 것을 지운다)
    p.i3.write_text(json.dumps(i3, ensure_ascii=False), encoding="utf-8")
    X.request_fund(AMOUNT, "운용자 12-07", datetime.fromisoformat(d1 + "T17:00:00"), p.state, p.i3)
    st = _st(p)
    st["pending"] = {"decided_on": d1, "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")

    r, calls = _trade(p, b, datetime.fromisoformat(d2 + "T08:50:00"))
    places = [e for e in b.events if e[0] == "place"]
    k = X.fund_shares(AMOUNT, PX[K.CASH])
    assert k == 4 and places[0] == ("place", "sell", K.CASH, 4, None)          # 마련 매도 먼저(시장가)
    lim = IL.limit_price(PX[X.LONG])
    assert places[1] == ("place", "buy", X.LONG, 4, lim)                       # 그다음 TIGER 200 지정가, 몫 안 정수
    assert calls == ["settle", "buy", "check"]                                 # 체결 확인 뒤에 산다
    st = _st(p)
    fee_sell, buy_amt = F.fee_won(4 * PX[K.CASH]), 4 * (lim - 5)
    assert st["cash"] == pytest.approx(AMOUNT - fee_sell - buy_amt - F.fee_won(buy_amt))
    assert st["capital"] == AMOUNT and st["funding"]["status"] == "done" and "pending" not in st
    i3 = json.loads(p.i3.read_text(encoding="utf-8"))
    assert [f["amount"] for f in i3["flows_declared"]] == [-AMOUNT]

    i3_notes = Notes()
    rec = run(IL.phase_decide(FakeMarket(days, d2), b, i3_notes, datetime.fromisoformat(d2 + "T15:50:00"),
                              p.i3, p.i3_events, reserved_path=p.state))
    assert rec["flow"]["how"] == "declared" and rec["flow"]["amount"] == -AMOUNT and abs(rec["flow"]["resid"]) <= 1
    assert rec["nav"] == pytest.approx(nav1 - AMOUNT, abs=1)
    i3 = json.loads(p.i3.read_text(encoding="utf-8"))
    assert i3["navs"][-1][1] == pytest.approx(i3["navs"][-2][1], abs=1)       # 성과 지수 그대로
    assert not i3_notes.crit()
    # 대조: 장부를 빼지 않는 옛 길이었다면 I3 자산에 실험 몫 현금이 섞였다
    eq, _ = run(b.equity())
    hold = run(b.holdings())
    assert IL.sleeve_nav(eq, hold) - IL.sleeve_nav(eq, hold, XL.reserved_cash(p.state)) == pytest.approx(st["cash"])


def test_switch_long_to_inverse_uses_sleeve_cash_and_proceeds_only(p):
    _seed(p, capital=AMOUNT, cash=33_000.0)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-10", "side": -1, "reason": "반대 방향으로 바꿔 탐", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({X.LONG: 4, K.CASH: 30}, cash=10_000_000.0)          # 계좌 현금이 많아도 몫 밖 돈은 쓰지 않는다
    _trade(p, b, datetime(2026, 12, 11, 8, 50))
    places = [e for e in b.events if e[0] == "place"]
    assert places[0] == ("place", "sell", X.LONG, 4, None)
    lim = IL.limit_price(PX[X.INV])
    avail = 33_000 + 4 * PX[X.LONG] * (1 - F.FEE_BPS / 1e4)
    q = IL.affordable(avail, lim)
    assert places[1] == ("place", "buy", X.INV, q, lim) and 250 < q < 300
    sell_amt, buy_amt = 4 * PX[X.LONG], q * (lim - 5)
    assert _st(p)["cash"] == pytest.approx(33_000 + sell_amt - F.fee_won(sell_amt) - buy_amt - F.fee_won(buy_amt))
    assert _st(p)["cash"] >= 0
    assert not p.i3.exists()                                         # 갈아타기는 I3 장부와 무관


def test_funding_sell_rejected_means_no_buy_and_no_i3_outflow(p):
    """★ 일부러 깨뜨리기 — 마련 매도가 거부되면 사지 않는다(I3 돈으로 사게 된다) · I3 출금 기록 없음 · 마련은 대기 그대로."""
    X.request_fund(AMOUNT, "", datetime(2026, 12, 8, 17, 0), p.state, p.i3)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({K.CASH: 34}, cash=10_000_000.0, reject=[("sell", K.CASH)])     # 계좌 현금이 넉넉해도(= I3 돈) 사면 안 된다
    notes = Notes()
    _trade(p, b, datetime(2026, 12, 9, 8, 50), notes=notes)
    assert not any(e[0] == "place" and e[1] == "buy" for e in b.events)
    st = _st(p)
    assert st["funding"]["status"] == "pending" and st["cash"] == 0 and st["capital"] == 0
    assert not p.i3.exists() and any("마련 매도" in m for m in notes.crit())


def test_funding_waits_when_i3_has_untraded_plan(p):
    X.request_fund(AMOUNT, "", datetime(2026, 12, 8, 17, 0), p.state, p.i3)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    p.i3.write_text(json.dumps({"pending": {"decided_on": "2026-12-08", "w": 0.5}}), encoding="utf-8")
    b = Broker({K.CASH: 34})
    r, _ = _trade(p, b, datetime(2026, 12, 9, 8, 50))
    assert "skip" in r and not [e for e in b.events if e[0] == "place"] and _st(p)["pending"]


def test_unknown_buy_is_not_resent_and_ledger_uses_fills(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, unknown=[("buy", X.LONG)])
    notes = Notes()
    _trade(p, b, datetime(2026, 12, 9, 8, 50), notes=notes)
    buys = [e for e in b.events if e[0] == "place" and e[1] == "buy"]
    assert len(buys) == 1 and any("응답 불명" in m for m in notes.crit())
    lim = IL.limit_price(PX[X.LONG])
    assert _st(p)["cash"] == pytest.approx(AMOUNT - 4 * (lim - 5) - F.fee_won(4 * (lim - 5)))


def test_fill_lookup_failure_estimates_cash_and_alerts(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577)
    b.exec_fail = True
    notes = Notes()
    _trade(p, b, datetime(2026, 12, 9, 8, 50), notes=notes)
    fills = [json.loads(x) for x in p.fills.read_text(encoding="utf-8").splitlines()]
    assert fills[0]["estimated"] is True and fills[0]["fill_qty"] == 4
    assert any("추정" in m for m in notes.crit())
    assert abs(_st(p)["cash"] - (AMOUNT - 4 * PX[X.LONG])) < 500


def test_dry_run_sends_no_orders(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({K.CASH: 30})
    r = run(X.phase_trade(b, Notes(), datetime(2026, 12, 9, 8, 50), p.state, p.events, p.fills, p.i3, dry_run=True))
    assert r["note"].startswith("모의") and not [e for e in b.events if e[0] == "place"]


def test_trade_guards_halt_window_and_missed(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-08", "side": 1, "reason": "새로 진입", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    b = Broker({K.CASH: 30})
    notes = Notes()
    r = run(X.phase_trade(b, notes, datetime(2026, 12, 9, 8, 50), p.state, p.events, p.fills, p.i3, dry_run=False,
                          halt=True))
    assert r["skip"] == "EXP_HALT=true" and "정지" in notes.msgs[0][1]
    notes = Notes()
    r = run(X.phase_trade(b, notes, datetime(2026, 12, 9, 9, 40), p.state, p.events, p.fills, p.i3, dry_run=False))
    assert "밖" in r["skip"] and any("매매 놓침" in m for m in notes.crit())
    assert not [e for e in b.events if e[0] == "place"]


def test_stale_plan_is_dropped(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    st = _st(p)
    st["pending"] = {"decided_on": "2026-12-01", "side": 1, "reason": "x", "stop": False}
    p.state.write_text(json.dumps(st), encoding="utf-8")
    notes = Notes()
    r, _ = _trade(p, Broker({K.CASH: 30}), datetime(2026, 12, 9, 8, 50), notes=notes)
    assert r["skip"] == "오래된 판단" and "pending" not in _st(p) and notes.crit()


def test_return_cash_to_i3_books_deposit(p):
    _seed(p, capital=AMOUNT, cash=40_000.0)
    X.request_fund(-40_000, "석 달 점검", datetime(2027, 3, 8, 17, 0), p.state, p.i3)
    st = _st(p)
    assert st["cash"] == 0 and st["capital"] == AMOUNT - 40_000
    assert json.loads(p.i3.read_text(encoding="utf-8"))["flows_declared"][0]["amount"] == 40_000
    with pytest.raises(ValueError):
        X.request_fund(-1, "", datetime(2027, 3, 8, 17, 0), p.state, p.i3)


# ─── I3 쪽 가드 ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("broken", ["corrupt", "bak_only"])
def test_i3_stops_when_sleeve_ledger_unreadable(p, broken):
    """★ 일부러 깨뜨리기 — 실험 몫 장부가 깨졌거나 .bak 만 있으면 I3 판단은 0 으로 믿지 않고 멈춘다(critical)."""
    if broken == "corrupt":
        p.state.write_text("{깨짐", encoding="utf-8")
    else:
        p.state.with_suffix(".bak").write_text("{}", encoding="utf-8")
    days = _days()
    notes = Notes()
    r = run(IL.phase_decide(FakeMarket(days, days[-1]), Broker({K.CASH: 34}), notes,
                            datetime.fromisoformat(days[-1] + "T15:50:00"), p.i3, p.i3_events, reserved_path=p.state))
    assert r == {"abort": "실험 몫 장부 읽기 실패"} and notes.crit() and not p.i3.exists()


def test_batches_and_guard_include_sleeve():
    """실험 몫은 판단 배치 맨 끝(N2 뒤)·매매 배치 I3 뒤에 돌고, 주문 시간 훅이 세션의 수동 실행을 막는다."""
    import claude_guard as G
    dec = (_ROOT / "scripts" / "i3_decide.cmd").read_text(encoding="utf-8")
    trd = (_ROOT / "scripts" / "i3_trade.cmd").read_text(encoding="utf-8")
    assert dec.index("llm_news_n2.py") < dec.index("exp_live.py --phase decide")
    assert trd.index("i3_live.py --phase trade") < trd.index("exp_live.py --phase trade")
    assert "exp_live" in G._OPS
