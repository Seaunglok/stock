"""I3 실전 — 장 마감 후 '판단', 다음 날 장 시작 전 '매매' (2026-10-22 운용자 승인).

Windows 작업 스케줄러가 단발로 부른다(상주 데몬 아님 — hang·락 문제를 원천 제거):
    python scripts/i3_live.py --phase decide   # 평일 15:50 — 오늘 종가로 내일 목표 비중 결정
    python scripts/i3_live.py --phase trade    # 평일 08:50 — 동시호가에 매도, 09:00 체결 뒤 매수
    python scripts/i3_live.py --phase status   # 상태 보기

안전장치
--------
- **I3_DRY_RUN=true 가 기본**이다. 이 상태에선 주문 도구를 부르지 않고 계획만 기록·알림한다.
  며칠 모의로 돌려 계획이 맞는지 확인한 뒤 운용자가 false 로 바꾼다. I3_HALT=true 면 매매 단계 전체 정지.
- 판단은 **15:35 이후**에만 — 장중엔 오늘 일봉이 미완성(현재가)이다.
- 오늘 일봉이 없으면(휴장·데이터 미갱신) 판단하지 않는다. 키움 최근 일봉과 장기 이력(FDR)이 겹치는
  날 종가가 0.5% 넘게 다르면 판단을 멈추고 알린다.
- 계좌 조회 실패를 '보유 0' 으로 믿지 않는다(`_broker_holdings_checked` 가 None → 중단).
- 주문 응답 불명은 **재전송하지 않는다** — 매매 후 잔고 대조로 확인하고 알린다.
  success:true 라도 return_code≠0 이면 거부로 본다(8005 유령 사고와 같은 규칙).
- **매수는 지정가**(2026-10-22, 실주문 전환 직전 발견): 키움은 시장가 매수를 상한가 매수로 보고 증거금을
  상한가(+30%)로 잡는다 — 자산의 99% 를 시장가로 사면 '주문가능금액 부족' 거부. 그래서 매수는 **09:05:30 이후**
  (LP 호가 의무 시간) **현재가 +1% 지정가**(5원 올림, 즉시 체결)로, 수량은 **실제 주문가능금액** 안으로 줄인다. 현재가·주문가능금액을
  못 읽으면 사지 않고 알린다(추측 주문 금지). 매도는 시장가(증거금 무관, 08:50 동시호가).
- 하루 한 번: 같은 날 판단·매매는 다시 돌려도 중복되지 않는다(상태 파일 기록).
- **장 시간이 바뀌는 날**(수능 · 새해 첫 거래일 — 백로그 ⑲, 11-23): 시각은 `market_session` 이 일정 파일
  (`scripts/market_calendar.json` 의 open·close)에서 그날 개장·마감에 맞춰 다시 잰다 — 10:00 개장이면 08:50 예약 실행이
  09:50 까지 기다렸다 팔고 10:05:30 에 산다, 16:30 마감이면 15:50 판단 배치가 16:35 까지 기다린다. 평소 날은 옛 상수 그대로.
  일정 파일을 못 읽으면 평소 시간으로 보고 critical. 기다림이 2시간을 넘으면 오타로 보고 기다리지 않는다(critical).
- **대기 판단의 유효 기간은 평일 4일**(11-23, 전엔 달력 4일 — 12-30 판단이 01-04 에 버려졌다). 버릴 때는 state.w 를
  계좌가 실제로 든 목표(prev_w)로 되돌린다 — 새 목표로 남기면 다음 판단이 '유지'로 굳어 엔진과 계좌가 어긋났다.

운용 자금: 계좌 추정예탁자산 − I3 외 보유분(SK이노베이션 · 실험 몫 ETF) − 실험 몫 현금(`exp_ledger`, 12-08~) = I3 자산.
실험 몫(12-07 운용자 결정, `exp_live.py`)은 계좌의 10% 로 공격형 리그 멤버 하나를 실제로 따라 한다 — 그 현금은 계좌 현금에
섞이므로 장부 값을 빼야 I3 가 그 돈으로 사지 않고, 낙폭 예산이 실험 손익을 I3 것으로 보지 않는다. 장부를 못 읽으면 중단.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import sys
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from typing import Any, Protocol

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import exp_ledger as XL  # noqa: E402  — 실험 몫 현금(12-08) — I3 자산에서 뺀다
import heartbeat as HB  # noqa: E402
import i3_core as K  # noqa: E402
import i3_fills as FL  # noqa: E402
import i3_flows as F  # noqa: E402
import market_session as MS  # noqa: E402

DATA_DIR = _ROOT / "data" / "i3"
STATE_FILE = DATA_DIR / "state.json"
EVENTS_FILE = DATA_DIR / "events.jsonl"
LOG_DIR = _ROOT / "logs" / "i3"
# 아래 시각은 **평소 날**(09:00~15:30) 값 — 장 시간이 바뀐 날은 `market_session.Session` 이 개장·마감에서 다시 잰다
# (백로그 ⑲, 11-23 — 평소 날엔 같은 값임을 시험이 잠근다).
DECIDE_AFTER = dtime(15, 35)
TRADE_WINDOW = (dtime(8, 30), dtime(9, 20))
# 대기 판단의 유효 기간 — **평일 수**(11-23, 전엔 달력 4일). 연말연시(12-30 판단 → 01-04 매매, 달력 5일)·설(목 → 화)에
# 판단이 버려지고, 버려도 state.w 는 새 목표로 남아 다음 판단이 '유지'로 굳는 결함이 있었다(이탈 판단이면 낙폭 방어 상실).
MAX_PLAN_AGE_WEEKDAYS = 4
MAX_SHIFT_WAIT = timedelta(hours=2)   # 장 시간이 바뀐 날 예약 실행이 기다리는 한도 — 넘으면 일정 오타로 보고 기다리지 않는다
CONSISTENCY_TOL = 0.005
BUY_LIMIT_PCT = 0.01      # 매수 지정가 = 현재가 × 1.01 — 즉시 체결되면서 상한가 증거금을 피한다
# 매수 시각 — ETF 유동성공급자(LP)의 호가 의무가 없는 09:00~09:05 를 피한다(호가 공백 시 +1% 상한까지 밀릴 수
# 있다). 시가 체결 자체는 유지: lab_exec_timing(사전선언 c9534b4)에서 '다음 날 종가'(10시 이후의 끝점) −1.2%p,
# '당일 종가' −2.8%p 로 둘 다 비열위 미달 — 매도는 08:50 동시호가(=검증의 시가) 그대로.
BUY_AFTER = dtime(9, 5, 30)
# 매매 단계 시작 때 MCP(계좌 조회)가 응답할 때까지 기다리는 한도 — PC 가 08:20 부팅, 로그온 뒤 워치독이 MCP 를
# 띄운다(10-22 실측: 서버 기동 08:40). 로그온이 늦어도 매매를 건너뛰지 않게 30초 간격으로 이 시각까지 다시 본다.
BROKER_WAIT_UNTIL = dtime(9, 15)
BROKER_WAIT_EVERY = 30.0
PRICE_STEP = 5            # 지정가 올림 단위 — ETF 호가 1원(머니마켓)·5원(KODEX200) 어느 쪽에도 유효
FEE_BUF = 0.001           # 주문가능금액 대비 수수료·반올림 여유

log = logging.getLogger("i3")
_FLOW_ARGS: dict = {}            # --phase flow 인자(main 이 채운다)


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    return default if v is None or not v.strip() else v.strip().lower() in ("1", "true", "yes")


# ── 상태 (원자적 쓰기) ────────────────────────────────────────────────────────
def load_state(path: Path = STATE_FILE) -> dict:
    if not path.exists():
        bak = AIO.bak_of(path)
        if bak.exists():           # 11-18: 상태가 사라진 것을 '처음 실행'으로 믿지 않는다(성과 지수·예산 최고치·대기 판단)
            raise FileNotFoundError(f"{path.name} 없음 · {bak.name} 있음 — 빈 상태로 시작하지 않는다(.bak 확인 뒤 복구)")
        return {}
    txt = path.read_text(encoding="utf-8")
    d = json.loads(txt)        # 깨졌으면 예외 — 빈 상태로 덮어쓰지 않는다
    if not isinstance(d, dict):
        raise ValueError(f"{path} 형식 오류")
    return d


def save_state(st: dict, path: Path = STATE_FILE) -> None:
    """원자적 쓰기 + 직전 본 .bak(복사) — 11-18 전엔 state.json 을 .bak 으로 '옮긴' 뒤 교체해, 교체가 막히면 state.json 이
    없어지고 다음 load_state 가 {} 로 처음부터 시작했다(atomic_io 문서).
    실험 몫 장부 모양(funded 칸)은 거부 — 12-08 저녁 경로 없이 불러 I3 장부를 실험 몫 장부로 덮어쓴 사고(state.bak 으로 되돌림)."""
    if "funded" in st:
        raise ValueError("실험 몫 장부(funded 칸)를 I3 save_state 로 쓰려 함 — exp_ledger.save 를 쓴다")
    st["updated"] = datetime.now().isoformat(timespec="seconds")
    AIO.write_text(path, json.dumps(st, ensure_ascii=False, indent=2), keep_bak=True)


def log_event(event: str, payload: dict, path: Path = EVENTS_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "event": event,
                            "payload": payload}, ensure_ascii=False) + "\n")


# ── 외부 의존 (테스트에서 가짜로 바꾼다) ──────────────────────────────────────
class Market(Protocol):
    async def base_bars(self) -> dict[str, dict]: ...
    async def kospi_bars(self) -> dict[str, dict]: ...
    async def recent(self, code: str) -> dict[str, dict]: ...     # 키움 최근 일봉(날짜 포함)


class Broker(Protocol):
    async def holdings(self) -> list[dict] | None: ...
    async def equity(self) -> tuple[float, float]: ...
    async def price(self, code: str) -> float | None: ...                   # 현재가(장중)
    async def orderable(self, code: str, price: int) -> float | None: ...    # 매수 주문가능금액
    async def place(self, side: str, code: str, qty: int, price: int | None = None) -> Any: ...
    async def executions(self, day: str) -> Any: ...                        # 그날 체결내역 원응답(ka10076)


class Notifier(Protocol):
    async def __call__(self, msg: str, critical: bool = False) -> None: ...


# ── 판단 ─────────────────────────────────────────────────────────────────────
def sleeve_nav(equity: float, holdings: list[dict], reserved: float = 0.0) -> float:
    """I3 자산 = 추정예탁자산 − I3 가 아닌 보유분 평가액(현재가) − reserved(실험 몫 현금, `exp_ledger`)."""
    other = sum(h["qty"] * h["cur"] for h in holdings if h["symbol"] not in (K.BASE, K.CASH))
    return equity - other - reserved


async def _reserved(path: Path | None, notify: Notifier, phase: str, open_sell_ok_on: str | None = None) -> float | None:
    """실험 몫 현금 — path 가 None 이면 0(옛 길·시험). 장부를 못 읽거나 실험 몫 주문이 정산 전이면 None + critical
    (0 으로 믿지 않는다). open_sell_ok_on = 매매 단계의 오늘 — 같은 날 아침 실험 몫 매도는 정산 전이어도 된다(`exp_ledger`)."""
    if path is None:
        return 0.0
    try:
        return XL.reserved_cash(path, open_sell_ok_on)
    except Exception as e:
        await notify(f"⛔ [I3] 실험 몫 장부(data/exp/state.json)를 못 읽어 {phase} 중단 — {type(e).__name__}: {str(e)[:150]}",
                     critical=True)
        return None


def check_consistency(long_hist: dict[str, dict], recent: dict[str, dict], today: str,
                      tol: float = CONSISTENCY_TOL) -> str | None:
    """키움 최근 일봉과 장기 이력이 겹치는 날(오늘 제외 최근 20일) 종가 차이 — 문제면 설명 문자열."""
    common = sorted(d for d in recent if d in long_hist and d < today)[-20:]
    if len(common) < 5:
        return f"겹치는 날이 {len(common)}일뿐 — 데이터 출처 확인 필요"
    worst = max(abs(recent[d]["close"] / long_hist[d]["close"] - 1) for d in common)
    return f"종가 최대 차이 {worst:.2%} > {tol:.1%}" if worst > tol else None


STEP_FLAT = 0.0005     # 같은 비율로 본다(정수 호가 반올림은 ~0.01% 이내)
STEP_MAX = 0.05        # 이보다 큰 계단은 분배금이 아니다(분할 오반영·다른 종목 등) — 진단을 붙이지 않는다


def basis_step(long_hist: dict[str, dict], recent: dict[str, dict], today: str,
               tol: float = CONSISTENCY_TOL) -> str | None:
    """불일치가 **분배금 반영 시차** 모양이면 설명, 아니면 None — 판단 중단은 그대로, 알림에 원인 후보로만 붙인다(11-25).

    FDR·키움 수정주가는 분배락일에 그 앞 모든 날을 같은 비율로 다시 계산한다. 한쪽이 하루 늦으면 겹치는 날 중
    분배락일 **앞 날만** 같은 비율로 어긋난다(4월이 크다 — 키움 실측 KODEX200 2025-04 1.24%·2026-04 0.44%, 223190 3.24%·1.07%).
      · 앞 날 전부 ×q(같은 비율) · 뒤 날 ×1 → 그 날이 분배락일
      · 겹치는 날 전부 ×q → 분배락일이 오늘(겹치는 날은 오늘 제외)
    q 가 tol 이하·STEP_MAX 초과·비율이 흩어짐이면 None(다른 원인)."""
    common = sorted(d for d in recent if d in long_hist and d < today)[-20:]
    qs = [(d, recent[d]["close"] / long_hist[d]["close"]) for d in common
          if long_hist[d].get("close") and recent[d].get("close")]
    if len(qs) < 5:
        return None

    def flat(xs, at):
        return all(abs(x / at - 1) <= STEP_FLAT for x in xs)
    for k in range(1, len(qs) + 1):
        before, after = [q for _, q in qs[:k]], [q for _, q in qs[k:]]
        m = sorted(before)[len(before) // 2]
        if not (tol < abs(m - 1) <= STEP_MAX and flat(before, m) and flat(after, 1.0)):
            continue
        where = (f"{qs[k][0]} 앞 날만" if after else "겹치는 날 전부(분배락일이 오늘이면 이 모양)")
        return (f"분배금 반영 시차로 보임 — {where} 두 출처가 같은 비율 ×{m:.4f}({m - 1:+.2%}) 차이"
                f"(한 출처만 과거를 다시 계산). 보통 다음 날 풀린다 — 다음 날도 같으면 출처 확인")
    return None


def _cause(src: Any, *codes: str) -> str:
    """조회 실패 원인(KiwoomMarket·KiwoomBroker 의 errors) 한 줄 — 가짜 객체엔 없을 수 있다."""
    errs = getattr(src, "errors", None) or {}
    return " · ".join(f"{c} {errs[c]}" for c in codes if errs.get(c))[:300]


def missing_bar_reason(today: str, long_base: dict, long_kospi: dict, rb: dict, rk: dict) -> tuple[str, bool]:
    """키움에 오늘 일봉이 없을 때 — (사유, 긴급 여부). 휴장과 조회 실패를 가른다.

    11-09 사고: 키움 인증이 '8050 IP 미등록'으로 막혔는데, 키움 호출이 오류를 삼키고 빈 결과를 돌려줘 판단이 '휴장'으로
    보고 일반 알림만 냈다. 보유 중 이탈 신호가 나는 날이었다면 매도가 조용히 하루 늦었다.
      · 키움 응답이 통째로 비었다 → 조회 실패(휴장일에도 지난 일봉은 온다)          → 긴급
      · FDR 에는 오늘 일봉이 있는데 키움엔 없다 → 키움 미갱신                       → 긴급
      · 둘 다 없다 → 휴장(또는 두 출처 모두 지연)                                   → 일반 알림
    """
    if not rb or not rk:
        return "키움 조회 실패 — 최근 일봉 응답이 비었다(인증·IP·서버 확인 · 11-09 8050 사고와 같은 모양)", True
    if today in long_base or today in long_kospi:
        return "키움에 오늘 일봉이 없다 — FDR 에는 있다(키움 미갱신)", True
    return "오늘 일봉 없음(휴장·미갱신)", False


async def phase_decide(market: Market, broker: Broker, notify: Notifier, now: datetime,
                       state_path: Path = STATE_FILE, events_path: Path = EVENTS_FILE,
                       dry_run: bool = True, session: MS.Session | None = None,
                       upcoming: tuple[MS.Session, ...] | list = (), reserved_path: Path | None = None) -> dict:
    """session = 오늘 장 시간(None 이면 평소 09:00~15:30) · upcoming = 곧 올 장 시간 변경일(알림에 미리 적는다) ·
    reserved_path = 실험 몫 장부(실전은 `exp_ledger.STATE_FILE` — None 이면 빼지 않는다)."""
    today = now.strftime("%Y-%m-%d")
    ses = session or MS.Session(today)
    if now.time() < ses.decide_after:
        return {"skip": f"{ses.decide_after:%H:%M} 이전 — 오늘 일봉이 미완성"}
    long_base, long_kospi = await market.base_bars(), await market.kospi_bars()
    rb, rk = await market.recent(K.BASE), await market.recent("KOSPI")
    if today not in rb or today not in rk:
        why, critical = missing_bar_reason(today, long_base, long_kospi, rb, rk)
        cause = _cause(market, K.BASE, "KOSPI")
        if cause:
            why = f"{why} · 키움: {cause}"
        if critical:
            log_event("decide_abort", {"reason": why}, events_path)
            await notify(f"⛔ [I3] {today} 판단 중단 — {why}. 고친 뒤 scripts\\i3_decide.cmd 를 다시 돌리면 오늘 판단이 "
                         f"된다(내일 08:50 매매는 그 판단을 따른다)", critical=True)
            return {"abort": why}
        log_event("decide_skip", {"reason": why}, events_path)
        # 운용자(10-26): 조용히 건너뛰면 평일 데이터 지연을 모르고 지나간다 — 휴장일엔 정상이라 일반 알림
        await notify(f"ℹ️ [I3] {today} 판단 건너뜀 — 오늘 일봉이 없다. 휴장일이면 정상, 평일이면 데이터 미갱신 확인 "
                     f"필요(이 경우 내일 아침 매매도 없다)")
        return {"skip": "오늘 일봉 없음 — 휴장이거나 데이터 미갱신"}
    for name, lh, rc in (("KODEX200", long_base, rb), ("KOSPI", long_kospi, rk)):
        bad = check_consistency(lh, rc, today)
        if bad:
            hint = basis_step(lh, rc, today)
            if hint:
                bad = f"{bad} · {hint}"
            await notify(f"⛔ [I3] {name} 데이터 불일치로 판단 중단 — {bad}", critical=True)
            log_event("decide_abort", {"reason": f"{name} {bad}"}, events_path)
            return {"abort": f"{name} {bad}"}
    base = {**long_base, **rb}
    kospi = {**long_kospi, **rk}
    short = K.history_short(base, kospi)
    if short:
        log_event("decide_abort", {"reason": short}, events_path)
        await notify(f"⛔ [I3] {today} 판단 중단 — {short}", critical=True)
        return {"abort": short}
    arch_errs = getattr(market, "archive_errors", None)
    arch_errs = arch_errs() if callable(arch_errs) else {}
    if arch_errs:
        await notify("⚠️ [I3] 일봉 보관소를 못 붙였다 — FDR 이력만으로 판단(재생 시작일 앞 여유가 남은 동안은 결과 같음): "
                     + " · ".join(f"{k} {v}" for k, v in arch_errs.items()))
    hold = await broker.holdings()
    if hold is None:
        await notify("⛔ [I3] 계좌 조회 실패 — 판단 중단(보유 0 으로 믿지 않는다)", critical=True)
        return {"abort": "계좌 조회 실패"}
    eq, _cash = await broker.equity()
    if eq <= 0:
        await notify("⛔ [I3] 예탁자산 조회 실패 — 판단 중단", critical=True)
        return {"abort": "예탁자산 0"}
    reserved = await _reserved(reserved_path, notify, "판단")
    if reserved is None:
        return {"abort": "실험 몫 장부 읽기 실패"}
    nav = sleeve_nav(eq, hold, reserved)

    st = load_state(state_path)
    # 입출금 보정(P1-①, i3_flows): 낙폭 예산은 '성과 지수'(실제 자산 ÷ 좌수)로 본다 — 출금이 손실로 보이지 않게.
    acct = st.get("acct")
    if acct and acct["date"] < today:
        st["acct_prev"] = acct
    acct_base = acct if acct and acct["date"] < today else st.get("acct_prev")
    declared_rows = [f for f in st.get("flows_declared", []) if f.get("applied_on") in (None, today)]
    declared = sum(float(f["amount"]) for f in declared_rows)
    traded_since = bool(acct_base) and st.get("traded_on", "") > acct_base["date"]
    last_trade = st.get("last_trade") or {}
    trades = (last_trade.get("fills") if traded_since and last_trade.get("date", "") > acct_base["date"] else None)
    # 최근 판단 때 보유 평가액(분배금 받을 권리 — 지급일 전에 팔았어도, 12-14). 기록이 없으면 어제 구성에서 시작.
    held_hist = [h for h in st.get("held_hist", []) if h[0] < today]
    if not held_hist and acct_base:
        held_hist = [[acct_base["date"], F.held_values(acct_base["snap"])]]
    held: dict[str, float] = {}
    for _, vals in held_hist[-F.HELD_KEEP:]:
        for c, v in vals.items():
            held[c] = max(held.get(c, 0.0), float(v))
    flow, how, resid = F.detect_flow(acct_base["snap"] if acct_base else None, hold, nav, traded_since, declared,
                                     trades, today, held)
    idx, units = F.apply_flow(acct_base["index"] if acct_base else None,
                              acct_base["units"] if acct_base else None, nav, flow)
    for f in declared_rows:
        f["applied_on"] = today
    navs = [x for x in st.get("navs", []) if x[0] != today] + [[today, idx]]
    eng = K.engine_state(base, kospi, today)
    if eng.last_date != today:
        return {"abort": f"엔진 마지막 날짜 {eng.last_date} ≠ 오늘"}
    w, need, reason = K.decide(eng, [n for _, n in navs], st.get("w"))
    e = K.budget_exposure([n for _, n in navs])
    rec = {"date": today, "nav": round(nav), "engine_holding": eng.holding, "engine_changed": eng.changed_today,
           "exposure": round(e, 4), "w": round(w, 4), "trade": need, "reason": reason,
           "close": {K.BASE: base[today]["close"], K.CASH: (await market.recent(K.CASH)).get(today, {}).get("close")},
           "index": round(idx, 2), "units": round(units, 10),
           "flow": {"amount": round(flow), "how": how, "resid": round(resid)}}
    if reserved:
        rec["exp_cash"] = round(reserved)          # 실험 몫 현금(I3 자산에서 뺀 값) — 0 이면 옛 기록과 같게 적지 않는다
    st["navs"] = navs[-600:]
    st["acct"] = {"date": today, "snap": F.snapshot(hold, nav, (K.BASE, K.CASH)), "index": idx, "units": units}
    st["held_hist"] = (held_hist + [[today, {c: round(v) for c, v in F.held_values(st["acct"]["snap"]).items()}]])[-F.HELD_KEEP:]
    st["last_decision"] = rec
    if need:
        # prev_w = 계좌가 실제로 들고 있는 목표(마지막으로 **매매된** 판단의 w). 아직 매매 안 된 대기 판단을 덮어쓰면 그 대기
        # 판단의 prev_w 를 잇는다. 판단이 버려지면(phase_trade) state.w 를 이것으로 되돌려 다음 판단이 다시 정하게 한다.
        old = st.get("pending")
        prev_w = (old.get("prev_w") if old else st.get("w"))
        st["w"] = w
        st["pending"] = {"decided_on": today, "w": w, "reason": reason, "prev_w": prev_w}
    save_state(st, state_path)
    log_event("decide", rec, events_path)
    tag = "🧪 모의" if dry_run else "💰 실전"
    soon = " · ".join(f"{s.day[5:]} {s.label()}" + ("" if s.confirmed else "(거래소 공지 확인 필요)") for s in upcoming)
    await notify(f"[I3 {tag}] {today} 판단 — 엔진 {'보유' if eng.holding else '이탈'} · 낙폭예산 {e:.0%} → "
                 f"KODEX200 목표 {w:.0%} · {'내일 매매' if need else '매매 없음'} ({reason}) · I3 자산 {nav:,.0f}원"
                 + (f" · 🕙 장 시간 변경 예정: {soon} — 매매 단계가 개장 시각에 맞춰 기다린다" if soon else ""))
    if how == "auto-withdrawal":
        await notify(f"⚠️ [I3] 출금으로 보고 자동 보정 — 설명 안 되는 감소 {-resid:,.0f}원(매매 없는 날). "
                     f"낙폭 예산(성과 지수)은 영향 없음. 출금한 적이 없다면 HTS 로 확인 필요", critical=True)
    elif how == "auto-deposit":
        await notify(f"ℹ️ [I3] 입금으로 보고 자동 반영 — +{resid:,.0f}원(입금·I3 밖 종목 매도 대금). 성과 지수 영향 없음. "
                     f"분배금이었다면 알려 달라")
    elif how == "distribution":
        names = "·".join(F.DIST_NAMES.get(c, c) for c in F.dist_codes(today))
        await notify(f"ℹ️ [I3] {names} 분배금으로 보고 성과에 포함 — +{resid:,.0f}원 (입금이었다면 알려 달라)")
    return rec


def record_flow(amount: float, memo: str, now: datetime, state_path: Path = STATE_FILE) -> dict:
    """운용자 입출금 기록(+입금 / −출금) — 다음 판단 때 성과 지수에서 뺀다(i3_flows). 매매일에도 반영된다."""
    st = load_state(state_path)
    row = {"date": now.strftime("%Y-%m-%d"), "amount": float(amount), "memo": memo, "applied_on": None}
    st.setdefault("flows_declared", []).append(row)
    save_state(st, state_path)
    return row


# ── 매매 ─────────────────────────────────────────────────────────────────────
def limit_price(cur: float, pct: float = BUY_LIMIT_PCT, step: int = PRICE_STEP) -> int:
    """현재가 → 매수 지정가(step 단위 올림). 현재가보다 위라 즉시 체결된다."""
    return int(math.ceil(cur * (1 + pct) / step) * step)


def affordable(cash: float, limit: int, fee_buf: float = FEE_BUF) -> int:
    """주문가능금액으로 지정가에 살 수 있는 주식수(내림)."""
    return int(cash // (limit * (1 + fee_buf))) if cash > 0 and limit > 0 else 0


# 키움에 닿았는지 모르는 실패의 표지(12-10) — 키움 클라이언트 '주문 응답 불명'(통신 예외·5xx, 재전송 안 함) ·
# 옛 클라이언트 'API request failed after N attempts' · MCP 도메인의 'Unexpected error'.
_UNKNOWN_HINTS = ("응답 불명", "API request failed after", "Unexpected error")


def order_status(resp: Any) -> str:
    """'ok' | 'rejected' | 'unknown'. success:true 라도 return_code≠0 이면 거부
    (trend_kiwoom_io._order_accepted 와 같은 규칙 — 8005 유령 포지션 사고).
    12-10: success:false 중 키움에 닿았는지 모르는 실패(`_UNKNOWN_HINTS`)는 **불명** — 재전송하지 않고 잔고로 확인한다.
    전엔 전부 거부로 셌다(받았을지 모르는 주문을 '없음'으로). 보내기 전 점검 실패 · HTTP 4xx · 키움 return_code≠0 은 거부."""
    if isinstance(resp, dict) and resp.get("unknown"):
        return "unknown"
    if not isinstance(resp, dict):
        return "rejected"
    if resp.get("success") is False:
        err = str(resp.get("error") or "")
        return "unknown" if any(h in err for h in _UNKNOWN_HINTS) else "rejected"
    d = resp.get("data", resp)
    rc = d.get("return_code") if isinstance(d, dict) else None
    return "ok" if rc in (0, "0", None) else "rejected"


def order_reason(resp: Any) -> str:
    """주문 응답에서 사람이 읽을 사유(300자) — 키움 거부면 '[return_code] return_msg', MCP·통신 실패면 error, 정상이면 ''.
    12-10 실험 몫 종가 매수 거부 때 이 문구를 버려 원인을 못 찾았다 — 알림·장부에 같이 싣는다."""
    if not isinstance(resp, dict):
        return f"응답 모양 이상: {str(resp)[:160]}"
    if resp.get("success") is False or resp.get("unknown"):
        return str(resp.get("error") or "사유 없음")[:300]
    d = resp.get("data", resp)
    if isinstance(d, dict):
        rc = d.get("return_code")
        if rc not in (0, "0", None):
            return f"[{rc}] {d.get('return_msg') or ''}".strip()[:300]
    return ""


async def _alert_missed_window(notify: Notifier, state_path: Path, now: datetime, today: str,
                               window: tuple[dtime, dtime] = TRADE_WINDOW) -> None:
    """매매 시간대 **뒤**에 돈 매매 단계 — 대기 판단이 남아 있으면 놓친 것이다(11-19 평가).

    PC 가 09:20 뒤에 켜지면 `I3Trade`(StartWhenAvailable)가 늦게 돌아 여기로 온다. 전엔 조용히 건너뛰어, 이탈(매도)
    판단이 하루 늦어도 운용자가 몰랐다. 동작은 그대로(주문 안 함 · 판단 유지 → 다음 매매일 08:50, 오래되면 폐기) —
    알림만 더한다. 오늘 판단한 것(내일 몫) · 오늘 이미 매매함 · 상태 읽기 실패(15:50 판단이 같은 이유로 critical
    중단한다)는 알리지 않는다.
    """
    try:
        st = load_state(state_path)
    except Exception:
        return
    plan = st.get("pending")
    if not plan or st.get("traded_on") == today or str(plan.get("decided_on", "")) >= today:
        return
    await notify(f"🚨 [I3] {today} 매매 놓침 — 대기 판단({plan['decided_on']} · KODEX200 목표 {float(plan['w']):.0%})이 "
                 f"있는데 매매 단계가 {now:%H:%M} 에 돌았다(시간대 {window[0]:%H:%M}~{window[1]:%H:%M} 밖). "
                 f"주문 안 함 · 다음 매매일 08:50 에 다시 시도(판단 평일 {MAX_PLAN_AGE_WEEKDAYS}일 넘으면 폐기). "
                 f"급하면 직접 매매해도 다음 실행이 잔고 기준으로 맞춘다", critical=True)


async def phase_trade(broker: Broker, notify: Notifier, now: datetime, prices: dict[str, float],
                      state_path: Path = STATE_FILE, events_path: Path = EVENTS_FILE,
                      dry_run: bool = True, halt: bool = False, wait_after_open=None,
                      before_check=None, fills_path: Path | None = None,
                      session: MS.Session | None = None, reserved_path: Path | None = None) -> dict:
    """session = 오늘 장 시간(None 이면 평소) — 매매 시간대가 개장 시각을 따른다(10:00 개장이면 09:30~10:20) ·
    reserved_path = 실험 몫 장부(판단과 같다)."""
    today = now.strftime("%Y-%m-%d")
    window = (session or MS.Session(today)).trade_window
    in_window = window[0] <= now.time() <= window[1]
    # 아침 알림(운용자 10-26 "1번 2번 다"): 할 일이 없거나 정지 중이어도 예약 시간대엔 한 줄 — 수동 실행엔 울리지 않는다
    if halt:
        if in_window:
            await notify(f"⏸️ [I3] {today} 매매 정지 중(I3_HALT=true) — 주문 안 함. 다시 켜려면 .env 에서 false")
        return {"skip": "I3_HALT=true"}
    if not in_window:
        if now.time() > window[1]:
            await _alert_missed_window(notify, state_path, now, today, window)
        return {"skip": f"매매 시간대({window[0]:%H:%M}~{window[1]:%H:%M}) 밖"}
    st = load_state(state_path)
    plan = st.get("pending")
    if not plan:
        await notify(f"ℹ️ [I3] {today} 매매 없음 — 대기 중인 판단 없음(전날 판단이 '매매 없음'). 정상")
        return {"skip": "대기 중인 판단 없음"}
    if st.get("traded_on") == today:
        return {"skip": "오늘 이미 매매함"}
    age = MS.weekdays_between(plan["decided_on"], today) if plan["decided_on"] < today else 0
    if age > MAX_PLAN_AGE_WEEKDAYS or plan["decided_on"] >= today:
        # 버리면 state.w 도 '계좌가 실제로 든 목표'로 되돌린다 — 새 목표로 남기면 다음 판단이 '유지'로 굳는다(11-23 발견).
        # prev_w 가 없는 옛 대기 판단이면 None → 다음 판단이 '첫 판단'으로 다시 정한다(잔고 기준 주문이라 이미 맞으면 주문 없음).
        restored = plan.get("prev_w")
        st["w"] = restored
        await notify(f"⚠️ [I3] 판단({plan['decided_on']})이 오래됐거나(평일 {age}일 > {MAX_PLAN_AGE_WEEKDAYS}) 오늘 것 — "
                     f"매매 안 함 · 직전 비중을 {'모름(다음 판단이 다시 정함)' if restored is None else f'{restored:.0%}'}"
                     f"으로 되돌림 — 오늘 15:50 판단이 다시 정한다", critical=True)
        st.pop("pending", None)
        save_state(st, state_path)
        return {"skip": "오래된 판단"}
    hold = await broker.holdings()
    if hold is None:
        await notify("⛔ [I3] 계좌 조회 실패 — 매매 중단", critical=True)
        return {"abort": "계좌 조회 실패"}
    eq, _ = await broker.equity()
    reserved = await _reserved(reserved_path, notify, "매매", open_sell_ok_on=today)
    if reserved is None:
        return {"abort": "실험 몫 장부 읽기 실패"}
    nav = sleeve_nav(eq, hold, reserved)
    cur = {h["symbol"]: h["qty"] for h in hold if h["symbol"] in (K.BASE, K.CASH)}
    if any(prices.get(c, 0) <= 0 for c in (K.BASE, K.CASH)):
        await notify("⛔ [I3] 기준가 없음 — 매매 중단", critical=True)
        return {"abort": "기준가 없음"}
    tgt = K.target_shares(plan["w"], nav, prices)
    orders = K.order_plan(cur, tgt)
    rec = {"date": today, "w": plan["w"], "nav": round(nav), "current": cur, "target": tgt,
           "orders": orders, "dry_run": dry_run, "results": []}
    if dry_run or not orders:
        rec["note"] = "모의 — 주문 미전송" if dry_run else "주문 필요 없음"
    else:
        sells = [o for o in orders if o[0] == "sell"]
        buys = [o for o in orders if o[0] == "buy"]
        for side, code, qty in sells:                       # 시장가 — 08:50 동시호가, 09:00 체결
            rec["results"].append([side, code, qty, await broker.place(side, code, qty)])
        if buys and wait_after_open is not None:
            await wait_after_open()            # 매수는 09:00 체결 뒤 — 매도 대금 확보 + 현재가로 지정가
        rec["buys"] = {}
        for side, code, planned in buys:
            px = await broker.price(code)
            if not px or px <= 0:
                cause = _cause(broker, code)
                await notify(f"⛔ [I3] {code} 현재가 조회 실패 — 매수 안 함(추측 주문 금지)"
                             + (f" · 키움: {cause}" if cause else ""), critical=True)
                rec["buys"][code] = {"planned": planned, "skip": "현재가 없음"}
                continue
            lim = limit_price(px)
            cash = await broker.orderable(code, lim)
            if cash is None:
                cause = _cause(broker, code)
                await notify(f"⛔ [I3] {code} 주문가능금액 조회 실패 — 매수 안 함" + (f" · 키움: {cause}" if cause else ""),
                             critical=True)
                rec["buys"][code] = {"planned": planned, "cur": px, "limit": lim, "skip": "주문가능금액 없음"}
                continue
            qty = min(planned, affordable(cash, lim))
            rec["buys"][code] = {"planned": planned, "qty": qty, "cur": px, "limit": lim, "cash": round(cash)}
            if qty <= 0:
                await notify(f"⚠️ [I3] {code} 살 수 있는 수량 0 — 주문가능 {cash:,.0f}원 · 지정가 {lim:,}원",
                             critical=True)
                continue
            rec["results"].append([side, code, qty, await broker.place(side, code, qty, lim)])
        status = [(s, c, q, order_status(r)) for s, c, q, r in rec["results"]]
        why = {f"{s} {c}": order_reason(r) for s, c, q, r in rec["results"] if order_reason(r)}   # 12-10 — 사유를 남긴다
        if why:
            rec["reasons"] = why
        unknown = [x for x in status if x[3] == "unknown"]
        rejected = [x for x in status if x[3] == "rejected"]

        def _items(xs):
            return ", ".join(f"{s} {c} {q}주" + (f"({why[f'{s} {c}']})" if f"{s} {c}" in why else "") for s, c, q, _ in xs)
        if unknown:
            await notify(f"⚠️ [I3] 응답 불명 주문 {len(unknown)}건 — 재전송 안 함, 잔고로 확인 필요: " + _items(unknown),
                         critical=True)
        if rejected:
            await notify(f"⚠️ [I3] 거부된 주문 {len(rejected)}건: " + _items(rejected), critical=True)
        # 매매 후 잔고 대조 — 보낸 주문(거부 제외)이 다 체결됐으면 나올 보유와 비교. 재전송은 하지 않는다.
        expect = {c: cur.get(c, 0) for c in (K.BASE, K.CASH)}
        for s, c, q, stt in status:
            if stt != "rejected":
                expect[c] += q if s == "buy" else -q
        if before_check is not None:
            await before_check()
        after = await broker.holdings()
        if after is None:
            await notify("⚠️ [I3] 매매 후 잔고 조회 실패 — HTS 로 확인 필요", critical=True)
        else:
            got = {h["symbol"]: h["qty"] for h in after if h["symbol"] in (K.BASE, K.CASH)}
            diff = {c: (got.get(c, 0), q) for c, q in expect.items() if got.get(c, 0) != q}
            rec["after"] = got
            if diff:
                await notify("⚠️ [I3] 매매 후 잔고가 주문과 다름(미체결·부분체결, 재전송 안 함): "
                             + ", ".join(f"{c} 보유 {g} / 기대 {q}" for c, (g, q) in diff.items()),
                             critical=True)
        # 체결 기록(P1-②, i3_fills) — 실제 체결가 vs 주문 직전 현재가(매수)·판단 종가(매도). 비용 가정 실측용.
        # 조회가 실패해도 매매 결과엔 영향 없다(기록만 '파싱 실패'로 남긴다).
        sent = [(s, c, q, r) for s, c, q, r in rec["results"] if order_status(r) != "rejected"]
        if sent:
            try:
                raw = await broker.executions(today.replace("-", ""))
            except Exception as e:
                log.warning("[FILL] 체결내역 조회 실패: %s", e)
                raw = None
            since = now.strftime("%H%M%S")
            fills = []
            for s, c, q, _r in sent:
                parsed = FL.parse_fills(raw, c, "매수" if s == "buy" else "매도", since) if raw is not None else None
                if s == "buy":
                    b = rec["buys"].get(c, {})
                    fills.append(FL.fill_record(today, s, c, q, "지정가", b.get("limit"), b.get("cur"), parsed))
                else:
                    fills.append(FL.fill_record(today, s, c, q, "시장가", None, prices.get(c), parsed))
            rec["fills"] = fills
            fp = fills_path or state_path.parent / "fills.jsonl"
            fp.parent.mkdir(parents=True, exist_ok=True)
            with fp.open("a", encoding="utf-8") as f:
                for x in fills:
                    f.write(json.dumps(x, ensure_ascii=False) + "\n")
    st["traded_on"] = today
    st.pop("pending", None)
    st["last_trade"] = {k: v for k, v in rec.items() if k != "results"} | {
        "results": [[s, c, q, order_status(r)] for s, c, q, r in rec["results"]]}
    save_state(st, state_path)
    log_event("trade", st["last_trade"], events_path)
    tag = "🧪 모의" if dry_run else "💰 실전"
    if dry_run or not orders:
        lines = " · ".join(f"{'매도' if s == 'sell' else '매수'} {c} {q}주" for s, c, q in orders) or "주문 없음"
    else:
        lines = " · ".join(
            f"{'매도' if s == 'sell' else '매수'} {c} {q}주"
            + (f"(지정가 {rec['buys'][c]['limit']:,})" if s == "buy" else "(시장가)") + f" {order_status(r)}"
            + (f"({order_reason(r)[:80]})" if order_reason(r) else "")
            for s, c, q, r in rec["results"]) or "주문 없음"
    filled = [f"{x['code']} {x['fill_qty']}주 @{x['fill_price']:,.0f}"
              + (f"({x['slippage_bp']:+.1f}bp)" if x.get("slippage_bp") is not None else "")
              for x in rec.get("fills", []) if x.get("fill_price")]
    await notify(f"[I3 {tag}] {today} 매매 — 목표 KODEX200 {plan['w']:.0%} · {lines}"
                 + (f" · 체결 {', '.join(filled)}" if filled else ""))
    return rec


# ── 실제 연결 ────────────────────────────────────────────────────────────────
class KiwoomMarket:
    """장기 이력은 FDR(검증과 같은 출처), 최근·오늘 일봉은 키움(날짜 포함·당일 반영).
    키움 조회는 `kiwoom_read`(직접·오류를 담는다) — 실패하면 빈 dict 를 돌려주고 원인은 `errors[code]` 에 남긴다
    (11-12 리팩터링: 옛 MCP 길은 8050 을 삼켜 '빈 응답'만 남겼다)."""

    def __init__(self):
        self.errors: dict[str, str] = {}

    async def base_bars(self):
        """FDR 이 최근 3,000거래일만 주는 앞쪽은 일봉 보관소가 채운다(11-24 ⑮ — 재생 시작일 앞 이력을 지킨다)."""
        import strategy_lab as L
        return L.load_bars(K.BASE, "2014-01-01", (datetime.now()).strftime("%Y-%m-%d"), archive=True)

    async def kospi_bars(self):
        import strategy_lab as L
        return L.load_bars("^KS11", "1996-01-01", (datetime.now()).strftime("%Y-%m-%d"), archive=True)

    def archive_errors(self) -> dict[str, str]:
        """이번 실행에서 보관 이력을 붙이지 못한 종목 → 이유(판단 알림에 붙는다)."""
        import bar_archive as BA
        return {k: v for k, v in BA.ERRORS.items() if k in (K.BASE, "IDX_KS11")}

    async def recent(self, code: str):
        """키움 최근 150 일봉 — 고가·저가도 담는다(리그 변동성돌파가 같은 함수를 쓴다 — 판단은 시가·종가만 본다)."""
        import kiwoom_read as KR
        bars, r = await KR.daily_bars(code, datetime.now().strftime("%Y%m%d"))
        if not r.ok:
            self.errors[code] = r.why()
        return bars


class KiwoomBroker:
    """계좌 평가·주문은 MCP(검증된 길), 현재가·주문가능금액은 `kiwoom_read` — 실패 원인은 `errors[code]`."""

    def __init__(self):
        self.errors: dict[str, str] = {}

    async def holdings(self):
        from trend_kiwoom_io import _broker_holdings_checked
        return await _broker_holdings_checked()

    async def equity(self):
        from trend_kiwoom_io import _account_equity
        return await _account_equity()

    async def price(self, code):
        import kiwoom_read as KR
        px, r = await KR.current_price(code)
        if px is None:
            self.errors[code] = r.why() if not r.ok else "현재가 0"
        return px

    async def orderable(self, code, price):
        """kt00010 증거금 100% 주문가능금액(판 돈 포함 — `kiwoom_read.parse_orderable`, 12-09). 이상하면 None — 0 으로 믿지 않는다."""
        import kiwoom_read as KR
        cash, r = await KR.orderable_amount(code, price)
        if cash is None:
            self.errors[code] = r.why()
        return cash

    async def place(self, side, code, qty, price=None):
        """주문 1회 — price 가 있으면 지정가(01), 없으면 시장가(03). **재전송하지 않는다**: 예외·타임아웃은
        접수 여부 불명({"unknown": True})으로 돌려 잔고 대조에 맡긴다(trend_kiwoom_io._place 와 같은 원칙)."""
        from src.claude_agents.base.mcp_client import MCPManager
        from ops_base import ACCOUNT_NO, TRADING_URL
        tool = "place_buy_order" if side == "buy" else "place_sell_order"
        args = {"stock_code": code, "quantity": qty, "price": price,
                "order_type": "01" if price else "03", "account_no": ACCOUNT_NO}
        try:
            async with MCPManager({"trading-domain": TRADING_URL}) as mcp:
                raw = await asyncio.wait_for(mcp.call_tool(tool, args), timeout=10.0)
            resp = json.loads(raw) if isinstance(raw, str) else raw
        except Exception as e:
            log.error("[ORDER] %s %s %d주 응답 불명(재전송 안 함): %s", side, code, qty, e)
            return {"success": False, "unknown": True, "error": f"주문 응답 불명: {type(e).__name__}: {e}"}
        stt = order_status(resp)
        if stt != "ok":           # 12-10 — 거부·불명 사유를 버리지 않는다(부르는 쪽도 알림·장부에 싣는다)
            log.warning("[ORDER] %s %s %d주%s → %s: %s", side, code, qty, f" @{price:,}" if price else "", stt,
                        order_reason(resp))
        return resp

    async def executions(self, day):
        """그날 체결내역 원응답(ka10076) — 체결가 기록용. 실패는 호출자가 '파싱 실패'로 남긴다."""
        from src.claude_agents.base.mcp_client import MCPManager
        from ops_base import ACCOUNT_NO, TRADING_URL
        async with MCPManager({"trading-domain": TRADING_URL}) as mcp:
            return await asyncio.wait_for(mcp.call_tool("get_order_executions",
                                                        {"account_no": ACCOUNT_NO, "start_date": day,
                                                         "end_date": day}), timeout=10.0)


async def _notify(msg: str, critical: bool = False) -> None:
    from ops_base import notify
    await notify(msg, critical=critical)


def _setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    h = logging.FileHandler(LOG_DIR / "i3_live.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)
    kr = logging.getLogger("kiwoom_read")              # 키움 조회 실패 원인도 같은 로그에(11-12 리팩터링)
    kr.addHandler(h)
    kr.setLevel(logging.INFO)


async def wait_broker_ready(broker: Broker, deadline: datetime, sleep=asyncio.sleep, clock=datetime.now,
                            every: float = BROKER_WAIT_EVERY) -> bool:
    """계좌 조회가 될 때까지(None 이 아닐 때까지) every 초 간격으로 deadline 까지 기다린다. 못 되면 False —
    그 뒤 phase_trade 가 '계좌 조회 실패 — 매매 중단' critical 로 멈춘다(추측으로 주문하지 않는다)."""
    while True:
        try:
            if await broker.holdings() is not None:
                return True
        except Exception as e:
            log.warning("[TRADE] 계좌 조회 대기 중 예외: %s", e)
        if clock() >= deadline:
            return False
        log.info("[TRADE] MCP/계좌 조회 아직 안 됨 — %.0f초 뒤 다시(한도 %s)", every, deadline.strftime("%H:%M"))
        await sleep(every)


async def _main(phase: str) -> int:
    if phase == "status":
        print(json.dumps(load_state(), ensure_ascii=False, indent=2))
        return 0
    if phase == "flow":
        if _FLOW_ARGS.get("amount") is None:
            print("사용법: python scripts/i3_live.py --phase flow --amount <+입금|-출금 원> [--memo 메모]")
            return 2
        row = record_flow(_FLOW_ARGS["amount"], _FLOW_ARGS.get("memo", ""), datetime.now())
        print(json.dumps({"기록": row, "안내": "다음 판단(15:50) 때 성과 지수에서 뺀다"}, ensure_ascii=False))
        return 0
    # 무소식 감시(㉑): 단계 시작 = 살아 있음 신호 — PC 밖 서비스가 시각까지 못 받으면 휴대폰 경보. 기다리지 않는다
    beat = HB.ping(phase)
    try:
        return await _run_phase(phase)
    except Exception as e:                      # 조용히 끝나면 '판단 없음'을 아무도 모른다
        log.exception("[%s] 예외", phase)
        await _notify(f"⛔ [I3] {phase} 단계 예외 — {type(e).__name__}: {str(e)[:150]}", critical=True)
        if beat:
            await asyncio.to_thread(beat.join, HB.TIMEOUT * HB.TRIES)   # 시작 신호 뒤에 /fail 이 가야 한다
        await asyncio.to_thread(HB.ping_now, phase, True)
        return 1
    finally:
        if beat:
            await asyncio.to_thread(beat.join, HB.TIMEOUT * HB.TRIES)


def session_today(day: str, path: Path | None = None) -> tuple[MS.Session, list[MS.Session], str | None]:
    """(오늘 장 시간, 곧 올 변경일, 오류). 일정 파일이 깨졌으면 평소 장 시간 + 오류 — 부르는 쪽이 critical 로 알린다."""
    try:
        p = path or MS.CALENDAR_FILE
        return MS.session_for(day, p), MS.upcoming(day, path=p), None
    except Exception as e:
        return MS.Session(day), [], f"{type(e).__name__}: {str(e)[:120]}"


def shift_wait(now: datetime, ses: MS.Session, phase: str) -> tuple[float, str | None]:
    """장 시간이 바뀐 날, 평소 시각에 돈 예약 실행이 기다릴 초와 알릴 문장. 평소 날·수동 실행(평소 시각 전)은 0.
    기다림이 MAX_SHIFT_WAIT 를 넘으면 0 + critical 문장(일정 오타로 보고 기다리지 않는다 — 단계가 '시간대 밖'으로 멈춘다)."""
    if not ses.shifted:
        return 0.0, None
    normal, target = ((DECIDE_AFTER, ses.decide_after) if phase == "decide" else (TRADE_WINDOW[0], ses.sell_at))
    if now.time() < normal or now.time() >= target:
        return 0.0, None
    secs = MS.wait_seconds(now, target, MAX_SHIFT_WAIT)
    if secs is None:
        return 0.0, (f"⛔ [I3] 오늘 장 {ses.label()} — {phase} 단계가 {target:%H:%M} 까지 {MAX_SHIFT_WAIT} 넘게 기다려야 한다. "
                     f"일정 파일(scripts/market_calendar.json) 오타로 보고 기다리지 않는다 — 확인 필요")
    what = "판단" if phase == "decide" else "매매(매도 동시호가)"
    return secs, (f"🕙 [I3] 오늘 장 {ses.label()}{'' if ses.confirmed else '(거래소 공지 확인 필요)'} — "
                  f"{what}을 {target:%H:%M} 까지 기다린다")


async def _run_phase(phase: str) -> int:
    dry = _env_bool("I3_DRY_RUN", True)
    halt = _env_bool("I3_HALT", False)
    now = datetime.now()
    ses, soon, cal_err = session_today(now.strftime("%Y-%m-%d"))
    if cal_err:
        await _notify(f"⚠️ [I3] 일정 파일을 못 읽어 평소 장 시간(09:00~15:30)으로 본다 — {cal_err}", critical=True)
    secs, msg = shift_wait(now, ses, phase)
    if msg:
        await _notify(msg, critical=msg.startswith("⛔"))
    if secs > 0:
        log.info("[%s] 오늘 장 %s — %.0f초 기다린다", phase, ses.label(), secs)
        await asyncio.sleep(secs)
        now = datetime.now()
    if phase == "decide":
        res = await phase_decide(KiwoomMarket(), KiwoomBroker(), _notify, now, dry_run=dry, session=ses,
                                 upcoming=soon, reserved_path=XL.STATE_FILE)
    else:
        st = load_state()
        close = (st.get("last_decision") or {}).get("close") or {}
        prices = {c: float(close.get(c) or 0) for c in (K.BASE, K.CASH)}

        async def wait_until(t: dtime):
            secs = (datetime.combine(now.date(), t) - datetime.now()).total_seconds()
            if secs > 0:
                await asyncio.sleep(secs)

        async def wait_buy():
            await wait_until(ses.buy_after)     # 매도 대금 확보 + LP 호가 의무 시간에 현재가로 지정가(평소 09:05:30)

        async def settle():
            await wait_until(ses.settle_at)     # 동시호가 매도는 개장에 체결 — 그 전엔 대조하지 않는다(평소 09:00:30)
            await asyncio.sleep(15)

        broker = KiwoomBroker()
        win = ses.trade_window
        if not halt and st.get("pending") and st.get("traded_on") != now.strftime("%Y-%m-%d") \
                and win[0] <= now.time() <= win[1]:
            await wait_broker_ready(broker, datetime.combine(now.date(), ses.broker_wait_until))
        res = await phase_trade(broker, _notify, now, prices, dry_run=dry, halt=halt,
                                wait_after_open=wait_buy, before_check=settle, session=ses,
                                reserved_path=XL.STATE_FILE)
    log.info("[%s] %s", phase, json.dumps(res, ensure_ascii=False, default=str)[:500])
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["decide", "trade", "status", "flow"])
    ap.add_argument("--amount", type=float, help="flow: +입금 / -출금 (원)")
    ap.add_argument("--memo", default="", help="flow: 메모")
    args = ap.parse_args()
    _FLOW_ARGS.update(amount=args.amount, memo=args.memo)
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    _setup_logging()
    return asyncio.run(_main(args.phase))


if __name__ == "__main__":
    raise SystemExit(main())
