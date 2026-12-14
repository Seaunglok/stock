"""I3 실전 — 판단 일치·주문 안전장치 회귀 (2026-10-22).

이 코드가 실계좌 주문을 낸다. 검증한 전략과 같은 판단을 하는지(실데이터 대조), 모의 모드에서 주문이
절대 안 나가는지, 응답 불명 주문을 재전송하지 않는지 — 안전장치는 **일부러 깨뜨려** 발동을 확인한다.
"""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import i3_core as K  # noqa: E402
import i3_live as LV  # noqa: E402


def run(coro):
    return asyncio.run(coro)


# ─── 판단 핵심 ────────────────────────────────────────────────────────────────
def test_declared_constants_come_from_validated_lab():
    """★ 실전 상수는 검증 선언값을 import 한다 — 따로 적으면 조용히 갈린다."""
    import lab_holdout as H
    assert (K.M, K.LOOKBACK) == H.I3_DEFAULT == (6, 252)
    assert K.FLOOR_DD == H.I3_FLOOR_DD == 18.0 and K.BAND == H.I3_BAND == 0.10
    assert (K.BASE, K.REPLAY_START) == ("069500", "2015-07-28")


def test_cash_leg_is_money_market():
    """현금 자리 = KODEX 머니마켓액티브(10-22 운용자 승인). 검증용 153130 으로 되돌아가면 실패한다."""
    assert K.CASH == "488770" and K.CASH != VALIDATED_CASH


VALIDATED_CASH = "153130"    # lab_holdout 검증에 쓴 현금(KODEX 단기채권) — 2015~ 이력이 있는 쪽


def test_engine_ignores_cash_code(monkeypatch):
    """★ 현금 종목을 바꿔도 엔진 판단은 같다 — 실데이터로 코드만 바꿔 재생해 대조(일부러 바꿔 보기)."""
    import strategy_lab as L
    cache = _ROOT / "docs_cache" / "lab"
    if not (cache / "069500_2026-08-24.json").exists() or not (cache / "IDX_KS11_2026-08-24.json").exists():
        pytest.skip("검증 캐시 없음")
    kodex = L.load_bars("069500", "2014-01-01", L.FULL[1])
    ks = L.load_bars("^KS11", "1996-01-01", L.FULL[1])
    probe = sorted(kodex)[-400::23]
    now = [K.engine_state(kodex, ks, d) for d in probe]
    monkeypatch.setattr(K, "CASH", VALIDATED_CASH)
    old = [K.engine_state(kodex, ks, d) for d in probe]
    assert now == old and any(not e.holding for e in now) and any(e.holding for e in now)


def test_budget_exposure():
    assert K.budget_exposure([100.0]) == 1.0                         # 6 × 18% ≥ 1
    assert K.budget_exposure([100.0, 82.0]) == 0.0                   # 바닥
    assert K.budget_exposure([100.0, 91.0]) == pytest.approx(6 * 9 / 91)


@pytest.mark.parametrize("eng, navs, prev, exp_w, exp_need", [
    (K.EngineState(True, False, "d"), [100.0], None, 1.0, True),          # 첫 판단
    (K.EngineState(False, True, "d"), [100.0], 1.0, 0.0, True),           # 엔진 이탈 전환
    (K.EngineState(True, False, "d"), [100.0, 99.0], 1.0, 1.0, False),    # 변화 < 10%p → 유지
    (K.EngineState(True, False, "d"), [100.0, 91.0], 1.0, 6 * 9 / 91, True),  # 비중 0.59 → 매매
    (K.EngineState(True, False, "d"), [100.0, 82.0], 0.05, 0.0, True),    # 0 으로
])
def test_decide_rules(eng, navs, prev, exp_w, exp_need):
    w, need, _ = K.decide(eng, navs, prev)
    assert need is exp_need and w == pytest.approx(exp_w if need else prev)


def test_order_plan_sells_before_buys_and_floors_shares():
    tgt = K.target_shares(0.5, 1_000_000, {K.BASE: 90_000, K.CASH: 113_000})
    assert tgt == {K.BASE: 5, K.CASH: 4}                             # 495,000 // 90,000 = 5
    plan = K.order_plan({K.CASH: 8}, tgt)
    assert plan == [("sell", K.CASH, 4), ("buy", K.BASE, 5)]


def test_live_decisions_match_validated_backtest_on_real_data():
    """★ 같은 가격·같은 자산 이력이면 실전 판단 == 검증한 lab_holdout.i3 판단 (실데이터, 표본 날짜)."""
    import strategy_lab as L
    import lab_holdout as H
    cache = _ROOT / "docs_cache" / "lab"
    if not (cache / "069500_2026-08-24.json").exists() or not (cache / "IDX_KS11_2026-08-24.json").exists():
        pytest.skip("검증 캐시 없음")
    kodex = L.load_bars("069500", "2014-01-01", L.FULL[1])
    cash = L.load_bars(VALIDATED_CASH, "2014-01-01", L.FULL[1])
    ks = L.load_bars("^KS11", "1996-01-01", L.FULL[1])
    dates = L.calendar(kodex, *L.FULL)
    lab_t = H.i3(kodex, ks, K.BASE, VALIDATED_CASH, *H.I3_DEFAULT)
    seen = []

    def probe(i, d, nav):
        w = lab_t(i, d, nav)
        seen.append((d, nav, None if w is None else w.get(K.BASE, 0.0)))
        return w
    L.simulate({K.BASE: L.Asset(K.BASE, kodex), VALIDATED_CASH: L.Asset(VALIDATED_CASH, cash)}, dates, probe,
               3_852_844.0, pass_nav=True)
    navs, prev = [], None
    sample = set(range(0, len(seen), 37)) | {k for k, (_, _, w) in enumerate(seen) if w is not None}
    checked = 0
    for k, (d, nav, lab_w) in enumerate(seen):
        navs.append(nav)
        if k in sample:                     # 매매가 일어난 모든 날(178) + 37일 간격 표본
            eng = K.engine_state(kodex, ks, d)
            w, need, _ = K.decide(eng, navs, prev)
            assert need == (lab_w is not None), f"{d} 매매 여부 불일치"
            if need:
                assert w == pytest.approx(lab_w), f"{d} 비중 불일치"
            checked += 1
        if lab_w is not None:
            prev = lab_w
    assert checked >= 200, f"대조한 날이 {checked}일뿐 — 검증이 비어 있다"


# ─── 가짜 외부 의존 ──────────────────────────────────────────────────────────
def _bars(days, start=100.0, step=0.1):
    return {d: {"open": start + i * step, "close": start + i * step} for i, d in enumerate(days)}


class FakeMarket:
    def __init__(self, days, today, drift=0.0):
        self.days = days
        self.base = _bars(days)
        self.kospi = _bars(days, 2000.0, 1.0)
        self.today = today
        self.drift = drift

    async def base_bars(self):
        return {d: v for d, v in self.base.items() if d < self.today}

    async def kospi_bars(self):
        return {d: v for d, v in self.kospi.items() if d < self.today}

    async def recent(self, code):
        src = self.kospi if code == "KOSPI" else self.base
        out = {d: dict(v) for d, v in list(src.items())[-60:]}
        if self.drift:
            for v in out.values():
                v["close"] *= 1 + self.drift
        return out


