"""실험 몫 아침 매매(12-11 운용자 "바꾸자") — 08:40 Claude N4 → 08:55 시가 동시호가 지정가 매수 → 09:00:45 대조·미체결 취소 →
10:00 시장가 매도 → 10:01 정산. 가짜 계좌는 test_exp_live 의 것(키움 응답 모양 — kt00010 · 체결내역 · 거부 return_code)에 미체결·취소를
더했다. 실제 경계: 장부(exp_ledger save→load) · 체결내역 해석(i3_fills) · I3 매매가 읽는 실험 몫 현금(reserved_cash)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, time
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import claude_guard as G  # noqa: E402
import exp_ledger as XL  # noqa: E402
import exp_live as X  # noqa: E402
import i3_core as K  # noqa: E402
import i3_flows as F  # noqa: E402
import market_session as MS  # noqa: E402
from test_exp_live import AMOUNT, PX, Broker, Clock, Notes, _open, _places, _pos, _seed, _settle, _st, asker, at, p, run  # noqa: E402,F401

DAY = "2026-12-14"                       # 월요일 — 첫 아침 매매
PREV = "2026-12-11"
CASH = 365_873.0
SIGNUP = "[2000](509247:파생상품 ETF 거래신청 등록 후 주문이 가능합니다.)"     # 12-11 10:30 실응답


class MBroker(Broker):
    """미체결(지정가 위로 열려 안 산 주문)을 들고 있다가 취소를 받는 계좌 — ka10075 미체결 · MCP 취소의 자리.
    시가 동시호가 매수는 시가(= 현재가)에 체결된다(12-14 실측: 지정가 82,530 · 체결 79,950) — 손절·목표 선의 기준이 된다."""

    AUCTION = True

    def __init__(self, *a, cancel_fails=False, oso_broken=False, **kw):
        super().__init__(*a, **kw)
        self.oso, self.cancelled, self.n = [], [], 0
        self.cancel_fails, self.oso_broken = cancel_fails, oso_broken

    async def place(self, side, code, qty, price=None):
        r = await super().place(side, code, qty, price)
        if (side, code) in self.no_fill and r.get("data", {}).get("return_code") == 0:
            self.n += 1
            self.oso.append({"ord_no": f"{self.n:07d}", "code": code, "qty": qty})
        return r

    async def outstanding(self, code):
        if self.oso_broken:
            return None
        return [{"ord_no": o["ord_no"], "qty": o["qty"]} for o in self.oso if o["code"] == code]

    async def cancel(self, no, code, qty):
        self.cancelled.append((no, code, qty))
        if self.cancel_fails:
            return {"success": True, "data": {"return_code": 20, "return_msg": "[2000](취소 거부)"}}
        self.oso = [o for o in self.oso if o["ord_no"] != no]
        return {"success": True, "data": {"return_code": 0}}


class SignupBroker(MBroker):
    REJECT_MSG = SIGNUP


class PxMkt:
    """키움 최근 일봉 — 전 거래일 종가만 쓴다(오늘 봉은 장 전이라 아직 없다)."""

    def __init__(self, close=None):
        self.close = close or {X.LONG: 82_000.0, X.INV: 1_250.0}

    async def recent(self, code):
        return {PREV: {"open": 1.0, "close": self.close.get(code, 1.0)}}


def _morning(p, b, iso=DAY + "T08:40:05", ask=None, **kw):
    now = at(b, iso)
    clk = Clock(b)
    notes = kw.pop("notes", Notes())
    r = run(X.phase_morning(kw.pop("mkt", PxMkt()), b, notes, now, p.state, p.events, p.fills, p.hist, p.i3,
                            asker=ask or asker(), dry_run=kw.pop("dry_run", False), sleep_until=clk.until,
                            pause=clk.pause, outstanding=b.outstanding, cancel=b.cancel, **kw))
    return r, clk, notes


def _hist(p):
    import csv
    with p.hist.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ─── 시각 · 지정가 ────────────────────────────────────────────────────────────
def test_morning_times_follow_session_and_guard_covers_until_ten():
    s = MS.Session(DAY)
    assert (s.morning_ask_at, s.morning_buy_at, s.morning_sell_at, s.morning_settle_at) == \
        (time(8, 40), time(8, 55), time(10, 0), time(10, 1))
    assert s.morning_window == (time(8, 30), time(10, 10))
    assert s.guard_windows()[0] == (time(8, 30), time(10, 10)) == G.WINDOWS[0]
    late = MS.Session("2027-01-04", time(10, 0), time(15, 30))       # 새해 첫 거래일 10:00 개장
    assert (late.morning_ask_at, late.morning_buy_at, late.morning_sell_at) == (time(9, 40), time(9, 55), time(11, 0))
    assert late.guard_windows()[0] == (time(8, 30), time(11, 10))
    assert G.in_order_window(datetime(2026, 12, 14, 9, 45)) and not G.in_order_window(datetime(2026, 12, 14, 10, 15))


def test_auction_limit_is_five_percent_up_on_tick():
    """밤 갭이 +5% 넘게 위로 열리면 안 산다 — 12-11 같은 −5% 장 다음 날의 인버스·반등 롱도 대개 안에 든다."""
    assert X.MORNING_LIMIT_PCT == 0.05
    assert X.auction_limit(1_294.0) == 1_359                    # 1원 호가(2,000 미만), 올림
    assert X.auction_limit(79_450.0) == 83_425                  # 5원 호가, 올림
    assert X.auction_limit(1_950.0) == 2_050                    # 올린 값이 2,000 넘으면 5원 호가


# ─── 하루 흐름 ───────────────────────────────────────────────────────────────
def test_full_morning_cycle_buys_at_open_sells_at_ten_and_books_the_hour(p):
    """★ 08:40 N4(+1) → 08:55 TIGER 200 지정가(기준 = max(전일 종가, 장 전 현재가) × 1.03) → 09:00:45 대조 → 10:00 시장가 매도 →
    10:01 정산. 장부 현금 = 산 대금·판 대금·수수료(실제 settle_cash) · 하루를 넘기지 않는다(보유 없음) · history 한 줄."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577)
    ask = asker(1, 58)
    r, clk, notes = _morning(p, b, ask=ask)
    ref = max(82_000.0, PX[X.LONG])
    lim = X.auction_limit(ref)
    q = X.IL.affordable(CASH, lim)
    assert _places(b) == [("place", "buy", X.LONG, q, lim), ("place", "sell", X.LONG, q, None)]
    assert [x[1] for x in b.placed] == ["085500", "100000"]                    # 매수는 동시호가 안, 매도는 10시
    watch = [("until", f"09:{m:02d}:03") for m in range(6, 60)]                # 손절·목표 선 — 매 분(값이 그대로라 안 닿음)
    assert clk.calls == [("until", "08:40:00"), ("until", "08:55:00"), ("until", "09:00:30"), ("pause", X.SETTLE_PAD_S),
                         *watch, ("until", "10:00:00"), ("until", "10:01:00"), ("pause", X.SETTLE_PAD_S)]
    assert len(ask.calls) == 1
    st = _st(p)
    buy, sell = q * PX[X.LONG], q * PX[X.LONG]                                  # 시가 동시호가 = 시가(현재가)에 산다
    assert st["cash"] == pytest.approx(CASH - buy - F.fee_won(buy) + sell - F.fee_won(sell))
    assert "unsettled" not in st and "position" not in st and st["last_morning"]["date"] == DAY
    h = _hist(p)[-1]
    assert (h["date"], h["n4"], h["side"], h["buy_qty"], h["rule"]) == (DAY, "1", "1", str(q), X.RULE)
    assert float(h["buy_price"]) == PX[X.LONG] and float(h["sell_price"]) == PX[X.LONG]
    assert (h["exit_why"], h["exit_at"]) == ("time", "100000")
    assert int(h["day_pnl"]) == round(sell - F.fee_won(sell) - buy - F.fee_won(buy))
    assert not notes.crit() and "시가" in notes.msgs[-1][1] and "10시" in notes.msgs[-1][1]
    sent = [m for c, m in notes.msgs if not c]          # 12-16 운용자 — 주문(08:55)·체결(09:00) 때도 알린다(전엔 10:01 한 통)
    assert len(sent) == 3
    assert "주문 받음" in sent[0] and f"{q}주" in sent[0] and f"지정가 {lim:,}원" in sent[0] and "N4 +1(58%" in sent[0]
    assert f"{q}주 체결 @{PX[X.LONG]:,.0f}" in sent[1] and "손절" in sent[1] and "목표" in sent[1] and "10:00 매도" in sent[1]
    fills = [json.loads(x) for x in p.fills.read_text(encoding="utf-8").splitlines()]
    assert [(f["side"], f["code"], f["fill_qty"]) for f in fills] == [("buy", X.LONG, q), ("sell", X.LONG, q)]
    r2, _, _ = _morning(p, b, DAY + "T08:45:00")                                # 다시 돌려도 두 번 사지 않는다
    assert "skip" in r2 and len(_places(b)) == 2


