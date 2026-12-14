"""실험 몫(exp_live) — 12-08 운용자 결정으로 종가매매: 14:50 Claude N3 → 15:21 종가 동시호가 매수 → 다음 날 08:50 시가 매도.
몫 마련과 I3 장부 · 정산 전 I3 멈춤 · 손실 한도 · 남은 보유 · 일부러 깨뜨리기."""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, time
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
import kiwoom_read as KR  # noqa: E402
import market_session as MS  # noqa: E402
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
    """주문이 바로 체결되는 계좌 — 매도는 현재가, 매수는 지정가 −5원. 현금·수수료(`i3_flows.fee_won`)까지 따라가고,
    체결내역엔 주문한 날·시각(가짜 시계 day·tm)을 찍는다.
    주문가능금액은 **키움 kt00010 응답 모양**(12-09 실측)으로 만들어 실제 해석 함수(`kiwoom_read.parse_orderable`)를
    지난다 — 판 돈은 예수금·`ord_alowa` 에 바로 안 들어가고 재사용 가능 금액(`tdy_reu_alowa`)으로 따로 잡힌다.
    (12-08 까지는 여기서 판 돈까지 든 현금을 그대로 돌려줘 '살 수량 0' 결함을 못 잡았다.)"""

    REJECT_MSG = "[2000](800033:테스트 거부 사유)"
    AUCTION = False      # True = 지정가 매수가 min(지정가, 현재가)에 체결(시가 동시호가는 시가 한 값 — 아침 매매 시험, 12-14)

    def __init__(self, hold, cash=45_577.0, px=None, reject=(), unknown=(), no_fill=(), mid_none=False, reject_once=()):
        self.q = dict(hold)
        self.cash = cash
        self.reuse = 0.0                          # 판 돈(결제 전) — 키움은 예수금과 따로 센다
        self.px = dict(PX if px is None else px)
        self.reject, self.unknown, self.no_fill = set(reject), set(unknown), set(no_fill)
        self.reject_once = set(reject_once)       # 첫 주문만 거부(일시 거부 — 다시 내면 받는다)
        self.mid_none = mid_none
        self.placed, self.events = [], []
        self.exec_fail = False
        self.day, self.tm = "20261209", "090000"

    async def holdings(self):
        self.events.append(("holdings",))
        if self.mid_none and self.placed:
            return None
        return [{"symbol": c, "qty": q, "cur": self.px[c], "name": c, "avg": 0} for c, q in self.q.items() if q > 0]

    async def equity(self):
        return self.cash + sum(q * self.px[c] for c, q in self.q.items()), self.cash

    async def price(self, code):
        return self.px.get(code)

    def kt00010(self) -> dict:
        """12-09 15:35 실응답과 같은 칸: ord_alowa = 예수금(entr) · tdy_reu_alowa = 판 돈 · profa_100 = 둘의 합."""
        z = lambda v: f"{int(round(max(0.0, v))):012d}"                       # noqa: E731 — 키움 제로패딩
        entr = self.cash - self.reuse
        return {"return_code": 0, "entr": z(entr), "ord_alowa": z(entr), "wthd_alowa": z(entr),
                "tdy_reu_alowa": z(self.reuse), "profa_100ord_alow_amt": z(self.cash)}

    async def orderable(self, code, price):
        return KR.parse_orderable(self.kt00010())[0]

    async def place(self, side, code, qty, price=None):
        self.events.append(("place", side, code, qty, price))
        if (side, code) in self.reject or (side, code) in self.reject_once:
            self.reject_once.discard((side, code))
            return {"success": True, "data": {"return_code": 20, "return_msg": self.REJECT_MSG}}   # 키움 업무 거부 모양
        if (side, code) not in self.no_fill:
            fp = (min(price, self.px[code]) if self.AUCTION else price - 5) if price else self.px[code]
            amt = qty * fp
            self.q[code] = self.q.get(code, 0) + (qty if side == "buy" else -qty)
            self.cash += (-amt - F.fee_won(amt)) if side == "buy" else (amt - F.fee_won(amt))
            if side == "sell":
                self.reuse += amt - F.fee_won(amt)
            self.placed.append((self.day, self.tm, side, code, qty, fp))
        if (side, code) in self.unknown:
            return {"success": False, "unknown": True}
        return {"success": True, "data": {"return_code": 0}}

    async def executions(self, day):
        if self.exec_fail:
            raise RuntimeError("체결내역 조회 실패")
        rows = [{"stk_cd": f"A{c}", "io_tp_nm": "+매수" if s == "buy" else "-매도", "ord_stt": "체결", "ord_tm": tm,
                 "ord_qty": str(q), "cntr_qty": str(q), "cntr_pric": str(p)} for d, tm, s, c, q, p in self.placed if d == day]
        return {"success": True, "data": {"return_code": 0, "cntr": rows}}