class FakeBroker:
    def __init__(self, holdings=None, equity=(3_800_000.0, 3_600_000.0), allow_orders=True,
                 responses=None, after=None, prices=None, orderable=10_000_000.0):
        self._h = holdings if holdings is not None else []
        self._eq = equity
        self.allow = allow_orders
        self.placed = []
        self.limits = []                      # 주문별 지정가(None = 시장가)
        self.responses = responses or {}
        self.after = after
        self.calls = 0
        self._px = dict(PRICES) if prices is None else prices
        self._cash = orderable
        self.events = []                      # 호출 순서(wait/price/orderable/place)

    async def holdings(self):
        self.calls += 1
        if self.after is not None and self.placed:
            return self.after
        return self._h

    async def equity(self):
        return self._eq

    async def price(self, code):
        self.events.append(("price", code))
        return self._px.get(code)

    async def orderable(self, code, price):
        self.events.append(("orderable", code, price))
        return self._cash

    async def place(self, side, code, qty, price=None):
        if not self.allow:
            raise AssertionError("모의 모드에서 주문이 나갔다")
        self.events.append(("place", side, code))
        self.placed.append((side, code, qty))
        self.limits.append(price)
        return self.responses.get((side, code), {"success": True, "data": {"return_code": 0}})

    exec_fail = False

    async def executions(self, day):
        """보낸 주문이 그대로 체결된 체결내역(ka10076 형식) — 매수는 지정가보다 조금 싸게, 매도는 기준가에."""
        if self.exec_fail:
            raise RuntimeError("체결내역 조회 실패")
        rows = []
        for (side, code, qty), lim in zip(self.placed, self.limits):
            px = (lim - 5) if lim else self._px.get(code, 0)
            rows.append({"stk_cd": f"A{code}", "io_tp_nm": "+매수" if side == "buy" else "-매도", "ord_stt": "체결",
                         "ord_tm": "090600", "ord_qty": str(qty), "cntr_qty": str(qty), "cntr_pric": str(px)})
        return {"success": True, "data": {"return_code": 0, "cntr": rows}}


class Notes:
    def __init__(self):
        self.msgs = []

    async def __call__(self, msg, critical=False):
        self.msgs.append((critical, msg))


def _days(n=3000):
    from datetime import date, timedelta
    d0 = date(2015, 1, 1)
    return [(d0 + timedelta(days=i)).isoformat() for i in range(n)]


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "state.json", tmp_path / "events.jsonl"


# ─── 판단 단계 ────────────────────────────────────────────────────────────────
def test_decide_refuses_before_close(paths):
    """장 마감 전 수동 실행 — 판단하지 않고, 알림도 보내지 않는다(예약 실행이 아니다)."""
    days = _days()
    today = days[-1]
    now = datetime.fromisoformat(today + "T14:00:00")
    notes = Notes()
    r = run(LV.phase_decide(FakeMarket(days, today), FakeBroker(), notes, now, *paths))
    assert "skip" in r and not paths[0].exists() and notes.msgs == []


def test_decide_skips_when_today_bar_missing(paths):
    """휴장·미갱신 — 오늘 일봉이 없으면 판단하지 않고, '판단 건너뜀'을 일반 알림으로 알린다(운용자 10-26).
    조용히 건너뛰면 평일 데이터 지연을 모르고 지나가 다음 날 매매도 빠진다."""
    days = _days()
    m = FakeMarket(days[:-1], days[-1])
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    notes = Notes()
    r = run(LV.phase_decide(m, FakeBroker(), notes, now, *paths))
    assert "skip" in r and not paths[0].exists()
    assert len(notes.msgs) == 1 and notes.msgs[0][0] is False and "판단 건너뜀" in notes.msgs[0][1]


class DeadKiwoom(FakeMarket):
    """11-09 사고 모양 — 키움 호출이 오류를 삼키고 빈 결과를 준다."""
    async def recent(self, code):
        return {}


class LaggingKiwoom(FakeMarket):
    """FDR 에는 오늘 일봉이 있는데 키움엔 없다(키움 미갱신)."""
    async def base_bars(self):
        return dict(self.base)

    async def recent(self, code):
        out = await super().recent(code)
        return {d: v for d, v in out.items() if d < self.today}


def test_missing_bar_reason_separates_holiday_from_failure():
    old = {"2026-11-06": {"close": 1.0}}
    now = {**old, "2026-11-09": {"close": 1.0}}
    assert LV.missing_bar_reason("2026-11-09", old, old, {}, old)[1] is True                 # 응답이 비었다
    assert LV.missing_bar_reason("2026-11-09", now, old, old, old)[1] is True                # FDR 에만 오늘
    why, crit = LV.missing_bar_reason("2026-11-09", old, old, old, old)                      # 둘 다 없다 = 휴장
    assert crit is False and why.startswith("오늘 일봉 없음")


@pytest.mark.parametrize("market_cls,word", [(DeadKiwoom, "조회 실패"), (LaggingKiwoom, "키움 미갱신")])
def test_decide_aborts_critically_when_kiwoom_fails(paths, market_cls, word):
    """★ 일부러 깨뜨린다 — 키움이 막혀도 '휴장'으로 넘기지 않고 판단 중단 + critical(11-09 8050 사고)."""
    days = _days()
    m = market_cls(days, days[-1])
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    notes = Notes()
    r = run(LV.phase_decide(m, FakeBroker(), notes, now, *paths))
    assert "abort" in r and word in r["abort"] and not paths[0].exists()
    assert len(notes.msgs) == 1 and notes.msgs[0][0] is True and "판단 중단" in notes.msgs[0][1]
    ev = [json.loads(x) for x in paths[1].read_text(encoding="utf-8").splitlines()]
    assert ev[-1]["event"] == "decide_abort"


def test_decide_aborts_on_source_mismatch(paths):
    """★ 키움 최근 일봉이 장기 이력과 0.5% 넘게 다르면 판단 중단 + critical."""
    days = _days()
    notes = Notes()
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    r = run(LV.phase_decide(FakeMarket(days, days[-1], drift=0.02), FakeBroker(), notes, now, *paths))
    assert "abort" in r and any(c for c, _ in notes.msgs) and not paths[0].exists()


def _stepped(days, ex_date, q, noise=0.0):
    """키움(recent)만 분배락일 앞 날을 ×q 로 다시 계산한 모양 — FDR 이 하루 늦은 날 흉내. noise 면 날마다 흔든다."""
    long_hist = _bars(days)
    recent = {d: {"open": v["open"], "close": v["close"] * (q if d < ex_date else 1.0)
                  * (1 + (noise if i % 2 else -noise))} for i, (d, v) in enumerate(long_hist.items())}
    return long_hist, recent


