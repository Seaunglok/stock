"""실험 몫 — 계좌의 10% 로 Claude 판단을 실제로 (2026-12-08~, 운용자 12-07·12-08·12-11 결정).

**12-11 운용자 "종가매매는 우리나라와 안 맞는거 같어. 밤사이에 미국증시가 안좋으면 영향을 바로 받으니까 밤사이 정보를 모아서
딱 9시-10시까지 매매를 하는게 좋을거 같은데" → "바꾸자"** — 12-14 부터 **아침 9~10시 매매**(아래 '아침' · Claude N4 `llm_news_n4`).
종가매매(`--phase close`)는 코드만 남기고 예약에서 뺐다 — 14:50 은 N3 그림자(`llm_news_n3 --shadow`, 주문 없음).

아침 규칙 (바꾸려면 운용자 결정)
  판단     평일 08:40(예약작업 ExpMorning — 개장 20분 전) 아침 일지(밤사이 미국·뉴스·전 거래일 수급)로 Claude N4 에게
           '오늘 9시 시가 → 10시'(+1/−1). 아침 일지가 없으면 묻지 않는다(그날 현금 + critical).
  들어감   +1 → TIGER 200 · −1 → KODEX 인버스. 08:55 시가 동시호가에 지정가 = max(전일 종가, 장 전 현재가) × 1.05(호가 올림 —
           동시호가는 시가 한 값에 체결, 밤 갭이 +5% 넘게 위로 열린 날만 안 산다), 수량 = 몫 현금 안 정수.
           09:00:45 잔고 확인 · 안 산 미체결은 취소(장중에 늦게 체결되지 않게).
  나옴     **12-15~ 손절·목표 선**(운용자 12-14 · `lab_morning_stop`): 09:06:03~09:59:03 매 분 현재가가 체결가 −2.5% 이하(손절)
           또는 +1.5% 이상(목표 — 둘 다 운용자 높이, 측정은 −2%·+0.5%)이면 그때 장중 시장가 매도 → 15초 뒤 장부. 안 닿으면 10:00 장중 시장가 매도 → 10:01 체결 대조·장부.
           (흐름을 따라가는 추적 매도·11시까지 들고 가기는 `lab_morning_exit` 에서 통과 없음.)
           **하루를 넘기지 않는다**(못 팔면 critical · 다음 날 08:50 시가 매도 · 그날 아침 매수 안 함).
  손실 한도 아침 단계가 사기 전에 본다(몫 현금 ≤ 넣은 돈의 85% → 멈춤). 몫 넣기(+)는 옛 마감 단계만 처리한다.
  주문 응답 확실한 거부면 20초 뒤 한 번 다시 · **509247(파생상품 ETF 거래신청 없음 — 계좌 설정)은 다시 내지 않는다** · 불명은 잔고로.

아래는 12-08~12-11 의 종가매매 설명(코드는 남아 있다):

운용자 12-07 밤: "결정이 너무 느린거 아냐?" · "계획만 3달 6달 걸리는 거는 아니라고 생각해" → "금액 10%, 손실 한도 −15%,
후보는 A(LLM-N2)로 진행해줘"(11-10 '공격형 실계좌 투입 안 함'을 뒤집음). 판정(120거래일)을 기다리는 대신 **몫 크기와
손실 한도로 위험을 묶고** 실제 체결로 배운다.
12-08 저녁(첫 매매 전): "들어갈 결정을 언제하는지 나올 결정을 언제하는지가 중요하고, 단타이기 때문에 하루를 넘으면 안돼.
그리고 종가매매를 할지 9시 초반장 매매를 할지도 정해야" → 고른 것: **종가매매**(12년 KODEX200 — 밤사이 비용 뺀 연 +1.5% ·
장중 −18.2%, 지수 상승이 거의 밤사이에 난다) · 내린다면 **인버스**(지금 규칙 그대로) · 질문은 **보유 기간에 맞춘 새 질문 N3**
(`llm_news_n3`). LLM-N2 5일 보유는 공격형 리그 그림자로만 남는다.

규칙 (바꾸려면 운용자 결정)
  판단     평일 14:50(예약작업 ExpClose — 장 마감 40분 전) 그때까지의 장중 뉴스로 Claude N3 에게 '오늘 종가 → 내일 시가'(+1/−1).
  들어감   +1 → TIGER 200(102110) · −1 → KODEX 인버스(114800). 장 마감 동시호가 15:21 에 현재가 +1% 지정가(종가에 체결 —
           키움은 시장가 매수 증거금을 상한가로 잡는다), 수량 = 몫 현금 안 정수.
  나옴     다음 거래일 시가 동시호가 — 08:50 시장가 주문(I3 매매보다 먼저 내고, 09:00 에 같이 체결). **하루를 넘기지 않는다**.
  몫       I3 자산의 10%(12-08 판단 I3 자산 3,663,450원 → 366,000원). 첫날 마감 단계가 I3 현금 자리(488770)를 정수 주식만큼
           장중 시장가로 팔아 마련하고 I3 장부에 출금으로 적는다(`i3_live.record_flow` — 낙폭 예산이 손실로 보지 않게).
           I3 자산 = 예탁 − 다른 보유 − 실험 몫 현금(`exp_ledger`). 마련 매도 수수료는 실험 몫이 낸다.
  손실 한도 몫 평가(아침에 판 뒤의 장부 현금)가 넣은 돈의 85% 이하 → 그날부터 사지 않고 멈춘다(critical). 다시 시작은 운용자만.
           (한도는 아침 매도 뒤에 보므로 밤사이 갭이 크면 −15% 보다 더 잃을 수 있다.)
  돌아보기  석 달마다(첫 2027-03-08) 결과로 몫·규칙 조정 — 운용자.

단계
  --phase morning ExpMorning 08:40(12-14~) — (지난 정산) → 휴장(일정 파일 closed)·정지·멈춤·남은 보유·손실 한도 → N4 →
                  08:55 시가 동시호가 매수 → 09:00:45 대조·미체결 취소 → 10:00 매도 → 10:01 장부 · `history.csv` 한 줄.
  --phase open    I3 매매 배치(08:50) **맨 앞** — 장부에 남은 실험 몫 ETF(10시에 못 판 것 · 옛 종가매매)를 시가 동시호가 시장가
                  매도 주문만 내고 끝(I3 가 바로 뒤 동시호가에 낸다). 든 것이 없으면 조용히.
  --phase settle  I3 매매 배치 맨 뒤 — 09:00:45 뒤 잔고·체결내역으로 아침 매도를 장부에. **진행 중인 아침 매매(10:01 전)는
                  건드리지 않는다.** 아침 주문을 못 냈으면 여기서 장중 시장가로 판다. 수동이면 남은 정산(어느 단계든)을 마친다.
  --phase close   (12-11 부터 예약 없음) 옛 종가매매 — (정산 안 된 것 먼저) → N3 묻기 → 손실 한도 → (첫날 몫 마련) →
                  15:21 동시호가 매수 → 15:31 잔고·체결 대조 → 장부 · `data/exp/history.csv` 한 줄.
  --phase fund --amount +원  몫 넣기 예약(다음 마감 단계가 488770 매도로 마련) · -원 = 몫 현금을 I3 로 돌려줌(즉시, 장부만)
  --phase status
안전장치: EXP_DRY_RUN(코드 기본 true — 주문 안 보냄) · EXP_HALT=true(또는 I3_HALT=true)면 주문 안 함 · 계좌 조회 실패는 중단 ·
  응답 불명 주문은 재전송하지 않는다(잔고로 확인) · 종가 매수가 키움에 **확실히 거부**(return_code≠0 — 주문번호 없음)되면
  20초 뒤 현재가·주문가능금액을 다시 읽어 **한 번만** 다시 낸다(12-10 사고 — 거부 사유는 알림·장부 메모에) ·
  몫 마련 매도가 확인돼야 산다 · 아침 매도가 안 된 ETF 가 남아 있으면 그날 사지
  않는다 · 주문을 낸 뒤 장부에 옮기기 전(unsettled)엔 I3 판단이 멈춘다(`exp_ledger`) — `--phase settle` 뒤 I3 판단 재실행 ·
  체결가를 못 읽으면 잔고 변화 × 기준가로 추정하고 critical(HTS 확인).
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
import math
import sys
from datetime import datetime, time as dtime, timedelta
from pathlib import Path
from typing import Any, Awaitable, Callable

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
import lab_morning_stop as MX  # noqa: E402 — 손절·목표 선은 검증 모듈의 값 그대로(실전 == 검증)
import market_session as MS  # noqa: E402

# ── 선언 (12-07 · 12-08 운용자) ───────────────────────────────────────────────
NAME = "N4 아침매매"               # 12-11 까지 "N3 종가매매" — 체결 기록(fills)의 sleeve · I3 장부 메모에 남는 이름
RULE = "N4 아침"                  # history.csv 의 rule 열(12-14~) — 비어 있으면 옛 종가매매 행
MORNING_ON = "2026-12-14"         # 아침 매매 첫날(12-11 운용자 "바꾸자")
MORNING_LIMIT_PCT = 0.05          # 시가 동시호가 매수 지정가 = 기준가 × 1.05 — 밤 갭이 +5% 넘게 위로 열린 날만 안 산다
# 손절·목표 선(12-14 운용자 "안전장치로 손절라인은 있어야하고, 10시이전라도 목표 퍼센트 되면 파는게" → `lab_morning_stop`
# 선언 d04748c → 측정: 손절 S20 — 허용(거래당 −1bp) 안에 든 유일한 선 · 목표 P05 — 세 조건 통과). 12-15 아침부터.
# 높이는 운용자 결정(12-14 낮 "손절선은 5프로" → 같은 날 "손절라인은 2.5프로. 이득라인은 1.5프로 그리고 10시에 다 팔기").
# 같은 36일: 손절 −2.5% 4번 · 목표 +1.5% 15번 걸림, 10시 대비 거래당 +0.0bp(앞 +0.9 · 뒤 −0.9) — 측정이 고른 S20·P05 와 다르다.
# +1.5% 는 측정 후보 P15(세 조건 통과), −2.5% 는 측정 후보 밖(S20 보다 넓다 — 넓을수록 평균을 덜 깎는 쪽).
# 12-16 운용자 "0.5프로로 하자"(첫 실매매 3일 — 장 초반 +0.4~0.9% 가 10시엔 사라짐, "한끗 차이로 이익이 안 나온다") →
# 목표 +0.5% = 측정이 고른 P05 로 돌아감(사후 조정 아님 — 12-14 선언 측정값). 손절 −2.5%·10시 매도는 그대로. 12-17 아침부터.
OPERATOR_STOP = 0.025
OPERATOR_TARGET = 0.005
EXIT_STOP = OPERATOR_STOP         # 체결가(시가) −2.5% 이하면 판다
EXIT_TARGET = OPERATOR_TARGET     # 체결가(시가) +0.5% 이상이면 판다(== MX.TARGETS["P05"])
EXIT_CHECK_FROM = MX.CHECK_FROM   # 개장+5분 봉 종가부터 본다 — 첫 매도 09:06(09:00~09:05 는 ETF LP 호가 의무가 없다)
EXIT_POLL_LAG_S = 3               # 매 분 경계 3초 뒤 현재가 = 직전 봉 종가(검증의 '봉 종가로 보고 다음 봉 시가')
EXIT_LATE_S = 30                  # 확인 시각보다 이만큼 넘게 늦게 깼으면 그 분은 건너뛴다(밀린 확인을 몰아서 하지 않는다)
EXIT_TXT = {"stop": "손절", "target": "목표", "time": "10시"}
# 손익비 감시(12-17 운용자 "두군데 모두 넣어줘" — 유튜브 「테스타의 이평선 3개」 판정 `lab_triple_ma` 의 셈을 아침 매매에, 보고만).
# 목표 +0.5% · 손절 −2.5% 는 손익비 1:5 — 선에서 끝난 거래 중 목표가 손절 ÷ (손절 + 목표) = 83% 이상이어야 (비용·10시 매도 빼고)
# 본전이다(3:1 이면 25% — 그 판정대는 승률 25.1% 로 정확히 본전이었다). 규칙은 바꾸지 않는다 — 10:01 정산 알림에 한 줄.
# 높이가 바뀐 날(운용자)마다 한 줄 — 마지막 줄 = 지금 선(시험이 OPERATOR_STOP·OPERATOR_TARGET 과 맞춰 본다, 빠뜨리면 실패).
LINE_HISTORY = (("2026-12-15", 0.025, 0.015),    # 12-14 낮 운용자 "손절라인은 2.5프로. 이득라인은 1.5프로"
                ("2026-12-17", 0.025, 0.005))    # 12-16 운용자 "0.5프로로 하자"
LINE_WARN_N = 10                  # 선에서 끝난 거래가 이만큼 쌓인 뒤 본전선 아래면 ⚠️ 를 붙인다(알림 글자만 — 매매는 그대로)
NEED_SIGNUP = "509247"            # 키움「파생상품 ETF 거래신청 등록 후 주문이 가능합니다.」— 계좌 설정, 다시 내도 같다(12-11)
JOURNAL_POLL_S = 15.0             # 아침 일지를 기다리는 간격
JOURNAL_SLACK = timedelta(minutes=3)   # 아침 일지를 매수 시각 3분 전까지 기다린다
LONG, INV, CODES = XL.LONG, XL.INV, XL.CODES
CODE_OF = {1: LONG, -1: INV}
SHARE = 0.10                      # 몫 = I3 자산의 10%
LOSS_LIMIT = 0.15                 # 넣은 돈의 −15% 면 멈춘다
FUND_CODE = K.CASH                # 몫 마련 = I3 현금 자리(머니마켓) 일부 매도
FUND_PAD = 0.002                  # 마련 수량 = ceil(금액 × 1.002 ÷ 현재가) — 체결가가 조금 낮아도 모자라지 않게
FUND_SETTLE_S = 20.0              # 마련 매도(장중 시장가) 뒤 잔고로 확인하기까지
SETTLE_PAD_S = 15.0               # 체결 시각(09:00 · 15:30) 뒤 잔고·체결내역 대조까지 여유
BUY_RETRY_S = 20.0                # 종가 매수가 확실히 거부되면 다시 한 번 내기까지(12-10 — 동시호가 15:20~15:30 안)
MAX_EARLY_WAIT = timedelta(hours=2)   # 마감 단계가 묻는 시각보다 일찍 돌았을 때 기다리는 한도(장 시간이 바뀐 날)
DECLARED_ON = "2026-12-07"
RULE_ON = "2026-12-08"            # 종가매매로 바꾼 날(첫 매매 전)
LABEL = {1: "TIGER 200(롱)", -1: "KODEX 인버스", 0: "현금"}
NAMES = {LONG: "TIGER 200", INV: "KODEX 인버스", FUND_CODE: "머니마켓"}

DATA_DIR = XL.DATA_DIR
STATE_FILE = XL.STATE_FILE
EVENTS_FILE = DATA_DIR / "events.jsonl"
FILLS_FILE = DATA_DIR / "fills.jsonl"
HIST_FILE = DATA_DIR / "history.csv"
LOG_DIR = _ROOT / "logs" / "exp"
HIST_COLS = ["date", "n3", "n3_conf", "side", "buy_qty", "buy_price", "night_pnl", "cash", "position", "equity",
             "capital", "ret_pct", "floor", "note",
             "n4", "n4_conf", "sell_price", "day_pnl", "rule",      # 12-11 아침 매매 열 — 뒤에 붙여 옛 행은 빈칸
             "exit_why", "exit_at"]                                   # 12-14 손절·목표 선 — stop·target·time 과 판 시각

log = logging.getLogger("exp")
_ARGS: dict = {}
Sleep = Callable[[dtime], Awaitable[None]]
Pause = Callable[[float], Awaitable[None]]


async def _no_sleep(_t: dtime) -> None:
    return None


async def _no_pause(_s: float) -> None:
    return None


# ── 순수 함수 ────────────────────────────────────────────────────────────────
def account_qty(hold: list[dict]) -> tuple[dict[str, int], dict[str, float]]:
    qty, px = {c: 0 for c in CODES}, {}
    for h in hold:
        if h["symbol"] in CODES:
            qty[h["symbol"]] = int(h["qty"])
            px[h["symbol"]] = float(h["cur"])
    return qty, px


def _qty_of(hold: list[dict], code: str) -> int:
    return next((int(h["qty"]) for h in hold if h["symbol"] == code), 0)


def _px_of(hold: list[dict], code: str) -> float:
    return next((float(h["cur"]) for h in hold if h["symbol"] == code), 0.0)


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


def line_tally(rows: list[dict], lines: tuple[str, float, float] | None = None) -> dict:
    """지금 선이 시작된 날(lines[0], 기본 LINE_HISTORY 마지막 줄)부터 아침 매매가 어디서 끝났나 — history.csv 행(rule == RULE)의
    exit_why 를 센다. 본전선 = 손절 ÷ (손절 + 목표). share = 선(목표·손절)에서 끝난 것 중 목표 비율 — 10시 매도는 따로 센다."""
    since, stop, target = lines or LINE_HISTORY[-1]
    n = {"target": 0, "stop": 0, "time": 0}
    pnl = 0
    for r in rows:
        if r.get("rule") != RULE or (r.get("date") or "") < since or r.get("exit_why") not in n:
            continue
        n[r["exit_why"]] += 1
        try:
            pnl += int(float(r.get("day_pnl") or 0))
        except ValueError:
            pass
    hit = n["target"] + n["stop"]
    return {"since": since, "stop_pct": stop, "target_pct": target, **n, "pnl": pnl,
            "breakeven": stop / (stop + target), "share": n["target"] / hit if hit else None}


def line_text(t: dict) -> str:
    """정산 알림에 붙는 한 줄 — 예: '선 누적(12-17~ 손절 −2.5%·목표 +0.5%) 목표 3 · 손절 1 · 10시 2 · +1,234원 — 선에서
    끝난 것 중 목표 75%(본전선 83% · 비용·10시 매도 빼고)'. 선에서 끝난 거래가 LINE_WARN_N 이상이고 본전선 아래면 ⚠️."""
    head = (f"선 누적({t['since'][5:]}~ 손절 −{t['stop_pct'] * 100:g}%·목표 +{t['target_pct'] * 100:g}%) "
            f"목표 {t['target']} · 손절 {t['stop']} · 10시 {t['time']} · {t['pnl']:+,}원")
    be = t["breakeven"]
    if t["share"] is None:
        return f"{head} — 선 걸림 아직 없음(본전선 목표 {be:.0%})"
    warn = "⚠️ " if t["target"] + t["stop"] >= LINE_WARN_N and t["share"] < be else ""
    return f"{warn}{head} — 선에서 끝난 것 중 목표 {t['share']:.0%}(본전선 {be:.0%} · 비용·10시 매도 빼고)"


