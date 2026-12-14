"""I3 입출금 보정 — 출금을 손실로, 입금을 수익으로 착각하지 않게 (2026-10-22, 개선 백로그 P1-①).

문제: I3 자산 = 예탁자산 − I3 외 보유분. 출금하면 자산이 줄어 **낙폭 예산이 손실로 보고 비중을 깎는다**.
입금·I3 외 종목 매도(SK이노베이션)도 수익처럼 보인다.

해법 — 좌수(units) 방식:
  성과 지수 = 실제 자산 ÷ 좌수.  입출금 F 가 있는 날: 지수 = (자산 − F) ÷ 어제 좌수, 좌수 = 자산 ÷ 지수.
  낙폭 예산은 **성과 지수**로 판단하고, 주문 수량은 실제 자산으로 정한다. 입출금이 없으면 지수 == 자산(기존과 같음).

입출금 찾기 — **자동**(운용자 요청 10-22 "입출금 기록도 자동으로"):
  기대 자산 = 어제 판단 때 구성(보유 수량·현금) + 그사이 매매(체결 기록 i3_fills 의 체결가·수수료) → 오늘 현재가로 평가.
  차이가 max(1만원, 자산의 0.3%) 이상이면:
    · 음수 → **출금**(자동 보정 + critical — 가짜 손실로 비중이 깎이는 위험한 쪽)
    · 양수 → **입금**(자동 보정 — 입금·I3 밖 종목 매도 대금). 단 KODEX200 분배금 지급 시기(2·5·8·11월 1~15일)에
      KODEX200 을 들고 있었고 차이가 그 평가액의 3% 이하이면 **분배금**으로 보고 성과로 둔다.
      **12-14 더함: 현금 자리 KODEX 머니마켓액티브(488770)** — 연 1회, 기준일 12-15(분배락 전 거래일) → 지급 12-17 무렵
      (2025: 12-17 · 1,498원). 12-15~12-24 에 최근 들고 있던 평가액의 6% 이하면 분배금. 고치기 전엔 이 돈을 '입금'으로 보아
      분배락일의 가격 하락(2026: 106,470 → 102,695)만 성과 지수에 남았다 — 가짜 손실 약 3% 가 낙폭 예산을 몇 달 깎을 뻔했다.
      지급일 전에 팔았어도 받을 권리는 남으므로, '들고 있던'은 오늘 구성과 최근 판단 때 구성(`held`) 중 큰 값.
  매매가 있었는데 체결가를 모르면(체결 조회 실패) 자동 감지를 건너뛴다.
  운용자 기록(`i3_live.py --phase flow --amount ±원`)은 덮어쓰기용으로 남는다(기록분은 먼저 뺀다).
"""
from __future__ import annotations

import math

FLOW_MIN_WON = 10_000.0
FLOW_MIN_PCT = 0.003
FEE_BPS = 3.0                    # 실제 수수료 0.030% — 10-23 거래내역 1,080원 ÷ 3,601,688원(운용자 11-30, `lab_cost_calib` A).
                                 # 11-30 전엔 1.5(가정 0.015%). 매매 반영 때 현금에서 뺀다(ETF 매도세 없음)
DIST_MONTHS = (2, 5, 8, 11)      # KODEX200 분배금 지급 달(기준일 1·4·7·10월 말 → 다음 달 초 지급)
DIST_MAX_DAY = 15
DIST_MAX_PCT = 0.03              # 분배금으로 볼 수 있는 상한(KODEX200 평가액 대비)
BASE_CODE = "069500"
CASH_CODE = "488770"             # I3 현금 자리 KODEX 머니마켓액티브(i3_core.CASH — 시험이 같은지 잠근다)
# 종목별 분배금 창 — (지급 달, 첫날, 끝날, 상한(그 종목 평가액 대비))
DIST_RULES: dict[str, tuple[tuple[int, ...], int, int, float]] = {
    BASE_CODE: (DIST_MONTHS, 1, DIST_MAX_DAY, DIST_MAX_PCT),
    # 머니마켓은 한 해 이자를 한 번에 준다 — 2026 은 약 3,800원/주(가격의 3.6%, 세후 약 3.1%)라 KODEX200 의 3% 로는 모자란다.
    # 끝날 12-24 = 기준일 + 2영업일 지급이 연휴·PC 꺼짐으로 밀려도 잡되, 연말 입금과 섞이는 날은 줄인다.
    CASH_CODE: ((12,), 15, 24, 0.06),
}
DIST_NAMES = {BASE_CODE: "KODEX200", CASH_CODE: "KODEX 머니마켓액티브"}
HELD_KEEP = 10                   # 최근 판단 몇 번의 보유 평가액을 기억하나(지급일 전에 판 경우 — 받을 권리는 기준일 보유)