def test_basis_step_names_ex_date_only_for_clean_distribution_steps():
    """★ 분배금 반영 시차 모양(분배락일 앞 날만 같은 비율)일 때만 진단을 붙인다 — 흩어진 차이·너무 큰 계단은 다른 원인."""
    days = _days(60)
    today, ex = days[-1], days[-8]
    lh, rc = _stepped(days, ex, 1.0124)                        # KODEX200 2025-04 크기
    assert LV.check_consistency(lh, rc, today) is not None      # 판단 중단은 그대로
    hint = LV.basis_step(lh, rc, today)
    assert "분배금 반영 시차" in hint and ex in hint and "+1.24%" in hint
    lh, rc = _stepped(days, today, 1.0324)                      # 분배락일이 오늘 — 겹치는 날 전부 같은 비율
    assert "겹치는 날 전부" in LV.basis_step(lh, rc, today)
    assert LV.basis_step(*_stepped(days, ex, 1.0124, noise=0.004), today) is None    # 흩어짐
    assert LV.basis_step(*_stepped(days, ex, 1.12), today) is None                    # 12% — 분배금 아님
    assert LV.basis_step(*_stepped(days, ex, 1.003), today) is None                   # 한도 안 — 불일치 아님


def test_decide_abort_message_carries_distribution_hint(paths):
    """분배락 시차 날 — 판단은 멈추고(critical), 알림에 '분배금 반영 시차로 보임'이 붙는다."""
    days = _days()
    m = FakeMarket(days, days[-1])
    ex = days[-6]
    orig = m.recent

    async def recent(code):
        out = await orig(code)
        if code != "KOSPI":
            for d, v in out.items():
                if d < ex:
                    v["close"] *= 1.0124
        return out
    m.recent = recent
    notes = Notes()
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    r = run(LV.phase_decide(m, FakeBroker(), notes, now, *paths))
    assert "abort" in r and "분배금 반영 시차" in r["abort"] and not paths[0].exists()
    assert notes.msgs and notes.msgs[0][0] is True and ex in notes.msgs[0][1]


def _trim_before_start(m, keep):
    """재생 시작일 앞 일봉을 keep 일만 남긴다(FDR 3,000거래일 상한이 앞쪽을 잘라 먹은 날 흉내)."""
    pre = sorted(d for d in m.base if d < K.REPLAY_START)
    cut = pre[-keep] if keep else K.REPLAY_START
    m.base = {d: v for d, v in m.base.items() if d >= cut}
    return m


def test_decide_aborts_when_history_before_replay_start_is_short(paths):
    """★ 일부러 깨뜨린다 — 재생 시작일 앞 KODEX200 이력이 20일(20일 고점)보다 적으면 판단 중단 + critical(11-24 ⑮).
    조용히 재생하면 검증과 다른 엔진 상태가 나올 수 있다. 20일이면 통과."""
    days = _days()
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    notes = Notes()
    r = run(LV.phase_decide(_trim_before_start(FakeMarket(days, days[-1]), K.ENGINE_N - 1), FakeBroker(),
                            notes, now, *paths))
    assert "abort" in r and "이력 부족" in r["abort"] and not paths[0].exists()
    assert len(notes.msgs) == 1 and notes.msgs[0][0] is True and "19일" in notes.msgs[0][1]
    ev = [json.loads(x) for x in paths[1].read_text(encoding="utf-8").splitlines()]
    assert ev[-1]["event"] == "decide_abort"
    r = run(LV.phase_decide(_trim_before_start(FakeMarket(days, days[-1]), K.ENGINE_N), FakeBroker(),
                            Notes(), now, *paths))
    assert "abort" not in r and paths[0].exists()


def test_history_short_checks_kospi_regime_window_too():
    """KOSPI 120일 평균(재진입 조건)도 재생 시작일 앞에 있어야 한다."""
    days = _days()
    base = _bars(days)
    assert K.history_short(base, _bars(days)) is None
    assert "KOSPI" in K.history_short(base, {d: v for d, v in _bars(days).items() if d >= "2015-04-01"})


def test_decide_warns_but_decides_when_archive_not_stitched(paths):
    """일봉 보관소를 못 붙인 날 — 앞쪽 여유가 남아 있으면 판단은 하고, 일반 알림으로 알린다."""
    days = _days()
    m = FakeMarket(days, days[-1])
    m.archive_errors = lambda: {"069500": "겹치는 날 가격 비율이 흩어짐"}
    notes = Notes()
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    r = run(LV.phase_decide(m, FakeBroker(), notes, now, *paths))
    assert "abort" not in r and paths[0].exists()
    assert any(not c and "일봉 보관소" in msg and "069500" in msg for c, msg in notes.msgs)


def test_decide_aborts_when_holdings_unknown(paths):
    """★ 계좌 조회 실패를 '보유 0' 으로 믿지 않는다."""
    days = _days()
    b = FakeBroker()

    async def none():
        return None
    b.holdings = none
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    r = run(LV.phase_decide(FakeMarket(days, days[-1]), b, Notes(), now, *paths))
    assert "abort" in r and not paths[0].exists()


def test_decide_writes_pending_and_is_idempotent_same_day(paths):
    days = _days()
    now = datetime.fromisoformat(days[-1] + "T15:50:00")
    hold = [{"symbol": "096770", "name": "SK이노베이션", "qty": 1, "avg": 152700, "cur": 142200}]
    b = FakeBroker(holdings=hold, equity=(3_790_000.0, 3_640_000.0))
    r = run(LV.phase_decide(FakeMarket(days, days[-1]), b, Notes(), now, *paths))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert r["nav"] == 3_790_000 - 142_200                          # I3 외 보유분 제외
    assert st["pending"]["decided_on"] == days[-1] and st["pending"]["w"] == pytest.approx(1.0)
    run(LV.phase_decide(FakeMarket(days, days[-1]), b, Notes(), now, *paths))
    st2 = json.loads(paths[0].read_text(encoding="utf-8"))
    assert len(st2["navs"]) == 1, "같은 날 재실행이 자산 이력을 중복 기록했다"


# ─── 매매 단계 ────────────────────────────────────────────────────────────────
def _seed(path, w=1.0, decided="2026-10-21", **extra):
    path.parent.mkdir(parents=True, exist_ok=True)
    st = {"pending": {"decided_on": decided, "w": w, "reason": "t"}, "w": w, **extra}
    path.write_text(json.dumps(st), encoding="utf-8")


NOW = datetime(2026, 10, 22, 8, 50)
PRICES = {K.BASE: 90_000.0, K.CASH: 113_000.0}


def test_dry_run_never_places_orders(paths):
    """★ 모의 모드 — 주문 도구가 불리면 FakeBroker 가 AssertionError 를 낸다(일부러 깨뜨리기)."""
    _seed(paths[0])
    b = FakeBroker(holdings=[{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}],
                   allow_orders=False)
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=True))
    assert r["orders"] and r["note"].startswith("모의")
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert st["traded_on"] == "2026-10-22" and "pending" not in st


