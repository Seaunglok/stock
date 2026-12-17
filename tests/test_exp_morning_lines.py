"""실험 몫 아침 매매 손절·목표 선(12-14 운용자 "안전장치로 손절라인은 있어야하고, 10시이전라도 목표 퍼센트 되면") —
`lab_morning_stop` 측정(S20 · P05)을 실전 `exp_live` 가 같은 규칙으로 쓰는가. 가짜 계좌는 매 분 경계 뒤 현재가 = 직전 봉 종가."""
from __future__ import annotations

import random
import sys
from datetime import datetime, time
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import exp_live as X  # noqa: E402
import i3_core as K  # noqa: E402
import lab_morning_stop as MX  # noqa: E402
import market_session as MS  # noqa: E402
from test_exp_live import AMOUNT, PX, _places, _seed, _st, asker, p, run  # noqa: E402,F401
from test_exp_morning import CASH, DAY, MBroker, _hist, _morning  # noqa: E402

ENTRY = PX[X.LONG]          # 시가 동시호가 = 현재가에 산다(MBroker.AUCTION)
UP = round(ENTRY * (1 + X.EXIT_TARGET) + 3)   # 목표선 바로 위
DN = round(ENTRY * (1 - X.EXIT_STOP) - 3)     # 손절선 바로 밑


class PathBroker(MBroker):
    """분마다 값이 바뀌는 계좌 — 시계가 HH:MM:03 이면 현재가 = 그 앞 봉(개장 뒤 k = 분−1) 종가. 시장가 매도는 그 값에 체결."""

    def __init__(self, closes: dict[int, float], *a, price_none=(), exec_fail=False, avg=True, **kw):
        super().__init__(*a, **kw)
        self.closes, self.price_none, self.reads = closes, set(price_none), []
        self.exec_fail, self.avg_ok = exec_fail, avg

    async def price(self, code):
        k = int(self.tm[:2]) * 60 + int(self.tm[2:4]) - 9 * 60 - 1
        self.reads.append((self.tm, k))
        if k in self.price_none:
            return None
        if k >= 0:
            v = self.closes.get(k, ENTRY)
            self.px[code] = v
            return v
        return self.px.get(code)

    async def holdings(self):
        h = await super().holdings()
        if h is not None and self.avg_ok:
            for x in h:
                if x["symbol"] == X.LONG:
                    x["avg"] = ENTRY
        return h


def _hold(closes, **kw):
    return PathBroker(closes, {K.CASH: 30}, cash=CASH + 45_577, **kw)


# ─── 실전 == 검증 ─────────────────────────────────────────────────────────────
def test_lines_are_the_measured_ones():
    assert X.EXIT_CHECK_FROM == MX.CHECK_FROM == 5
    assert (X.EXIT_STOP, X.EXIT_TARGET) == (X.OPERATOR_STOP, X.OPERATOR_TARGET) == (0.025, 0.005)  # 운용자(12-14 "2.5프로" · 12-16 "0.5프로")
    assert X.EXIT_TARGET == MX.TARGETS["P05"]                                  # 목표 = 측정이 고른 값(세 조건 통과 · 가장 큼)
    assert X.EXIT_STOP >= max(MX.STOPS.values())                              # 측정이 허용한 쪽(넓을수록 평균을 덜 깎는다)으로만
    assert MS.MORNING_SELL_FROM_OPEN.total_seconds() // 60 == MX.DEADLINE == 60


@pytest.mark.parametrize("px,why", [(ENTRY * (1 - X.EXIT_STOP), "stop"), (ENTRY * (1 + X.EXIT_TARGET), "target"),
                                    (ENTRY * (1 - X.EXIT_STOP) + 1, None), (ENTRY * (1 + X.EXIT_TARGET) - 1, None)])
def test_line_edges_match_the_lab(px, why):
    """선에 정확히 닿은 값은 판다(≤ · ≥) — 검증 `exit_lines` 와 같은 경계."""
    assert X.exit_line_hit(ENTRY, px) == why
    bars = {k: {"o": ENTRY, "h": ENTRY, "l": ENTRY, "c": ENTRY} for k in range(70)}
    bars[10] = {"o": ENTRY, "h": ENTRY, "l": ENTRY, "c": px}
    lab = MX.exit_lines(bars, X.EXIT_STOP, X.EXIT_TARGET)
    assert (lab[2] if lab[2] != "time" else None) == why