def _line_note(hist: Path) -> str:
    """history.csv → 손익비 한 줄. 읽기·셈이 실패해도 정산 알림은 나가야 한다 — 실패면 빈 글자 + 로그."""
    try:
        with hist.open(encoding="utf-8", newline="") as f:
            return line_text(line_tally(list(csv.DictReader(f))))
    except Exception as e:      # noqa: BLE001 — 보고 한 줄 때문에 정산 알림을 잃지 않는다
        log.warning("[morning] 손익비 누적 못 셈 — %s: %s", type(e).__name__, e)
        return ""


def _append_hist(path: Path, row: dict) -> None:
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("date") != row["date"]]
    AIO.write_csv(path, HIST_COLS, [{k: r.get(k, "") for k in HIST_COLS} for r in rows] +
                  [{k: row.get(k, "") for k in HIST_COLS}])


def _write_fills(path: Path, fills: list[dict]) -> None:
    if not fills:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for x in fills:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")


def _hms(now: datetime) -> str:
    return now.strftime("%H%M%S")


# ── 몫 넣기·돌려주기 ─────────────────────────────────────────────────────────
def request_fund(amount: float, memo: str, now: datetime, path: Path = STATE_FILE,
                 i3_state: Path = IL.STATE_FILE) -> dict:
    """+금액 = 다음 마감 단계가 마련(예약) · −금액 = 몫 현금을 I3 로 돌려줌(즉시 — I3 장부엔 입금)."""
    today = now.strftime("%Y-%m-%d")
    st = XL.load(path)
    if not st:
        st = {"name": NAME, "created": today, "capital": 0.0, "cash": 0.0, "funded": []}
    if st.get("unsettled"):
        raise ValueError("정산 전 주문이 있다 — `--phase settle` 뒤에 다시")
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
    XL.save(st, path)
    IL.log_event("fund", {"amount": amount, "memo": memo}, path.parent / "events.jsonl")
    return st