class Clock:
    """단계가 기다리는 시각을 가짜 계좌 시계로 옮긴다 — 주문 시각이 체결내역에 그대로 찍힌다."""

    def __init__(self, b):
        self.b, self.calls = b, []

    async def until(self, t):
        self.calls.append(("until", t.strftime("%H:%M:%S")))
        self.b.tm = max(self.b.tm, t.strftime("%H%M%S"))

    async def pause(self, s):
        self.calls.append(("pause", s))


def at(b, iso):
    now = datetime.fromisoformat(iso)
    b.day, b.tm = now.strftime("%Y%m%d"), now.strftime("%H%M%S")
    return now


class Mkt:
    def __init__(self, days):
        self.days = days

    async def recent(self, code):
        return {d: {"open": 1.0, "close": 1.0} for d in self.days}


def asker(direction=1, conf=55, fail=False):
    calls = []

    async def f(now):
        calls.append(now)
        if fail:
            raise RuntimeError("claude 오류")
        return {"row": {"direction": direction, "confidence": conf, "reason": "테스트 근거"}}
    f.calls = calls
    return f


@pytest.fixture
def p(tmp_path):
    class P:
        state = tmp_path / "exp" / "state.json"
        events = tmp_path / "exp" / "events.jsonl"
        hist = tmp_path / "exp" / "history.csv"
        fills = tmp_path / "exp" / "fills.jsonl"
        i3 = tmp_path / "i3" / "state.json"
        i3_events = tmp_path / "i3" / "events.jsonl"
    P.state.parent.mkdir(parents=True)
    P.i3.parent.mkdir(parents=True)
    return P


def _seed(p, **kw):
    st = {"name": X.NAME, "created": "2026-12-08", "capital": 0.0, "cash": 0.0, "funded": []} | kw
    p.state.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")


def _st(p):
    return json.loads(p.state.read_text(encoding="utf-8"))


def _pos(code=X.LONG, qty=4, price=83_000.0, day="2026-12-09"):
    return {"code": code, "qty": qty, "cost": qty * price + F.fee_won(qty * price), "price": price, "date": day}


def _close(p, b, iso, ask=None, days=None, **kw):
    now = at(b, iso)
    clk = Clock(b)
    r = run(X.phase_close(Mkt([now.strftime("%Y-%m-%d")] if days is None else days), b, kw.pop("notes", Notes()), now, p.state, p.events,
                          p.fills, p.hist, p.i3, asker=ask or asker(), dry_run=kw.pop("dry_run", False),
                          sleep_until=clk.until, pause=clk.pause, **kw))
    return r, clk


def _open(p, b, iso, **kw):
    now = at(b, iso)
    return run(X.phase_open(b, kw.pop("notes", Notes()), now, p.state, p.events, p.fills, p.i3,
                            dry_run=kw.pop("dry_run", False), **kw))


def _settle(p, b, iso, **kw):
    now = at(b, iso)
    clk = Clock(b)
    r = run(X.phase_settle(b, kw.pop("notes", Notes()), now, p.state, p.events, p.fills, p.i3,
                           dry_run=kw.pop("dry_run", False), sleep_until=clk.until, pause=clk.pause, **kw))
    return r, clk


def _places(b, side=None):
    return [e for e in b.events if e[0] == "place" and (side is None or e[1] == side)]


# ─── 시각 ────────────────────────────────────────────────────────────────────
def test_close_phase_times_follow_session():
    s = MS.Session("2026-12-09")
    assert (s.close_ask_at, s.close_buy_at, s.close_settle_at) == (time(14, 50), time(15, 21), time(15, 31))
    assert s.close_window == (time(14, 50), time(15, 35))
    late = MS.Session("2026-11-19", time(10, 0), time(16, 30))          # 수능 — 마감 16:30
    assert (late.close_ask_at, late.close_buy_at, late.close_settle_at) == (time(15, 50), time(16, 21), time(16, 31))


