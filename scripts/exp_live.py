"""실험 몫 — 계좌의 10% 로 공격형 리그 멤버 하나를 실제로 따라 한다 (2026-12-08 구현, 12-07 운용자 결정).

운용자 12-07 밤: "결정이 너무 느린거 아냐?" · "버핏옹도 계속 거래를 하면서 배워간 거 같은데… 계획만 3달 6달 걸리는 거는
아니라고 생각해" → "금액 10%, 손실 한도 −15%, 후보는 A(LLM-N2)로 진행해줘". 11-10 '공격형 실계좌 투입 안 함'을 뒤집는다.
판정(120거래일)을 기다리는 대신 **몫 크기와 손실 한도로 위험을 묶고** 실제 체결로 배운다. 그림자 LLM-N2 는 그대로 기록된다
(실계좌와 나란히 — 차이가 곧 실행 비용이다).

규칙 (바꾸려면 운용자 결정)
  따라 할 것  공격형 리그 LLM-N2(`lab_llm_fwd` 12-03 선언) 그대로 — Claude N2 판단(+1/−1) → 다음 날 시가 진입, 5거래일 보유,
             청산 판단일에 같은 방향이면 이어서·반대면 바꿔 탄다. 판정 함수 `lab_llm_fwd.plan` 을 **import** 한다(다시 구현 금지 —
             시험이 그림자 `lab_llm_fwd.run` 의 보유와 날마다 같음을 잠근다).
  종목       롱 TIGER 200(102110 — 그림자는 069500 이지만 I3 와 계좌에서 섞이지 않게 같은 지수의 다른 ETF) ·
             인버스 KODEX 인버스(114800, 그림자와 같다).
  몫         I3 자산의 10%(12-08 판단 I3 자산 3,663,450원 → 366,000원). 자금은 I3 현금 자리(488770)를 정수 주식만큼 팔아
             마련하고 I3 장부에 출금으로 적는다(`i3_live.record_flow` — 낙폭 예산이 손실로 보지 않게). 그 뒤 I3 자산 =
             예탁 − 다른 보유 − 실험 몫 현금(`exp_ledger`). 몫을 마련하는 488770 매도 수수료는 실험 몫이 낸다.
  손실 한도   몫 평가(장부 현금 + 보유 × 종가)가 넣은 돈의 85% 이하 → 다음 매매일 아침 전부 팔고 멈춘다(critical).
             다시 시작·몫 돌려주기(`--phase fund --amount -원`)는 운용자만.
  매매       I3 와 같은 방식 — 매도 08:50 동시호가 시장가 · 매수 09:05:30 이후 현재가 +1% 지정가, 수량 = 몫 현금 안 정수.
             사는 날 = 갈아타는 날·몫을 넣은 날뿐(같은 방향을 이어 갈 땐 남은 현금으로 더 사지 않는다 — 그림자와 같다).
             I3 매매 단계 뒤에 돈다(`i3_trade.cmd`) — I3 가 매매하는 날은 매도가 장중(~09:06)이 된다(드물다).
  돌아보기    석 달마다(첫 번째 2027-03) 결과로 몫 조정 — 운용자.

단계
  --phase fund --amount +원  몫 넣기 예약 — 다음 매매 단계가 488770 을 팔아 마련(대기 판단이 있어야 한다)
  --phase fund --amount -원  몫 현금을 I3 로 돌려줌 — 즉시, 장부만(주문 없음, I3 장부엔 입금)
  --phase decide             판단 배치 맨 끝(N2 판단 뒤) — 내일 들 방향 · 평가 · 손실 한도 · `data/exp/history.csv` 한 줄
  --phase trade              I3 매매 뒤 — 몫 마련 → 매도 → (체결 확인) → 매수 → 잔고 대조 → 체결가로 장부 현금
  --phase status
안전장치: EXP_DRY_RUN(코드 기본 true — 주문 안 보냄) · EXP_HALT=true(또는 I3_HALT=true)면 매매 정지 · 계좌·장부 조회 실패는 중단 · 응답 불명 주문은
재전송하지 않는다 · 몫 마련 매도가 체결된 게 확인돼야 산다 · 체결가를 못 읽으면 장부 현금을 추정하고 critical(HTS 확인).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
import math
import sys
from datetime import datetime, time as dtime
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import exp_ledger as XL  # noqa: E402
import i3_core as K  # noqa: E402
import i3_fills as FL  # noqa: E402
import i3_flows as F  # noqa: E402
import i3_live as IL  # noqa: E402
import lab_llm_fwd as LW  # noqa: E402  — 따라 할 규칙(LLM-N2 선언) — 다시 구현하지 않는다
import llm_news_n2 as N2  # noqa: E402
import market_session as MS  # noqa: E402

# ── 선언 (12-07 운용자) ───────────────────────────────────────────────────────
NAME = LW.NAME_N2                 # 1호 = 공격형 리그 LLM-N2
LONG, INV, CODES = XL.LONG, XL.INV, XL.CODES
CODE_OF = {1: LONG, -1: INV}
SIDE_OF_SHADOW = {LW.LONG: 1, LW.INV: -1, LW.CASH: 0}     # 그림자 종목 → 방향
SHARE = 0.10                      # 몫 = I3 자산의 10%
LOSS_LIMIT = 0.15                 # 넣은 돈의 −15% 면 전부 팔고 멈춘다
FUND_CODE = K.CASH                # 몫 마련 = I3 현금 자리(머니마켓) 일부 매도
FUND_PAD = 0.002                  # 마련 수량 = ceil(금액 × 1.002 ÷ 전날 종가) — 시가가 조금 낮아도 모자라지 않게
DECLARED_ON = "2026-12-07"
STARTED_ON = "2026-12-08"
LABEL = {1: "TIGER 200(롱)", -1: "KODEX 인버스", 0: "현금"}
NAMES = {LONG: "TIGER 200", INV: "KODEX 인버스", FUND_CODE: "머니마켓"}

DATA_DIR = XL.DATA_DIR
STATE_FILE = XL.STATE_FILE
EVENTS_FILE = DATA_DIR / "events.jsonl"
FILLS_FILE = DATA_DIR / "fills.jsonl"
HIST_FILE = DATA_DIR / "history.csv"
AGGR_SHADOW = _ROOT / "data" / "aggr" / "shadow.json"
LOG_DIR = _ROOT / "logs" / "exp"
HIST_COLS = ["date", "n2", "n2_conf", "held", "target", "trade", "qty_long", "qty_inv", "cash", "equity", "capital",
             "ret_pct", "floor", "shadow_nav", "note"]

log = logging.getLogger("exp")
_ARGS: dict = {}


# ── 순수 함수 ────────────────────────────────────────────────────────────────
def plan_side(dates: list[str], sig: dict[str, int], upto: int) -> int:
    """`lab_llm_fwd.plan` 의 목표를 위치 upto(포함)까지 따라간 방향(+1 롱 · −1 인버스 · 0 현금).
    upto = 오늘이면 '내일 시가부터 들 방향', 어제면 '오늘 든 방향'(그림자 기준)."""
    targets, _ = LW.plan(dates, sig)
    side = 0
    for k in sorted(targets):
        if k > upto:
            break
        (code,) = targets[k].keys()
        side = SIDE_OF_SHADOW[code]
    return side


def account_qty(hold: list[dict]) -> tuple[dict[str, int], dict[str, float]]:
    qty, px = {c: 0 for c in CODES}, {}
    for h in hold:
        if h["symbol"] in CODES:
            qty[h["symbol"]] = int(h["qty"])
            px[h["symbol"]] = float(h["cur"])
    return qty, px


def account_side(qty: dict[str, int]) -> int | None:
    """계좌가 든 방향 — 둘 다 들고 있으면 None(있으면 안 되는 상태)."""
    lo, inv = qty.get(LONG, 0) > 0, qty.get(INV, 0) > 0
    if lo and inv:
        return None
    return 1 if lo else (-1 if inv else 0)


def fund_shares(amount: float, price: float, pad: float = FUND_PAD) -> int:
    return int(math.ceil(amount * (1 + pad) / price)) if amount > 0 and price > 0 else 0


def settle_cash(cash: float, fills: list[dict], fund_amount: float = 0.0) -> float:
    """장부 현금 = 지난 현금 + 넣은 몫(마련 매도 수수료는 몫이 낸다) + 판 대금 − 산 대금 − 수수료(`i3_flows.fee_won`).
    fills 의 마련 매도(FUND_CODE)는 대금이 아니라 수수료만 몫에서 뺀다 — 대금 중 몫(fund_amount) 밖은 I3 현금이다."""
    out = float(cash) + float(fund_amount)
    for x in fills:
        q, p = x.get("fill_qty") or 0, x.get("fill_price") or 0.0
        if not q or not p:
            continue
        amt = q * p
        fee = F.fee_won(amt)
        if x["code"] == FUND_CODE:
            if fund_amount > 0:              # 마련이 확인 안 된 매도는 I3 자기 매도 — 몫과 무관
                out -= fee
        elif x["side"] == "sell":
            out += amt - fee
        else:
            out -= amt + fee
    return out


def _side_txt(s: int | None) -> str:
    return "모름" if s is None else LABEL[s]


def _read_shadow(path: Path, today: str) -> dict:
    """공격형 리그 그림자 LLM-N2 (그날 기록이면) — 대조·보고용. 못 읽어도 판단엔 영향 없다."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        m = (d.get("models") or {}).get(NAME) or {}
        return m if d.get("asof") == today else {}
    except Exception:          # noqa: BLE001
        return {}