@pytest.mark.parametrize("seed", range(40))
def test_live_watch_sells_on_the_same_minute_and_reason_as_the_lab(seed, monkeypatch):
    """무작위 1분 경로 40개 — 실전 감시(09:06:03~09:59:03 현재가)가 검증 `exit_lines`(봉 종가 → 다음 봉 시가)와 같은 분·같은 이유."""
    rnd = random.Random(seed)
    drift = -0.0015 if seed >= 30 else 0.0006 if seed >= 20 else 0.0          # 30~39 밀리는 날(손절) · 20~29 오르는 날(목표)
    closes, c = {}, ENTRY
    for k in range(70):
        c = round(c * (1 + rnd.gauss(drift, 0.0012)), 0)
        closes[k] = c
    bars, prev = {}, ENTRY
    for k in range(70):
        bars[k] = {"o": prev, "h": max(prev, closes[k]), "l": min(prev, closes[k]), "c": closes[k]}
        prev = closes[k]
    lab = MX.exit_lines(bars, X.EXIT_STOP, X.EXIT_TARGET)
    monkeypatch.setattr(X.XL, "save", lambda st, path: None)
    b = _hold(closes)
    from test_exp_live import Clock
    clk = Clock(b)
    hit = run(X._watch_lines({}, {}, None, b, MS.Session(DAY), X.LONG, ENTRY, datetime(2026, 12, 14).date(),
                             clk.until, None))
    if lab[2] == "time" or lab[1] == MX.DEADLINE:      # 59분 봉 종가에 닿으면 검증도 10:00 시가에 판다 — 실전은 10시 매도(같은 값·시각)
        assert hit is None
    else:
        assert hit is not None and hit["why"] == lab[2]
        assert int(hit["at"][2:4]) == lab[1] and hit["at"][:2] == "09"         # 판 분 = 검증의 '다음 봉'
        assert hit["price"] == closes[lab[1] - 1]