# ── 정산 (주문 → 장부) ───────────────────────────────────────────────────────
async def settle(st: dict, broker: IL.Broker, notify: IL.Notifier, now: datetime, path: Path, events: Path,
                 fills_path: Path, i3_state: Path) -> dict:
    """st['unsettled'] 의 주문을 잔고·체결내역으로 장부에 옮긴다. 잔고를 못 읽으면 정산 전 그대로(I3 판단이 멈춘다)."""
    u = st["unsettled"]
    day, kind = u["date"], u["kind"]
    hold = await broker.holdings()
    if hold is None:
        await notify(f"⛔ [실험] 정산용 잔고 조회 실패 — {kind} {day} 정산 전 그대로(I3 판단이 멈춘다). "
                     f"`python scripts\\exp_live.py --phase settle` 다시", critical=True)
        return {"abort": "정산 잔고 조회 실패"}
    after, _px = account_qty(hold)
    try:
        raw = await broker.executions(day.replace("-", ""))
    except Exception as e:      # noqa: BLE001
        log.warning("[FILL] 체결내역 조회 실패: %s", e)
        raw = None
    fills, guessed = [], []

    def one(side: str, code: str, qty: int, otype: str, limit, ref, got: int) -> dict:
        parsed = FL.parse_fills(raw, code, "매수" if side == "buy" else "매도", u["at"]) if raw is not None else None
        x = FL.fill_record(day, side, code, qty, otype, limit, ref, parsed)
        if not x.get("fill_price") and got > 0:          # 체결가 모름 — 잔고 변화 × 기준가로 추정
            x.update(fill_qty=got, fill_price=ref, estimated=True)
            guessed.append(code)
        x["sleeve"] = NAME
        fills.append(x)
        return x

    out: dict[str, Any] = {"kind": kind, "date": day}
    cash0 = float(st.get("cash", 0.0))
    if kind == XL.OPEN_SELL:
        sold = {}
        for code, q in u["before"].items():
            if q <= 0:
                continue
            sold[code] = max(0, q - after.get(code, 0))
            one("sell", code, q, "시장가", None, u["ref"].get(code), sold[code])
        new_cash = settle_cash(cash0, fills)
        pos = st.get("position") or {}
        left = {c: after.get(c, 0) for c in CODES if after.get(c, 0) > 0}
        proceeds = new_cash - cash0
        pnl = proceeds - float(pos.get("cost", 0.0)) if pos and not left else None
        out.update(sold=sold, left=left, proceeds=round(proceeds), night_pnl=None if pnl is None else round(pnl))
        if left:
            st["position"] = {**pos, "qty": sum(left.values()), "code": next(iter(left)), "left_after_open": day}
            why = "; ".join(f"{NAMES.get(c, c)}: {w}" for c, w in (u.get("reasons") or {}).items())
            await notify(f"⚠️ [실험] {day} 아침 매도가 다 안 됐다 — 남은 {', '.join(f'{NAMES[c]} {q}주' for c, q in left.items())}"
                         f"(주문 {u.get('status')}{' — ' + why if why else ''}). 재전송 안 함 · 오늘 종가에 사지 않는다 — HTS 확인",
                         critical=True)
        else:
            st.pop("position", None)
        st["last_open"] = {"date": day, **{k: v for k, v in out.items() if k not in ("kind", "date")}}
    elif kind == XL.MORNING:
        # 아침 매매(12-11~) — 시가 매수(u['buy']) + 10시 매도(u['sell']). 산 수량은 09:00:45 잔고(u['bought']) → 없으면 잔고 변화.
        b, s = u.get("buy") or {}, u.get("sell") or {}
        sb = s.get("before") or {}
        bx = None
        if b:
            code = b["code"]
            got = u.get("bought")
            if got is None:
                got = sb.get(code, after.get(code, 0)) - (u.get("before") or {}).get(code, 0)
            bx = one("buy", code, b["qty"], "지정가", b["limit"], b["cur"], max(0, int(got)))
        sx = [one("sell", c, q, "시장가", None, (s.get("ref") or {}).get(c), max(0, q - after.get(c, 0)))
              for c, q in sb.items() if q > 0]
        new_cash = settle_cash(cash0, fills)
        left = {c: after.get(c, 0) for c in CODES if after.get(c, 0) > 0}
        bq, bp = int((bx or {}).get("fill_qty") or 0), (bx or {}).get("fill_price")
        sq = sum(int(x.get("fill_qty") or 0) for x in sx)
        sp = sum((x.get("fill_qty") or 0) * (x.get("fill_price") or 0.0) for x in sx) / sq if sq else None
        out.update(bought=bq, buy_price=bp, sold=sq, sell_price=round(sp, 2) if sp else None, left=left,
                   day_pnl=None if left else round(new_cash - cash0))
        if left:
            lq = sum(left.values())
            amt = bq * (bp or 0.0)
            st["position"] = {"code": next(iter(left)), "qty": lq,
                              "cost": round((amt + F.fee_won(amt)) * lq / bq, 2) if bq else 0.0, "price": bp, "date": day,
                              "left_after_morning": day}
            why = "; ".join(f"{NAMES.get(c, c)}: {w}" for c, w in (s.get("reasons") or {}).items())
            await notify(f"🚨 [실험] {day} 10시 매도가 다 안 됐다 — 남은 {', '.join(f'{NAMES.get(c, c)} {q}주' for c, q in left.items())}"
                         f"(매도 {s.get('status', '안 냄')}{' — ' + why if why else ''}). 재전송 안 함 · 다음 거래일 08:50 시가 "
                         f"매도가 판다(하루를 넘김) · 그날 아침 매수는 안 함. HTS 로 팔았으면 장부(data/exp/state.json)를 맞춘다",
                         critical=True)
        else:
            st.pop("position", None)
    else:
        fund, buy = u.get("fund"), u.get("buy")
        fund_done = False
        if fund:
            fsold = max(0, fund["before"] - _qty_of(hold, FUND_CODE))
            fund_done = fund.get("status") != "rejected" and fsold >= fund["k"]
            one("sell", FUND_CODE, fund["k"], "시장가", None, fund["ref"], fsold)
        if buy:
            got = max(0, after.get(buy["code"], 0) - u["before"].get(buy["code"], 0))
            one("buy", buy["code"], buy["qty"], "지정가", buy["limit"], buy["cur"], got)
            out.update(bought=got)
        fund_amt = float(fund["amount"]) if fund_done else 0.0
        new_cash = settle_cash(cash0, fills, fund_amt)
        if buy and after.get(buy["code"], 0) > 0:
            bx = fills[-1]
            amt = (bx.get("fill_qty") or 0) * (bx.get("fill_price") or 0.0)
            st["position"] = {"code": buy["code"], "qty": after[buy["code"]], "cost": round(amt + F.fee_won(amt), 2),
                              "price": bx.get("fill_price"), "date": day}
            out.update(buy_price=bx.get("fill_price"))
        if fund_done:
            st["capital"] = float(st.get("capital", 0.0)) + fund_amt
            st.setdefault("funded", []).append({"date": day, "amount": fund_amt, "memo": fund.get("memo", ""),
                                                "fund_qty": fund["k"]})
            st["funding"] = {**(st.get("funding") or {}), "status": "done", "done_on": day}
            IL.record_flow(-fund_amt, f"실험 몫({NAME}) 자금 — 488770 {fund['k']}주 매도", now, i3_state)
        out.update(fund_done=fund_done)
    if guessed:
        await notify(f"⚠️ [실험] 체결가를 못 읽어 장부 현금을 추정 — {', '.join(guessed)}. HTS 체결가로 data/exp/state.json 의 "
                     f"cash 확인 필요(차이는 I3 자산에 섞인다)", critical=True)
    _write_fills(fills_path, fills)
    st["cash"] = round(new_cash, 2)
    st.pop("unsettled", None)
    XL.save(st, path)
    out.update(cash=round(new_cash), fills=fills)
    IL.log_event("settle", out, events)
    return out


# ── 아침: 시가 동시호가 매도 ─────────────────────────────────────────────────
async def _sell_all(st: dict, broker: IL.Broker, hold: list[dict], now: datetime, path: Path, late: bool) -> dict:
    qty, px = account_qty(hold)
    today = now.strftime("%Y-%m-%d")
    sells = {c: q for c, q in qty.items() if q > 0}
    st["unsettled"] = {"kind": XL.OPEN_SELL, "date": today, "at": _hms(now), "before": qty, "ref": px, "late": late,
                       "status": "sending"}
    XL.save(st, path)                             # 주문 전에 적는다 — 주문 뒤 죽어도 '정산 전'이 남는다
    results, reasons = [], {}
    for c, q in sells.items():
        resp = await broker.place("sell", c, q)
        results.append([c, q, IL.order_status(resp)])
        if IL.order_reason(resp):
            reasons[c] = IL.order_reason(resp)          # 12-10 — 거부·불명 사유(남은 보유 알림에 싣는다)
    st["unsettled"]["status"] = ",".join(r[2] for r in results)
    st["unsettled"]["orders"] = results
    if reasons:
        st["unsettled"]["reasons"] = reasons
    XL.save(st, path)
    return {"sells": results}


async def phase_open(broker: IL.Broker, notify: IL.Notifier, now: datetime, path: Path = STATE_FILE,
                     events: Path = EVENTS_FILE, fills_path: Path = FILLS_FILE, i3_state: Path = IL.STATE_FILE,
                     dry_run: bool = True, halt: bool = False, session: MS.Session | None = None) -> dict:
    today = now.strftime("%Y-%m-%d")
    win = (session or MS.Session(today)).trade_window
    st = XL.load(path)
    if not st:
        return {"skip": "실험 몫 없음"}
    if st.get("unsettled") and st["unsettled"].get("date") != today:
        r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)      # 어제 마감 단계 정산부터
        if "abort" in r:
            return r
        st = XL.load(path)
    if st.get("unsettled"):                            # 오늘 이미 매도 주문을 냈다 — 다시 내면 두 번 판다
        return {"skip": "오늘 매도 주문을 이미 냈다 — 정산 대기(--phase settle)"}
    if not st.get("position"):
        return {"skip": "든 것 없음"}                    # 조용히 — 멈춤·첫날·어제 못 산 날
    if not win[0] <= now.time() <= win[1]:
        if now.time() > win[1]:
            await notify(f"🚨 [실험] {today} 아침 매도 시간대({win[0]:%H:%M}~{win[1]:%H:%M})를 놓쳤다 — "
                         f"{NAMES.get(st['position'].get('code'), '')} {st['position'].get('qty')}주가 남았다. "
                         f"HTS 로 팔거나 `--phase settle`(시간대 안에서만 판다)", critical=True)
        return {"skip": "매매 시간대 밖"}
    if halt:
        await notify(f"⏸️ [실험] {today} 매매 정지(EXP_HALT·I3_HALT) — 든 {NAMES.get(st['position'].get('code'), '')} "
                     f"{st['position'].get('qty')}주를 팔지 않는다(하루를 넘긴다 — 운용자 결정)", critical=True)
        return {"skip": "정지"}
    hold = await broker.holdings()
    if hold is None:
        await notify("⛔ [실험] 아침 계좌 조회 실패 — 매도 주문 못 냄. I3 매매 뒤 `--phase settle` 이 장중에 다시 판다",
                     critical=True)
        return {"abort": "계좌 조회 실패"}
    qty, _ = account_qty(hold)
    if not any(qty.values()):
        await notify(f"⚠️ [실험] {today} 장부엔 {st['position']} 인데 계좌에 실험 몫 ETF 가 없다 — 매도 안 함, HTS 확인",
                     critical=True)
        return {"abort": "계좌에 없음"}
    if dry_run:
        await notify(f"[실험 🧪 모의] {today} 아침 매도 계획 — " + " · ".join(f"{NAMES[c]} {q}주" for c, q in qty.items() if q)
                     + " (주문 안 보냄)")
        return {"dry_run": True, "plan": qty}
    r = await _sell_all(st, broker, hold, now, path, late=False)
    IL.log_event("open", r, events)
    log.info("[open] %s", r)
    return r