# ─── 첫날: 몫 마련 → 종가 매수 → I3 판단 ─────────────────────────────────────
def test_first_close_funds_from_i3_buys_at_close_and_i3_sees_declared_outflow(p):
    """★ 실제 경계: I3 판단(전날) → 실험 몫 마감 단계(488770 장중 매도로 마련 → 15:21 TIGER 200 지정가 → 15:31 대조 · I3 장부
    출금) → I3 판단(오늘 15:50, 실험 몫 장부를 읽는다). I3 는 366,000원을 '기록된 출금'으로 보고 성과 지수가 그대로여야 한다."""
    days = _days()
    d1, d2 = days[-2], days[-1]
    b = Broker({K.CASH: 34, "096770": 1})
    run(IL.phase_decide(FakeMarket(days[:-1], d1), b, Notes(), datetime.fromisoformat(d1 + "T15:50:00"),
                        p.i3, p.i3_events, reserved_path=p.state))
    i3 = json.loads(p.i3.read_text(encoding="utf-8"))
    nav1 = i3["last_decision"]["nav"]
    i3.pop("pending", None)                    # 실제 12-08 처럼 I3 대기 판단 없음('첫 판단'이 남긴 것을 지운다)
    p.i3.write_text(json.dumps(i3, ensure_ascii=False), encoding="utf-8")
    X.request_fund(AMOUNT, "운용자 12-07", datetime.fromisoformat(d1 + "T17:00:00"), p.state, p.i3)

    ask = asker(1, 57)
    r, clk = _close(p, b, d2 + "T14:50:00", ask=ask)
    places = _places(b)
    assert X.fund_shares(AMOUNT, PX[K.CASH]) == 4 and places[0] == ("place", "sell", K.CASH, 4, None)   # 마련 먼저(장중 시장가)
    lim = IL.limit_price(PX[X.LONG])
    assert places[1] == ("place", "buy", X.LONG, 4, lim)                       # 그다음 TIGER 200 지정가, 몫 안 정수
    assert clk.calls == [("pause", X.FUND_SETTLE_S), ("until", "15:21:00"), ("until", "15:31:00"), ("pause", X.SETTLE_PAD_S)]
    assert b.placed[1][1] == "152100"                                          # 매수는 동시호가 시각에 나갔다
    assert len(ask.calls) == 1
    st = _st(p)
    fee_sell, buy_amt = F.fee_won(4 * PX[K.CASH]), 4 * (lim - 5)
    assert st["cash"] == pytest.approx(AMOUNT - fee_sell - buy_amt - F.fee_won(buy_amt))
    assert st["capital"] == AMOUNT and st["funding"]["status"] == "done" and "unsettled" not in st
    assert st["position"] == {"code": X.LONG, "qty": 4, "cost": pytest.approx(buy_amt + F.fee_won(buy_amt)),
                              "price": lim - 5, "date": d2}
    assert r["n3"] == 1 and r["buy_qty"] == 4 and st["last_close"]["date"] == d2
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
    # 다시 돌려도 두 번 사지 않는다
    r2, _ = _close(p, b, d2 + "T15:05:00")
    assert "skip" in r2 and len(_places(b)) == 2


def test_same_day_sale_proceeds_count_for_buying(p):
    """★ 12-09 사고 — 실험 몫 첫날 488770 4주를 팔아 몫을 마련했는데 15:21 매수가 '살 수량 0'. 키움 kt00010 `ord_alowa`
    는 예수금 45,577원뿐이고 판 돈 425,612원은 `tdy_reu_alowa` 에 따로 있었다(증거금 100% 주문가능 471,189원).
    I3 도 같다 — 머니마켓 → KODEX200 으로 바꾸는 날 08:50 에 판 돈으로 09:05 에 산다. 둘 다 판 돈으로 살 수 있어야 한다."""
    real = {"entr": "000000045577", "ord_alowa": "000000045577", "wthd_alowa": "000000045577",
            "tdy_reu_alowa": "000000425612", "pred_reu_alowa": "000000000000",
            "profa_100ord_alow_amt": "000000471189", "d2entra": "000000471257", "return_code": 0}
    assert KR.parse_orderable(real)[0] == 471_189.0                           # 12-09 15:35 실응답
    # I3 전환일: 34주 시장가 매도 → 판 돈으로 KODEX200 지정가
    b = Broker({K.CASH: 34})
    p.i3.write_text(json.dumps({"pending": {"decided_on": "2026-12-09", "w": 1.0, "reason": "t"}, "w": 0.0}),
                    encoding="utf-8")
    t = run(IL.phase_trade(b, Notes(), datetime(2026, 12, 10, 8, 50, 30), {K.BASE: PX[K.BASE], K.CASH: PX[K.CASH]},
                           p.i3, p.i3_events, dry_run=False))
    assert _places(b, "sell") == [("place", "sell", K.CASH, 34, None)]
    buy = t["buys"][K.BASE]
    assert buy["cash"] > 3_600_000                         # 판 돈 포함(ord_alowa 로 읽으면 45,577원 → 0주)
    assert buy["qty"] == buy["planned"] >= 40 and _places(b, "buy") == [("place", "buy", K.BASE, buy["qty"], buy["limit"])]