# ─── 하루 흐름 ───────────────────────────────────────────────────────────────
def test_target_sells_when_it_is_reached_and_skips_ten(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes.update({20: UP - 60, 21: UP})                                       # 21분 봉 종가가 목표를 넘음 → 09:22:03 매도
    b = _hold(closes)
    r, clk, notes = _morning(p, b)
    q = X.IL.affordable(CASH, X.auction_limit(max(82_000.0, ENTRY)))
    assert _places(b)[1:] == [("place", "sell", X.LONG, q, None)]
    assert [x[1] for x in b.placed] == ["085500", "092203"]
    assert ("until", "10:00:00") not in clk.calls and clk.calls[-1] == ("pause", X.SETTLE_PAD_S)
    h = _hist(p)[-1]
    assert (h["exit_why"], h["exit_at"]) == ("target", "092203") and float(h["sell_price"]) == closes[21]
    st = _st(p)
    assert "unsettled" not in st and "position" not in st
    assert not notes.crit() and "목표 09:22" in notes.msgs[-1][1]


def test_stop_sells_at_minus_two_percent(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes.update({k: round(ENTRY * 0.979) for k in range(30, 40)})           # −2.1% — 측정의 S20 이면 팔았을 값, −2.5% 선은 들고 있다
    closes[40] = DN                                                            # 손절선 밑 → 09:41:03
    b = _hold(closes)
    r, clk, notes = _morning(p, b)
    assert [x[1] for x in b.placed] == ["085500", "094103"]
    h = _hist(p)[-1]
    assert h["exit_why"] == "stop" and int(h["day_pnl"]) < 0
    assert "손절 09:41" in notes.msgs[-1][1]


def test_nothing_is_decided_before_0906_and_unreadable_minutes_are_skipped(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes.update({k: round(ENTRY * 0.97) for k in range(0, 5)})              # 09:00~09:04 −3% — LP 의무 전, 보지 않는다
    closes.update({k: UP for k in range(12, 15)})           # 12·13분 종가는 못 읽고 14분에 본다
    b = _hold(closes, price_none={12, 13})
    r, clk, notes = _morning(p, b)
    assert min(t for t, k in b.reads if t >= "090000") == "090603"            # 08:55 은 장 전 기준가 조회
    assert [x[1] for x in b.placed] == ["085500", "091503"]
    assert _st(p)["last_morning"]["exit_why"] == "target"


def test_late_wake_does_not_rush_through_missed_minutes(p):
    """늦게 깬 분(확인 시각 + 30초 넘음)은 건너뛴다 — 밀린 확인을 몰아서 옛 값으로 팔지 않는다."""
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[10] = UP                                         # 09:11:03 에 닿을 값 — 하지만 09:30 까지 늦었다
    b = _hold(closes)
    r, clk, notes = _morning(p, b, clock=lambda: datetime(2026, 12, 14, 9, 30, 0))
    assert [x[1] for x in b.placed] == ["085500", "100000"]                   # 09:11 을 건너뛰고 10시에 판다
    assert min(t for t, _ in b.reads if t >= "090000") == "093003"
    assert _st(p)["last_morning"]["exit_why"] == "time"


class _Gap(PathBroker):
    """장 전 현재가 = 전일 종가 · 시가는 갭(12-14 실측: 78,600 → 시가 79,950, +1.7%) — 매수는 시가에 체결."""

    def __init__(self, open_px, *a, **kw):
        super().__init__(*a, **kw)
        self.open_px = open_px

    async def place(self, side, code, qty, price=None):
        if side == "buy":
            self.px[code] = self.open_px
        return await super().place(side, code, qty, price)

    async def holdings(self):
        h = await super().holdings()
        for x in h or []:
            if x["symbol"] == X.LONG:
                x["avg"] = self.open_px
        return h


def test_lines_are_from_the_open_fill_not_the_previous_close(p):
    """기준 = 오늘 시가 체결가. 전일 종가(장 전 현재가)로 선을 그으면 갭 상승 날 바로 '목표'로 판다(12-14 같은 날)."""
    _seed(p, capital=AMOUNT, cash=CASH)
    op = round(ENTRY * 1.017)
    closes = {k: round(op * 1.004) for k in range(70)}                       # 시가 대비 +0.4% — 목표 아님(전일 대비 +2.1%)
    b = _Gap(op, closes, {K.CASH: 30}, cash=CASH + 45_577)
    r, clk, notes = _morning(p, b)
    assert [x[1] for x in b.placed] == ["085500", "100000"]
    h = _hist(p)[-1]
    assert float(h["buy_price"]) == op and h["exit_why"] == "time"


class _ExecFail(PathBroker):
    async def executions(self, day):
        if self.placed and self.tm < "091000":                               # 09:00:45 의 매수가 읽기만 실패(정산은 된다)
            raise RuntimeError("체결내역 조회 실패")
        return await super().executions(day)


def test_entry_falls_back_to_holdings_avg(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[30] = UP
    b = _ExecFail(closes, {K.CASH: 30}, cash=CASH + 45_577)                   # 체결내역 실패 → 잔고 매입단가
    r, clk, notes = _morning(p, b)
    assert [x[1] for x in b.placed][1] == "093103" and _st(p)["last_morning"]["exit_why"] == "target"


def test_no_entry_price_means_no_lines_and_a_critical(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: UP for k in range(70)}
    b = _ExecFail(closes, {K.CASH: 30}, cash=CASH + 45_577, avg=False)
    r, clk, notes = _morning(p, b)
    assert [x[1] for x in b.placed][1] == "100000"                           # 선 없이 10시
    assert any("손절·목표 선 없이" in m for m in notes.crit())


def test_line_sell_rejected_twice_falls_back_to_ten(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[20] = UP
    b = _hold(closes, reject={("sell", X.LONG)})
    r, clk, notes = _morning(p, b)
    sells = [x for x in _places(b) if x[1] == "sell"]
    assert len(sells) == 4                                                    # 목표 매도 + 한 번 다시 · 10시 + 한 번 다시
    crit = notes.crit()
    assert any("목표 매도 거부" in m or "목표 매도" in m for m in crit) and any("10시에 다시 판다" in m for m in crit)
    assert _st(p)["position"]["left_after_morning"] == DAY                    # 끝내 못 팔면 남은 보유(다음 날 08:50)


def test_line_sell_unknown_is_never_resent(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[20] = UP
    b = _hold(closes, unknown={("sell", X.LONG)})
    r, clk, notes = _morning(p, b)
    assert len([x for x in _places(b) if x[1] == "sell"]) == 1
    assert ("until", "10:00:00") not in clk.calls
    assert _st(p)["last_morning"]["exit_why"] == "target"


# ─── 손익비 감시(12-17, 보고만 — 유튜브 판정 `lab_triple_ma` 의 셈) ───────────────────────────────
def test_line_history_last_row_is_the_live_lines():
    """높이를 바꾸고 LINE_HISTORY 에 줄을 안 더하면 여기서 깨진다 — 감시가 옛 선으로 세지 않게."""
    days = [d for d, _, _ in X.LINE_HISTORY]
    assert days == sorted(days) and len(set(days)) == len(days) and days[0] >= X.MORNING_ON
    assert X.LINE_HISTORY[-1][1:] == (X.OPERATOR_STOP, X.OPERATOR_TARGET)


def _row(day, why, pnl, rule=X.RULE):
    return {"date": day, "rule": rule, "exit_why": why, "day_pnl": pnl}


def test_line_tally_reads_what_the_ledger_writes(tmp_path):
    """실제 writer(_append_hist) → reader(_line_note) — 선이 시작된 날 전 · 옛 종가매매 행 · 거부(빈 exit_why) 는 세지 않는다."""
    h = tmp_path / "history.csv"
    for r in [_row("2026-12-11", "", "", rule=""),                       # 옛 종가매매
              _row("2026-12-16", "time", -3617),                          # 지금 선 전(+1.5% 목표 때)
              _row("2026-12-17", "target", 2945), _row("2026-12-18", "", 0),   # 거부 — 세지 않음
              _row("2026-12-19", "target", 500, rule="다른 규칙"),        # 다른 규칙의 행 — 세지 않음
              _row("2026-12-21", "stop", -9100), _row("2026-12-22", "time", 300),
              _row("2026-12-23", "target", 1800)]:
        X._append_hist(h, r)
    import csv
    with h.open(encoding="utf-8", newline="") as f:
        t = X.line_tally(list(csv.DictReader(f)), ("2026-12-17", 0.025, 0.005))
    assert (t["target"], t["stop"], t["time"], t["pnl"]) == (2, 1, 1, 2945 - 9100 + 300 + 1800)
    assert t["breakeven"] == pytest.approx(0.025 / 0.030) and t["share"] == pytest.approx(2 / 3)
    note = X._line_note(h)                                                # 기본 = LINE_HISTORY 마지막 줄
    assert note.startswith("선 누적(12-17~ 손절 −2.5%·목표 +0.5%) 목표 2 · 손절 1 · 10시 1")
    assert "목표 67%(본전선 83%" in note and "⚠️" not in note            # 선 걸림 3 < LINE_WARN_N — 표시 안 함


@pytest.mark.parametrize("n_line,warn", [(X.LINE_WARN_N - 1, False), (X.LINE_WARN_N, True)])
def test_warn_mark_only_after_enough_line_exits(n_line, warn):
    rows = [_row(f"2027-01-{k + 1:02d}", "target" if k % 2 else "stop", 0) for k in range(n_line)]   # 목표 절반 < 83%
    assert ("⚠️" in X.line_text(X.line_tally(rows, ("2027-01-01", 0.025, 0.005)))) is warn
    rows = [_row(f"2027-01-{k + 1:02d}", "target", 0) for k in range(n_line)]                       # 전부 목표 — 본전선 위
    assert "⚠️" not in X.line_text(X.line_tally(rows, ("2027-01-01", 0.025, 0.005)))


def test_morning_message_carries_the_line_tally(p, monkeypatch):
    """하루 흐름 — 10:01 정산 알림 끝에 오늘 행까지 센 한 줄."""
    monkeypatch.setattr(X, "LINE_HISTORY", ((DAY, X.OPERATOR_STOP, X.OPERATOR_TARGET),))
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[21] = UP
    r, clk, notes = _morning(p, _hold(closes))
    last = notes.msgs[-1][1]
    assert "목표 09:22" in last and f"\n선 누적({DAY[5:]}~ 손절 −2.5%·목표 +0.5%) 목표 1 · 손절 0 · 10시 0" in last
    assert "목표 100%(본전선 83%" in last and not notes.crit()


def test_line_tally_failure_never_blocks_the_settlement_message(p, monkeypatch):
    def boom(*a, **k):
        raise ValueError("깨진 장부")
    monkeypatch.setattr(X, "line_tally", boom)
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: ENTRY for k in range(70)}
    closes[21] = UP
    r, clk, notes = _morning(p, _hold(closes))
    last = notes.msgs[-1][1]
    assert "목표 09:22" in last and "선 누적" not in last and "몫 평가" in last


def test_no_trade_day_has_no_line_tally(p):
    _seed(p, capital=AMOUNT, cash=CASH)
    r, clk, notes = _morning(p, _hold({k: ENTRY for k in range(70)}), ask=asker(fail=True))   # N4 실패 → 매수 없음
    assert notes.crit() and all("선 누적" not in m for _, m in notes.msgs)


def test_unfilled_buy_day_reaches_the_final_message_without_the_tally(p):
    """시가 체결 없음 — 정산 알림까지는 가지만 매매가 없었으니 한 줄을 붙이지 않는다."""
    _seed(p, capital=AMOUNT, cash=CASH)
    from test_exp_morning import MBroker as _MB
    b = _MB({K.CASH: 30}, cash=CASH + 45_577, no_fill=[("buy", X.LONG)])
    r, clk, notes = _morning(p, b)
    last = notes.msgs[-1][1]
    assert "Claude N4" in last and "매수 없음" in last and "선 누적" not in last


def test_uncancelled_buy_skips_lines_and_goes_to_ten(p):
    """미체결 취소가 확인 안 된 날은 선을 보지 않는다 — 10시 길이 다시 취소하고 판다(늦은 체결까지)."""
    _seed(p, capital=AMOUNT, cash=CASH)
    closes = {k: UP for k in range(70)}
    b = _hold(closes, cancel_fails=True)
    b.no_fill = set()
    b.oso.append({"ord_no": "9999999", "code": X.LONG, "qty": 1})            # 남은 미체결 한 건(취소 거부)
    r, clk, notes = _morning(p, b)
    assert not [t for t, _ in b.reads if t >= "090000"]                       # 선 확인 없음(08:55 장 전 기준가만)
    assert [x[1] for x in b.placed][-1] == "100000"