async def phase_settle(broker: IL.Broker, notify: IL.Notifier, now: datetime, path: Path = STATE_FILE,
                       events: Path = EVENTS_FILE, fills_path: Path = FILLS_FILE, i3_state: Path = IL.STATE_FILE,
                       dry_run: bool = True, halt: bool = False, session: MS.Session | None = None,
                       sleep_until: Sleep = _no_sleep, pause: Pause = _no_pause) -> dict:
    """정산 전 주문을 장부에. 아침 주문을 못 냈고 매매 시간대 안이면 지금 장중 시장가로 판다(처음 내는 주문 — 재전송 아님)."""
    today = now.strftime("%Y-%m-%d")
    ses = session or MS.Session(today)
    st = XL.load(path)
    if not st:
        return {"skip": "실험 몫 없음"}
    u = st.get("unsettled")
    if not u:
        win = ses.trade_window
        if not (st.get("position") and not dry_run and not halt and win[0] <= now.time() <= win[1]):
            return {"skip": "정산할 것 없음"}
        hold = await broker.holdings()
        if hold is None or not any(account_qty(hold)[0].values()):
            return {"skip": "계좌 조회 실패 또는 계좌에 없음 — 마감 단계가 다시 본다"}
        late = await _sell_all(st, broker, hold, now, path, late=True)
        await notify(f"⚠️ [실험] {today} 아침 매도 주문을 못 내 지금 장중 시장가로 판다 — {late['sells']}", critical=True)
        await pause(FUND_SETTLE_S)
        st = XL.load(path)
        u = st["unsettled"]
    elif u["kind"] == XL.MORNING and u["date"] == today and now.time() < ses.morning_settle_at:
        return {"skip": "오늘 아침 매매 진행 중 — 아침 단계(10:01)가 정산한다"}       # I3 매매 배치 끝(09:00:45) — 팔면 안 된다
    elif u["date"] == today:
        await sleep_until({XL.OPEN_SELL: ses.settle_at, XL.MORNING: ses.morning_settle_at}.get(u["kind"], ses.close_settle_at))
        await pause(SETTLE_PAD_S)
    r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)
    if "abort" not in r and r["kind"] == XL.OPEN_SELL:
        pnl = r.get("night_pnl")
        cap = float(st.get("capital", 0.0))
        await notify(f"[실험] {r['date']} 아침 매도 — " + " · ".join(f"{NAMES[x['code']]} {x['fill_qty']}주 @{x['fill_price']:,.0f}"
                                                               + ("(추정)" if x.get("estimated") else "")
                                                               for x in r["fills"] if x.get("fill_price"))
                     + (f" · 밤사이 {pnl:+,.0f}원" + (f"({pnl / cap:+.2%})" if cap else "") if pnl is not None else "")
                     + f" · 몫 현금 {r['cash']:,}원")
    elif "abort" not in r and r["kind"] == XL.MORNING:
        await notify(f"[실험] {r['date']} 아침 매매 정산(수동) — 매수 {r.get('bought', 0)}주 · 매도 {r.get('sold', 0)}주"
                     + (f" · 남은 {r['left']}" if r.get("left") else "") + f" · 몫 현금 {r['cash']:,}원")
    elif "abort" not in r:
        await notify(f"[실험] {r['date']} 마감 단계 정산(수동) — 매수 {r.get('bought', 0)}주"
                     + (" · 몫 마련 확인" if r.get("fund_done") else "") + f" · 몫 현금 {r['cash']:,}원")
    log.info("[settle] %s", json.dumps({k: v for k, v in r.items() if k != "fills"}, ensure_ascii=False, default=str))
    return r


# ── 오후: 판단 → 종가 동시호가 매수 ──────────────────────────────────────────
async def _record_day(st: dict, path: Path, hist: Path, today: str, final: bool = True, key: str = "last_close",
                      **kw) -> dict:
    """history 한 줄. final=False 면 '오늘 그 단계를 마침'(st[key] — 마감 last_close · 아침 last_morning)으로 적지 않는다
    (판단 실패·남은 보유 — 고친 뒤 다시 돌릴 수 있게)."""
    cash, capital = float(st.get("cash", 0.0)), float(st.get("capital", 0.0))
    pos = st.get("position") or {}
    pos_val = float(pos.get("cost", 0.0)) if pos.get("date") == today else 0.0
    equity = cash + pos_val
    lo = st.get("last_open") or {}
    row = {"date": today, "cash": round(cash), "position": f"{pos.get('code')}×{pos.get('qty')}" if pos else "",
           "equity": round(equity), "capital": round(capital),
           "ret_pct": round((equity / capital - 1) * 100, 3) if capital > 0 else "",
           "floor": round(capital * (1 - LOSS_LIMIT)), "night_pnl": lo.get("night_pnl") if lo.get("date") == today else "",
           **kw}
    if final:
        st[key] = row
        XL.save(st, path)
    _append_hist(hist, row)
    return row


async def _send_buy(u: dict, st: dict, path: Path, broker: IL.Broker, notify: IL.Notifier, pause: Pause,
                    tcode: str, avail: float, what: str = "종가 매수", limit_of: Callable[[float], int] | None = None) -> None:
    """매수 주문(종가 · 12-11~ 시가) — u['buy'] 에 status·reason 을 남긴다(12-10 사고: 거부 사유를 버렸다).

    키움이 **확실히 거부**(`order_status` rejected — return_code≠0 · 보내기 전 점검 실패 · HTTP 4xx, 주문번호 없음)했으면 주문이
    없으니 `BUY_RETRY_S` 뒤 현재가·주문가능금액을 다시 읽어 **한 번만** 다시 낸다(동시호가 안). 첫 주문은 u['buy']['first'].
    단 **509247(파생상품 ETF 거래신청 없음)은 계좌 설정이라 다시 내도 같다** — 다시 내지 않고 「거래신청」 critical(12-11 점검).
    응답 불명(unknown)은 다시 내지 않는다 — 키움이 받았을 수 있다(잔고 대조).
    limit_of(기준가) → 다시 낼 때의 지정가(종가 `IL.limit_price` · 시가 `auction_limit` — 기준가 = max(현재가, 전일 종가))."""
    limit_of = limit_of or IL.limit_price
    b = u["buy"]
    resp = await broker.place("buy", tcode, b["qty"], b["limit"])
    b.update(status=IL.order_status(resp), reason=IL.order_reason(resp))
    XL.save(st, path)
    if b["status"] == "rejected" and NEED_SIGNUP in (b["reason"] or ""):
        b["first"] = {k: b[k] for k in ("qty", "limit", "cur", "status", "reason")}
        b["retry"] = "안 함 — 계좌 설정(파생상품 ETF 거래신청)"
        XL.save(st, path)
        await notify(f"⛔ [실험] {what} {NAMES[tcode]} {b['qty']}주 거부 — {b['reason']} · 파생상품 ETF 거래신청이 없다(영웅문4 [0723] "
                     f"또는 영웅문S# 거래신청 > ETF거래신청 — 운용자). 다시 내도 같아 다시 내지 않음 · 오늘 매수 없음(현금)",
                     critical=True)
        return
    if b["status"] == "rejected":
        b["first"] = {k: b[k] for k in ("qty", "limit", "cur", "status", "reason")}
        await notify(f"⚠️ [실험] {what} {NAMES[tcode]} {b['qty']}주(지정가 {b['limit']:,}) 거부 — {b['reason'] or '사유 없음'} · "
                     f"{BUY_RETRY_S:.0f}초 뒤 한 번 다시", critical=True)
        await pause(BUY_RETRY_S)
        cur = await broker.price(tcode)
        ref = max(float(cur or 0), float(b.get("prev_close") or 0))
        lim = limit_of(ref) if ref > 0 else 0
        ok_cash = await broker.orderable(tcode, lim) if lim else None
        q = min(IL.affordable(avail, lim), IL.affordable(ok_cash, lim)) if ok_cash is not None and lim else 0
        if q > 0:
            b.update(qty=q, limit=lim, cur=cur, orderable=round(ok_cash), status="sending", reason="", retry=True)
            XL.save(st, path)                     # 다시 내기 전에 적는다
            resp = await broker.place("buy", tcode, q, lim)
            b.update(status=IL.order_status(resp), reason=IL.order_reason(resp))
        else:
            b["retry"] = f"못 냄 — 현재가 {cur} · 주문가능 {ok_cash} · 수량 0"
        XL.save(st, path)
    if b["status"] == "unknown":
        await notify(f"⚠️ [실험] {what} {NAMES[tcode]} {b['qty']}주 응답 불명 — 재전송 안 함, 잔고로 확인"
                     + (f" · {b['reason']}" if b.get("reason") else ""), critical=True)
    elif b["status"] == "rejected":
        head = "또 거부" if b.get("retry") is True else f"다시 못 냄({b.get('retry')})"
        await notify(f"⛔ [실험] {what} {NAMES[tcode]} {head} — {b.get('reason') or b['first'].get('reason') or '사유 없음'} · "
                     f"오늘 매수 없음(현금). 사유를 보고 고친다", critical=True)


def _buy_note(b: dict, bought: int, none: str = "체결 없음(종가가 지정가 위?)") -> str:
    """장부 메모 — 거부·불명·미체결을 가른다(12-10 전엔 거부도 '체결 없음(종가가 지정가 위?)'로 적혔다). none = 미체결 문구."""
    first = (b.get("first") or {}).get("reason") or "사유 없음"
    if bought:
        return f"매수(첫 주문 거부 — {first} · 다시 주문)" if b.get("first") else ""
    if b.get("status") == "rejected":
        if b.get("retry") is True:
            return f"주문 거부 2번 — {b.get('reason') or first}"
        return f"주문 거부 — {b.get('reason') or first}"
    if b.get("status") == "unknown":
        return "응답 불명 — 체결 없음(잔고 대조)"
    return none