# ─── 다음 날 아침: 시가 매도 → I3 매매 → 정산 ────────────────────────────────
def test_next_open_sells_before_i3_and_books_overnight_pnl(p):
    """★ 아침 배치 순서 그대로: 실험 몫 매도 주문(08:50) → I3 매매(같은 날 아침 매도는 정산 전이어도 읽는다) → 정산(09:00:45).
    I3 판단은 정산 전 장부를 믿지 않는다."""
    pos = _pos()
    _seed(p, capital=AMOUNT, cash=30_000.0, position=pos)
    b = Broker({X.LONG: 4, K.CASH: 30})
    r = _open(p, b, "2026-12-10T08:50:00")
    assert _places(b) == [("place", "sell", X.LONG, 4, None)]
    assert _st(p)["unsettled"]["kind"] == XL.OPEN_SELL
    assert XL.reserved_cash(p.state, "2026-12-10") == 30_000                  # I3 매매(오늘)는 읽는다
    for bad in (None, "2026-12-11"):
        with pytest.raises(XL.Unsettled):
            XL.reserved_cash(p.state, bad)                                     # I3 판단 · 다른 날은 못 읽는다
    # I3 매매가 실제로 그 사이에 돈다(모의 — 주문 없이 nav 까지)
    p.i3.write_text(json.dumps({"pending": {"decided_on": "2026-12-09", "w": 0.0, "reason": "t"}, "w": 1.0}), encoding="utf-8")
    t = run(IL.phase_trade(b, Notes(), datetime(2026, 12, 10, 8, 50, 30), {K.BASE: 83_250.0, K.CASH: 106_430.0},
                           p.i3, p.i3_events, dry_run=True, reserved_path=p.state))
    assert "abort" not in t and t["nav"] > 0
    assert _open(p, b, "2026-12-10T08:52:00")["skip"].startswith("오늘 매도 주문을 이미")   # 다시 돌려도 두 번 팔지 않는다
    r, clk = _settle(p, b, "2026-12-10T08:50:40")
    assert clk.calls == [("until", "09:00:30"), ("pause", X.SETTLE_PAD_S)]
    st = _st(p)
    sale = 4 * PX[X.LONG]
    assert "unsettled" not in st and "position" not in st
    assert st["cash"] == pytest.approx(30_000 + sale - F.fee_won(sale))
    assert st["last_open"]["night_pnl"] == round(sale - F.fee_won(sale) - pos["cost"])
    assert len(_places(b)) == 1