def test_real_trade_sells_first_then_waits_then_buys(paths):
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 10_000.0))

    async def waited():
        b.events.append(("wait",))
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False, wait_after_open=waited))
    seq = [p[0] for p in b.placed]
    assert seq and seq[0] == "sell" and seq[-1] == "buy"
    assert r["target"][K.BASE] == int(3_400_000 * 0.99 // 90_000)
    ev = [e[0] for e in b.events]
    assert ev.index("wait") > ev.index("place") and ev.index("price") > ev.index("wait")
    # ★ 매도는 시장가, 매수는 현재가 +1% 지정가(5원 올림)
    assert b.limits[0] is None and b.limits[-1] == LV.limit_price(90_000) == 90_900


def test_fills_are_recorded_with_slippage(paths):
    """★ 체결 기록(P1-②) — 보낸 주문마다 체결가·슬리피지가 fills.jsonl 에 남는다(상태 파일 옆, 테스트는 임시 폴더)."""
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0))
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False))
    rows = [json.loads(x) for x in (paths[0].parent / "fills.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {(x["side"], x["code"]) for x in rows} == {("sell", K.CASH), ("buy", K.BASE)}
    buy = next(x for x in rows if x["side"] == "buy")
    assert buy["parsed"] and buy["fill_price"] == LV.limit_price(90_000) - 5 and buy["ref_price"] == 90_000
    assert buy["slippage_bp"] == pytest.approx(((90_895) / 90_000 - 1) * 1e4, abs=0.01)
    assert r["fills"] == rows


def test_fill_lookup_failure_does_not_break_trade(paths):
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0))
    b.exec_fail = True
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False))
    assert r["fills"] and all(not x["parsed"] and x["fill_price"] is None for x in r["fills"])
    assert json.loads(paths[0].read_text(encoding="utf-8"))["traded_on"] == "2026-10-22"


def _two_days(paths, eq1, eq2, hold, between=None):
    days = _days()
    d1, d2 = days[-2], days[-1]
    notes = Notes()
    run(LV.phase_decide(FakeMarket(days[:-1], d1), FakeBroker(holdings=hold, equity=(eq1, 0.0)), notes,
                        datetime.fromisoformat(d1 + "T15:50:00"), *paths))
    if between:
        between()
    r = run(LV.phase_decide(FakeMarket(days, d2), FakeBroker(holdings=hold, equity=(eq2, 0.0)), notes,
                            datetime.fromisoformat(d2 + "T15:50:00"), *paths))
    return r, json.loads(paths[0].read_text(encoding="utf-8")), notes


def test_withdrawal_between_decides_is_not_a_loss(paths):
    """★ 일부러 깨뜨리기(P1-①) — 매매 없는 날 50만원 출금: 자동 보정, 성과 지수 그대로, 낙폭 예산 100% 유지."""
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    r, st, notes = _two_days(paths, 3_400_000.0, 2_900_000.0, hold)
    assert r["flow"]["how"] == "auto-withdrawal" and r["flow"]["amount"] == -500_000
    assert st["navs"][-1][1] == pytest.approx(st["navs"][0][1]) and r["exposure"] == 1.0
    assert r["nav"] == 2_900_000                                     # 주문 수량은 실제 자산으로
    assert any(c and "출금" in m for c, m in notes.msgs)


def test_without_flow_correction_a_withdrawal_would_cut_exposure():
    """보정이 없으면(원시 자산으로 예산) 50만원 출금이 14.7% 손실로 보여 비중이 깎인다 — 이 보정이 막는 사고."""
    assert K.budget_exposure([3_400_000.0, 2_900_000.0]) < 0.25


def test_deposit_is_recorded_automatically(paths):
    """★ 운용자 요청(입출금 기록 자동) — SK이노 매도 대금 14만원이 들어와도 기록 없이 입금으로 반영된다."""
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    r, st, notes = _two_days(paths, 3_400_000.0, 3_542_200.0, hold)
    assert r["flow"]["how"] == "auto-deposit" and r["flow"]["amount"] == 142_200
    assert st["navs"][-1][1] == pytest.approx(st["navs"][0][1])
    assert any("입금" in m for _, m in notes.msgs)


def test_trade_day_flow_uses_recorded_fills(paths):
    """판단 → 매매(체결 기록) → 다음 판단: 매매 영향은 빼고, 그날 출금만 입출금으로 잡는다(실제 경계 — 쓰는 쪽·읽는 쪽 둘 다)."""
    days = _days()
    d1, d2 = days[-2], days[-1]
    hold1 = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    run(LV.phase_decide(FakeMarket(days[:-1], d1), FakeBroker(holdings=hold1, equity=(3_400_000.0, 0.0)), Notes(),
                        datetime.fromisoformat(d1 + "T15:50:00"), *paths))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    st["pending"] = {"decided_on": d1, "w": 0.5, "reason": "t"}
    paths[0].write_text(json.dumps(st), encoding="utf-8")
    b = FakeBroker(holdings=hold1, equity=(3_400_000.0, 0.0))
    run(LV.phase_trade(b, Notes(), datetime.fromisoformat(d2 + "T08:50:00"), PRICES, *paths, dry_run=False))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    fills = st["last_trade"]["fills"]
    after = LV.F.apply_trades(st["acct"]["snap"], fills)
    hold2 = [{"symbol": c, "qty": q, "cur": PRICES[c], "name": "x", "avg": 0} for c, q in after["q"].items() if q > 0]
    nav2 = after["cash"] + sum(h["qty"] * h["cur"] for h in hold2) - 200_000          # 매매 + 20만원 출금
    r = run(LV.phase_decide(FakeMarket(days, d2), FakeBroker(holdings=hold2, equity=(nav2, 0.0)), Notes(),
                            datetime.fromisoformat(d2 + "T15:50:00"), *paths))
    assert r["flow"]["how"] == "auto-withdrawal" and r["flow"]["amount"] == pytest.approx(-200_000, abs=1)


def _days_to(last: str):
    from datetime import date
    return _days((date.fromisoformat(last) - date(2015, 1, 1)).days + 1)