async def phase_close(market: IL.Market, broker: IL.Broker, notify: IL.Notifier, now: datetime,
                      path: Path = STATE_FILE, events: Path = EVENTS_FILE, fills_path: Path = FILLS_FILE,
                      hist: Path = HIST_FILE, i3_state: Path = IL.STATE_FILE, asker=None, dry_run: bool = True,
                      halt: bool = False, session: MS.Session | None = None, sleep_until: Sleep = _no_sleep,
                      pause: Pause = _no_pause) -> dict:
    """asker(now) → {'row': {'direction': ±1, 'confidence': %, 'reason': …}} — 실전은 `llm_news_n3.run`."""
    today = now.strftime("%Y-%m-%d")
    ses = session or MS.Session(today)
    win = ses.close_window
    st = XL.load(path)
    if not st:
        return {"skip": "실험 몫 없음"}
    tag = "🧪 모의" if dry_run else "💰 실전"
    done = (st.get("last_close") or {}).get("date") == today
    if not win[0] <= now.time() <= win[1]:
        if now.time() > win[1] and not done:
            await notify(f"🚨 [실험] {today} 마감 단계를 시간대({win[0]:%H:%M}~{win[1]:%H:%M}) 밖 {now:%H:%M} 에 돌았다 — "
                         f"오늘 매수 없음(현금). 정산이 남았으면 `--phase settle`", critical=True)
        return {"skip": "마감 단계 시간대 밖"}
    if done:
        return {"skip": "오늘 이미 마감 단계를 마침"}
    if st.get("unsettled"):
        r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)
        if "abort" in r:
            return r
        st = XL.load(path)
    if (st.get("position") or {}).get("date") == today:     # 마감 단계가 사고 죽은 뒤 재실행 — 다시 사지 않는다
        row = await _record_day(st, path, hist, today, note="오늘 이미 매수(재실행 — 정산만)")
        await notify(f"ℹ️ [실험] {today} 오늘 이미 {NAMES.get(st['position']['code'])} {st['position']['qty']}주를 샀다 — "
                     f"정산만 하고 끝(몫 현금 {row['cash']:,}원)")
        return {"skip": "오늘 이미 매수", **row}
    if halt:
        await notify(f"⏸️ [실험] {today} 매매 정지(EXP_HALT·I3_HALT) — 오늘 사지 않는다")
        return {"skip": "정지"}
    if st.get("halted"):
        h = st["halted"]
        row = await _record_day(st, path, hist, today, note=f"멈춤({h.get('date')})")
        await notify(f"⏸️ [실험] {today} 멈춤 중({h.get('date')} {h.get('reason', '')}) — 몫 현금 {row['cash']:,}원. "
                     f"다시 시작·몫 돌려주기는 운용자 결정")
        return {"halted": h}
    recent = await market.recent(K.BASE)
    if today not in (recent or {}):
        crit = not recent
        await notify(f"{'⛔' if crit else 'ℹ️'} [실험] {today} 키움에 오늘 KODEX200 일봉이 "
                     f"{'없다(조회 실패) — 오늘 매수 없음' if crit else '없다 — 휴장이면 정상, 매수 없음'}", critical=crit)
        return {"skip": "오늘 일봉 없음"}
    hold = await broker.holdings()
    if hold is None:
        await notify(f"⛔ [실험] {today} 계좌 조회 실패 — 오늘 매수 없음(보유 0 으로 믿지 않는다)", critical=True)
        return {"abort": "계좌 조회 실패"}
    qty, _ = account_qty(hold)
    if any(qty.values()):
        await notify(f"⛔ [실험] {today} 실험 몫 ETF 가 아직 계좌에 있다({qty}) — 아침 매도가 안 됐다. 오늘 사지 않는다(HTS 확인)",
                     critical=True)
        row = await _record_day(st, path, hist, today, final=False, note="남은 보유 — 매수 안 함")
        return {"abort": "남은 보유", **row}
    # 판단
    try:
        ans = (await asker(now))["row"]
        side, conf = int(ans["direction"]), ans.get("confidence")
    except Exception as e:      # noqa: BLE001
        log.exception("[close] N3 실패")
        await notify(f"⛔ [실험] {today} Claude N3 판단 실패 — 오늘 매수 없음(현금). {type(e).__name__}: {str(e)[:200]} · "
                     f"15:20 전이면 `python scripts\\exp_live.py --phase close` 재실행", critical=True)
        row = await _record_day(st, path, hist, today, final=False, note=f"N3 실패 — {type(e).__name__}")
        return {"abort": "N3 실패", **row}
    cash, capital = float(st.get("cash", 0.0)), float(st.get("capital", 0.0))
    funding = st.get("funding") if (st.get("funding") or {}).get("status") == "pending" else None
    floor = capital * (1 - LOSS_LIMIT)
    base = {"n3": side, "n3_conf": conf, "side": side}
    if capital > 0 and cash <= floor:
        st["halted"] = {"date": today, "reason": f"손실 한도 — 몫 현금 {cash:,.0f}원 ≤ {floor:,.0f}원"
                                                 f"(넣은 돈 {capital:,.0f}원의 {1 - LOSS_LIMIT:.0%})", "cash": round(cash)}
        row = await _record_day(st, path, hist, today, **{**base, "side": 0}, note="손실 한도 — 멈춤")
        await notify(f"🛑 [실험] {today} 손실 한도 도달 — {st['halted']['reason']}. 오늘부터 사지 않고 멈춘다(운용자 결정 전까지)",
                     critical=True)
        return {"halted": st["halted"], **row}
    if capital <= 0 and not funding:
        row = await _record_day(st, path, hist, today, **{**base, "side": 0}, note="몫 없음")
        return {"skip": "몫 없음(돌려받음) — 다시 넣으려면 --phase fund", **row}
    tcode = CODE_OF[side]
    fund_k, fund_px, fund_have = 0, _px_of(hold, FUND_CODE), _qty_of(hold, FUND_CODE)
    if funding:
        try:
            i3 = IL.load_state(i3_state)
        except Exception as e:      # noqa: BLE001
            await notify(f"⛔ [실험] I3 상태를 못 읽어 몫 마련 중단 — {type(e).__name__}: {str(e)[:120]}", critical=True)
            return {"abort": "I3 상태 읽기 실패"}
        if i3.get("pending") and i3.get("traded_on") != today:
            await notify(f"⚠️ [실험] {today} I3 대기 판단이 아직 매매되지 않아 몫 마련을 미룬다(488770 이 겹친다) — 다음 거래일",
                         critical=True)
            row = await _record_day(st, path, hist, today, **{**base, "side": 0}, note="몫 마련 미룸(I3 대기)")
            return {"skip": "I3 매매 대기 — 몫 마련 미룸", **row}
        fund_k = fund_shares(funding["amount"], fund_px)
        if fund_k <= 0 or fund_k > fund_have:
            await notify(f"⛔ [실험] 몫 마련 불가 — 488770 {fund_have}주 · 필요 {fund_k}주(현재가 {fund_px:,.0f}) — 매수 안 함",
                         critical=True)
            return {"abort": "몫 마련 수량"}
    avail_guess = cash + (float(funding["amount"]) if funding else 0.0)
    if dry_run:
        row = await _record_day(st, path, hist, today, **base, note="모의 — 주문 미전송")
        await notify(f"[실험 {tag}] {today} Claude N3 {side:+d}({conf}%) → 종가에 {_side_txt(side)} 약 {avail_guess:,.0f}원어치"
                     + (f" · 몫 마련 488770 {fund_k}주 매도" if fund_k else "") + " (주문 안 보냄)")
        return {"dry_run": True, **row}

    u = {"kind": "close", "date": today, "at": _hms(now), "before": qty, "fund": None, "buy": None}
    st["unsettled"] = u
    XL.save(st, path)                             # 주문 전에 적는다
    fund_done = False
    if fund_k:
        u["fund"] = {"k": fund_k, "before": fund_have, "ref": fund_px, "amount": float(funding["amount"]),
                     "memo": funding.get("memo", ""), "status": "sending"}
        XL.save(st, path)
        resp = await broker.place("sell", FUND_CODE, fund_k)                                  # 장중 시장가
        u["fund"]["status"], u["fund"]["reason"] = IL.order_status(resp), IL.order_reason(resp)
        XL.save(st, path)
        await pause(FUND_SETTLE_S)
        mid = await broker.holdings()
        fund_done = (mid is not None and u["fund"]["status"] != "rejected"
                     and fund_have - _qty_of(mid, FUND_CODE) >= fund_k)
        if not fund_done:
            await notify(f"⚠️ [실험] 몫 마련 매도(488770 {fund_k}주)가 확인되지 않아 매수 안 함 — 결과 {u['fund']['status']}"
                         + (f"({u['fund']['reason']})" if u["fund"]["reason"] else "") + " · "
                         f"잔고 {'조회 실패' if mid is None else _qty_of(mid, FUND_CODE)}. 몫은 마련 대기 그대로", critical=True)
    avail = cash + ((float(funding["amount"]) - F.fee_won(fund_k * fund_px)) if fund_done else 0.0)
    buy_note = ""
    if fund_k and not fund_done:
        buy_note = "몫 마련 확인 안 됨"
    else:
        await sleep_until(ses.close_buy_at)              # 장 마감 동시호가(15:20~15:30) 안
        cur = await broker.price(tcode)
        if not cur or cur <= 0:
            await notify(f"⛔ [실험] {tcode} 현재가 조회 실패 — 오늘 매수 없음", critical=True)
            buy_note = "현재가 없음"
        else:
            lim = IL.limit_price(cur)
            ok_cash = await broker.orderable(tcode, lim)
            q = min(IL.affordable(avail, lim), IL.affordable(ok_cash, lim)) if ok_cash is not None else 0
            if ok_cash is None or q <= 0:
                await notify(f"⚠️ [실험] {tcode} 살 수량 0 — 몫 현금 {avail:,.0f}원 · 주문가능 "
                             f"{'조회 실패' if ok_cash is None else f'{ok_cash:,.0f}원'} · 지정가 {lim:,}원", critical=True)
                buy_note = "살 수량 0"
            else:
                u["buy"] = {"code": tcode, "qty": q, "limit": lim, "cur": cur, "avail": round(avail),
                            "orderable": round(ok_cash), "status": "sending"}
                XL.save(st, path)
                await _send_buy(u, st, path, broker, notify, pause, tcode, avail)
                await sleep_until(ses.close_settle_at)     # 종가 체결(15:30) 뒤 대조
                await pause(SETTLE_PAD_S)
    r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)
    if "abort" in r:
        return r
    st = XL.load(path)
    pos = st.get("position") or {}
    bought = pos.get("qty") if pos.get("date") == today else 0
    if u.get("buy") and not buy_note:
        buy_note = _buy_note(u["buy"], bought)
    row = await _record_day(st, path, hist, today, **base, buy_qty=bought or 0, buy_price=pos.get("price") or "",
                            note=buy_note or ("몫 마련 + 매수" if r.get("fund_done") else "매수"))
    lo = st.get("last_open") or {}
    night = lo.get("night_pnl") if lo.get("date") == today else None
    await notify(f"[실험 {tag}] {today} Claude N3 {side:+d}({conf}% · {ans.get('reason', '')[:80]}) → "
                 + (f"종가 {NAMES[tcode]} {bought}주 @{pos.get('price'):,.0f}" if bought else f"매수 없음({buy_note})")
                 + (f" · 몫 {funding['amount']:,.0f}원 마련(I3 장부 출금)" if r.get("fund_done") else "")
                 + (f" · 오늘 아침 밤사이 손익 {night:+,}원" if night is not None else "")
                 + f" · 몫 평가 {row['equity']:,}원" + (f"({row['ret_pct']:+.2f}%)" if row["ret_pct"] != "" else "")
                 + " · 내일 08:50 시가 매도")
    return {**row, "settle": {k: v for k, v in r.items() if k != "fills"}}