def _append_hist(path: Path, row: dict) -> None:
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("date") != row["date"]]
    AIO.write_csv(path, HIST_COLS, rows + [row])


def _wd_since(a: str, b: str) -> int:
    return MS.weekdays_between(a, b) if a < b else 0


# ── 몫 넣기·돌려주기 ─────────────────────────────────────────────────────────
def request_fund(amount: float, memo: str, now: datetime, path: Path = STATE_FILE,
                 i3_state: Path = IL.STATE_FILE) -> dict:
    """+금액 = 다음 매매 단계가 마련(예약) · −금액 = 몫 현금을 I3 로 돌려줌(즉시 — I3 장부엔 입금)."""
    today = now.strftime("%Y-%m-%d")
    st = XL.load(path)
    if not st:
        st = {"name": NAME, "created": today, "capital": 0.0, "cash": 0.0, "funded": []}
    if amount > 0:
        if (st.get("funding") or {}).get("status") == "pending":
            raise ValueError("이미 마련 대기 중인 몫이 있다 — 그 매매 뒤에 다시")
        st["funding"] = {"amount": float(amount), "requested_on": today, "status": "pending", "memo": memo}
    else:
        back = -float(amount)
        if back > float(st.get("cash", 0.0)) + 1e-9:
            raise ValueError(f"돌려줄 {back:,.0f}원 > 몫 현금 {float(st.get('cash', 0.0)):,.0f}원 — 먼저 팔아야 한다")
        st["cash"] = float(st.get("cash", 0.0)) - back
        st["capital"] = float(st.get("capital", 0.0)) - back
        st.setdefault("funded", []).append({"date": today, "amount": -back, "memo": memo})
        IL.record_flow(back, f"실험 몫({NAME}) 현금 돌려받음 — {memo}".strip(" —"), now, i3_state)
    IL.save_state(st, path)
    IL.log_event("fund", {"amount": amount, "memo": memo}, EVENTS_FILE if path == STATE_FILE else path.parent / "events.jsonl")
    return st