def test_money_market_distribution_is_performance_not_a_deposit(paths):
    """★ 12-14 — 488770 연 1회 분배: 분배락일(12-14) 가격 하락 → 지급일(12-17) 현금 입금. 입금으로 보면 하락만 남아
    성과 지수가 영구히 ~3% 낮다(낙폭 예산이 비중을 깎는다). 분배금으로 보면 세금만큼만 낮다. 쓰는 쪽(held_hist)·읽는 쪽 둘 다."""
    days = _days_to("2023-12-17")
    i = {d: n for n, d in enumerate(days)}
    d0, d1, d2 = "2023-12-11", "2023-12-14", "2023-12-17"
    cash, net = 104_716.0, 96_500.0                                  # 세후 분배금(3,803원 × 30 × 0.846 ≈ 96,500)
    notes = Notes()

    def decide(d, px, extra=0.0):
        hold = [{"symbol": K.CASH, "qty": 30, "cur": px, "name": "x", "avg": 0}]
        return run(LV.phase_decide(FakeMarket(days[:i[d] + 1], d), FakeBroker(holdings=hold, equity=(30 * px + cash + extra, 0.0)),
                                   notes, datetime.fromisoformat(d + "T15:50:00"), *paths))

    decide(d0, 106_470.0)
    r1 = decide(d1, 102_695.0)                                       # 분배락 — 가격만 내려간다(입출금 없음)
    assert r1["flow"]["how"] == "none"
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert [h[0] for h in st["held_hist"]] == [d0, d1] and st["held_hist"][0][1] == {K.CASH: 30 * 106_470}
    r2 = decide(d2, 102_700.0, extra=net)
    assert r2["flow"]["how"] == "distribution" and r2["flow"]["amount"] == 0
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    idx0, idx2 = st["navs"][0][1], st["navs"][-1][1]
    assert idx2 / idx0 - 1 == pytest.approx((30 * 102_700 + cash + net) / (30 * 106_470 + cash) - 1)   # 세금만큼(≈ −0.5%)
    assert idx2 / idx0 > 0.99 and r2["exposure"] == 1.0
    assert any("머니마켓액티브 분배금" in m for _, m in notes.msgs)


def test_money_market_distribution_after_selling_it_still_counts(paths):
    """지급일 전에 머니마켓을 다 팔아도(재진입) 받을 권리는 기준일 보유 — 최근 판단의 보유 평가액(held_hist)으로 잡는다."""
    days = _days_to("2023-12-17")
    i = {d: n for n, d in enumerate(days)}
    d1, d2 = "2023-12-15", "2023-12-16"
    hold1 = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    run(LV.phase_decide(FakeMarket(days[:i[d1] + 1], d1), FakeBroker(holdings=hold1, equity=(3_400_000.0, 0.0)), Notes(),
                        datetime.fromisoformat(d1 + "T15:50:00"), *paths))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    st["pending"] = {"decided_on": d1, "w": 1.0, "reason": "t"}
    paths[0].write_text(json.dumps(st), encoding="utf-8")
    b = FakeBroker(holdings=hold1, equity=(3_400_000.0, 0.0))
    run(LV.phase_trade(b, Notes(), datetime.fromisoformat(d2 + "T08:50:00"), PRICES, *paths, dry_run=False))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    after = LV.F.apply_trades(st["acct"]["snap"], st["last_trade"]["fills"])
    assert after["q"].get(K.CASH, 0) == 0                            # 머니마켓은 다 팔았다
    hold2 = [{"symbol": c, "qty": q, "cur": PRICES[c], "name": "x", "avg": 0} for c, q in after["q"].items() if q > 0]
    nav2 = after["cash"] + sum(h["qty"] * h["cur"] for h in hold2) + 96_500
    r = run(LV.phase_decide(FakeMarket(days[:i[d2] + 1], d2), FakeBroker(holdings=hold2, equity=(nav2, 0.0)), Notes(),
                            datetime.fromisoformat(d2 + "T15:50:00"), *paths))
    assert r["flow"]["how"] == "distribution"


def test_declared_deposit_is_applied(paths):
    """운용자가 입금(SK이노 매도 대금 등)을 기록하면 다음 판단에서 성과 지수에 안 섞인다."""
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    r, st, _ = _two_days(paths, 3_400_000.0, 3_542_200.0, hold,
                         between=lambda: LV.record_flow(142_200, "SK이노 매도", datetime(2026, 10, 23), paths[0]))
    assert r["flow"] == {"amount": 142_200, "how": "declared", "resid": 0}
    assert st["navs"][-1][1] == pytest.approx(st["navs"][0][1])
    assert st["flows_declared"][0]["applied_on"] is not None


def test_wait_broker_ready_retries_until_mcp_answers():
    """★ 08:20 부팅·로그온 지연으로 MCP 가 늦게 떠도 매매를 건너뛰지 않는다 — 응답할 때까지 다시 본다."""
    from datetime import timedelta
    answers = [None, None, []]
    slept = []

    class B:
        async def holdings(self):
            return answers.pop(0)
    t0 = datetime(2026, 10, 23, 8, 50)
    clock = iter([t0 + timedelta(seconds=30 * i) for i in range(10)])

    async def fake_sleep(s):
        slept.append(s)
    ok = run(LV.wait_broker_ready(B(), datetime(2026, 10, 23, 9, 15), fake_sleep, lambda: next(clock)))
    assert ok is True and slept == [LV.BROKER_WAIT_EVERY] * 2


def test_wait_broker_ready_gives_up_at_deadline():
    class B:
        async def holdings(self):
            return None
    times = iter([datetime(2026, 10, 23, 9, 14), datetime(2026, 10, 23, 9, 15, 1)])

    async def fake_sleep(s):
        pass
    assert run(LV.wait_broker_ready(B(), datetime(2026, 10, 23, 9, 15), fake_sleep, lambda: next(times))) is False


def test_buys_wait_for_lp_quoting_hours():
    """09:00~09:05 는 ETF LP 호가 의무가 없다 — 매수는 그 뒤, 매매 시간대(시작 검사) 안."""
    from datetime import time as dtime
    assert dtime(9, 5) <= LV.BUY_AFTER < LV.TRADE_WINDOW[1]


def test_limit_price_and_affordable():
    assert LV.limit_price(105_902) == 106_965                        # 106,961.02 → 5원 올림
    assert LV.limit_price(88_210) % 5 == 0 and LV.limit_price(88_210) >= 88_210 * 1.01
    assert LV.affordable(3_647_805, 106_965) == 34
    assert LV.affordable(0, 106_965) == 0 and LV.affordable(1e6, 0) == 0


def test_buy_waits_for_open_even_without_sells(paths):
    """첫 매수(전액 예수금) — 매도가 없어도 매수는 09:00 체결 뒤 현재가로 지정가."""
    _seed(paths[0], w=0.0)
    b = FakeBroker(holdings=[], equity=(3_647_805.0, 3_647_805.0))

    async def waited():
        b.events.append(("wait",))
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False, wait_after_open=waited))
    assert [e[0] for e in b.events][:2] == ["wait", "price"]
    assert b.placed == [("buy", K.CASH, r["target"][K.CASH])] and b.limits == [LV.limit_price(PRICES[K.CASH])]


def test_buy_qty_capped_by_orderable_cash(paths):
    """★ 일부러 깨뜨리기 — 주문가능금액이 계획보다 적으면 살 수 있는 만큼만(거부 대신 축소)."""
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0), orderable=1_000_000.0)
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False))
    lim = LV.limit_price(PRICES[K.BASE])
    assert r["buys"][K.BASE]["qty"] == LV.affordable(1_000_000.0, lim) == 10
    assert ("buy", K.BASE, 10) in b.placed