# ── 아침: 08:40 N4 → 08:55 시가 동시호가 지정가 매수 → 10:00 시장가 매도 (12-11 운용자 "바꾸자") ──────────────
def etf_tick(price: float) -> int:
    """KRX ETF 호가 단위 — 2,000원 미만 1원 · 이상 5원."""
    return 1 if price < 2000 else 5


def auction_limit(ref: float, pct: float = MORNING_LIMIT_PCT) -> int:
    """시가 동시호가 매수 지정가 = 기준가 × (1 + pct), 호가 단위 올림. 동시호가는 한 값(시가)에 체결되니 지정가가 높아도 시가에 산다 —
    pct 는 '밤 갭이 이만큼 넘게 위로 열리면 안 산다'는 상한이자, 주문가능금액을 지정가로 잡는 몫(투입 ≈ 1/(1+pct))."""
    t = etf_tick(ref * (1 + pct))
    return int(math.ceil(ref * (1 + pct) / t) * t)


async def _cancel_open_buys(code: str, outstanding, cancel, notify: IL.Notifier, today: str) -> dict:
    """그 종목 미체결 매수를 찾아 취소 — 미체결 조회 실패는 '없음'으로 믿지 않는다(outstanding None + critical).
    ok = 조회가 됐고 취소가 전부 받아졌다(취소할 것이 없었으면 그것도 ok)."""
    rows = await outstanding(code)
    if rows is None:
        await notify(f"⚠️ [실험] {today} {NAMES.get(code, code)} 미체결 조회 실패 — 취소 확인 못 함(10:00 에 다시 본다 · HTS 확인)",
                     critical=True)
        return {"outstanding": None, "cancels": [], "ok": False}
    res = []
    for r in rows:
        c = await cancel(r["ord_no"], code, r["qty"])
        res.append({"ord_no": r["ord_no"], "qty": r["qty"], "status": IL.order_status(c), "reason": IL.order_reason(c)})
    return {"outstanding": rows, "cancels": res, "ok": all(x["status"] == "ok" for x in res)}


def exit_line_hit(entry: float, price: float, stop: float = EXIT_STOP, target: float = EXIT_TARGET) -> str | None:
    """손절·목표 선 — `lab_morning_stop.exit_lines` 와 같은 비교(손절을 먼저 본다). 선은 체결가(시가) 기준 고정."""
    if price <= entry * (1 - stop):
        return "stop"
    if price >= entry * (1 + target):
        return "target"
    return None


async def _entry_price(broker: IL.Broker, u: dict, code: str, mid: list[dict] | None) -> tuple[float, str]:
    """오늘 시가 매수의 체결가 — 체결내역(정산과 같은 해석 `i3_fills.parse_fills`) → 안 되면 잔고 매입단가. 못 읽으면 (0, '')."""
    try:
        pf = FL.parse_fills(await broker.executions(u["date"].replace("-", "")), code, "매수", u["at"])
        if pf and pf[1] > 0 and pf[2] > 0:
            return float(pf[2]), "체결내역"
    except Exception as e:      # noqa: BLE001
        log.warning("[morning] 체결내역으로 매수가를 못 읽음: %s", e)
    avg = next((float(h.get("avg") or 0) for h in (mid or []) if h["symbol"] == code), 0.0)
    return (avg, "잔고 매입단가") if avg > 0 else (0.0, "")