def test_open_is_quiet_without_position_and_alerts_when_window_missed(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    notes = Notes()
    assert _open(p, Broker({}), "2026-12-10T08:50:00", notes=notes) == {"skip": "든 것 없음"} and not notes.msgs
    _seed(p, capital=AMOUNT, cash=30_000.0, position=_pos())
    b = Broker({X.LONG: 4})
    notes = Notes()
    r = _open(p, b, "2026-12-10T09:40:00", notes=notes)
    assert "밖" in r["skip"] and any("놓쳤다" in m for m in notes.crit()) and not _places(b)


def test_settle_sells_late_when_open_could_not_place(p):
    """아침 단계가 계좌 조회 실패로 주문을 못 냈으면 정산 단계(시간대 안)가 지금 장중 시장가로 판다 — 처음 내는 주문(재전송 아님)."""
    _seed(p, capital=AMOUNT, cash=30_000.0, position=_pos())
    b = Broker({X.LONG: 4})
    notes = Notes()
    r, clk = _settle(p, b, "2026-12-10T09:02:00", notes=notes)
    assert _places(b) == [("place", "sell", X.LONG, 4, None)] and clk.calls == [("pause", X.FUND_SETTLE_S)]
    assert "position" not in _st(p) and any("장중 시장가" in m for m in notes.crit())


def test_unknown_open_sell_is_not_resent_and_leftover_blocks_close_buy(p):
    """★ 일부러 깨뜨리기 — 아침 매도 응답 불명 · 체결 안 됨: 정산이 남은 보유를 알리고(재전송 없음), 마감 단계는 그날 사지 않는다."""
    _seed(p, capital=AMOUNT, cash=30_000.0, position=_pos())
    b = Broker({X.LONG: 4}, unknown=[("sell", X.LONG)], no_fill=[("sell", X.LONG)])
    _open(p, b, "2026-12-10T08:50:00")
    notes = Notes()
    _settle(p, b, "2026-12-10T08:51:00", notes=notes)
    assert len(_places(b)) == 1 and any("다 안 됐다" in m for m in notes.crit())
    assert _st(p)["position"]["qty"] == 4
    notes = Notes()
    ask = asker()
    r, _ = _close(p, b, "2026-12-10T14:50:00", ask=ask, notes=notes)
    assert r["abort"] == "남은 보유" and not _places(b, "buy") and not ask.calls
    assert any("아직 계좌에 있다" in m for m in notes.crit())
    assert "last_close" not in _st(p)                                         # 고친 뒤 다시 돌릴 수 있다


# ─── 오후 판단 ───────────────────────────────────────────────────────────────
def test_close_buys_inverse_when_n3_says_down(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, px=dict(PX, **{X.INV: 1_239.0}))
    _close(p, b, "2026-12-10T14:50:00", ask=asker(-1, 60))
    lim = IL.limit_price(PX[X.INV])
    q = IL.affordable(AMOUNT, lim)
    assert _places(b) == [("place", "buy", X.INV, q, lim)] and 280 < q < 300
    st = _st(p)
    assert st["position"]["code"] == X.INV and st["position"]["qty"] == q
    assert st["cash"] == pytest.approx(AMOUNT - q * (lim - 5) - F.fee_won(q * (lim - 5)))


def test_close_uses_sleeve_cash_only_even_if_account_is_rich(p):
    _seed(p, capital=220_000.0, cash=200_000.0)                     # 한도(187,000원) 위
    b = Broker({K.CASH: 30}, cash=10_000_000.0)                    # 계좌 현금이 많아도 몫 밖 돈은 쓰지 않는다
    _close(p, b, "2026-12-10T14:50:00")
    lim = IL.limit_price(PX[X.LONG])
    assert _places(b) == [("place", "buy", X.LONG, IL.affordable(200_000.0, lim), lim)]
    assert _st(p)["cash"] >= 0


def test_n3_failure_means_no_buy_and_rerun_is_allowed(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577)
    notes = Notes()
    r, _ = _close(p, b, "2026-12-10T14:50:00", ask=asker(fail=True), notes=notes)
    assert r["abort"] == "N3 실패" and not _places(b) and any("N3 판단 실패" in m for m in notes.crit())
    r, _ = _close(p, b, "2026-12-10T15:05:00")                      # 15:20 전 재실행 — 산다
    assert _places(b, "buy") and _st(p)["last_close"]["date"] == "2026-12-10"


def test_loss_limit_halts_and_stays_halted(p):
    """★ 일부러 깨뜨리기 — 아침에 판 뒤 몫 현금이 넣은 돈의 85% 이하: 그날부터 사지 않고 멈춘다. 다음 날도 사지 않는다."""
    _seed(p, capital=AMOUNT, cash=AMOUNT * 0.85 - 1)
    b = Broker({K.CASH: 30}, cash=AMOUNT)
    notes = Notes()
    r, _ = _close(p, b, "2026-12-10T14:50:00", notes=notes)
    assert "halted" in r and not _places(b) and any("손실 한도" in m for m in notes.crit())
    notes = Notes()
    r, _ = _close(p, b, "2026-12-11T14:50:00", notes=notes)
    assert "halted" in r and not _places(b) and "멈춤 중" in notes.msgs[-1][1]


def test_funding_sell_rejected_means_no_buy_and_no_i3_outflow(p):
    """★ 일부러 깨뜨리기 — 마련 매도가 거부되면 사지 않는다(I3 돈으로 사게 된다) · I3 출금 기록 없음 · 마련은 대기 그대로."""
    X.request_fund(AMOUNT, "", datetime(2026, 12, 8, 17, 0), p.state, p.i3)
    b = Broker({K.CASH: 34}, cash=10_000_000.0, reject=[("sell", K.CASH)])   # 계좌 현금이 넉넉해도(= I3 돈) 사면 안 된다
    notes = Notes()
    _close(p, b, "2026-12-09T14:50:00", notes=notes)
    assert not _places(b, "buy")
    st = _st(p)
    assert st["funding"]["status"] == "pending" and st["cash"] == 0 and st["capital"] == 0 and "unsettled" not in st
    assert not p.i3.exists() and any("마련 매도" in m and Broker.REJECT_MSG in m for m in notes.crit())   # 사유까지


def test_funding_waits_when_i3_has_untraded_plan(p):
    X.request_fund(AMOUNT, "", datetime(2026, 12, 8, 17, 0), p.state, p.i3)
    p.i3.write_text(json.dumps({"pending": {"decided_on": "2026-12-08", "w": 0.5}}), encoding="utf-8")
    b = Broker({K.CASH: 34})
    r, _ = _close(p, b, "2026-12-09T14:50:00")
    assert "skip" in r and not _places(b) and _st(p)["funding"]["status"] == "pending"


def test_unknown_buy_is_not_resent_and_ledger_uses_holdings(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, unknown=[("buy", X.LONG)])
    notes = Notes()
    _close(p, b, "2026-12-10T14:50:00", notes=notes)
    assert len(_places(b, "buy")) == 1 and any("재전송 안 함" in m for m in notes.crit())
    lim = IL.limit_price(PX[X.LONG])
    assert _st(p)["position"]["qty"] == 4
    assert _st(p)["cash"] == pytest.approx(AMOUNT - 4 * (lim - 5) - F.fee_won(4 * (lim - 5)))


def test_rejected_close_buy_is_tried_once_more_and_the_reason_is_kept(p):
    """★ 12-10 사고 — 15:21 KODEX 인버스 293주 지정가 1,245원이 거부됐는데 키움 사유를 버려 알림·장부엔 'rejected' 한 단어,
    메모는 '체결 없음(종가가 지정가 위?)'로 틀리게 남았다. 키움이 확실히 거부(return_code ≠ 0 — 주문번호 없음, 12-10
    kt00007 에 기록 없음 확인)했으면 주문이 없으니 동시호가 안에서 **한 번만** 다시 낸다(현재가·주문가능금액 다시 읽고).
    또 거부되면 현금 그대로 · 사유는 알림 · 메모 · 장부(history)에."""
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, reject=[("buy", X.INV)])
    notes = Notes()
    r, clk = _close(p, b, "2026-12-10T14:50:00", ask=asker(-1, 53), notes=notes)
    buys = _places(b, "buy")
    assert len(buys) == 2 and buys[0] == buys[1]                              # 딱 한 번 더(같은 값이면 같은 주문)
    assert ("pause", X.BUY_RETRY_S) in clk.calls
    assert clk.calls.index(("pause", X.BUY_RETRY_S)) < clk.calls.index(("until", "15:31:00"))   # 동시호가 안
    st = _st(p)
    assert "position" not in st and st["cash"] == AMOUNT and "unsettled" not in st
    assert "주문 거부" in r["note"] and Broker.REJECT_MSG in r["note"] and "체결 없음" not in r["note"]
    assert Broker.REJECT_MSG in st["last_close"]["note"]
    crit = notes.crit()
    assert any("다시" in m and Broker.REJECT_MSG in m for m in crit)           # 첫 거부 알림 — 사유와 다시 낸다는 말
    assert any("또 거부" in m and Broker.REJECT_MSG in m for m in crit)
    assert Broker.REJECT_MSG in notes.msgs[-1][1]                               # 마감 알림에도


