"""단타 대상 ETF 스캐너 — 그날 주목받는 ETF 의 5분 시가 범위 돌파(Stocks in Play ORB), 공격형 리그에 **앞으로만**
(아이디어 장부 19번 · 2026-12-01 선언, 기록 전).

운용자(12-01) "ETF 도 KODEX 말고 많이 있을텐데 다 검색해서 조건식이 맞으면 사야되는거 아닌가?" → 대상 거르기(`lab_etf_universe`,
25묶음) → "추천대로 진행하자"(분봉은 25 대표 다 모으고, 조건식은 국내 14묶음부터) → 스캐너 조건식 초안 "만들어줘".

출처   Zarattini·Barbon·Aziz(2024) 'A Profitable Day Trading Strategy For The U.S. Equity Market'(Swiss Finance Institute
       Research Paper 24-98, SSRN 4729284) — **원문 PDF 로 수치 확인(12-01)**.
       §2.1 기본 전략: 시가 > $5 · 직전 14일 평균 거래량 ≥ 100만 주 · 직전 14일 ATR > $0.50 종목. 첫 5분이 오르면 5분 고가에 스톱
         매수, 내리면 5분 저가에 스톱 매도, 시가 = 종가(도지)면 주문 없음. 체결되면 체결가에서 ATR 의 10% 떨어진 곳에 손절,
         손절이 안 나면 장 마감 청산(익절 없음). 크기 = 손절 때 그 자리 자본 1% 손실, 레버리지 4배 상한.
         → 거르기를 통과한 전 종목에 걸면 2016~2023 연 3.2% · 샤프 0.48(같은 기간 S&P500 0.78 보다 못함, 표 1).
       §3 '주목받는 종목(Stocks in Play)': 상대 거래량 = 오늘 첫 5분 거래량 ÷ 직전 14일 첫 5분 거래량 평균. 100% 미만이면 거래당
         −0.02R, 넘으면 +0.08R, 30배(3,000%) 넘으면 +0.38R(그림 4).
       §4 상대 거래량 ≥ 100% · 그중 **상위 20 종목만** → 연 41.6% · 샤프 2.81 · MDD 12% · 하루 최악 −1.61%(표 2, 수수료 주당 $0.0035
         뺌 — 호가 차이·슬리피지는 넣지 않았다). §5 범위를 15·30·60분으로 늘리면 연 17.4·2.3·4.1%(표 3) — 5분이 가장 좋았고 이유는
         모른다고 적었다(이 숫자들의 민감함은 약점으로 안고 간다).
왜 돈이 되나(누가 손해) — 뉴스·이벤트로 기관이 자리를 다시 잡아야 하는 날은 첫 몇 분에 거래가 몰리고(상대 거래량), 그 수급
       불균형이 하루 내내 이어진다 — 큰 물량은 하루에 나눠 사고팔기 때문에, 첫 방향을 먼저 따라간 쪽이 뒤에 사는 쪽이 내는 가격
       충격을 가져간다. 평소 거래량인 날의 돌파는 잡음이라 비용만 낸다(§2.1 이 그 결과).
       원 출처는 개별 주식(실적·FDA·인수합병)이고 우리는 ETF(업종 뉴스·수급) — 같은 힘이 ETF 에도 있는지가 이 기록의 질문이다.

우리 판 (바뀌는 것만 — 숫자는 원 출처 그대로, 우리가 고른 값은 '정함'이라 적었다)
  대상   단타 대상 거르기(12-01) 25묶음 대표 중 **매매차익 비과세 국내 주식형 14**(UNIVERSE, 분봉은 `collect_i3_minutes` 가 모은다).
         원 출처 거름 ①시가 $5 · ③ATR $0.50 은 동전주·저변동 종목을 빼는 값이라 ETF 엔 해당 없음 — 뺐다.
         ②거래량은 우리 값으로: 직전 14일 평균 하루 거래대금(분봉 거래량 × 종가 합) ≥ MIN_VALUE_EOK(100억 — 거르기 기준과 같은 값).
  범위   그날 개장부터 OR_MIN(5)분(평소 09:00~09:04 1분봉 — 장 시간이 바뀌는 날은 `market_session` 개장 기준). 체결 없는 분은
         키움이 봉을 빼고 준다 — 그 분 거래량은 0. 범위 안 봉이 없으면 그 종목은 그날 '범위 없음'.
  온전한 날 그날 분봉에 **개장 봉**이 있어야 그날 거래량·고가·저가를 안다(수집이 늦어 앞이 잘린 날 — 11-27 처럼 — 은 '모름').
         분봉 파일이 없는 날(수집 실패)도 '모름' — 거래 0 과 다르다.
  상대 거래량 = 오늘 범위 거래량 ÷ 직전 REL_DAYS(14) 거래일 범위 거래량 평균(원 출처 식). 14일 중 하루라도 '모름'이거나 평균이
         0 이면 그 종목은 그날 '모름' → 후보에서 뺀다.
  방향   범위 종가 > 범위 시가 → 오른 범위(스톱 매수 후보). 같으면 도지(주문 없음). **내린 범위는 쉰다 — 롱만**(14 중 12 묶음은
         인버스가 없어 공매도 대신 살 것이 없다. 코스피200 의 내린 범위는 ORB-B1 이 이미 잰다).
  고르기 후보 = 상대 거래량 ≥ REL_MIN(1.0) · 오른 범위 · 거래대금 기준 통과. 상대 거래량 큰 순(같으면 UNIVERSE 순서)으로
         PICK_N(1) 종목만 — **여러 종목이 동시에 맞으면**: 원 출처는 상위 20 에 각각 1% 위험 · 4배 상한인데, 우리는 현금 계좌라
         1배 상한이고 1% 위험 크기(손절폭 0.2~0.5% → 2~5배)가 한 종목만으로 1배를 넘어 두 번째 종목 몫이 남지 않는다. 그래서
         원 출처의 순위 규칙(상대 거래량)대로 1위 하나(정함).
  진입   그 종목 범위 고가에 스톱 매수: 범위 다음 분(평소 09:05) ~ 마감 동시호가 전 마지막 연속매매 분(평소 15:19) 봉 중
         고가 ≥ 범위 고가인 첫 봉에서 체결 = max(범위 고가, 그 봉 시가)(갭이면 시가). 끝까지 안 닿으면 거래 없음.
  손절   **S1(논문 그대로)**: 체결가 − ATR_FRAC(10%) × ATR14. ATR14 = 직전 ATR_DAYS(14) 거래일 참범위(고가−저가 · |고가−전일 종가| ·
           |저가−전일 종가| 중 큰 값)의 단순 평균 — 하루 고가·저가는 그 종목 분봉(개장 ~ 마감 봉), 종가는 마감 봉(없으면 마지막 봉).
           14일이 온전해야 하고, 첫날의 전일 종가는 그날 종가만 있으면 된다.
         **S2(같은 저자 2023 'Can Day Trading Really Be Profitable?' SSRN 4416622 의 손절 — ORB-B1 과 같다)**: 범위 저가. 진입가 ≤ 손절이면 쉼.
         왜 둘인가 — **선언 전 계산으로 보이는 약점**: 원 출처 비용은 수수료뿐인데 우리는 왕복 23bp(리그 공통, 2027-01 점검 뒤 비용표
           '기타' 26bp). ATR 이 2~3% 면 S1 손절폭은 0.2~0.3% 라 **비용만 거래당 0.8~1.1R** — 원 출처 평균 +0.08R 로는 못 넘는다.
           범위 저가 손절(S2)은 손절폭이 첫 5분 폭만큼이라 비용 몫이 작다. 결과를 보고 고른 게 아니라 비용 구조로 미리 갈랐다.
  청산   진입 봉부터 저가 ≤ 손절인 첫 봉에서 min(손절, 그 봉 시가)(진입 봉은 손절가 — 같은 봉에서 진입·손절이 다 닿으면 손절,
         보수적). 익절 없음(원 출처). 아니면 마감 봉(평소 15:30 동시호가) 종가, 없으면 진입 뒤 마감 시각까지의 마지막 봉 종가.
  크기   min(MAX_SIZE 1, RISK_PCT 1% ÷ 손절폭)(원 출처 1% 위험 · 현금 계좌 1배 상한 — ORB 와 같다). 소수 주식 가정(ORB 와 같다).
  비용   그날 날짜별 비용표 '기타'(`cost_table.other_rate` — 지금 11.5bp, 2027-01 점검 뒤 적용일부터) × 2 × 크기. 세금 없음 —
         대상이 모두 매매차익 비과세 국내 주식형이고, 과세 ETF 라도 같은 날 사고팔면 과표기준가 차이가 0 이다(12-01 확인).
  기록   거래일 = KODEX200 일봉 날짜. START(2026-12-02) 부터, 출발 자금 기준일 ANCHOR 2026-12-01. **14 종목 모두의 상대 거래량을
         처음 안 날부터 기록** — 그 전은 '준비 중'(기록일 아님, 곡선에 안 넣는다. 새 12 종목 분봉은 12-01 저녁부터라 12월 셋째 주
         무렵. KODEX200·코스닥150 은 10월부터 있어 먼저 준비되지만 둘만 훑으면 스캐너가 아니다). 시작 뒤엔 아는 종목만으로 고르고,
         아는 종목이 없는 날·KODEX200 분봉 파일이 없는 날은 '분봉 없음'(ORB 와 같다 — 조용히 빠지지 않게).
  판정   기록 ≥ JUDGE_DAYS(60) · 완료 거래 ≥ JUDGE_MIN_TRADES(20) 뒤에만: 누적 > 0 · MDD ≤ 30% · 거래당 평균(비용 뺌) > 0
         (CLOSE 와 같다). 실계좌 재검토 자격은 ㉔ S2(`aggr_shadow.with_stat`). 판정 무렵 2027-03~04.
  보고만(12-17 더함 — 기록 시작 전후, 판정 계산 전) **같은 날 비교** `twin`: 고른 날마다 오른 범위·거래대금 기준을 통과한 다른
         종목에 같은 진입·손절·청산·크기 → 평균. '상대 거래량 1위'가 보탬이 되는지(유튜브 판정 `lab_triple_ma` 에서 고르기 규칙이
         같은 날 아무 종목과 같았던 것이 결정타). 판정 조건은 그대로 — 리그 기록 `vs_random` 에 숫자만.
  알고 넣는 치우침  분봉은 수정주가가 아니다 — 분배락일의 ATR·범위에 분배금이 섞인다(그대로 둔다). 대상 14 는 12-01 거르기 그대로 —
         상장·거래대금이 바뀌어도 이 멤버는 바꾸지 않는다(월간 갱신을 정하면 새 변형으로).
  장부   `lab_trials` +2(S1·S2 — 앞으로만도 센다).
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cost_table as CT  # noqa: E402  — 날짜별 비용표(12-01 — 2027-01 점검 뒤 매매부터 '기타' 실측 보정값)
import lab_fear as F  # noqa: E402  — 공격형 공통(자금·MDD 한도·기준 종목)
import lab_orb as B  # noqa: E402  — 공격형 단타 공통(비용·분봉 폴더·1% 위험)
import market_session as MS  # noqa: E402
import strategy_lab as L  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME_S1, NAME_S2 = "SCAN-S1", "SCAN-S2"
VARIANTS = ((NAME_S1, "atr"), (NAME_S2, "range"))      # 리그 멤버 — 손절만 다르다
UNIVERSE = (                         # 12-01 거르기 25묶음 대표 중 매매차익 비과세 국내 주식형 14 — 묶음 번호 순
    "069500",   # 1 KODEX 200
    "229200",   # 2 KODEX 코스닥150
    "305720",   # 5 KODEX 2차전지산업
    "455850",   # 6 SOL AI반도체소부장
    "487240",   # 8 KODEX AI전력핵심설비
    "091230",   # 9 TIGER 반도체
    "0148J0",   # 10 TIGER 코리아휴머노이드로봇산업
    "0080G0",   # 11 KODEX 방산TOP10
    "228790",   # 16 TIGER 화장품
    "466920",   # 17 SOL 조선TOP3플러스
    "457990",   # 20 PLUS 태양광&ESS
    "475050",   # 21 ACE KPOP포커스
    "161510",   # 22 PLUS 고배당주
    "329200",   # 23 TIGER 리츠부동산인프라
)
OR_MIN = 5                           # 원 출처 — 5분 범위
REL_DAYS = 14                        # 원 출처 — 상대 거래량 기준 14일
REL_MIN = 1.0                        # 원 출처 — 상대 거래량 ≥ 100%
ATR_DAYS = 14                        # 원 출처 — ATR 14일
ATR_FRAC = 0.10                      # 원 출처 — 손절 = 체결가 − ATR 10%(S1)
RISK_PCT = B.RISK_PCT                # 원 출처 — 1% 위험(ORB 와 같다)
MAX_SIZE = B.MAX_SIZE                # 현금 계좌 1배(원 출처 4배 불가)
MIN_VALUE_EOK = 100.0                # 원 출처 ②(14일 평균 거래량 100만 주)의 우리 값 = 거르기 기준(lab_etf_universe.MIN_VALUE_EOK)
PICK_N = 1                           # 정함 — 1배 상한에서 1% 위험 크기가 한 종목으로 차므로 상대 거래량 1위 하나
AUCTION_MIN = 10                     # 마감 동시호가 10분 — 그 앞 마지막 분까지 진입·손절(평소 15:19 봉)
ANCHOR = "2026-12-01"
START = "2026-12-02"
DECLARED_ON = "2026-12-01"
JUDGE_DAYS = 60
JUDGE_MIN_TRADES = 20
MAX_MDD_PCT = F.F_MAX_MDD_PCT
EQUITY = F.F_EQUITY
SIDE_COST = B.SIDE_COST
BASE = F.BASE                        # 거래일 달력·'분봉 없음' 판단 = KODEX200


def _hhmm(t) -> str:
    return f"{t.hour:02d}{t.minute:02d}"


def _shift(t, minutes: int):
    return (datetime.combine(date(2000, 1, 1), t) + timedelta(minutes=minutes)).time()


def window(open_t, close_t) -> tuple[str, str, str, str]:
    """(범위 첫 봉, 범위 끝 봉, 마지막 연속매매 봉, 마감 봉) — 평소 ('0900', '0904', '1519', '1530')."""
    return (_hhmm(open_t), _hhmm(_shift(open_t, OR_MIN - 1)), _hhmm(_shift(close_t, -(AUCTION_MIN + 1))),
            _hhmm(close_t))


def day_stat(bars: list[dict], open_t, close_t) -> dict | None:
    """하루 요약 — 봉이 없으면 None('모름'). complete = 개장 봉이 있다(앞이 잘리지 않았다).
    or_v 는 범위 거래량(체결 없는 분은 0), or_ohlc 는 범위 안 봉이 없으면 None."""
    t0, t_or, _, t_close = window(open_t, close_t)
    sess = sorted((b for b in bars if t0 <= b["t"] <= t_close), key=lambda b: b["t"])
    if not sess:
        return None
    rng = [b for b in sess if b["t"] <= t_or]
    close_bar = next((b for b in sess if b["t"] == t_close), sess[-1])
    return {"complete": sess[0]["t"] == t0,
            "or_v": float(sum(b["v"] for b in rng)),
            "or_ohlc": ((rng[0]["o"], max(b["h"] for b in rng), min(b["l"] for b in rng), rng[-1]["c"]) if rng else None),
            "hi": max(b["h"] for b in sess), "lo": min(b["l"] for b in sess), "cl": close_bar["c"],
            "value": float(sum(b["v"] * b["c"] for b in sess))}


def features(today: dict | None, prev: list[dict | None]) -> dict:
    """한 종목의 그날 값 — prev 는 직전 거래일 순서대로(가장 오래된 것 먼저, 길이 ≥ ATR_DAYS + 1 이면 ATR 까지).
    모르는 값은 None. 'why' 는 후보가 못 된 첫 이유."""
    out = {"rel": None, "atr": None, "value": None, "dir": None, "or": None, "why": None}
    if not today or not today["complete"]:
        out["why"] = "오늘 분봉 없음·앞 잘림"
        return out
    out["or"] = today["or_ohlc"]
    if out["or"] is None:
        out["why"] = "범위 없음"
    else:
        o, _, _, c = out["or"]
        out["dir"] = "up" if c > o else ("down" if c < o else "doji")
    last = prev[-REL_DAYS:]
    if len(last) == REL_DAYS and all(s and s["complete"] for s in last):
        base = statistics.fmean(s["or_v"] for s in last)
        out["rel"] = today["or_v"] / base if base > 0 else None
        out["value"] = statistics.fmean(s["value"] for s in last)
    elif out["why"] is None:
        out["why"] = f"직전 {REL_DAYS}일 분봉 부족"
    span = prev[-(ATR_DAYS + 1):]
    if len(span) == ATR_DAYS + 1 and span[0] and all(s and s["complete"] for s in span[1:]):
        trs = [max(s["hi"] - s["lo"], abs(s["hi"] - p["cl"]), abs(s["lo"] - p["cl"])) for p, s in zip(span, span[1:])]
        out["atr"] = statistics.fmean(trs)
    return out


def pick(feats: dict[str, dict]) -> tuple[list[tuple[float, str]], str | None]:
    """후보(상대 거래량 큰 순) · 후보가 없으면 그 이유."""
    known = [c for c in UNIVERSE if feats.get(c, {}).get("rel") is not None]
    cands = [(feats[c]["rel"], c) for c in known
             if feats[c]["rel"] >= REL_MIN and feats[c]["dir"] == "up"
             and feats[c]["value"] is not None and feats[c]["value"] >= MIN_VALUE_EOK * 1e8]
    order = {c: k for k, c in enumerate(UNIVERSE)}
    cands.sort(key=lambda x: (-x[0], order[x[1]]))
    if cands:
        return cands, None
    up = sum(1 for c in known if feats[c]["dir"] == "up")
    hot = sum(1 for c in known if feats[c]["rel"] >= REL_MIN)
    return [], f"후보 없음(아는 종목 {len(known)}/{len(UNIVERSE)} · 오른 범위 {up} · 상대 거래량 ≥ {REL_MIN:g} {hot})"


def trade(bars: list[dict], feat: dict, mode: str, open_t, close_t, cost: float = SIDE_COST) -> dict:
    """고른 종목 하루 매매 — {'ret': 자본 대비 순수익, ...}. 순수 함수. mode 'atr'(S1) | 'range'(S2)."""
    _, t_or, t_last, t_close = window(open_t, close_t)
    _, hi, lo, _ = feat["or"]
    sb = sorted(bars, key=lambda b: b["t"])
    trig = next((b for b in sb if t_or < b["t"] <= t_last and b["h"] >= hi), None)
    if trig is None:
        return {"ret": 0.0, "why": "범위 고가에 안 닿음(거래 없음)"}
    entry = max(hi, trig["o"])
    if mode == "atr":
        if feat["atr"] is None:
            return {"ret": 0.0, "why": f"ATR{ATR_DAYS} 모름(분봉 부족, 쉼)"}
        stop = entry - ATR_FRAC * feat["atr"]
    else:
        stop = lo
    if entry <= stop:
        return {"ret": 0.0, "why": "진입가 ≤ 손절(쉼)"}
    risk = (entry - stop) / entry
    size = min(MAX_SIZE, (RISK_PCT / 100.0) / risk)
    exit_px, how = None, None
    for b in sb:
        if not (trig["t"] <= b["t"] <= t_last):
            continue
        if b["l"] <= stop:
            exit_px, how = (stop if b is trig else min(stop, b["o"])), f"손절 {b['t']}"
            break
    if exit_px is None:
        close_bar = next((b for b in sb if b["t"] == t_close), None)
        if close_bar is not None:
            exit_px, how = close_bar["c"], "마감 동시호가"
        else:
            tail = [b for b in sb if trig["t"] <= b["t"] <= t_close]
            exit_px, how = tail[-1]["c"], f"마감 봉 없음 → {tail[-1]['t']} 종가"
    ret = size * (exit_px / entry - 1) - size * 2 * cost
    return {"ret": ret, "entry": entry, "stop": stop, "exit": exit_px, "size": size, "risk": risk,
            "t_entry": trig["t"], "how": how}


def twin(feats: dict[str, dict], picked: str, load, mode: str, open_t, close_t, cost: float = SIDE_COST) -> dict:
    """같은 날 비교(**보고만** — 12-17 운용자 "두군데 모두 넣어줘", 유튜브 판정 `lab_triple_ma` 의 E2 셈. 판정과 무관).
    고른 종목을 뺀, 그날 **오른 범위 · 거래대금 기준 통과**인 다른 종목에 같은 진입·손절·청산·크기·비용(`trade`) → 수익 평균.
    상대 거래량은 보지 않는다 — '상대 거래량 1위를 고르는 것'이 보탬이 되는지가 질문이다. 범위 고가에 안 닿은 종목은 0
    (고른 종목이 안 닿은 날의 0 과 같은 셈). load(code) → 그날 분봉 또는 None(없으면 뺀다)."""
    rets = []
    for c in UNIVERSE:
        f = feats.get(c) or {}
        if c == picked or f.get("dir") != "up" or f.get("value") is None or f["value"] < MIN_VALUE_EOK * 1e8:
            continue
        bars = load(c)
        if bars:
            rets.append(trade(bars, f, mode, open_t, close_t, cost)["ret"])
    return {"n": len(rets), "mean": statistics.fmean(rets) if rets else None}


def _load(minute_dir: Path, code: str, day: str) -> list[dict] | None:
    p = minute_dir / code / f"{day}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def scan_day(day: str, prev_days: list[str], mode: str, minute_dir: Path, calendar: Path,
             cost: float = SIDE_COST, cache: dict | None = None) -> dict:
    """그날 스캔 → {'ready': 아는 종목이 있나, 'ret', 'code', 'rel', 'cands', ...}. cache: (종목, 날짜) → day_stat."""
    cache = {} if cache is None else cache

    def stat(code: str, d: str):
        if (code, d) not in cache:
            s = MS.session_for(d, calendar)
            bars = _load(minute_dir, code, d)
            cache[(code, d)] = None if bars is None else day_stat(bars, s.open, s.close)
        return cache[(code, d)]
    sess = MS.session_for(day, calendar)
    feats = {c: features(stat(c, day), [stat(c, d) for d in prev_days]) for c in UNIVERSE}
    known = sum(1 for f in feats.values() if f["rel"] is not None)
    if not known:
        why = next((f["why"] for f in feats.values() if f["why"]), "모름")
        return {"ready": False, "known": 0, "ret": 0.0, "why": f"상대 거래량을 아는 종목 없음({why})"}
    cands, why = pick(feats)
    top = [(c, round(r, 2)) for r, c in cands[:3]]
    if not cands:
        return {"ready": True, "known": known, "ret": 0.0, "why": why, "cands": top}
    rel, code = cands[0]
    x = trade(_load(minute_dir, code, day) or [], feats[code], mode, sess.open, sess.close, cost)
    tw = twin(feats, code, lambda c: _load(minute_dir, c, day), mode, sess.open, sess.close, cost)   # 보고만(12-17)
    return {"ready": True, "known": known, "code": code, "rel": rel, "cands": top, **x,
            "twin": tw["mean"], "twin_n": tw["n"]}


def run(px: dict, upto: str, mode: str, equity: float = EQUITY, minute_dir: Path = B.MINUTE_DIR,
        calendar: Path = MS.CALENDAR_FILE) -> dict:
    """ANCHOR 부터 upto 까지 그림자 기록. 기록은 **14 종목 모두의 상대 거래량을 처음 안 날**부터 — 그 전은 '준비 중'(warm,
    곡선에 안 넣는다. KODEX200·코스닥150 은 10월부터 분봉이 있어 먼저 준비되지만 둘만으로 훑으면 스캐너가 아니다).
    기록이 시작된 뒤엔 아는 종목만으로 고르고, 아는 종목이 없거나 KODEX200 분봉 파일이 없는 날은 '분봉 없음'(missing)."""
    all_dates = sorted(d for d in px.get(BASE, {}) if d <= upto)
    dates = L.calendar(px.get(BASE, {}), ANCHOR, upto)
    empty = {"curve": [], "trades": [], "missing": [], "warm": [], "last": None, "days": 0, "vs": []}
    if not dates or dates[0] != ANCHOR:
        return empty
    nav, curve, done, missing, warm, last, cache = equity, [(ANCHOR, equity)], [], [], [], None, {}
    vs: list[dict] = []          # 보고만(12-17) — 고른 날마다 (고른 종목 수익, 같은 날 다른 종목 같은 규칙 평균)
    span = max(REL_DAYS, ATR_DAYS + 1)
    for d in dates[1:]:
        if d < START:
            continue
        started = len(curve) > 1
        if _load(minute_dir, BASE, d) is None:
            (missing if started else warm).append(d)
            continue
        prev = [x for x in all_dates if x < d][-span:]
        x = scan_day(d, prev, mode, minute_dir, calendar, cost=CT.other_rate(d), cache=cache)   # 그날 비용표 '기타'
        if not started and x["known"] < len(UNIVERSE):
            warm.append(d)
            last = (d, {"ready": False, "ret": 0.0, "why": f"준비 중 {x['known']}/{len(UNIVERSE)}종목"})
            continue
        last = (d, x)
        if not x["ready"]:
            missing.append(d)
            continue
        nav *= 1 + x["ret"]
        curve.append((d, nav))
        if "entry" in x:
            done.append({"date": d, "code": x["code"], "rel": x["rel"], "ret": x["ret"], "how": x["how"]})
        if "code" in x:
            vs.append({"date": d, "code": x["code"], "pick": x["ret"], "twin": x.get("twin"), "n": x.get("twin_n", 0)})
    return {"curve": curve, "trades": done, "missing": missing, "warm": warm, "last": last, "days": len(curve) - 1,
            "vs": vs}


def verdict(curve: list[tuple[str, float]], done: list[dict]) -> dict:
    """선언한 판정 — 기록일·완료 거래가 모자라면 판정하지 않는다(CLOSE 와 같은 세 조건)."""
    n = max(0, len(curve) - 1)
    if n < JUDGE_DAYS or len(done) < JUDGE_MIN_TRADES:
        return {"judged": False, "why": f"기록 {n}/{JUDGE_DAYS}영업일 · 완료 거래 {len(done)}/{JUDGE_MIN_TRADES}"}
    vals = [v for _, v in curve]
    mdd = L.metrics([d for d, _ in curve], vals)["mdd"]
    checks = {"누적>0": vals[-1] > vals[0], f"MDD≤{MAX_MDD_PCT:g}%": mdd <= MAX_MDD_PCT,
              "거래당>0": statistics.fmean(x["ret"] for x in done) > 0}
    return {"judged": True, "pass": all(checks.values()), "checks": checks}