async def _watch_lines(u: dict, st: dict, path: Path, broker: IL.Broker, ses: MS.Session, code: str, entry: float,
                       day, sleep_until: Sleep, clock: Callable[[], datetime] | None) -> dict | None:
    """09:06:03 ~ 09:59:03 매 분 현재가 — 손절·목표 선에 닿으면 {'why','at','price'}, 끝까지 안 닿으면 None(10:00 매도).
    현재가를 못 읽은 분은 건너뛴다(선 판단 없음 — 10:00 매도는 그대로). clock 이 있으면 늦게 깬 분을 건너뛴다."""
    lines = {"entry": entry, "stop": round(entry * (1 - EXIT_STOP), 2), "target": round(entry * (1 + EXIT_TARGET), 2),
             "misses": 0, "skipped": 0}
    u["lines"] = lines
    XL.save(st, path)
    base = datetime.combine(day, ses.open)
    last = int(MS.MORNING_SELL_FROM_OPEN.total_seconds() // 60) - 1     # 59 — 그 봉 종가에 닿으면 10:00 매도와 같다
    for k in range(EXIT_CHECK_FROM, last):
        when = base + timedelta(minutes=k + 1, seconds=EXIT_POLL_LAG_S)
        if clock is not None and clock() > when + timedelta(seconds=EXIT_LATE_S):
            lines["skipped"] += 1
            continue
        await sleep_until(when.time())
        px = await broker.price(code)
        if not px:
            lines["misses"] += 1
            continue
        why = exit_line_hit(entry, float(px))
        if why:
            return {"why": why, "at": when.strftime("%H%M%S"), "price": float(px)}
    return None


async def _sell_on_line(u: dict, st: dict, path: Path, broker: IL.Broker, notify: IL.Notifier, pause: Pause,
                        hit: dict, today: str) -> bool:
    """선에 닿음 — 든 실험 몫 ETF 전부 장중 시장가. True = 받아졌거나 불명(다시 내지 않는다 — 정산이 잔고로 본다) ·
    False = 계좌 조회 실패·확실한 거부 → 10:00 매도 길이 잔고를 다시 보고 판다."""
    u["exit"] = hit
    what = EXIT_TXT[hit["why"]]
    hold = None
    for _ in range(3):                                  # 계좌 조회가 잠깐 안 되면 10초 간격 3번
        hold = await broker.holdings()
        if hold is not None:
            break
        await pause(10.0)
    if hold is None:
        XL.save(st, path)
        await notify(f"🚨 [실험] {today} {what} 선에 닿았는데({hit['price']:,.0f}) 계좌 조회 실패 — 10시에 다시 보고 판다",
                     critical=True)
        return False
    if not any(account_qty(hold)[0].values()):
        XL.save(st, path)
        return False
    await _sell_morning(u, st, path, broker, notify, pause, hold, hit["at"], what=f"{what} 매도")
    sts = [o[2] for o in u["sell"]["orders"]]
    if sts and (all(s == "ok" for s in sts) or "unknown" in sts):
        await pause(SETTLE_PAD_S)
        return True
    u["sell_on_line_rejected"] = u.pop("sell")
    XL.save(st, path)
    await notify(f"🚨 [실험] {today} {what} 매도가 거부됐다({sts}) — 10시에 다시 판다", critical=True)
    return False


async def _sell_morning(u: dict, st: dict, path: Path, broker: IL.Broker, notify: IL.Notifier, pause: Pause,
                        hold: list[dict], at: str, what: str = "10시 매도") -> None:
    """10:00(또는 손절·목표 선) — 든 실험 몫 ETF 전부 장중 시장가. 확실한 거부(509247 제외)면 BUY_RETRY_S 뒤 한 번만 다시 ·
    불명은 다시 내지 않는다."""
    qty, px = account_qty(hold)
    sells = {c: q for c, q in qty.items() if q > 0}
    u["sell"] = {"at": at, "before": qty, "ref": px, "orders": [], "reasons": {}, "status": "sending"}
    XL.save(st, path)                               # 주문 전에 적는다
    for c, q in sells.items():
        resp = await broker.place("sell", c, q)
        s, why = IL.order_status(resp), IL.order_reason(resp)
        if s == "rejected" and NEED_SIGNUP not in why:
            await notify(f"⚠️ [실험] {what} {NAMES[c]} {q}주 거부 — {why or '사유 없음'} · {BUY_RETRY_S:.0f}초 뒤 한 번 다시",
                         critical=True)
            await pause(BUY_RETRY_S)
            resp = await broker.place("sell", c, q)
            s, why = IL.order_status(resp), IL.order_reason(resp) or why
        u["sell"]["orders"].append([c, q, s])
        if why:
            u["sell"]["reasons"][c] = why
    u["sell"]["status"] = ",".join(o[2] for o in u["sell"]["orders"]) or "없음"
    XL.save(st, path)


async def phase_morning(market: IL.Market, broker: IL.Broker, notify: IL.Notifier, now: datetime,
                        path: Path = STATE_FILE, events: Path = EVENTS_FILE, fills_path: Path = FILLS_FILE,
                        hist: Path = HIST_FILE, i3_state: Path = IL.STATE_FILE, asker=None, dry_run: bool = True,
                        halt: bool = False, session: MS.Session | None = None, sleep_until: Sleep = _no_sleep,
                        pause: Pause = _no_pause, outstanding=None, cancel=None,
                        closed: frozenset[str] | set[str] = frozenset(),
                        clock: Callable[[], datetime] | None = None) -> dict:
    """asker(now) → {'row': {'direction': ±1, 'confidence': %, 'reason': …}} — 실전은 `llm_news_n4.run`(아침 일지를 기다린 뒤).
    outstanding(code) → [{ord_no, qty}] | None(모름) · cancel(ord_no, code, qty) → 응답 — 실전은 `order_probe` 의 같은 길
    (ka10075 미체결 · MCP cancel_order). closed = 일정 파일의 휴장일(`market_session.closed_days`).
    clock = 지금 시각(실전 datetime.now — 손절·목표 확인에서 늦게 깬 분을 건너뛴다, 시험은 None)."""
    today = now.strftime("%Y-%m-%d")
    ses = session or MS.Session(today)
    st = XL.load(path)
    if not st:
        return {"skip": "실험 몫 없음"}
    tag = "🧪 모의" if dry_run else "💰 실전"
    u0 = st.get("unsettled") or {}
    if (st.get("last_morning") or {}).get("date") == today or (u0.get("kind") == XL.MORNING and u0.get("date") == today):
        return {"skip": "오늘 아침 단계를 이미 돌았다(또는 진행 중)"}
    if today in closed:
        await notify(f"ℹ️ [실험] {today} 휴장(일정 파일) — 아침 매매 없음")
        return {"skip": "휴장"}
    if not ses.morning_window[0] <= now.time() < ses.morning_buy_at:
        if now.time() >= ses.morning_buy_at:
            await notify(f"🚨 [실험] {today} 아침 단계가 매수 시각({ses.morning_buy_at:%H:%M}) 뒤 {now:%H:%M} 에 돌았다 — "
                         f"오늘 매수 없음(현금)", critical=True)
        return {"skip": "아침 단계 시간대 밖"}
    if u0:                                              # 지난 것 — 정산부터(아침·마감 단계가 못 마친 것)
        r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)
        if "abort" in r:
            return r
        st = XL.load(path)
    if halt:
        await notify(f"⏸️ [실험] {today} 매매 정지(EXP_HALT·I3_HALT) — 오늘 아침 매매 안 함")
        return {"skip": "정지"}
    if st.get("halted"):
        h = st["halted"]
        row = await _record_day(st, path, hist, today, key="last_morning", rule=RULE, note=f"멈춤({h.get('date')})")
        await notify(f"⏸️ [실험] {today} 멈춤 중({h.get('date')} {h.get('reason', '')}) — 몫 현금 {row['cash']:,}원. "
                     f"다시 시작·몫 돌려주기는 운용자 결정")
        return {"halted": h}
    if st.get("position"):                              # 어제 못 판 것 — 08:50 아침 매도 단계(I3 매매 배치 맨 앞)가 판다
        row = await _record_day(st, path, hist, today, final=False, key="last_morning", rule=RULE,
                                note="남은 보유 — 매수 안 함")
        await notify(f"⛔ [실험] {today} 장부에 남은 보유({NAMES.get(st['position'].get('code'), '')} {st['position'].get('qty')}주) — "
                     f"08:50 아침 매도가 판다. 오늘 아침 매수는 안 함", critical=True)
        return {"abort": "남은 보유", **row}
    cash, capital = float(st.get("cash", 0.0)), float(st.get("capital", 0.0))
    floor = capital * (1 - LOSS_LIMIT)
    if capital <= 0:
        row = await _record_day(st, path, hist, today, key="last_morning", rule=RULE, side=0, note="몫 없음")
        return {"skip": "몫 없음(돌려받음) — 다시 넣으려면 --phase fund", **row}
    if cash <= floor:
        st["halted"] = {"date": today, "reason": f"손실 한도 — 몫 현금 {cash:,.0f}원 ≤ {floor:,.0f}원"
                                                 f"(넣은 돈 {capital:,.0f}원의 {1 - LOSS_LIMIT:.0%})", "cash": round(cash)}
        row = await _record_day(st, path, hist, today, key="last_morning", rule=RULE, side=0, note="손실 한도 — 멈춤")
        await notify(f"🛑 [실험] {today} 손실 한도 도달 — {st['halted']['reason']}. 오늘부터 사지 않고 멈춘다(운용자 결정 전까지)",
                     critical=True)
        return {"halted": st["halted"], **row}
    # 판단 — 개장 20분 전(아침 일지 08:30 뒤)
    await sleep_until(ses.morning_ask_at)
    try:
        ans = (await asker(now))["row"]
        side, conf = int(ans["direction"]), ans.get("confidence")
        if side not in CODE_OF:
            raise ValueError(f"방향 {side}")
    except Exception as e:      # noqa: BLE001
        log.exception("[morning] N4 실패")
        await notify(f"⛔ [실험] {today} Claude N4 판단 실패 — 오늘 아침 매수 없음(현금). {type(e).__name__}: {str(e)[:200]} · "
                     f"{ses.morning_buy_at:%H:%M} 전이면 `python scripts\\exp_live.py --phase morning` 재실행", critical=True)
        row = await _record_day(st, path, hist, today, final=False, key="last_morning", rule=RULE,
                                note=f"N4 실패 — {type(e).__name__}")
        return {"abort": "N4 실패", **row}
    tcode = CODE_OF[side]
    base = {"n4": side, "n4_conf": conf, "side": side, "rule": RULE}
    if dry_run:
        row = await _record_day(st, path, hist, today, key="last_morning", **base, note="모의 — 주문 미전송")
        await notify(f"[실험 {tag}] {today} Claude N4 {side:+d}({conf}%) → 시가에 {_side_txt(side)} 약 {cash:,.0f}원어치 → "
                     f"손절 −{EXIT_STOP:.1%}·목표 +{EXIT_TARGET:.1%} 아니면 {ses.morning_sell_at:%H:%M} 매도 (주문 안 보냄)")
        return {"dry_run": True, **row}
    # 개장 5분 전 — 시가 동시호가 안 · I3 매매(08:50 잔고로 수량을 정한다) 뒤
    await sleep_until(ses.morning_buy_at)
    hold = await broker.holdings()
    st = XL.load(path)                                  # 08:50 I3 매매 배치(아침 매도 단계)가 바꿨을 수 있다
    held = account_qty(hold)[0] if hold is not None else {}
    if hold is None or any(held.values()) or st.get("unsettled") or st.get("position"):
        why = ("계좌 조회 실패" if hold is None else f"실험 몫 ETF 가 계좌에 있다({held})" if any(held.values())
               else "장부 정산 전·남은 보유")
        await notify(f"⛔ [실험] {today} 아침 매수 전 확인 실패 — {why}. 오늘 매수 없음(HTS 확인)", critical=True)
        row = await _record_day(st, path, hist, today, final=False, key="last_morning", **base, note=f"매수 전 확인 실패 — {why}")
        return {"abort": why, **row}
    bars = await market.recent(tcode)
    prev = [d for d in sorted(bars or {}) if d < today]
    prev_close = float((bars or {})[prev[-1]].get("close") or 0) if prev else 0.0
    cur = float(await broker.price(tcode) or 0)
    ref = max(prev_close, cur)
    lim = auction_limit(ref) if ref > 0 else 0
    ok_cash = await broker.orderable(tcode, lim) if lim else None
    q = min(IL.affordable(cash, lim), IL.affordable(ok_cash, lim)) if ok_cash is not None and lim else 0
    if q <= 0:
        why = ("기준가 없음(전일 종가·현재가 조회 실패)" if not lim else
               f"몫 현금 {cash:,.0f}원 · 주문가능 {'조회 실패' if ok_cash is None else f'{ok_cash:,.0f}원'} · 지정가 {lim:,}원")
        await notify(f"⚠️ [실험] {today} {NAMES[tcode]} 살 수량 0 — {why}", critical=True)
        row = await _record_day(st, path, hist, today, key="last_morning", **base, note="살 수량 0")
        return {"skip": "살 수량 0", **row}
    u = {"kind": XL.MORNING, "date": today, "at": _hms(now), "before": held, "side": side,
         "buy": {"code": tcode, "qty": q, "limit": lim, "cur": ref, "prev_close": prev_close, "pre_open_price": cur,
                 "avail": round(cash), "orderable": round(ok_cash), "status": "sending"}}
    st["unsettled"] = u
    XL.save(st, path)                                   # 주문 전에 적는다 — 주문 뒤 죽어도 '정산 전'이 남는다
    await _send_buy(u, st, path, broker, notify, pause, tcode, cash, what="시가 매수", limit_of=auction_limit)
    b = u["buy"]
    if b["status"] == "ok":
        # 12-16 운용자 "텔레그램에는 뭐 산다고 알림없이, 9시에 인버스를 샀네" — 실전은 10:01 정산 한 통뿐이었다(모의만 미리 알렸다).
        # 거부·불명은 `_send_buy` 가 critical 로 알린다.
        await notify(f"[실험 {tag}] {today} Claude N4 {side:+d}({conf}% · {str(ans.get('reason', ''))[:80]}) → "
                     f"시가 동시호가 {NAMES[tcode]} {b['qty']}주 지정가 {b['limit']:,}원 주문 받음"
                     + (" (첫 주문 거부 뒤 다시)" if b.get("first") else "")
                     + f" → {ses.settle_at:%H:%M} 체결 확인 · 손절 −{EXIT_STOP:.1%}·목표 +{EXIT_TARGET:.1%} 아니면 "
                       f"{ses.morning_sell_at:%H:%M} 매도")
    on_line = False                                     # 손절·목표 선에서 팔았다(10:00 매도 안 함)
    if b["status"] != "rejected":
        # 시가 체결 뒤(09:00:45) — 산 수량 · 지정가 위로 열려 안 산 주문은 취소(장중에 늦게 체결되지 않게)
        await sleep_until(ses.settle_at)
        await pause(SETTLE_PAD_S)
        c = await _cancel_open_buys(tcode, outstanding, cancel, notify, today)
        u["cancel"] = c
        if c["outstanding"] is not None and not c["ok"]:
            await notify(f"⚠️ [실험] {today} {NAMES[tcode]} 미체결 취소가 확인 안 됨({c['cancels']}) — "
                         f"{ses.morning_sell_at:%H:%M} 에 다시 취소하고 든 것을 판다", critical=True)
        mid = await broker.holdings()
        u["bought"] = None if mid is None else max(0, account_qty(mid)[0].get(tcode, 0) - held.get(tcode, 0))
        XL.save(st, path)
        if mid is None:
            await notify(f"⚠️ [실험] {today} 시가 뒤 잔고 조회 실패 — {ses.morning_sell_at:%H:%M} 에 든 만큼 판다", critical=True)
        if u["bought"] == 0 and c["ok"]:
            log.info("[morning] 시가 체결 없음 — 지정가 %s 위로 열림(취소 %s건)", lim, len(c["cancels"]))
        else:
            # 09:06~09:59 — 손절·목표 선(12-14). 취소가 확인된 날만(취소 못 한 주문이 남았으면 10:00 길이 다시 취소하고 판다)
            if u["bought"]:
                entry, src = await _entry_price(broker, u, tcode, mid)
                if entry <= 0:
                    await notify(f"⚠️ [실험] {today} {NAMES[tcode]} 매수 체결가를 못 읽어 손절·목표 선 없이 "
                                 f"{ses.morning_sell_at:%H:%M} 에 판다 — HTS 확인", critical=True)
                elif c["ok"]:
                    u["entry_src"] = src
                    await notify(f"[실험 {tag}] {today} {NAMES[tcode]} {u['bought']}주 체결 @{entry:,.0f} → 손절 "
                                 f"{entry * (1 - EXIT_STOP):,.0f}원·목표 {entry * (1 + EXIT_TARGET):,.0f}원 매 분 확인, 아니면 "
                                 f"{ses.morning_sell_at:%H:%M} 매도")
                    hit = await _watch_lines(u, st, path, broker, ses, tcode, entry, now.date(), sleep_until, clock)
                    if hit:
                        on_line = await _sell_on_line(u, st, path, broker, notify, pause, hit, today)
        if not on_line and not (u["bought"] == 0 and c["ok"]):
            # 10:00 — 장중 시장가 매도(든 것 전부 · 취소 못 한 주문이 그사이 체결됐어도 판다)
            await sleep_until(ses.morning_sell_at)
            if not c["ok"]:
                c2 = await _cancel_open_buys(tcode, outstanding, cancel, notify, today)
                u["cancel_late"] = c2
                if not c2["ok"]:
                    await notify(f"🚨 [실험] {today} {NAMES[tcode]} 미체결 매수 취소를 끝내 확인 못 함 — 장중에 체결될 수 있다. "
                                 f"HTS 로 미체결 확인·취소", critical=True)
            hold2 = None
            for _ in range(3):                          # 계좌 조회가 잠깐 안 되면 10초 간격 3번
                hold2 = await broker.holdings()
                if hold2 is not None:
                    break
                await pause(10.0)
            if hold2 is None:
                await notify(f"🚨 [실험] {today} {ses.morning_sell_at:%H:%M} 계좌 조회 실패 — 매도 못 냄. HTS 로 팔고 "
                             f"`python scripts\\exp_live.py --phase settle`", critical=True)
            elif any(account_qty(hold2)[0].values()):
                await _sell_morning(u, st, path, broker, notify, pause, hold2,
                                    _hms(datetime.combine(now.date(), ses.morning_sell_at)))
                await sleep_until(ses.morning_settle_at)
                await pause(SETTLE_PAD_S)
    r = await settle(st, broker, notify, now, path, events, fills_path, i3_state)
    if "abort" in r:
        return r
    st = XL.load(path)
    bought = r.get("bought") or 0
    note = _buy_note(b, bought, none="시가 체결 없음(시가가 지정가 위?)") or "매매"
    if r.get("left"):
        note += f" · 10시 매도 안 끝남 {r['left']}"
    pnl = r.get("day_pnl")
    traded = bought and r.get("buy_price") and r.get("sell_price")
    ex = u.get("exit") if on_line else None
    exit_why = ex["why"] if ex else ("time" if traded else "")
    exit_at = ex["at"] if ex else ((u.get("sell") or {}).get("at", "") if traded else "")
    exit_txt = (f"{EXIT_TXT[ex['why']]} {ex['at'][:2]}:{ex['at'][2:4]}" if ex
                else f"{ses.morning_sell_at:%H:%M}" if ses.shifted else "10시")
    row = await _record_day(st, path, hist, today, key="last_morning", **base, buy_qty=bought,
                            buy_price=r.get("buy_price") or "", sell_price=r.get("sell_price") or "",
                            day_pnl="" if pnl is None else pnl, note=note, exit_why=exit_why, exit_at=exit_at)
    rr = _line_note(hist) if traded else ""          # 손익비 감시 한 줄(12-17, 보고만) — 방금 쓴 오늘 행까지 센다
    await notify(f"[실험 {tag}] {today} Claude N4 {side:+d}({conf}% · {str(ans.get('reason', ''))[:80]}) → "
                 + (f"시가 {NAMES[tcode]} {bought}주 @{r['buy_price']:,.0f} → {exit_txt} @{r['sell_price']:,.0f}" if traded
                    else f"매수 없음({note})" if not bought else f"{NAMES[tcode]} {bought}주 — {note}")
                 + (f" · {pnl:+,}원" if pnl is not None and bought else "")
                 + f" · 몫 평가 {row['equity']:,}원" + (f"({row['ret_pct']:+.2f}%)" if row["ret_pct"] != "" else "")
                 + (f"\n{rr}" if rr else ""))
    log.info("[morning] %s", json.dumps({k: v for k, v in r.items() if k != "fills"}, ensure_ascii=False, default=str))
    return {**row, "settle": {k: v for k, v in r.items() if k != "fills"}}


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