def test_i3_trade_can_read_sleeve_cash_while_the_morning_order_waits_for_the_open(p):
    """★ I3 매매(08:50 잔고로 수량)가 실험 몫 주문(08:55~10:01 정산 전) 중에 장부를 읽어도 된다 — 시가 체결 전엔 계좌와 장부가 맞다.
    I3 판단(15:50 — open_sell_ok_on 없음)과 어제 것은 그대로 멈춘다."""
    _seed(p, capital=AMOUNT, cash=CASH, unsettled={"kind": XL.MORNING, "date": DAY, "at": "084005"})
    assert XL.reserved_cash(p.state, open_sell_ok_on=DAY) == CASH
    with pytest.raises(XL.Unsettled):
        XL.reserved_cash(p.state)
    with pytest.raises(XL.Unsettled):
        XL.reserved_cash(p.state, open_sell_ok_on="2026-12-15")


def test_i3_batch_settle_leaves_the_morning_cycle_alone(p):
    """I3 매매 배치 끝의 `--phase settle`(09:06 무렵)은 진행 중인 아침 매매를 건드리지 않는다(10:00 매도 전 — 팔면 안 된다)."""
    _seed(p, capital=AMOUNT, cash=CASH - 4 * 85_000, unsettled={"kind": XL.MORNING, "date": DAY, "at": "084005",
                                                                "before": {X.LONG: 0, X.INV: 0}, "bought": 4,
                                                                "buy": {"code": X.LONG, "qty": 4, "limit": 85_475, "cur": 82_985}})
    b = MBroker({X.LONG: 4, K.CASH: 30})
    r, _ = _settle(p, b, DAY + "T09:06:10")
    assert "skip" in r and not _places(b) and _st(p)["unsettled"]["kind"] == XL.MORNING