# ── 판단 ─────────────────────────────────────────────────────────────────────
async def phase_decide(market: IL.Market, broker: IL.Broker, notify: IL.Notifier, now: datetime,
                       path: Path = STATE_FILE, events: Path = EVENTS_FILE, hist: Path = HIST_FILE,
                       n2_path: Path | None = None, shadow_path: Path = AGGR_SHADOW, dry_run: bool = True,
                       session: MS.Session | None = None) -> dict:
    today = now.strftime("%Y-%m-%d")
    ses = session or MS.Session(today)
    if now.time() < ses.decide_after:
        return {"skip": f"{ses.decide_after:%H:%M} 이전"}
    st = XL.load(path)
    if not st:
        return {"skip": "실험 몫 없음(--phase fund 전)"}
    tag = "🧪 모의" if dry_run else "💰 실전"
    hold = await broker.holdings()
    if hold is None:
        await notify(f"⛔ [실험] {today} 계좌 조회 실패 — 판단 중단(보유 0 으로 믿지 않는다)", critical=True)
        return {"abort": "계좌 조회 실패"}
    qty, px = account_qty(hold)
    if any(qty[c] > 0 and not px.get(c) for c in CODES):
        await notify(f"⛔ [실험] {today} 보유 종목 현재가 없음 — 판단 중단", critical=True)
        return {"abort": "현재가 없음"}
    held = account_side(qty)
    cash, capital = float(st.get("cash", 0.0)), float(st.get("capital", 0.0))
    equity = cash + sum(qty[c] * px.get(c, 0.0) for c in CODES)
    floor = capital * (1 - LOSS_LIMIT)
    ret = equity / capital - 1 if capital > 0 else None
    funding = st.get("funding") if (st.get("funding") or {}).get("status") == "pending" else None
    shadow = _read_shadow(shadow_path, today)
    row = {"date": today, "held": held, "qty_long": qty[LONG], "qty_inv": qty[INV], "cash": round(cash),
           "equity": round(equity), "capital": round(capital), "ret_pct": None if ret is None else round(ret * 100, 3),
           "floor": round(floor), "shadow_nav": shadow.get("nav")}
    money = (f"몫 평가 {equity:,.0f}원" + (f"({ret:+.2%})" if ret is not None else "")
             + (f" · 손실 한도 {floor:,.0f}원까지 {equity / floor - 1:.1%}" if capital > 0 and equity > floor else ""))

    if st.get("halted"):
        h = st["halted"]
        st.pop("pending", None)
        row.update(target=None, trade=False, note=f"멈춤({h.get('date')})")
        st["last_mark"] = row
        IL.save_state(st, path)
        _append_hist(hist, row)
        await notify(f"⏸️ [실험] {today} 멈춤 중({h.get('date')} {h.get('reason', '')}) — {money}. "
                     f"다시 시작·몫 돌려주기는 운용자 결정")
        return {"halted": h, **row}

    # 판단 달력 = KODEX200 거래일(FDR·보관소 ∪ 키움 최근) — 그림자(`aggr_shadow`)와 같은 달력
    long_base, recent = await market.base_bars(), await market.recent(K.BASE)
    if today not in recent:
        crit = not recent or today in long_base
        await notify(f"{'⛔' if crit else 'ℹ️'} [실험] {today} 판단 건너뜀 — 키움에 오늘 KODEX200 일봉이 "
                     f"{'없다(조회 실패·미갱신)' if crit else '없다(휴장이면 정상)'}. 내일 매매 없음(지금 든 것 유지)",
                     critical=crit)
        return {"skip": "오늘 일봉 없음"}
    dates = sorted({d for d in (*long_base, *recent) if LW.ANCHOR_N2 <= d <= today})
    n2_file = n2_path or N2.FILE
    sig = LW.signals(n2_file, LW.START_N2)
    n2row = next((r for r in N2.load(n2_file) if r.get("date") == today), {})
    row.update(n2=sig.get(today), n2_conf=n2row.get("confidence"))
    target: int | None
    if held is None:
        target, reason = None, "계좌에 TIGER 200 과 인버스가 같이 있다 — 확인 필요"
        await notify(f"⛔ [실험] {today} {reason}(롱 {qty[LONG]} · 인버스 {qty[INV]}주) — 내일 매매 없음", critical=True)
    elif today not in sig:
        target, reason = None, "오늘 N2 판단 없음"
        await notify(f"⛔ [실험] {today} Claude N2 판단이 없다 — 내일 매매 없음(지금 든 {_side_txt(held)} 유지). "
                     f"`python scripts\\llm_news_n2.py` 재실행 뒤 `python scripts\\exp_live.py --phase decide`", critical=True)
    else:
        shadow_today = plan_side(dates, sig, len(dates) - 2) if len(dates) > 1 else 0
        target = plan_side(dates, sig, len(dates) - 1)
        if target == held:
            reason = "같은 방향 이어 감" if target else "현금 유지"
        elif held == 0:
            reason = "새로 진입" + (" — 그림자가 이미 든 쪽" if shadow_today == target else "")
        elif target == 0:
            reason = "청산"
        else:
            reason = "반대 방향으로 바꿔 탐"
        if capital > 0 and not funding and held != shadow_today:
            await notify(f"⚠️ [실험] {today} 계좌({_side_txt(held)})가 그림자 규칙({_side_txt(shadow_today)})과 다르다 — "
                         f"지난 매매가 안 됐을 수 있다. 내일 규칙대로 맞춘다", critical=True)
    stop = capital > 0 and equity <= floor
    if stop:
        target, reason = 0, f"손실 한도 — 평가 {equity:,.0f}원 ≤ {floor:,.0f}원(넣은 돈 {capital:,.0f}원의 {1 - LOSS_LIMIT:.0%})"
    if capital <= 0 and not funding and target:
        target, reason = 0, "몫 없음(돌려받음) — 다시 넣으려면 --phase fund"
    need = target is not None and held is not None and (target != held or (funding is not None and target != 0))
    if need:
        st["pending"] = {"decided_on": today, "side": target, "reason": reason, "stop": stop}
    else:
        st.pop("pending", None)
    row.update(target=target, trade=need, note=reason)
    st["last_mark"] = row
    IL.save_state(st, path)
    IL.log_event("decide", row, events)
    _append_hist(hist, row)
    if stop:
        await notify(f"🛑 [실험] {today} 손실 한도 도달 — {reason}. 내일 아침 전부 팔고 멈춘다", critical=True)
    sh = shadow.get("ret")
    n2 = {1: "+1 오른다", -1: "−1 내린다"}.get(sig.get(today), "없음")
    conf = f"(확신 {n2row.get('confidence')}%)" if n2row.get("confidence") not in (None, "") else ""
    fund_txt = f" · 몫 {funding['amount']:,.0f}원 마련 예정(488770 매도)" if funding and need else ""
    await notify(f"[실험 {tag}] {today} {NAME} — Claude N2 {n2}{conf} → 내일 {_side_txt(target)} "
                 f"{'매매' if need else '유지'}({reason}){fund_txt} · {money}"
                 + (f" · 그림자 {NAME} {sh:+.2f}%" if sh is not None else ""))
    return {**row, "reason": reason}