def test_close_buy_rejected_once_then_accepted(p):
    """일시 거부(다시 내면 받는다) — 두 번째 주문이 체결돼 장부에 그대로, 메모에 첫 거부 사유가 남는다."""
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, reject_once=[("buy", X.INV)])
    notes = Notes()
    r, _ = _close(p, b, "2026-12-10T14:50:00", ask=asker(-1, 53), notes=notes)
    lim = IL.limit_price(PX[X.INV])
    q = IL.affordable(AMOUNT, lim)
    assert len(_places(b, "buy")) == 2 and r["buy_qty"] == q > 0
    st = _st(p)
    assert st["position"]["code"] == X.INV and st["position"]["qty"] == q
    assert st["cash"] == pytest.approx(AMOUNT - q * (lim - 5) - F.fee_won(q * (lim - 5)))
    assert "첫 주문 거부" in r["note"] and Broker.REJECT_MSG in r["note"]


def test_unknown_close_buy_is_never_retried(p):
    """응답 불명은 다시 내지 않는다(키움이 받았을 수 있다) — 거부 재시도와 섞이지 않게."""
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, unknown=[("buy", X.INV)])
    _close(p, b, "2026-12-10T14:50:00", ask=asker(-1, 53))
    assert len(_places(b, "buy")) == 1


def test_open_sell_rejection_reason_reaches_the_alert(p):
    """아침 매도가 거부돼 ETF 가 남으면 — '남았다' 알림에 키움 사유."""
    _seed(p, capital=AMOUNT, cash=0.0, position=_pos(X.LONG, 4, day="2026-12-10"))
    b = Broker({X.LONG: 4, K.CASH: 30}, reject=[("sell", X.LONG)])
    _open(p, b, "2026-12-11T08:50:00")
    notes = Notes()
    _settle(p, b, "2026-12-11T09:00:50", notes=notes)
    assert any("다 안 됐다" in m and Broker.REJECT_MSG in m for m in notes.crit())