def fee_won(amount: float, fee_bps: float = FEE_BPS) -> int:
    """주문 하나의 수수료(원) — 원 미만 절사. 10-23 실제 청구 1,080원 = floor(3,601,688 × 0.03%)
    (10원 미만 절사여도 같은 값이라 그 규칙은 아직 모른다 — 다음 매매 거래내역으로 확인)."""
    return math.floor(amount * fee_bps / 1e4 + 1e-9)


def in_dist_window(day: str, code: str = BASE_CODE) -> bool:
    months, d0, d1, _ = DIST_RULES[code]
    return int(day[5:7]) in months and d0 <= int(day[8:10]) <= d1


def dist_codes(day: str) -> list[str]:
    """오늘 분배금 창이 열린 종목."""
    return [c for c in DIST_RULES if day and in_dist_window(day, c)]


def held_values(snap: dict | None) -> dict[str, float]:
    """판단 때 구성의 종목별 평가액 — `held` 기록용."""
    if not snap:
        return {}
    return {c: q * snap["px"].get(c, 0.0) for c, q in snap["q"].items() if q > 0}


def apply_trades(prev: dict, trades: list[dict], fee_bps: float = FEE_BPS) -> dict | None:
    """어제 구성에 그사이 매매(체결 기록)를 반영한 구성. 체결가를 모르는 주문이 하나라도 있으면 None."""
    q, cash = dict(prev["q"]), float(prev["cash"])
    for t in trades:
        filled, px = t.get("fill_qty"), t.get("fill_price")
        if filled is None or (filled and not px):
            return None                                  # 체결 여부·가격 모름
        if not filled:
            continue                                     # 미체결 — 구성 변화 없음
        amt = filled * px
        fee = fee_won(amt, fee_bps)
        if t["side"] == "buy":
            q[t["code"]] = q.get(t["code"], 0.0) + filled
            cash -= amt + fee
        else:
            q[t["code"]] = q.get(t["code"], 0.0) - filled
            cash += amt - fee
    return {"q": q, "px": prev["px"], "cash": cash}


def snapshot(hold: list[dict], nav_real: float, codes: tuple[str, ...]) -> dict:
    """판단 시점 구성 — {q: {종목: 수량}, px: {종목: 현재가}, cash: 자산 − 평가액}."""
    q = {h["symbol"]: float(h["qty"]) for h in hold if h["symbol"] in codes}
    px = {h["symbol"]: float(h["cur"]) for h in hold if h["symbol"] in codes}
    return {"q": q, "px": px, "cash": nav_real - sum(q[c] * px[c] for c in q)}


def detect_flow(prev: dict | None, hold_now: list[dict], nav_real: float, traded_since: bool,
                declared: float = 0.0, trades: list[dict] | None = None,
                day: str = "", held: dict[str, float] | None = None) -> tuple[float, str, float]:
    """(반영할 입출금, 방식, 설명 안 된 차이).
    방식: none · declared · auto-withdrawal · auto-deposit · distribution · skip-trade.
    held = 최근 판단 때 종목별 평가액 중 가장 큰 값(분배금 받을 권리 — 지급일 전에 팔았어도)."""
    if prev is None:
        return declared, "declared" if declared else "none", 0.0
    base = apply_trades(prev, trades) if traded_since and trades else (None if traded_since else prev)
    if base is None:
        return declared, "skip-trade", 0.0
    cur = {h["symbol"]: float(h["cur"]) for h in hold_now}
    expected = base["cash"] + sum(q * cur.get(c, base["px"].get(c, 0.0)) for c, q in base["q"].items())
    resid = nav_real - expected - declared
    tol = max(FLOW_MIN_WON, FLOW_MIN_PCT * nav_real)
    if resid <= -tol:
        return declared + resid, "auto-withdrawal", resid
    if resid >= tol:
        for code in dist_codes(day):
            val = max(base["q"].get(code, 0.0) * cur.get(code, base["px"].get(code, 0.0)), (held or {}).get(code, 0.0))
            if val > 0 and resid <= DIST_RULES[code][3] * val:
                return declared, "distribution", resid
        return declared + resid, "auto-deposit", resid
    return declared, "declared" if declared else "none", resid


def apply_flow(prev_index: float | None, prev_units: float | None, nav_real: float, flow: float) -> tuple[float, float]:
    """(성과 지수, 좌수). 첫날은 좌수 1 · 지수 = 자산."""
    if prev_index is None or not prev_units:
        return nav_real, 1.0
    index = (nav_real - flow) / prev_units
    if index <= 0:
        raise ValueError(f"입출금 반영 뒤 지수가 0 이하 — 자산 {nav_real:,.0f} · 입출금 {flow:,.0f}")
    return index, nav_real / index