# ── 매매 ─────────────────────────────────────────────────────────────────────
async def phase_trade(broker: IL.Broker, notify: IL.Notifier, now: datetime, path: Path = STATE_FILE,
                      events: Path = EVENTS_FILE, fills_path: Path = FILLS_FILE, i3_state: Path = IL.STATE_FILE,
                      dry_run: bool = True, halt: bool = False, session: MS.Session | None = None,
                      wait_settle=None, wait_buy=None, before_check=None) -> dict:
    today = now.strftime("%Y-%m-%d")
    window = (session or MS.Session(today)).trade_window
    in_window = window[0] <= now.time() <= window[1]
    st = XL.load(path)
    plan = st.get("pending")
    funding = st.get("funding") if (st.get("funding") or {}).get("status") == "pending" else None
    if not plan:
        return {"skip": "대기 판단 없음"}                  # 조용히 — 할 일 없는 날이 대부분이다
    if halt:
        if in_window:
            await notify(f"⏸️ [실험] {today} 매매 정지 중(EXP_HALT=true) — 대기 판단({_side_txt(plan['side'])}) 그대로")
        return {"skip": "EXP_HALT=true"}
    if not in_window:
        if now.time() > window[1] and plan["decided_on"] < today and st.get("traded_on") != today:
            await notify(f"🚨 [실험] {today} 매매 놓침 — 대기 판단({plan['decided_on']} · {_side_txt(plan['side'])})이 있는데 "
                         f"매매 단계가 {now:%H:%M} 에 돌았다. 주문 안 함 · 다음 매매일에 다시", critical=True)
        return {"skip": "매매 시간대 밖"}
    if st.get("traded_on") == today:
        return {"skip": "오늘 이미 매매함"}
    age = _wd_since(plan["decided_on"], today)
    if plan["decided_on"] >= today or age > IL.MAX_PLAN_AGE_WEEKDAYS:
        st.pop("pending", None)
        IL.save_state(st, path)
        await notify(f"⚠️ [실험] 판단({plan['decided_on']})이 오래됐거나(평일 {age}일) 오늘 것 — 매매 안 함 · 오늘 판단이 다시 정한다",
                     critical=True)
        return {"skip": "오래된 판단"}
    hold = await broker.holdings()
    if hold is None:
        await notify("⛔ [실험] 계좌 조회 실패 — 매매 중단", critical=True)
        return {"abort": "계좌 조회 실패"}
    qty, px = account_qty(hold)
    fund_have = next((int(h["qty"]) for h in hold if h["symbol"] == FUND_CODE), 0)
    fund_px = next((float(h["cur"]) for h in hold if h["symbol"] == FUND_CODE), 0.0)
    side = plan["side"]
    tcode = CODE_OF.get(side)
    fund_k = 0
    if not tcode:
        funding = None                      # 청산·멈춤 날엔 몫을 마련하지 않는다(대기 그대로)
    if funding:
        try:
            i3 = IL.load_state(i3_state)
        except Exception as e:      # noqa: BLE001
            await notify(f"⛔ [실험] I3 상태를 못 읽어 몫 마련 중단 — {type(e).__name__}: {str(e)[:120]}", critical=True)
            return {"abort": "I3 상태 읽기 실패"}
        if i3.get("pending") and i3.get("traded_on") != today:
            await notify(f"⚠️ [실험] {today} I3 대기 판단이 아직 매매되지 않아 몫 마련을 미룬다(488770 이 겹친다) — 다음 매매일",
                         critical=True)
            return {"skip": "I3 매매 대기 — 몫 마련 미룸"}
        fund_k = fund_shares(funding["amount"], fund_px)
        if fund_k <= 0 or fund_k > fund_have:
            await notify(f"⛔ [실험] 몫 마련 불가 — 488770 {fund_have}주 · 필요 {fund_k}주(종가 {fund_px:,.0f}) — 매매 안 함",
                         critical=True)
            return {"abort": "몫 마련 수량"}
    sells = [("sell", c, qty[c]) for c in CODES if qty[c] > 0 and c != tcode]
    if fund_k:
        sells.append(("sell", FUND_CODE, fund_k))
    tag = "🧪 모의" if dry_run else "💰 실전"
    rec: dict[str, Any] = {"date": today, "side": side, "reason": plan.get("reason"), "before": qty,
                           "fund_k": fund_k, "dry_run": dry_run, "results": []}
    if dry_run:
        rec["note"] = "모의 — 주문 미전송"
        st["traded_on"] = today
        st.pop("pending", None)
        st["last_trade"] = rec
        IL.save_state(st, path)
        IL.log_event("trade", rec, events)
        await notify(f"[실험 {tag}] {today} 매매 계획 — 목표 {_side_txt(side)} · "
                     + (" · ".join(f"매도 {c} {q}주" for _, c, q in sells) or "매도 없음")
                     + (f" · 매수 {tcode}" if tcode else "") + " (주문 안 보냄)")
        return rec

    for s, c, q in sells:                                      # 시장가 — 08:50 동시호가(I3 가 매매한 날은 장중)
        rec["results"].append([s, c, q, await broker.place(s, c, q)])
    st_of = {c: IL.order_status(r) for _, c, _, r in rec["results"]}
    mid = hold
    if sells:
        if wait_settle is not None:
            await wait_settle()                                 # 개장 체결 뒤 잔고로 확인하고 산다
        mid = await broker.holdings()
    fund_done = False
    sold = {}
    if mid is None:
        await notify("⚠️ [실험] 매도 뒤 잔고 조회 실패 — 매수 안 함(HTS 확인)", critical=True)
    else:
        mq = {h["symbol"]: int(h["qty"]) for h in mid}
        sold = {c: max(0, (fund_have if c == FUND_CODE else qty.get(c, 0)) - mq.get(c, 0)) for _, c, _ in sells}
        fund_done = bool(fund_k) and st_of.get(FUND_CODE) != "rejected" and sold.get(FUND_CODE, 0) >= fund_k
        px.update({h["symbol"]: float(h["cur"]) for h in mid if h["symbol"] in CODES})
    rec["sold"] = sold
    # 몫 현금(추정) — 매수 수량만 정한다. 장부는 체결가로 다시 계산한다(settle_cash)
    avail = float(st.get("cash", 0.0))
    if fund_done:
        avail += funding["amount"] - F.fee_won(fund_k * fund_px)
    for c in CODES:
        if sold.get(c):
            avail += sold[c] * px.get(c, 0.0) * (1 - F.FEE_BPS / 1e4)
    still = {c: qty[c] - sold.get(c, 0) for c in CODES}
    want_buy = (mid is not None and tcode is not None and (not funding or fund_done)
                and (still.get(tcode, 0) == 0 or fund_done))
    rec["buys"] = {}
    if funding and not fund_done:
        await notify(f"⚠️ [실험] 몫 마련 매도(488770 {fund_k}주)가 확인되지 않아 매수 안 함 — 결과 "
                     f"{st_of.get(FUND_CODE)} · 잔고 감소 {sold.get(FUND_CODE, 0)}주. 몫은 마련 대기 그대로", critical=True)
    if want_buy:
        if wait_buy is not None:
            await wait_buy()
        cur = await broker.price(tcode)
        if not cur or cur <= 0:
            await notify(f"⛔ [실험] {tcode} 현재가 조회 실패 — 매수 안 함", critical=True)
            rec["buys"][tcode] = {"skip": "현재가 없음"}
        else:
            lim = IL.limit_price(cur)
            cash_ok = await broker.orderable(tcode, lim)
            if cash_ok is None:
                await notify(f"⛔ [실험] {tcode} 주문가능금액 조회 실패 — 매수 안 함", critical=True)
                rec["buys"][tcode] = {"cur": cur, "limit": lim, "skip": "주문가능금액 없음"}
            else:
                planned = IL.affordable(avail, lim)
                q = min(planned, IL.affordable(cash_ok, lim))
                rec["buys"][tcode] = {"planned": planned, "qty": q, "cur": cur, "limit": lim, "avail": round(avail),
                                      "orderable": round(cash_ok)}
                if q <= 0:
                    await notify(f"⚠️ [실험] {tcode} 살 수량 0 — 몫 현금 {avail:,.0f}원 · 주문가능 {cash_ok:,.0f}원 · "
                                 f"지정가 {lim:,}원", critical=True)
                else:
                    rec["results"].append(["buy", tcode, q, await broker.place("buy", tcode, q, lim)])
    status = [(s, c, q, IL.order_status(r)) for s, c, q, r in rec["results"]]
    for word, bad in (("응답 불명(재전송 안 함, 잔고로 확인)", "unknown"), ("거부", "rejected")):
        xs = [x for x in status if x[3] == bad]
        if xs:
            await notify(f"⚠️ [실험] {word} 주문 {len(xs)}건: " + ", ".join(f"{s} {c} {q}주" for s, c, q, _ in xs),
                         critical=True)
    if before_check is not None and any(s == "buy" for s, *_ in status):
        await before_check()
    after = await broker.holdings() if rec["results"] else hold
    if after is None:
        await notify("⚠️ [실험] 매매 후 잔고 조회 실패 — 장부 현금은 주문 기준 추정(HTS 확인)", critical=True)
        after_q = {c: still.get(c, qty[c]) for c in CODES}
    else:
        after_q, _ = account_qty(after)
    rec["after"] = after_q
    # 체결가 → 장부 현금. 체결가를 모르면 잔고 변화 × 기준가로 추정하고 알린다.
    fills, guessed = [], []
    sent = [(s, c, q) for s, c, q, stt in status if stt != "rejected"]
    if sent:
        try:
            raw = await broker.executions(today.replace("-", ""))
        except Exception as e:      # noqa: BLE001
            log.warning("[FILL] 체결내역 조회 실패: %s", e)
            raw = None
        since = now.strftime("%H%M%S")
        for s, c, q in sent:
            parsed = FL.parse_fills(raw, c, "매수" if s == "buy" else "매도", since) if raw is not None else None
            if s == "buy":
                b = rec["buys"].get(c, {})
                x = FL.fill_record(today, s, c, q, "지정가", b.get("limit"), b.get("cur"), parsed)
                got = after_q.get(c, 0) - still.get(c, 0)
                ref = b.get("cur")
            else:
                x = FL.fill_record(today, s, c, q, "시장가", None, fund_px if c == FUND_CODE else px.get(c), parsed)
                got = sold.get(c, 0)
                ref = x["ref_price"]
            if not x.get("fill_price") and got > 0:          # 체결가 모름 — 잔고 변화 × 기준가로 추정
                x.update(fill_qty=got, fill_price=ref, estimated=True)
                guessed.append(c)
            x["sleeve"] = NAME
            fills.append(x)
    fund_fill = next((x for x in fills if x["code"] == FUND_CODE), None)
    if fund_done and fund_fill and not fund_fill.get("fill_qty"):
        fund_fill.update(fill_qty=sold.get(FUND_CODE, fund_k), fill_price=fund_px, estimated=True)
    new_cash = settle_cash(float(st.get("cash", 0.0)), fills, funding["amount"] if fund_done else 0.0)
    if guessed:
        await notify(f"⚠️ [실험] 체결가를 못 읽어 장부 현금을 추정 — {', '.join(guessed)}. HTS 체결가로 data/exp/state.json 의 "
                     f"cash 확인 필요(차이는 I3 자산에 섞인다)", critical=True)
    rec["fills"] = fills
    if fills:
        fills_path.parent.mkdir(parents=True, exist_ok=True)
        with fills_path.open("a", encoding="utf-8") as f:
            for x in fills:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    st["cash"] = round(new_cash, 2)
    if fund_done:
        amt = float(funding["amount"])
        st["capital"] = float(st.get("capital", 0.0)) + amt
        st.setdefault("funded", []).append({"date": today, "amount": amt, "memo": funding.get("memo", ""),
                                            "fund_qty": fund_k})
        funding.update(status="done", done_on=today)
        st["funding"] = funding
        IL.record_flow(-amt, f"실험 몫({NAME}) 자금 — 488770 {fund_k}주 매도", now, i3_state)
    st["traded_on"] = today
    st.pop("pending", None)
    if plan.get("stop") and all(after_q.get(c, 0) == 0 for c in CODES):
        st["halted"] = {"date": today, "reason": plan.get("reason", "손실 한도"), "cash": round(new_cash)}
    st["last_trade"] = {k: v for k, v in rec.items() if k != "results"} | {"results": [list(x) for x in status]}
    IL.save_state(st, path)
    IL.log_event("trade", st["last_trade"], events)
    lines = " · ".join(f"{'매도' if s == 'sell' else '매수'} {NAMES.get(c, c)} {q}주 {stt}" for s, c, q, stt in status)
    filled = [f"{NAMES.get(x['code'], x['code'])} {x['fill_qty']}주 @{x['fill_price']:,.0f}" + ("(추정)" if x.get("estimated") else "")
              for x in fills if x.get("fill_price")]
    await notify(f"[실험 {tag}] {today} 매매 — 목표 {_side_txt(side)} · {lines or '주문 없음'}"
                 + (f" · 체결 {', '.join(filled)}" if filled else "")
                 + (f" · 몫 {funding['amount']:,.0f}원 마련(I3 장부 출금)" if fund_done else "")
                 + f" · 몫 현금(장부) {new_cash:,.0f}원"
                 + (" · 🛑 손실 한도로 멈춤" if st.get("halted") and plan.get("stop") else ""))
    return rec