def test_close_buy_not_filled_keeps_cash(p):
    """종가가 지정가(현재가 +1%) 위로 끝나 체결이 없으면 — 현금 그대로 · 보유 없음 · 알림에 이유."""
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577, no_fill=[("buy", X.LONG)])
    r, _ = _close(p, b, "2026-12-10T14:50:00")
    st = _st(p)
    assert "position" not in st and st["cash"] == AMOUNT and "체결 없음" in r["note"]


def test_fill_lookup_failure_estimates_cash_and_alerts(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577)
    b.exec_fail = True
    notes = Notes()
    _close(p, b, "2026-12-10T14:50:00", notes=notes)
    fills = [json.loads(x) for x in p.fills.read_text(encoding="utf-8").splitlines()]
    assert fills[0]["estimated"] is True and fills[0]["fill_qty"] == 4
    assert any("추정" in m for m in notes.crit())
    assert abs(_st(p)["cash"] - (AMOUNT - 4 * PX[X.LONG])) < 500


def test_close_skips_without_kiwoom_bar_today(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30}, cash=AMOUNT + 45_577)
    notes = Notes()
    ask = asker()
    r, _ = _close(p, b, "2026-12-10T14:50:00", ask=ask, days=["2026-12-09"], notes=notes)
    assert "skip" in r and not ask.calls and not _places(b) and notes.msgs and not notes.crit()   # 휴장 쪽
    r, _ = _close(p, b, "2026-12-10T14:50:00", ask=ask, days=[], notes=(n2 := Notes()))
    assert n2.crit()                                                                              # 조회 실패 쪽


def test_dry_run_sends_no_orders(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30})
    r, _ = _close(p, b, "2026-12-10T14:50:00", dry_run=True)
    assert r["dry_run"] and not _places(b) and "unsettled" not in _st(p)
    _seed(p, capital=AMOUNT, cash=30_000.0, position=_pos())
    assert _open(p, Broker({X.LONG: 4}), "2026-12-10T08:50:00", dry_run=True)["dry_run"]


def test_close_guards_halt_and_missed_window(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 30})
    notes = Notes()
    r, _ = _close(p, b, "2026-12-10T14:50:00", notes=notes, halt=True)
    assert r["skip"] == "정지" and "정지" in notes.msgs[-1][1]
    notes = Notes()
    r, _ = _close(p, b, "2026-12-10T15:40:00", notes=notes)
    assert "밖" in r["skip"] and any("마감 단계를 시간대(14:50~15:35) 밖" in m for m in notes.crit()) and not _places(b)


# ─── 정산 전 = I3 멈춤 ───────────────────────────────────────────────────────
def test_crash_after_buy_stops_i3_decide_until_settled(p):
    """★ 일부러 깨뜨리기 — 마감 단계가 매수 주문 뒤 죽으면 장부는 '정산 전' → 15:50 I3 판단은 실험 몫 돈을 제 손익으로 보지
    않고 멈춘다(critical) → `--phase settle` 뒤 I3 판단이 돈다 · 마감 단계를 다시 돌려도 다시 사지 않는다."""
    days = _days()
    d = days[-1]
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = Broker({K.CASH: 34}, cash=AMOUNT + 45_577)
    now = at(b, d + "T14:50:00")

    async def boom(t):
        if t == MS.Session(d).close_settle_at:
            raise RuntimeError("죽음")
        b.tm = t.strftime("%H%M%S")
    with pytest.raises(RuntimeError):
        run(X.phase_close(Mkt([d]), b, Notes(), now, p.state, p.events, p.fills, p.hist, p.i3, asker=asker(),
                          dry_run=False, sleep_until=boom))
    assert _st(p)["unsettled"]["buy"]["qty"] == 4 and b.q[X.LONG] == 4
    notes = Notes()
    r = run(IL.phase_decide(FakeMarket(days, d), b, notes, datetime.fromisoformat(d + "T15:50:00"), p.i3, p.i3_events,
                            reserved_path=p.state))
    assert r == {"abort": "실험 몫 장부 읽기 실패"} and any("정산 전" in m for m in notes.crit())
    _settle(p, b, d + "T15:52:00")
    st = _st(p)
    assert "unsettled" not in st and st["position"]["qty"] == 4
    r = run(IL.phase_decide(FakeMarket(days, d), b, Notes(), datetime.fromisoformat(d + "T15:53:00"), p.i3, p.i3_events,
                            reserved_path=p.state))
    assert "abort" not in r
    r, _ = _close(p, b, d + "T15:00:00", days=[d])
    assert "skip" in r and len(_places(b, "buy")) == 1