async def _sleep_until(t: dtime) -> None:
    s = (datetime.combine(datetime.now().date(), t) - datetime.now()).total_seconds()
    if s > 0:
        await asyncio.sleep(s)


async def _n3(now: datetime) -> dict:
    import llm_news_n3 as N3
    return await N3.run(now)


def _n4_asker(ses: MS.Session):
    """아침 일지(08:30 MarketJournalMorning)가 생길 때까지 JOURNAL_POLL_S 간격으로 기다렸다가(매수 3분 전 한도) N4 를 묻는다.
    끝내 없으면 N4 가 묻지 않고 예외 → 아침 단계가 그날 현금 + critical."""
    async def ask(now: datetime) -> dict:
        import llm_news_n4 as N4
        import market_journal as MJ
        day = now.strftime("%Y-%m-%d")
        deadline = datetime.combine(now.date(), MS._plus(ses.morning_buy_at, -JOURNAL_SLACK))
        while not MJ.load_day(day).get("morning") and datetime.now() < deadline:
            log.info("[morning] 아침 일지 아직 없음 — %.0f초 뒤 다시(한도 %s)", JOURNAL_POLL_S, deadline.strftime("%H:%M"))
            await asyncio.sleep(JOURNAL_POLL_S)
        return await N4.run(datetime.now())
    return ask


def _closed_days() -> set[str]:
    try:
        return MS.closed_days()
    except Exception as e:      # noqa: BLE001 — 일정 파일 오류는 I3 판단·매매가 critical 로 알린다
        log.warning("[morning] 일정 파일 휴장일을 못 읽음: %s", e)
        return set()


async def _run_phase(phase: str) -> int:
    dry = IL._env_bool("EXP_DRY_RUN", True)
    halt = IL._env_bool("EXP_HALT", False) or IL._env_bool("I3_HALT", False)   # I3 를 세우면 실험 몫도 선다
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    ses, _soon, _err = IL.session_today(today)          # 일정 파일 오류는 I3 가 알린다
    broker = IL.KiwoomBroker()
    if phase == "open":
        secs, _msg = IL.shift_wait(now, ses, "trade")    # 장 시간이 바뀐 날 — I3 가 알린다, 여기선 기다리기만
        if secs > 0:
            await asyncio.sleep(secs)
            now = datetime.now()
        st = XL.load()
        if not halt and (st.get("position") or st.get("unsettled")) and ses.trade_window[0] <= now.time() <= ses.trade_window[1]:
            # 아침 매도는 동시호가 안에 내야 한다 — 개장 1분 전까지만 기다린다(I3 매매가 바로 뒤에 돈다)
            await IL.wait_broker_ready(broker, datetime.combine(now.date(), MS._plus(ses.open, timedelta(minutes=-1))))
        res = await phase_open(broker, _notify, now, dry_run=dry, halt=halt, session=ses)
    elif phase == "settle":
        res = await phase_settle(broker, _notify, now, dry_run=dry, halt=halt, session=ses,
                                 sleep_until=_sleep_until, pause=asyncio.sleep)
    elif phase == "morning":
        if now.time() < ses.morning_ask_at:               # 장 시간이 바뀐 날(10:00 개장) — 개장 20분 전까지
            secs = MS.wait_seconds(now, ses.morning_ask_at, MAX_EARLY_WAIT)
            if secs is None:
                print(f"[exp morning] {ses.morning_ask_at:%H:%M} 보다 {MAX_EARLY_WAIT} 넘게 일찍 — 기다리지 않는다")
                return 0
            log.info("[morning] 오늘 장 %s — %.0f초 기다린다", ses.label(), secs)
            await asyncio.sleep(secs)
            now = datetime.now()
        if (XL.load().get("last_morning") or {}).get("date") != today and not halt:
            # MCP 서버는 08:40 워치독이 띄운다 — 계좌 조회가 될 때까지(매수 1분 전 한도). 안 되면 매수 전 확인이 critical 로 멈춘다
            await IL.wait_broker_ready(broker, datetime.combine(now.date(), MS._plus(ses.morning_buy_at, timedelta(minutes=-1))))
        import order_probe as OP                          # 미체결(ka10075)·취소(MCP cancel_order) — 12-11 점검과 같은 길
        res = await phase_morning(IL.KiwoomMarket(), broker, _notify, now, asker=_n4_asker(ses), dry_run=dry, halt=halt,
                                  session=ses, sleep_until=_sleep_until, pause=asyncio.sleep,
                                  outstanding=OP._outstanding, cancel=OP._cancel, closed=_closed_days(),
                                  clock=datetime.now)
    else:
        if now.time() < ses.close_ask_at:
            secs = MS.wait_seconds(now, ses.close_ask_at, MAX_EARLY_WAIT)
            if secs is None:
                print(f"[exp close] {ses.close_ask_at:%H:%M} 보다 {MAX_EARLY_WAIT} 넘게 일찍 — 기다리지 않는다")
                return 0
            log.info("[close] 오늘 장 %s — %.0f초 기다린다", ses.label(), secs)
            await asyncio.sleep(secs)
            now = datetime.now()
        if (XL.load().get("last_close") or {}).get("date") != today and not halt:
            await IL.wait_broker_ready(broker, datetime.combine(now.date(), MS._plus(ses.close_buy_at, timedelta(minutes=-2))))
        res = await phase_close(IL.KiwoomMarket(), broker, _notify, now, asker=_n3, dry_run=dry, halt=halt, session=ses,
                                sleep_until=_sleep_until, pause=asyncio.sleep)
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
    ap.add_argument("--phase", required=True, choices=["morning", "open", "settle", "close", "status", "fund"])
    ap.add_argument("--amount", type=float, help="fund: +넣기(다음 마감 단계가 488770 매도로 마련) / -돌려주기(즉시)")
    ap.add_argument("--memo", default="", help="fund: 메모")
    args = ap.parse_args()
    _ARGS.update(amount=args.amount, memo=args.memo)
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    _setup_logging()
    return asyncio.run(_main(args.phase))


if __name__ == "__main__":
    raise SystemExit(main())