def test_inverse_without_signup_is_not_retried_and_says_so(p):
    """★ 509247(파생상품 ETF 거래신청 없음 — 계좌 설정)은 20초 뒤 다시 내도 같다 → 한 번만 내고 현금 · 「거래신청」 critical."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = SignupBroker({K.CASH: 30}, cash=CASH + 45_577, reject=[("buy", X.INV)])
    r, clk, notes = _morning(p, b, ask=asker(-1, 55))
    assert len(_places(b, "buy")) == 1 and not _places(b, "sell") and ("pause", X.BUY_RETRY_S) not in clk.calls
    assert ("until", "10:00:00") not in clk.calls                               # 주문이 없으니 10시까지 기다리지 않는다
    st = _st(p)
    assert st["cash"] == CASH and "unsettled" not in st and "position" not in st
    assert any("거래신청" in m and "509247" in m for m in notes.crit())
    assert "509247" in r["note"]
    assert not any("주문 받음" in m for _, m in notes.msgs)                     # 거부를 '받음'으로 알리지 않는다


def test_close_buy_without_signup_is_not_retried_either(p):
    """같은 규칙이 남겨 둔 종가 매수 길(--phase close)에도 — 509247 은 다시 내지 않는다."""
    from test_exp_live import _close
    _seed(p, capital=AMOUNT, cash=AMOUNT)
    b = SignupBroker({K.CASH: 30}, cash=AMOUNT + 45_577, reject=[("buy", X.INV)])
    notes = Notes()
    r, clk = _close(p, b, "2026-12-10T14:50:00", ask=asker(-1, 53), notes=notes)
    assert len(_places(b, "buy")) == 1 and ("pause", X.BUY_RETRY_S) not in clk.calls
    assert any("거래신청" in m for m in notes.crit())


def test_not_filled_at_open_is_cancelled_and_nothing_is_sold(p):
    """시가가 지정가(+3%) 위로 열려 안 샀으면 미체결을 취소한다(장중에 늦게 체결되지 않게) — 10시 매도 없음 · 현금 그대로."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, no_fill=[("buy", X.LONG)])
    r, clk, notes = _morning(p, b)
    assert len(b.cancelled) == 1 and not b.oso and not _places(b, "sell") and ("until", "10:00:00") not in clk.calls
    st = _st(p)
    assert st["cash"] == CASH and "unsettled" not in st and "position" not in st
    assert r["buy_qty"] == 0 and "체결 없음" in r["note"] and not notes.crit()
    sent = [m for _, m in notes.msgs]
    assert "주문 받음" in sent[0] and not any("체결 @" in m for m in sent)        # 안 산 날은 체결 알림 없음 — 정산 한 통이 끝


def test_cancel_not_confirmed_goes_on_to_ten_and_is_critical(p):
    """★ 일부러 깨뜨리기 — 취소가 거부되면 '안 샀다'로 끝내지 않는다: 10시에 다시 취소·든 것 매도 · critical."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, no_fill=[("buy", X.LONG)], cancel_fails=True)
    r, clk, notes = _morning(p, b)
    assert ("until", "10:00:00") in clk.calls and len(b.cancelled) == 2
    assert any("취소" in m for m in notes.crit())


def test_unreadable_outstanding_is_not_trusted_as_empty(p):
    """미체결 조회 실패는 '없음'이 아니다 — 10시 단계까지 가서 다시 본다 · critical."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, no_fill=[("buy", X.LONG)], oso_broken=True)
    r, clk, notes = _morning(p, b)
    assert ("until", "10:00:00") in clk.calls and any("미체결 조회 실패" in m for m in notes.crit())


