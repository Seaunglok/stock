"""체결 비용 보정 — 사전 선언 (2026-11-30, 측정 전 · 개선 백로그 P1-②).

운용자(11-30) "비용 보정 가이드줘" → 가이드 → "수수료 1080원이야. 10bp 추천으로 결정할께".

왜
--
  모든 백테스트·두 리그가 편도 11.5bp(수수료 1.5 + 슬리피지 10, `src/mcp_servers/trend_mcp/costs.py`)를 가정한다.
  계획은 2027-01 에 실계좌 체결(`data/i3/fills.jsonl`)로 바꾸는 것이었지만, I3 가 그 뒤 매매하지 않아 체결은 1건(10-23 머니마켓
  매수)뿐이다 → 체결 수를 기다리지 말고 **조각마다 따로, 자료가 되는 만큼만** 고친다. 기준은 1월 데이터를 보기 전에 여기 박는다.

비용을 세 조각으로 나눈다
--------------------------
  A 수수료      계좌가 실제로 떼는 비율. 표본이 필요 없다 — 거래내역 1건으로 끝난다.
  B 체결 마찰   호가 차·내 주문의 충격. 매수(09:05:30 지정가) = 체결가 ÷ 주문 직전 현재가(`fills.jsonl` 의 `slippage_bp`),
                매도(08:50 동시호가 시장가) = 체결가 ÷ **그날 시가**. 매도 기록의 `slippage_bp` 는 쓰지 않는다 — 기준값이 전날 종가라
                (`i3_live.py` 매도 `prices` = 판단 종가) 밤사이 변동이 섞인다.
  C 시각 차이   백테스트는 시가에 사고(`strategy_lab.simulate` — 다음 날 시가) 실전은 개장 + 5분 30초(`market_session.BUY_FROM_OPEN`)에
                산다. 1분봉으로 **매매가 없는 날도 매일** 잰다: 개장 + 5분 봉의 (시가 + 종가) ÷ 2 ÷ 그날 첫 봉 시가.
                매도는 동시호가 단일가 = 시가 그 자체 → C = 0.

선언 (측정 전 — 결과를 보고 고치면 무효)
---------------------------------------
  A    3.0bp(FEE_BPS_MEASURED). 근거: 10-23 488770 매수 34주 × 105,932원 = 3,601,688원 → 수수료 1,080원(운용자가 거래내역에서
       확인, 11-30) = 0.0300%(원 미만 절사 — 10원 미만 절사여도 같은 값이라 그 규칙은 아직 모른다). 가정 1.5bp 의 두 배. **계좌 전체 ETF 매매에 적용**(B·C 와 달리 종목·
       시각과 무관). 다음 KODEX200 매매 때 거래내역으로 한 번 더 확인한다(종목에 따라 다르면 그때 종목별로).
  B    종목·방향별 선언 뒤 체결 B_MIN_FILLS(5)건 이상 → 그 평균. 모자라면 1틱(TICK_WON 5원 ÷ 표본 기간 시가 평균 — ETF 2,000원 이상
       호가 단위). 지금 값 488770 0.47bp · 069500 0.65bp.
  C    선언 뒤 C_MIN_DAYS(20)거래일 이상이고 평균의 표준오차 ≤ C_MAX_SE_BP(3bp) → 그 평균(유의한지와 무관하게 — 정밀하면 그대로 쓴다).
       채우기 전 값 C_PLACEHOLDER_BP **10bp**(운용자 결정 11-30 「10bp 추천」 — 지금 평균이 +10bp 로 가정과 같은 크기라 0 으로 두면
       낙관 쪽으로 틀릴 수 있고, 시험을 여러 번 하는 구조에선 비용을 낮추면 회전 많은 후보가 비용 착시로 통과한다).
  표본  SAMPLE_FROM 2026-12-01 부터의 분봉·체결만. 선언 전 탐색(10-20~11-27 분봉 26일 — 시가 → 09:05 차이 069500 평균 +10.2bp ·
       표준편차 45.5bp · 488770 +0.1bp · 0.1bp)은 숫자를 봤으므로 판정에 넣지 않는다.
  대상  B·C 는 CODES(069500·488770)를 I3 방식(동시호가 매도 · 개장 + 5분 30초 지정가 매수)으로 매매할 때만 — I3 리그 멤버의 그 두 종목.
       그 밖(다른 종목 · 장중 돌파 매수 변동성돌파·ORB 계열 · 공격형 리그)은 A + OTHER_SLIPPAGE_BP(10) = 13.0bp. 주식 거래세는 그대로.
  적용  FIRST_REVIEW 2027-01 월간 점검(그달 첫 실행)부터, 그 뒤 월간 점검마다 조건을 채운 조각만 바꾼다(절차를 미리 선언했으므로
       '규칙 변경은 1월만' 과 부딪치지 않는다). **새 비용은 적용일 뒤 매매에만** — 지난 리그 기록·지난 판정(변동성돌파 −11% 등)은
       다시 계산하지 않는다. 적용 코드(날짜별 비용표 → `strategy_lab.side_cost`·리그 재생)는 2027-01 에 따로 만든다(실전 코드 규칙 4).
       → 12-01 미리 만듦(운용자 "제안 내용 진행해줘"): `cost_table.py` — 1월 첫 I3 리그 실행이 이 표(`table`)로 첫 항목을 적는다.
  1월 예상(C 가 지금 모양이면 — 판정 아님) 488770 매수 3.0 + 0.47 + 약 0.1 ≈ 3.6 · 매도 ≈ 3.5 · 069500 매도 ≈ 3.7 ·
       **069500 매수 3.0 + 0.65 + 10 ≈ 13.7** · 그 밖 13.0 (지금 모두 11.5). I3 계보는 모두 같은 두 종목을 오가므로 리그 안 순위는 거의
       안 바뀐다 — 성적을 올리려는 보정이 아니라 가정을 실측으로 바꾸는 일이다. C(069500) 판정은 표준편차 45bp 면 약 230거래일
       (2027-10 무렵, 변동성이 평시로 돌아오면 더 빨리).
  시험 장부(`lab_trials`)엔 넣지 않는다 — 수익 후보가 아니라 비용 측정이다.

실전 장부(11-30 같이 고침): `i3_flows.FEE_BPS`·`i3_notion_sync.FEE_BPS` 1.5 → 3.0(입출금 감지의 기대 현금 · 매매일지 매매비용).
판단·주문엔 쓰이지 않는다(낙폭 예산은 계좌 실제 자산이라 수수료가 이미 들어 있다).

쓰는 법: `python scripts/lab_cost_calib.py` — 2027-01 전엔 표본 수만, 그 뒤엔 조각별 값과 비용표.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import market_session as MS  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
DECLARED_ON = "2026-11-30"
SAMPLE_FROM = "2026-12-01"
FIRST_REVIEW = "2027-01"
FEE_BPS_MEASURED = 3.0              # A — 1,080원 ÷ 3,601,688원(10-23 거래내역, 운용자 11-30)
FEE_BPS_ASSUMED = 1.5               # 지금까지의 가정(costs.FEE_BPS) — 대조용
CODES = ("069500", "488770")
TICK_WON = 5.0
B_MIN_FILLS = 5
C_MIN_DAYS = 20
C_MAX_SE_BP = 3.0
C_PLACEHOLDER_BP = 10.0             # 운용자 결정 11-30 「10bp 추천」
OTHER_SLIPPAGE_BP = 10.0
BUY_OFFSET = timedelta(minutes=5)   # 개장 + 5분 봉 = 매수 시각(개장 + 5분 30초)이 든 봉 (분봉 t 는 시작 시각 — 0900 봉 시가 = 그날 시가)

MINUTE_DIR = _ROOT / "data" / "minute"
FILLS_FILE = _ROOT / "data" / "i3" / "fills.jsonl"


# ── 조각 ─────────────────────────────────────────────────────────────────────
def tick_bp(price: float) -> float:
    return TICK_WON / price * 1e4


def shortfall_bp(side: str, fill: float, ref: float) -> float:
    """비용 쪽이 + : 매수는 기준보다 비싸게, 매도는 싸게 체결될수록 +."""
    return ((fill / ref - 1) if side == "buy" else (1 - fill / ref)) * 1e4


def _hhmm(t) -> str:
    return f"{t.hour:02d}{t.minute:02d}"


def day_gap(bars: list[dict], open_t) -> tuple[float, float] | None:
    """(그날 시가, 시가 → 매수 시각 차이 bp). 개장 봉이나 개장 + 5분 봉이 없으면 None."""
    by = {b["t"]: b for b in bars}
    first = by.get(_hhmm(open_t))
    buy_t = (datetime.combine(date(2000, 1, 1), open_t) + BUY_OFFSET).time()
    b5 = by.get(_hhmm(buy_t))
    if not first or not b5 or not first.get("o"):
        return None
    o = float(first["o"])
    return o, ((float(b5["o"]) + float(b5["c"])) / 2 / o - 1) * 1e4


def load_gaps(code: str, since: str = SAMPLE_FROM, upto: str = "9999-12-31",
              minute_dir: Path = MINUTE_DIR, calendar: Path = MS.CALENDAR_FILE) -> dict[str, tuple[float, float]]:
    """날짜 → (시가, 차이 bp). 수집기(`collect_i3_minutes.merge_save`)가 쓴 파일을 그대로 읽는다."""
    out = {}
    for f in sorted((minute_dir / code).glob("*.json")):
        day = f.stem
        if not (since <= day <= upto):
            continue
        g = day_gap(json.loads(f.read_text(encoding="utf-8")), MS.session_for(day, calendar).open)
        if g:
            out[day] = g
    return out


def load_fills(path: Path = FILLS_FILE, since: str = SAMPLE_FROM, upto: str = "9999-12-31") -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if since <= r.get("date", "") <= upto and r.get("fill_price") and r.get("fill_qty")]


def friction(fills: list[dict], code: str, side: str, opens: dict[str, float]) -> list[float]:
    """B 표본. 매수 = 체결가 ÷ 주문 직전 현재가 · 매도 = 체결가 ÷ 그날 시가(시가를 모르는 날은 뺀다)."""
    out = []
    for r in fills:
        if r.get("code") != code or r.get("side") != side:
            continue
        ref = r.get("ref_price") if side == "buy" else opens.get(r["date"])
        if ref:
            out.append(shortfall_bp(side, float(r["fill_price"]), float(ref)))
    return out


def piece_b(samples: list[float], mean_open: float) -> dict:
    if len(samples) >= B_MIN_FILLS:
        return {"bp": statistics.mean(samples), "how": f"체결 {len(samples)}건 평균"}
    return {"bp": tick_bp(mean_open), "how": f"1틱(체결 {len(samples)}/{B_MIN_FILLS}건)"}


def piece_c(gaps: list[float]) -> dict:
    n = len(gaps)
    se = statistics.stdev(gaps) / n ** 0.5 if n >= 2 else None
    if n >= C_MIN_DAYS and se is not None and se <= C_MAX_SE_BP:
        return {"bp": statistics.mean(gaps), "how": f"분봉 {n}일 평균(표준오차 {se:.2f}bp)", "judged": True}
    why = f"분봉 {n}/{C_MIN_DAYS}일" if n < C_MIN_DAYS else f"표준오차 {se:.1f} > {C_MAX_SE_BP}bp"
    return {"bp": C_PLACEHOLDER_BP, "how": f"판정 전 {C_PLACEHOLDER_BP:g}bp({why})", "judged": False}


def table(upto: str = "9999-12-31", minute_dir: Path = MINUTE_DIR, fills_path: Path = FILLS_FILE,
          calendar: Path = MS.CALENDAR_FILE) -> dict:
    """(종목, 방향) → 편도 bp = A + B + C, 그 밖 = A + OTHER_SLIPPAGE_BP."""
    fills = load_fills(fills_path, upto=upto)
    out = {}
    for code in CODES:
        g = load_gaps(code, upto=upto, minute_dir=minute_dir, calendar=calendar)
        opens = {d: o for d, (o, _) in g.items()}
        if not opens:                                   # 분봉이 없으면 조용히 빼지 않고 '없음' 으로 남긴다(11-30)
            for side in ("sell", "buy"):
                out[(code, side)] = {"bp": None, "A": FEE_BPS_MEASURED, "B": {"bp": None, "how": "분봉 없음 — 계산 못 함"},
                                     "C": {"bp": None, "how": "분봉 없음", "judged": False}}
            continue
        mean_open = statistics.mean(opens.values())
        for side in ("sell", "buy"):
            b = piece_b(friction(fills, code, side, opens), mean_open)
            c = piece_c([x for _, x in g.values()]) if side == "buy" else {"bp": 0.0, "how": "동시호가 = 시가", "judged": True}
            out[(code, side)] = {"bp": FEE_BPS_MEASURED + b["bp"] + c["bp"], "A": FEE_BPS_MEASURED, "B": b, "C": c}
    out[("기타", "both")] = {"bp": FEE_BPS_MEASURED + OTHER_SLIPPAGE_BP, "A": FEE_BPS_MEASURED,
                           "B": {"bp": OTHER_SLIPPAGE_BP, "how": "잰 적 없음 — 가정 그대로"}, "C": {"bp": 0.0, "how": "B 에 포함"}}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="체결 비용 보정(선언 11-30) — 2027-01 점검 전엔 표본 수만")
    ap.add_argument("--asof", default=date.today().isoformat())
    a = ap.parse_args(argv)
    if a.asof[:7] < FIRST_REVIEW:
        fills = load_fills(FILLS_FILE, upto=a.asof)
        for code in CODES:
            n = len(load_gaps(code, upto=a.asof, minute_dir=MINUTE_DIR))
            print(f"[cost_calib] {code} 분봉 {n}일 · 체결 {len([r for r in fills if r['code'] == code])}건"
                  f" — {FIRST_REVIEW} 점검 전(값은 보지 않는다)")
        return 0
    for (code, side), v in table(upto=a.asof, minute_dir=MINUTE_DIR, fills_path=FILLS_FILE).items():
        if v["bp"] is None:
            print(f"[cost_calib] {code} {side}: ⚠️ {v['B']['how']} — 이 종목은 가정(A + {OTHER_SLIPPAGE_BP:g}bp) 그대로 둔다")
            continue
        print(f"[cost_calib] {code} {side}: {v['bp']:.2f}bp = A {v['A']:g} + B {v['B']['bp']:.2f}({v['B']['how']})"
              f" + C {v['C']['bp']:.2f}({v['C']['how']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