def test_open_settles_yesterdays_unsettled_close_first(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT,
          unsettled={"kind": "close", "date": "2026-12-09", "at": "145000", "before": {X.LONG: 0, X.INV: 0},
                     "fund": None, "buy": {"code": X.LONG, "qty": 4, "limit": 83_815, "cur": 82_985.0, "status": "ok"}})
    b = Broker({X.LONG: 4})
    b.placed.append(("20261209", "152100", "buy", X.LONG, 4, 83_810.0))
    _open(p, b, "2026-12-10T08:50:00")
    st = _st(p)
    assert st["unsettled"]["kind"] == XL.OPEN_SELL and st["position"]["date"] == "2026-12-09"
    assert st["cash"] == pytest.approx(AMOUNT - 4 * 83_810 - F.fee_won(4 * 83_810))
    assert _places(b) == [("place", "sell", X.LONG, 4, None)]


# ─── 몫 돌려주기 · 장부 깨짐 ─────────────────────────────────────────────────
def test_return_cash_to_i3_books_deposit(p):
    _seed(p, capital=AMOUNT, cash=40_000.0)
    X.request_fund(-40_000, "석 달 점검", datetime(2027, 3, 8, 17, 0), p.state, p.i3)
    st = _st(p)
    assert st["cash"] == 0 and st["capital"] == AMOUNT - 40_000
    assert json.loads(p.i3.read_text(encoding="utf-8"))["flows_declared"][0]["amount"] == 40_000
    with pytest.raises(ValueError):
        X.request_fund(-1, "", datetime(2027, 3, 8, 17, 0), p.state, p.i3)


def test_ledgers_cannot_be_written_into_each_other(p, tmp_path):
    """★ 12-08 사고 재현 — 실험 몫 장부를 I3 save_state(기본 경로 = I3 장부)로 쓰면 거부 · 실험 몫 save 는 I3 폴더에 안 쓴다."""
    _seed(p, capital=AMOUNT, cash=1.0)
    st = XL.load(p.state)
    with pytest.raises(ValueError, match="funded"):
        IL.save_state(st, tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()
    with pytest.raises(ValueError, match="I3 폴더"):
        XL.save(st, p.i3)
    assert not p.i3.exists()
    XL.save(st, p.state)
    assert XL.load(p.state)["cash"] == 1.0 and p.state.with_suffix(".bak").exists()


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


# ─── 배치 · 예약작업 · 훅 ─────────────────────────────────────────────────────
def test_batches_task_and_guard_include_sleeve():
    """아침 배치: 실험 몫 매도 → I3 매매 → 실험 몫 정산. 판단 배치엔 실험 몫이 없다(14:50 ExpClose 로 옮김). 훅이 오후 창을 막는다."""
    import claude_guard as G
    dec = (_ROOT / "scripts" / "i3_decide.cmd").read_text(encoding="utf-8")
    trd = (_ROOT / "scripts" / "i3_trade.cmd").read_text(encoding="utf-8")
    cls = (_ROOT / "scripts" / "exp_close.cmd").read_text(encoding="utf-8")
    reg = (_ROOT / "scripts" / "register_exp_close.ps1").read_text(encoding="utf-8")
    assert trd.index("exp_live.py --phase open") < trd.index("i3_live.py --phase trade") < trd.index("exp_live.py --phase settle")
    assert "exp_live.py" not in dec
    # 12-11 운용자 "바꾸자" — 14:50 은 N3 그림자(판단만 기록 · 주문 없음). 종가매매 코드(--phase close)는 남기되 돌리지 않는다.
    assert "llm_news_n3.py --shadow" in cls and "exp_live" not in cls and "-At 14:50" in reg and "'ExpClose'" in reg
    for name in ("i3_trade.cmd", "i3_decide.cmd", "exp_close.cmd"):
        raw = (_ROOT / "scripts" / name).read_bytes()
        assert raw.isascii() and raw.count(b"\r\n") == raw.count(b"\n"), name     # cmd 는 ASCII · CRLF
    assert {"exp_live", "exp_close", "llm_news_n3"} <= set(G._OPS)
    assert G.in_order_window(datetime(2026, 12, 9, 15, 10)) and not G.in_order_window(datetime(2026, 12, 9, 15, 40))
    assert G.decide("PowerShell", {"command": "scripts\\exp_close.cmd"}, datetime(2026, 12, 9, 15, 0))