def test_unknown_buy_is_never_resent_but_what_was_bought_is_sold(p):
    """응답 불명은 다시 내지 않는다 — 키움이 받았으면 잔고에 있고, 10시에 판다."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, unknown=[("buy", X.LONG)])
    r, _, notes = _morning(p, b)
    assert len(_places(b, "buy")) == 1 and len(_places(b, "sell")) == 1 and r["buy_qty"] > 0
    assert "position" not in _st(p) and any("응답 불명" in m for m in notes.crit())


def test_sell_rejected_once_is_sent_once_more(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, reject_once=[("sell", X.LONG)])
    r, clk, _ = _morning(p, b)
    assert len(_places(b, "sell")) == 2 and ("pause", X.BUY_RETRY_S) in clk.calls and "position" not in _st(p)


def test_unsold_at_ten_stays_as_position_and_the_next_open_sells_it(p):
    """★ 10시 매도가 끝내 안 되면 — 장부에 오늘 날짜 보유로 남고(I3 는 실험 몫 ETF 를 I3 밖 보유로 뺀다) critical,
    다음 날 08:50 아침 매도 단계가 시가에 판다(하루를 넘긴 것은 알림에 남는다)."""
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577, reject=[("sell", X.LONG)])
    r, _, notes = _morning(p, b)
    st = _st(p)
    assert st["position"]["code"] == X.LONG and st["position"]["date"] == DAY and st["position"]["left_after_morning"] == DAY
    assert "unsettled" not in st and any("10시 매도" in m for m in notes.crit())
    r2 = _open(p, b, "2026-12-15T08:50:00")
    assert r2["sells"][0][:2] == [X.LONG, st["position"]["qty"]]


# ─── 지키는 것 ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("iso, kw, word", [
    (DAY + "T08:40:05", {"closed": {DAY}}, "휴장"),
    (DAY + "T08:56:00", {}, "시간대 밖"),
    (DAY + "T08:40:05", {"halt": True}, "정지"),
])
def test_guards_do_not_ask_or_order(p, iso, kw, word):
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577)
    ask = asker()
    r, _, notes = _morning(p, b, iso, ask=ask, **kw)
    assert word in r["skip"] and not ask.calls and not _places(b)
    if word == "시간대 밖":
        assert notes.crit()


def test_leftover_position_blocks_buying(p):
    _seed(p, capital=AMOUNT, cash=0.0, position=_pos(X.LONG, 4, day=PREV))
    b = MBroker({X.LONG: 4, K.CASH: 30})
    ask = asker()
    r, _, notes = _morning(p, b, ask=ask)
    assert r["abort"] == "남은 보유" and not ask.calls and not _places(b) and notes.crit()


def test_loss_limit_stops_before_asking(p):
    _seed(p, capital=AMOUNT, cash=AMOUNT * 0.85 - 1)
    b = MBroker({K.CASH: 30})
    ask = asker()
    r, _, notes = _morning(p, b, ask=ask)
    assert "halted" in r and not ask.calls and not _places(b) and _st(p)["halted"]["date"] == DAY


def test_n4_failure_is_critical_and_no_order(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577)
    r, _, notes = _morning(p, b, ask=asker(fail=True))
    assert r["abort"] == "N4 실패" and not _places(b) and any("N4" in m for m in notes.crit())


def test_dry_run_records_without_orders(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    b = MBroker({K.CASH: 30}, cash=CASH + 45_577)
    r, _, notes = _morning(p, b, dry_run=True)
    assert r["dry_run"] and not _places(b) and "주문 안 보냄" in notes.msgs[-1][1]


def test_closed_days_come_from_the_calendar_file(tmp_path):
    f = tmp_path / "cal.json"
    f.write_text(json.dumps([{"date": "2026-12-25", "event": "성탄절 휴장", "closed": True},
                             {"date": "2026-12-24", "event": "무엇"},
                             {"date": "2027-01-04", "event": "10시 개장", "open": "10:00"}], ensure_ascii=False), encoding="utf-8")
    assert MS.closed_days(f) == {"2026-12-25"}
    assert "2026-12-25" in MS.closed_days() and "2026-12-31" in MS.closed_days() and "2027-01-01" in MS.closed_days()


def test_batch_task_and_guard_for_the_morning():
    cmd = (_ROOT / "scripts" / "exp_morning.cmd").read_bytes()
    reg = (_ROOT / "scripts" / "register_exp_morning.ps1").read_text(encoding="utf-8")
    assert cmd.isascii() and cmd.count(b"\r\n") == cmd.count(b"\n") and b"exp_live.py --phase morning" in cmd
    assert "-At 08:40" in reg and "'ExpMorning'" in reg
    assert {"exp_morning", "llm_news_n4"} <= set(G._OPS)