# ── 실제 연결 ────────────────────────────────────────────────────────────────
async def _notify(msg: str, critical: bool = False) -> None:
    from ops_base import notify
    await notify(msg, critical=critical)


def _setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    h = logging.FileHandler(LOG_DIR / "exp_live.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    log.addHandler(h)
    log.setLevel(logging.INFO)


async def _run_phase(phase: str) -> int:
    dry = IL._env_bool("EXP_DRY_RUN", True)
    halt = IL._env_bool("EXP_HALT", False) or IL._env_bool("I3_HALT", False)   # I3 를 세우면 실험 몫도 선다
    now = datetime.now()
    ses, _soon, _err = IL.session_today(now.strftime("%Y-%m-%d"))   # 일정 파일 오류는 I3 가 이미 알린다
    if phase == "decide":
        res = await phase_decide(IL.KiwoomMarket(), IL.KiwoomBroker(), _notify, now, dry_run=dry, session=ses)
    else:
        secs, _msg = IL.shift_wait(now, ses, "trade")                 # 장 시간이 바뀐 날 — I3 가 알렸다, 여기선 기다리기만
        if secs > 0:
            await asyncio.sleep(secs)
            now = datetime.now()

        async def wait_until(t: dtime):
            s = (datetime.combine(now.date(), t) - datetime.now()).total_seconds()
            if s > 0:
                await asyncio.sleep(s)

        async def settle():
            await wait_until(ses.settle_at)
            await asyncio.sleep(15)

        async def buy_time():
            await wait_until(ses.buy_after)

        async def after_buy():
            await asyncio.sleep(15)

        broker = IL.KiwoomBroker()
        st = XL.load()
        win = ses.trade_window
        if not halt and st.get("pending") and st.get("traded_on") != now.strftime("%Y-%m-%d") \
                and win[0] <= now.time() <= win[1]:
            await IL.wait_broker_ready(broker, datetime.combine(now.date(), ses.broker_wait_until))
        res = await phase_trade(broker, _notify, now, dry_run=dry, halt=halt, session=ses,
                                wait_settle=settle, wait_buy=buy_time, before_check=after_buy)
    log.info("[%s] %s", phase, json.dumps(res, ensure_ascii=False, default=str)[:800])
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
    return 0


async def _main(phase: str) -> int:
    if phase == "status":
        st = XL.load()
        tail = []
        if HIST_FILE.exists():
            with HIST_FILE.open(encoding="utf-8", newline="") as f:
                tail = list(csv.DictReader(f))[-5:]
        print(json.dumps({"state": st, "history": tail}, ensure_ascii=False, indent=2))
        return 0
    if phase == "fund":
        if _ARGS.get("amount") is None:
            print("사용법: python scripts/exp_live.py --phase fund --amount <+넣기|-돌려주기 원> [--memo 메모]")
            return 2
        st = request_fund(_ARGS["amount"], _ARGS.get("memo", ""), datetime.now())
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0
    try:
        return await _run_phase(phase)
    except Exception as e:                      # noqa: BLE001 — 조용히 끝나면 아무도 모른다
        log.exception("[%s] 예외", phase)
        await _notify(f"⛔ [실험] {phase} 단계 예외 — {type(e).__name__}: {str(e)[:150]}", critical=True)
        return 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["decide", "trade", "status", "fund"])
    ap.add_argument("--amount", type=float, help="fund: +넣기(다음 매매에 488770 매도로 마련) / -돌려주기(즉시)")
    ap.add_argument("--memo", default="", help="fund: 메모")
    args = ap.parse_args()
    _ARGS.update(amount=args.amount, memo=args.memo)
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    _setup_logging()
    return asyncio.run(_main(args.phase))


if __name__ == "__main__":
    raise SystemExit(main())
