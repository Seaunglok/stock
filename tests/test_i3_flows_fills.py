"""입출금 보정(i3_flows)·체결 기록(i3_fills) — 출금이 손실로 보이지 않는지, 체결가를 바르게 읽는지."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import i3_core as K  # noqa: E402
import i3_fills as FL  # noqa: E402
import i3_flows as F  # noqa: E402

CODES = (K.BASE, K.CASH)


def _hold(q_base, p_base, q_cash, p_cash):
    out = []
    if q_base:
        out.append({"symbol": K.BASE, "qty": q_base, "cur": p_base})
    if q_cash:
        out.append({"symbol": K.CASH, "qty": q_cash, "cur": p_cash})
    return out


def test_no_flow_keeps_index_equal_to_nav():
    snap = F.snapshot(_hold(0, 0, 34, 105_900), 3_647_500, CODES)
    flow, how, _ = F.detect_flow(snap, _hold(0, 0, 34, 105_910), 3_647_840, traded_since=False)
    assert how == "none" and flow == 0
    idx, units = F.apply_flow(3_647_500, 1.0, 3_647_840, flow)
    assert idx == 3_647_840 and units == 1.0


def test_withdrawal_is_detected_and_not_seen_as_loss():
    """★ 일부러 깨뜨리기 — 50만원 출금(매매 없는 날): 자동 보정, 성과 지수는 시장 움직임만큼만 변한다."""
    snap = F.snapshot(_hold(0, 0, 34, 105_900), 3_647_500, CODES)
    nav_after = 3_647_500 + 34 * 10 - 500_000                      # 머니마켓 +10원, 50만원 출금
    flow, how, resid = F.detect_flow(snap, _hold(0, 0, 34, 105_910), nav_after, traded_since=False)
    assert how == "auto-withdrawal" and flow == pytest.approx(-500_000)
    idx, units = F.apply_flow(3_647_500, 1.0, nav_after, flow)
    assert idx == pytest.approx(3_647_840) and units < 1.0          # 지수는 출금과 무관
    assert K.budget_exposure([3_647_500, idx]) == 1.0                # 예산이 비중을 깎지 않는다


def test_gain_is_auto_deposit_unless_it_looks_like_a_distribution():
    """입금·SK이노 매도 대금 → 자동 입금. KODEX200 분배금 지급기(2·5·8·11월 초)에 평가액 3% 이하면 분배금(성과)."""
    snap = F.snapshot(_hold(40, 90_000, 0, 0), 3_640_000, CODES)
    flow, how, resid = F.detect_flow(snap, _hold(40, 90_000, 0, 0), 3_640_000 + 142_200, False, day="2026-10-27")
    assert how == "auto-deposit" and flow == pytest.approx(142_200)
    flow, how, _ = F.detect_flow(snap, _hold(40, 90_000, 0, 0), 3_640_000 + 50_000, False, day="2027-05-04")
    assert how == "distribution" and flow == 0                      # 5월 초 · 360만원의 1.4% → 분배금
    flow, how, _ = F.detect_flow(snap, _hold(40, 90_000, 0, 0), 3_640_000 + 500_000, False, day="2027-05-04")
    assert how == "auto-deposit"                                     # 3% 넘으면 분배금이 아니다
    flow, how, _ = F.detect_flow(snap, _hold(40, 90_000, 0, 0), 3_640_000 + 142_200, False, declared=142_200)
    assert how == "declared" and flow == 142_200                    # 운용자 기록이 있으면 그것만


def test_money_market_distribution_window_and_cap():
    """12-14 — 현금 자리 488770 연 1회 분배(기준일 12-15 → 지급 12-17 무렵): 12-15~12-24 · 평가액의 6% 이하면 분배금."""
    assert F.CASH_CODE == K.CASH and F.BASE_CODE == K.BASE
    snap = F.snapshot(_hold(0, 0, 30, 102_695), 30 * 102_695 + 104_716, CODES)
    now = _hold(0, 0, 30, 102_700)
    nav = 30 * 102_700 + 104_716
    flow, how, resid = F.detect_flow(snap, now, nav + 96_500, False, day="2026-12-17")
    assert how == "distribution" and flow == 0 and resid == pytest.approx(96_500)        # 평가액의 3.1% — KODEX200 의 3% 로는 못 잡는다
    assert 96_500 > F.DIST_MAX_PCT * 30 * 102_700
    for day in ("2026-12-14", "2026-12-25", "2026-11-17", "2027-01-05"):
        assert F.detect_flow(snap, now, nav + 96_500, False, day=day)[1] == "auto-deposit", day
    assert F.detect_flow(snap, now, nav + 200_000, False, day="2026-12-17")[1] == "auto-deposit"   # 6.5% — 분배금이 아니다
    assert F.dist_codes("2026-12-17") == [K.CASH] and F.dist_codes("2027-05-04") == [K.BASE] and F.dist_codes("2026-12-10") == []
    # KODEX200 창은 그대로 — 머니마켓만 들고 있는 5월 초 입금은 입금
    assert F.detect_flow(snap, now, nav + 50_000, False, day="2027-05-04")[1] == "auto-deposit"


def test_money_market_distribution_after_selling_uses_recent_holding():
    """지급일 전에 다 팔았어도 받을 권리는 남는다 — 오늘 구성엔 없고 최근 판단 때 보유(held)로 잡는다."""
    snap = F.snapshot(_hold(0, 0, 30, 102_695), 30 * 102_695 + 104_716, CODES)
    trades = [{"side": "sell", "code": K.CASH, "fill_qty": 30, "fill_price": 102_700.0},
              {"side": "buy", "code": K.BASE, "fill_qty": 35, "fill_price": 89_000.0}]
    after = F.apply_trades(snap, trades)
    hold_now = _hold(35, 89_000, 0, 0)
    nav = after["cash"] + 35 * 89_000 + 96_500
    assert F.detect_flow(snap, hold_now, nav, True, trades=trades, day="2026-12-17")[1] == "auto-deposit"
    held = F.held_values(snap)
    assert held == {K.CASH: 30 * 102_695}
    assert F.detect_flow(snap, hold_now, nav, True, trades=trades, day="2026-12-17", held=held)[1] == "distribution"


def test_trade_day_uses_fills_to_detect_flows():
    """★ 매매가 있던 날도 체결 기록으로 계산 — 머니마켓 34주 팔고 KODEX200 40주 산 날 30만원 출금을 잡는다."""
    snap = F.snapshot(_hold(0, 0, 34, 105_900), 3_647_500, CODES)
    trades = [{"side": "sell", "code": K.CASH, "fill_qty": 34, "fill_price": 105_910.0},
              {"side": "buy", "code": K.BASE, "fill_qty": 40, "fill_price": 89_000.0}]
    after = F.apply_trades(snap, trades)
    hold_now = _hold(40, 89_500, 0, 0)
    nav_ok = after["cash"] + 40 * 89_500
    flow, how, _ = F.detect_flow(snap, hold_now, nav_ok, traded_since=True, trades=trades, day="2026-10-27")
    assert how == "none" and flow == 0                               # 매매만 있었다 — 입출금 없음
    flow, how, _ = F.detect_flow(snap, hold_now, nav_ok - 300_000, True, trades=trades, day="2026-10-27")
    assert how == "auto-withdrawal" and flow == pytest.approx(-300_000)


def test_trade_day_without_fills_skips_auto_detection_but_applies_declared():
    snap = F.snapshot(_hold(0, 0, 34, 105_900), 3_647_500, CODES)
    flow, how, _ = F.detect_flow(snap, _hold(39, 90_000, 0, 0), 3_100_000, traded_since=True, declared=-500_000)
    assert how == "skip-trade" and flow == -500_000
    unknown = [{"side": "buy", "code": K.BASE, "fill_qty": None, "fill_price": None}]
    _, how, _ = F.detect_flow(snap, _hold(39, 90_000, 0, 0), 3_100_000, True, trades=unknown)
    assert how == "skip-trade"                                       # 체결가를 모르면 추측하지 않는다


def test_small_noise_is_ignored_and_first_day():
    snap = F.snapshot(_hold(0, 0, 34, 105_900), 3_647_500, CODES)
    _, how, _ = F.detect_flow(snap, _hold(0, 0, 34, 105_900), 3_647_500 - 5_000, traded_since=False)
    assert how == "none"                                             # 5천원 < 1만원 한도
    assert F.apply_flow(None, None, 3_647_500, 0) == (3_647_500, 1.0)
    with pytest.raises(ValueError):
        F.apply_flow(100.0, 1.0, 50.0, 60.0)


PAYLOAD = {"success": True, "data": {"return_code": 0, "cntr": [
    {"stk_cd": "A488770", "io_tp_nm": "+매수", "ord_stt": "체결", "ord_tm": "090540", "ord_qty": "34",
     "cntr_qty": "34", "cntr_pric": "105912"},
    {"stk_cd": "A488770", "io_tp_nm": "+매수", "ord_stt": "취소", "ord_tm": "111500", "ord_qty": "1",
     "cntr_qty": "0", "cntr_pric": "0"},                            # 오늘 낮 시험 주문(취소) — 빼야 한다
    {"stk_cd": "A069500", "io_tp_nm": "-매도", "ord_stt": "체결", "ord_tm": "085000", "ord_qty": "10",
     "cntr_qty": "10", "cntr_pric": "88500"},
]}}


def test_parse_fills_buy_and_sell():
    assert FL.parse_fills(PAYLOAD, "488770", "매수", "085000") == (34, 34, 105912.0)
    assert FL.parse_fills(PAYLOAD, "069500", "매도", "084500") == (10, 10, 88500.0)
    assert FL.parse_fills({"success": False}, "488770", "매수") is None


def test_trend_io_sell_parser_delegates_with_same_rules():
    """trend_kiwoom_io._parse_sell_orders(= i3_fills.parse_fills 매도) — 보관한 test_unknown_sell 의 파서 검사를 옮겨 왔다.
    부호 붙은 숫자·종목코드 앞 'A'·취소/거부 제외·시각 이후만·오류 응답은 None(8050 을 '주문 없음'으로 읽지 않는다)."""
    import json
    import trend_kiwoom_io as IO

    def row(sym="000001", side="-매도", oq="3", cq="3", px="94", tm="152100", stt="체결"):
        return {"stk_cd": sym, "io_tp_nm": side, "ord_qty": oq, "cntr_qty": cq, "cntr_pric": px,
                "ord_stt": stt, "ord_tm": tm}

    def execs(*rows):
        return json.dumps({"success": True, "data": {"cntr": list(rows), "return_code": 0}}, ensure_ascii=False)
    got = IO._parse_sell_orders(execs(row(sym="A000001", oq="+3", cq="2", px="-94", tm="152032"),
                                      row(oq="1", cq="1", px="96", tm="152040"),
                                      row(side="-매도취소", tm="152050"), row(stt="거부", tm="152055"),
                                      row(tm="151000")), "000001", "152000")
    assert got[0] == 4 and got[1] == 3 and got[2] == pytest.approx((2 * 94 + 1 * 96) / 3)
    assert IO._parse_sell_orders("not json", "000001") is None
    bad_rc = json.dumps({"success": True, "data": {"cntr": [], "return_code": 3, "return_msg": "8050"}})
    assert IO._parse_sell_orders(bad_rc, "000001") is None


def test_fill_record_slippage_sign():
    r = FL.fill_record("2026-10-23", "buy", "488770", 34, "지정가", 106_965, 105_905, (34, 34, 105_912.0))
    assert r["fill_price"] == 105_912.0 and r["slippage_bp"] == pytest.approx((105_912 / 105_905 - 1) * 1e4, abs=0.01)
    s = FL.fill_record("2026-10-23", "sell", "069500", 10, "시장가", None, 88_600, (10, 10, 88_500.0))
    assert s["slippage_bp"] > 0                                      # 기준보다 싸게 팔면 비용 +