@pytest.mark.parametrize("kw, word", [({"prices": {}}, "현재가"), ({"orderable": None}, "주문가능금액")])
def test_buy_skipped_when_price_or_cash_unknown(paths, kw, word):
    """★ 현재가·주문가능금액을 못 읽으면 사지 않는다(추측 주문 금지) — 매도는 이미 나갔어도 critical."""
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0), **kw)
    notes = Notes()
    run(LV.phase_trade(b, notes, NOW, PRICES, *paths, dry_run=False))
    assert all(s == "sell" for s, _, _ in b.placed)
    assert any(c and word in m for c, m in notes.msgs)


def test_success_true_with_nonzero_return_code_is_rejected(paths):
    """★ 8005 유령 사고와 같은 형태 — success:true 라도 return_code≠0 은 거부로 알린다."""
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    bad = {"success": True, "data": {"return_code": 8005, "return_msg": "토큰 무효"}}
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0), responses={("buy", K.BASE): bad})
    notes = Notes()
    run(LV.phase_trade(b, notes, NOW, PRICES, *paths, dry_run=False))
    assert any(c and "거부" in m for c, m in notes.msgs)
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert ["buy", K.BASE, st["last_trade"]["buys"][K.BASE]["qty"], "rejected"] in st["last_trade"]["results"]
    # ★ 12-10 — 거부 사유(키움 return_code·return_msg)를 버리지 않는다: 알림 · 장부 · 매매 알림 줄
    assert any(c and "[8005] 토큰 무효" in m for c, m in notes.msgs)
    assert st["last_trade"]["reasons"] == {f"buy {K.BASE}": "[8005] 토큰 무효"}
    assert "[8005] 토큰 무효" in notes.msgs[-1][1]


def test_order_status():
    assert LV.order_status({"success": True, "data": {"return_code": 0}}) == "ok"
    assert LV.order_status({"success": True, "data": {"return_code": "0"}}) == "ok"
    assert LV.order_status({"success": True, "data": {"return_code": 20}}) == "rejected"
    assert LV.order_status({"success": False, "error": "x"}) == "rejected"
    assert LV.order_status({"success": False, "unknown": True}) == "unknown"
    assert LV.order_status("garbage") == "rejected"
    # 12-10 — 키움에 닿았는지 모르는 실패는 거부가 아니라 불명(재전송 금지 · 잔고 대조). 보내기 전 점검 실패는 거부.
    assert LV.order_status({"success": False, "error": "주문 응답 불명(재전송 안 함): ReadTimeout: timed out"}) == "unknown"
    assert LV.order_status({"success": False, "error": "API request failed after 3 attempts: ReadTimeout('')"}) == "unknown"
    assert LV.order_status({"success": False, "error": "Unexpected error: boom"}) == "unknown"
    assert LV.order_status({"success": False, "error": "주문 위험 관리 실패: 최대 주문 금액 초과"}) == "rejected"
    assert LV.order_status({"success": False, "error": "주문 거부(HTTP 429): 허용된 요청 개수를 초과"}) == "rejected"


def test_order_reason_keeps_kiwoom_message():
    assert LV.order_reason({"success": True, "data": {"return_code": 0, "ord_no": "1"}}) == ""
    assert LV.order_reason({"success": True, "data": {"return_code": 20, "return_msg": "[2000](571489:주문가능금액을 초과합니다)"}}) \
        == "[20] [2000](571489:주문가능금액을 초과합니다)"
    assert LV.order_reason({"success": False, "error": "주문 위험 관리 실패: x"}) == "주문 위험 관리 실패: x"
    assert LV.order_reason({"success": False, "unknown": True, "error": "주문 응답 불명: TimeoutError"}) == "주문 응답 불명: TimeoutError"
    assert LV.order_reason({"success": False}) == "사유 없음"
    assert LV.order_reason("garbage").startswith("응답 모양 이상")
    assert len(LV.order_reason({"success": False, "error": "x" * 1000})) <= 300


def test_unknown_order_is_not_resent_and_alerts(paths):
    """★ 응답 불명 주문은 한 번만 — 재전송 없음, critical 알림."""
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0),
                   responses={("sell", K.CASH): {"success": False, "unknown": True}})
    notes = Notes()
    run(LV.phase_trade(b, notes, NOW, PRICES, *paths, dry_run=False))
    assert sum(1 for s, c, _ in b.placed if (s, c) == ("sell", K.CASH)) == 1
    assert any(c and "응답 불명" in m for c, m in notes.msgs)


def test_post_trade_mismatch_alerts(paths):
    _seed(paths[0])
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0), after=hold)   # 체결 안 된 것처럼
    notes = Notes()
    run(LV.phase_trade(b, notes, NOW, PRICES, *paths, dry_run=False))
    assert any(c and "주문과 다름" in m for c, m in notes.msgs)


@pytest.mark.parametrize("kw, seed_extra, now, reason", [
    ({"halt": True}, {}, NOW, "I3_HALT"),
    ({}, {"traded_on": "2026-10-22"}, NOW, "이미"),
    ({}, {}, datetime(2026, 10, 22, 10, 30), "시간대"),
])
def test_trade_guards(paths, kw, seed_extra, now, reason):
    _seed(paths[0], **seed_extra)
    b = FakeBroker(allow_orders=False)
    r = run(LV.phase_trade(b, Notes(), now, PRICES, *paths, dry_run=False, **kw))
    assert reason in r.get("skip", "")


@pytest.mark.parametrize("kw, seed, now, word", [
    ({}, False, NOW, "매매 없음"),                               # 예약 시간대 · 대기 판단 없음 → 한 줄
    ({"halt": True}, True, NOW, "매매 정지 중"),                  # 정지 중이면 매일 아침 상기
    ({"halt": True}, True, datetime(2026, 10, 22, 10, 30), None),  # 시간대 밖 수동 실행 — 조용히
    ({}, False, datetime(2026, 10, 22, 10, 30), None),
    ({}, "traded", NOW, None),                                   # 같은 날 두 번째 실행 — 조용히
])
def test_morning_notice_only_for_scheduled_quiet_days(paths, kw, seed, now, word):
    """아침 알림(운용자 10-26) — 할 일이 없거나 정지 중이면 예약 시간대에 일반 알림 한 줄. 수동·재실행엔 울리지 않는다.
    주문은 어떤 경우에도 나가지 않는다."""
    if seed == "traded":
        _seed(paths[0], traded_on="2026-10-22")
    elif seed:
        _seed(paths[0])
    b = FakeBroker(allow_orders=False)
    notes = Notes()
    r = run(LV.phase_trade(b, notes, now, PRICES, *paths, dry_run=False, **kw))
    assert "skip" in r
    if word is None:
        assert notes.msgs == []
    else:
        assert len(notes.msgs) == 1 and notes.msgs[0][0] is False and word in notes.msgs[0][1]


@pytest.mark.parametrize("decided, extra, now, alert", [
    ("2026-10-21", {}, datetime(2026, 10, 22, 10, 30), True),                          # ★ 대기 판단 + 시간대 뒤 = 놓침
    ("2026-10-21", {"traded_on": "2026-10-22"}, datetime(2026, 10, 22, 10, 30), False),  # 오늘 이미 매매함
    ("2026-10-22", {}, datetime(2026, 10, 22, 16, 5), False),                          # 오늘 판단한 내일 몫 — 놓친 게 아님
    ("2026-10-21", {}, datetime(2026, 10, 22, 8, 0), False),                           # 시간대 전 — 08:50 예약 실행이 남음
])
def test_missed_trade_window_alerts_critically(paths, decided, extra, now, alert):
    """11-19 평가: PC 가 09:20 뒤에 켜지면 늦게 돈 매매 단계(StartWhenAvailable)가 시간대 밖으로 **조용히** 건너뛰었다 —
    대기 판단이 이탈(매도)이면 폭락장 매도가 하루 늦어도 운용자는 몰랐다. 동작(주문 안 함 · 판단 유지)은 그대로, critical 만."""
    _seed(paths[0], decided=decided, **extra)
    b = FakeBroker(allow_orders=False)
    notes = Notes()
    r = run(LV.phase_trade(b, notes, now, PRICES, *paths, dry_run=False))
    assert "시간대" in r["skip"]
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert st["pending"]["decided_on"] == decided            # 대기 판단은 다음 매매일 08:50 몫으로 남는다
    if alert:
        assert len(notes.msgs) == 1 and notes.msgs[0][0] is True
        assert "매매 놓침" in notes.msgs[0][1] and decided in notes.msgs[0][1]
    else:
        assert notes.msgs == []


def test_missed_window_alert_does_not_break_on_bad_state(paths):
    """상태 파일이 깨졌으면 알림 쪽은 조용히 물러난다 — 예전처럼 건너뜀만(15:50 판단이 같은 이유로 critical 중단한다)."""
    paths[0].write_text("{깨짐", encoding="utf-8")
    notes = Notes()
    r = run(LV.phase_trade(FakeBroker(allow_orders=False), notes, datetime(2026, 10, 22, 10, 30), PRICES, *paths,
                           dry_run=False))
    assert "시간대" in r["skip"] and notes.msgs == []


def test_stale_plan_is_dropped(paths):
    """평일 8일 묵은 판단(prev_w 없는 옛 형식) — 버리고 state.w 를 모름(None)으로: 다음 판단이 '첫 판단'으로 다시 정한다."""
    _seed(paths[0], decided="2026-10-10")
    b = FakeBroker(allow_orders=False)
    notes = Notes()
    r = run(LV.phase_trade(b, notes, NOW, PRICES, *paths, dry_run=False))
    assert "오래된" in r["skip"] and any(c for c, _ in notes.msgs)
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert "pending" not in st and st["w"] is None


# ─── 장 시간이 바뀌는 날 · 연휴 뒤 판단(백로그 ⑲, 11-23) ─────────────────────
NEWYEAR = "2027-01-04"


def test_year_end_plan_survives_new_year_gap_and_trades_at_shifted_open(paths):
    """★ 12-30 판단 → 01-04 매매. 옛 규칙(달력 4일)은 5일째라 버렸다 — 이제 평일 3일이라 매매하고, 10:00 개장이라 09:50 에 판다."""
    from datetime import date
    assert (date(2027, 1, 4) - date(2026, 12, 30)).days == 5 > 4          # 옛 규칙이 버리던 경우(기록)
    ses = LV.MS.session_for(NEWYEAR)
    _seed(paths[0], decided="2026-12-30", w=1.0)
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    b = FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0))
    r = run(LV.phase_trade(b, Notes(), datetime(2027, 1, 4, 9, 50), PRICES, *paths, dry_run=False, session=ses))
    assert [p[0] for p in b.placed] == ["sell", "buy"] and r["date"] == NEWYEAR


def test_shifted_day_trade_before_window_is_quiet_and_keeps_plan(paths):
    """10:00 개장일 08:50 에 (기다리지 않고) 불리면 시간대(09:30~10:20) 전 — 주문 없음, 판단 유지, 알림 없음."""
    ses = LV.MS.session_for(NEWYEAR)
    _seed(paths[0], decided="2026-12-30")
    notes = Notes()
    r = run(LV.phase_trade(FakeBroker(allow_orders=False), notes, datetime(2027, 1, 4, 8, 50), PRICES, *paths,
                           dry_run=False, session=ses))
    assert "09:30~10:20" in r["skip"] and notes.msgs == []
    assert json.loads(paths[0].read_text(encoding="utf-8"))["pending"]["decided_on"] == "2026-12-30"
    r = run(LV.phase_trade(FakeBroker(allow_orders=False), notes, datetime(2027, 1, 4, 10, 30), PRICES, *paths,
                           dry_run=False, session=ses))
    assert len(notes.msgs) == 1 and "매매 놓침" in notes.msgs[0][1] and "09:30~10:20" in notes.msgs[0][1]


def test_dropped_plan_restores_w_so_next_decide_trades_again(paths, monkeypatch):
    """★ 일부러 깨뜨리기 — 판단(writer) → 버려짐 → 다음 판단(reader). 버릴 때 state.w 를 prev_w 로 되돌리지 않으면
    다음 판단이 '유지'로 굳어 대기 판단이 다시 생기지 않는다(옛 결함). 되돌리면 다시 생긴다."""
    days = _days()
    d1, d2 = days[-12], days[-1]
    paths[0].write_text(json.dumps({"w": 0.0}), encoding="utf-8")       # 계좌는 현금(마지막 매매 목표 0)
    hold = [{"symbol": K.CASH, "qty": 30, "cur": 113000, "name": "x", "avg": 0}]
    run(LV.phase_decide(FakeMarket(days[:-11], d1), FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0)), Notes(),
                        datetime.fromisoformat(d1 + "T15:50:00"), *paths))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert st["pending"]["w"] == pytest.approx(1.0) and st["pending"]["prev_w"] == 0.0 and st["w"] == pytest.approx(1.0)
    r = run(LV.phase_trade(FakeBroker(allow_orders=False), Notes(), datetime.fromisoformat(d2 + "T08:50:00"), PRICES,
                           *paths, dry_run=False))
    assert "오래된" in r["skip"] and json.loads(paths[0].read_text(encoding="utf-8"))["w"] == 0.0
    run(LV.phase_decide(FakeMarket(days, d2), FakeBroker(holdings=hold, equity=(3_400_000.0, 0.0)), Notes(),
                        datetime.fromisoformat(d2 + "T15:50:00"), *paths))
    st = json.loads(paths[0].read_text(encoding="utf-8"))
    assert st["pending"]["decided_on"] == d2 and st["pending"]["w"] == pytest.approx(1.0)


def test_overwriting_unexecuted_plan_keeps_held_prev_w(paths, monkeypatch):
    """대기 판단이 매매되기 전에 새 판단이 덮어쓰면 prev_w 는 '계좌가 든 것'(처음 대기 판단의 prev_w)을 잇는다."""
    days = _days()
    d = days[-1]
    paths[0].write_text(json.dumps({"w": 1.0, "pending": {"decided_on": days[-2], "w": 1.0, "reason": "t",
                                                          "prev_w": 0.0}}), encoding="utf-8")
    monkeypatch.setattr(LV.K, "decide", lambda eng, navs, prev: (0.0, True, "이탈(시험)"))
    run(LV.phase_decide(FakeMarket(days, d), FakeBroker(), Notes(), datetime.fromisoformat(d + "T15:50:00"), *paths))
    p = json.loads(paths[0].read_text(encoding="utf-8"))["pending"]
    assert p["decided_on"] == d and p["w"] == 0.0 and p["prev_w"] == 0.0


def test_decide_waits_for_shifted_close_and_announces_upcoming(paths):
    """수능(16:30 마감) — 15:50 엔 판단하지 않는다(16:35 이전). 곧 올 변경일은 판단 알림에 미리 적는다."""
    days = _days()
    today = days[-1]
    suneung = LV.MS.Session(today, LV.dtime(10, 0), LV.dtime(16, 30))
    notes = Notes()
    r = run(LV.phase_decide(FakeMarket(days, today), FakeBroker(), notes, datetime.fromisoformat(today + "T15:50:00"),
                            *paths, session=suneung))
    assert "16:35 이전" in r["skip"] and not paths[0].exists() and notes.msgs == []
    soon = [LV.MS.session_for(NEWYEAR)]
    run(LV.phase_decide(FakeMarket(days, today), FakeBroker(), notes, datetime.fromisoformat(today + "T16:36:00"),
                        *paths, session=suneung, upcoming=soon))
    assert any("장 시간 변경 예정: 01-04 10:00~15:30(거래소 공지 확인 필요)" in m for _, m in notes.msgs)


@pytest.mark.parametrize("now, phase, secs, word", [
    (datetime(2027, 1, 4, 8, 50), "trade", 3600, "09:50 까지"),      # 예약 08:50 → 개장 10분 전까지
    (datetime(2027, 1, 4, 7, 0), "trade", 0, None),                  # 평소 시간대 전 수동 실행 — 기다리지 않는다
    (datetime(2027, 1, 4, 9, 55), "trade", 0, None),                 # 이미 매도 시각 뒤
    (datetime(2026, 11, 19, 15, 50), "decide", 2700, "16:35 까지"),  # 수능 — 15:50 → 16:35
    (datetime(2026, 11, 19, 14, 0), "decide", 0, None),
    (datetime(2026, 11, 23, 8, 50), "trade", 0, None),               # 평소 날 — 옛 길 그대로
])
def test_shift_wait_uses_real_calendar(now, phase, secs, word):
    ses = LV.MS.session_for(now.strftime("%Y-%m-%d"))
    s, msg = LV.shift_wait(now, ses, phase)
    assert s == secs and (msg is None if word is None else word in msg and not msg.startswith("⛔"))


@pytest.mark.parametrize("start, phase, slept, ses_open", [
    (datetime(2027, 1, 4, 8, 50), "trade", 3600.0, "10:00"),    # 새해 첫 거래일 — 08:50 예약 → 09:50 까지
    (datetime(2026, 11, 23, 8, 50), "trade", None, "09:00"),    # 평소 날 — 기다리지 않는다(옛 길)
    (datetime(2026, 11, 19, 15, 50), "decide", 2700.0, "10:00"),  # 수능 — 15:50 → 16:35
])
def test_run_phase_wiring_waits_and_passes_session(monkeypatch, start, phase, slept, ses_open):
    """실제 연결(_run_phase) — 실제 일정 파일로 오늘 장 시간을 찾아, 기다리고, 그 장 시간을 단계에 넘긴다."""
    clock = {"t": start}

    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock["t"]
    sleeps, got = [], {}

    async def fake_sleep(s):
        sleeps.append(s)
        clock["t"] = clock["t"] + __import__("datetime").timedelta(seconds=s)

    async def fake_trade(broker, notify, now, prices, **kw):
        got.update(kw, now=now)
        await kw["wait_after_open"]()
        return {"skip": "시험"}

    async def fake_decide(market, broker, notify, now, **kw):
        got.update(kw, now=now)
        return {"skip": "시험"}
    notes = Notes()
    monkeypatch.setattr(LV, "datetime", FakeDT)
    monkeypatch.setattr(LV.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(LV, "_notify", notes)
    monkeypatch.setattr(LV, "load_state", lambda *a, **k: {})
    monkeypatch.setattr(LV, "phase_trade", fake_trade)
    monkeypatch.setattr(LV, "phase_decide", fake_decide)
    monkeypatch.setattr(LV, "KiwoomBroker", lambda: object())
    monkeypatch.setattr(LV, "KiwoomMarket", lambda: object())
    assert run(LV._run_phase(phase)) == 0
    assert f"{got['session'].open:%H:%M}" == ses_open
    assert got["reserved_path"] == LV.XL.STATE_FILE        # 12-08 실험 몫 현금을 실전 길에서 뺀다
    if slept is None:
        assert sleeps[:1] != [3600.0] and notes.msgs == []
    else:
        assert sleeps[0] == slept and "기다린다" in notes.msgs[0][1] and not notes.msgs[0][0]
        assert got["now"] == start + __import__("datetime").timedelta(seconds=slept)
    if phase == "trade":                                          # 매수는 그날 개장 + 5분 30초까지 기다린다
        assert clock["t"].time() == got["session"].buy_after       # 10:05:30 · 평소 09:05:30


def test_shift_wait_refuses_absurd_calendar():
    """★ 일부러 깨뜨리기 — 개장 12:00 오타면 3시간을 기다리지 않고 critical 문장(단계는 '시간대 밖'으로 멈춘다)."""
    ses = LV.MS.Session("2027-01-04", LV.dtime(12, 0), LV.dtime(15, 30))
    s, msg = LV.shift_wait(datetime(2027, 1, 4, 8, 50), ses, "trade")
    assert s == 0 and msg.startswith("⛔") and "오타" in msg


def test_trade_aborts_when_holdings_unknown(paths):
    _seed(paths[0])
    b = FakeBroker(allow_orders=False)

    async def none():
        return None
    b.holdings = none
    r = run(LV.phase_trade(b, Notes(), NOW, PRICES, *paths, dry_run=False))
    assert "abort" in r


def test_phase_exception_alerts_critically(monkeypatch):
    """★ 단계 중 예외는 조용히 끝나지 않는다 — critical 알림 + 종료코드 1."""
    notes = Notes()
    monkeypatch.setattr(LV, "_notify", notes)

    async def boom(phase):
        raise RuntimeError("FDR 조회 실패")
    monkeypatch.setattr(LV, "_run_phase", boom)
    assert run(LV._main("decide")) == 1
    assert notes.msgs and notes.msgs[0][0] is True and "FDR" in notes.msgs[0][1]


def test_dry_run_is_default():
    """★ 환경변수가 없으면 모의 — 실주문은 운용자가 명시적으로 켠다."""
    import os
    old = os.environ.pop("I3_DRY_RUN", None)
    try:
        assert LV._env_bool("I3_DRY_RUN", True) is True
    finally:
        if old is not None:
            os.environ["I3_DRY_RUN"] = old
