"""마감 헤지 수요 따라가기 — 공격형 리그에 **앞으로만** 기록 (아이디어 장부 18번 · 2026-11-30 선언, 측정 전).

운용자(11-30) "추가 단타 매매 알고리즘은 어떨지 고민해줘" → 후보 A 추천 → "넣어줘".

출처   Cheng·Madhavan(2009) 'The Dynamics of Leveraged and Inverse Exchange-Traded Funds' — 레버리지·인버스 ETF 는 매일 마감 무렵
       그날 수익과 **같은 방향**으로 기초자산을 더 사고판다(오른 날 더 사고, 내린 날 더 판다). Gao·Han·Li·Zhou(2018, JFE)
       'Market Intraday Momentum' — 첫 30분 수익이 마지막 30분 수익을 예측. Baltussen·Da·Lammers·Martens(2021, JFE) 'Hedging
       Demand and Market Intraday Momentum' — 그 힘은 감마 헤지(옵션 매도 쪽)·레버리지 ETF 재조정 같은 **헤지 수요**에서 나온다.
왜 돈이 되나(누가 손해) — 레버리지 ETF 운용사와 옵션을 판 쪽은 가격과 무관하게, 정해진 시각에, 그날 움직임과 같은 방향으로
       사고팔아야 한다(안 하면 배수가 틀어지거나 헤지가 깨진다). 그 강제 주문이 마지막 30분 가격을 같은 방향으로 민다 — 그들이
       불리한 값에 체결하는 몫을 먼저 들어간 쪽이 가져간다. 한국은 KODEX 레버리지·인버스2X 와 코스피200 옵션 시장이 크다.
       **아직 한 번도 재지 않았다**(과거 분봉 이력이 없고, 재 보고 고르면 그 숫자로 판정하게 된다). 약점: 재조정의 상당 부분이 선물
       시장에서 이뤄져 ETF 가격엔 덜 나타날 수 있고, 문헌의 효과 크기(수 bp~10bp)가 왕복 비용과 비슷하다.
선언 (기록 전 — 바꾸려면 새 변형을 선언해 나란히, 공격형 리그 방식)
  시각   그날 마감 시각 close(`market_session` — 평소 15:30, 수능 등은 일정 파일)에서 동시호가 AUCTION_MIN(10분)과 마지막 연속매매
         WINDOW_MIN(30분)을 뺀 **진입 시각**(평소 14:50). 분봉 t 는 시작 시각이다(0900 봉 시가 = 그날 시가 — `lab_cost_calib`).
  신호   KODEX200(069500) 진입 직전 1분봉(평소 14:49 봉) 종가 ÷ 전 거래일 마감 봉(평소 15:30 동시호가) 종가 − 1 = r.
         |r| ≥ THRESH_PCT(1%) 일 때만 — r > 0 이면 KODEX200 매수, r < 0 이면 KODEX 인버스(114800) 매수(공매도 대신, ORB-B1 과 같다).
         1% 는 운용자에게 보인 그대로(11-30 가이드 '예: ±1%') — 결과를 보고 고르지 않았다. 전 거래일 분봉이 없으면 쉰다.
  체결   진입 = 산 상품의 진입 시각 봉 시가(없으면 그 뒤 ENTRY_GRACE(5)분 안 첫 봉 시가, 없으면 쉼).
         청산 = 산 상품의 마감 봉(평소 1530 동시호가) 종가(없으면 진입 뒤 마감 시각까지의 마지막 봉 종가 — 마감 뒤 시간외 봉은 쓰지 않는다).
         실전이라면 14:50 시장가 매수 · 15:20 동시호가 시장가 매도 — 지금은 주문 없음(그림자 기록).
  크기   자본 전부 1배(소수 주식 가정 — ORB 와 같다), 하루 안에 끝난다(밤을 넘기지 않는다).
  비용   공격형 리그 공통 편도(`lab_orb.SIDE_COST`, 지금 11.5bp) × 2. 2027-01 비용표가 적용되면 그 표의 '그 밖' 값(`lab_cost_calib`).
  시작   START(2026-12-01) 부터의 날만 성적. 출발 자금 기준일 ANCHOR 2026-11-30. 그 전 분봉(10-20~)은 돌리지 않는다.
  판정   기록(분봉 있는 거래일) ≥ JUDGE_DAYS(60) 이고 완료 거래 ≥ JUDGE_MIN_TRADES(20) 뒤에만: 누적 > 0 · MDD ≤ 30% ·
         거래당 평균(왕복 비용 뺌) > 0. 실계좌 재검토 자격은 ㉔ S2(`aggr_shadow.with_stat`). 판정 무렵 2027-03.
  알고 넣는 치우침  분봉은 수정주가가 아니다 — KODEX200 분배락일(1년 4번)엔 r 에 분배금만큼 하락이 섞인다(그대로 둔다, 기록엔 표시).
  정지선 그림자 MDD 30%(공격형 리그 공통 `aggr_shadow.stop_alerts`).
  장부   `lab_trials` +1(앞으로만도 센다).

CLOSE-H2 — 20일선 방향 조건 (2026-11-30 선언, 운용자: "상승에 살꺼면 20일선 위에 있을때를 하거나 하락에 살꺼면 20일선 아래에
있거나 조건이 더 붙어야지" — **기록 시작 전**(H1 성적 0일)이라 결과를 보고 고른 조건이 아니다)
  바뀌는 것만  H1 신호가 난 날, 신호 가격(진입 직전 1분봉 종가)이 20일선(MA_DAYS) **위일 때만 KODEX200**, **아래일 때만 인버스**.
         어긋나면 쉰다(하락 추세 속 하루 반등·상승 추세 속 하루 급락은 따라가지 않는다 — 추세와 같은 쪽 강제 주문만 탄다).
  20일선 직전 MA_DAYS(20)거래일의 마감 봉(평소 1530 동시호가) 종가 평균 — 신호와 **같은 분봉 원자료**(수정주가 일봉과 섞지 않는다).
         그 20일 중 하루라도 마감 봉이 없으면 쉰다('20일선 계산 불가'). 분배락 치우침은 H1 과 같다.
  나머지  시각·문턱 1%·체결·비용·시작(12-01)·판정(기록 60 · 완료 거래 20) 모두 H1 과 같다. 거래가 줄어 판정이 H1 보다 늦을 수 있다.
  H1 은 비교군으로 그대로 둔다 — 같은 날을 같이 기록하므로 '20일선 조건이 도움이 됐나'를 그대로 비교할 수 있다. 장부 +1.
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

import lab_fear as F  # noqa: E402  — 공격형 공통(자금·MDD 한도·기준 종목)
import lab_orb as B  # noqa: E402  — 공격형 단타 공통(비용·분봉 폴더)
import market_session as MS  # noqa: E402
import strategy_lab as L  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME = "CLOSE-H1"
NAME_H2 = "CLOSE-H2"
MA_DAYS = 20                        # H2 — 20일선(운용자 11-30)
SIGNAL = LONG = "069500"
INV = "114800"
THRESH_PCT = 1.0
WINDOW_MIN = 30
AUCTION_MIN = 10
ENTRY_GRACE = 5
ANCHOR = "2026-11-30"
START = "2026-12-01"
DECLARED_ON = "2026-11-30"
JUDGE_DAYS = 60
JUDGE_MIN_TRADES = 20
MAX_MDD_PCT = F.F_MAX_MDD_PCT
EQUITY = F.F_EQUITY
SIDE_COST = B.SIDE_COST


def _hhmm(t) -> str:
    return f"{t.hour:02d}{t.minute:02d}"


def _shift(t, minutes: int):
    return (datetime.combine(date(2000, 1, 1), t) + timedelta(minutes=minutes)).time()


def times(close_t) -> tuple[str, str, str, str]:
    """(신호 봉, 진입 봉, 진입 유예 끝 봉, 마감 봉) — 평소 ('1449', '1450', '1454', '1530')."""
    entry = _shift(close_t, -(AUCTION_MIN + WINDOW_MIN))
    return _hhmm(_shift(entry, -1)), _hhmm(entry), _hhmm(_shift(entry, ENTRY_GRACE - 1)), _hhmm(close_t)


NO_FILTER = object()                # H1 — 20일선 조건 없음(None 은 'H2 인데 20일선을 못 구함')


def close_day(prev_close: float | None, sig_bars: list[dict], long_bars: list[dict], inv_bars: list[dict],
              close_t=MS.NORMAL_CLOSE, ma=NO_FILTER) -> dict:
    """하루 결과 — {'side': 'long'|'inv'|None, 'ret': 순수익(자본 대비 소수), 'r': 그날 등락, ...}. 순수 함수.
    ma: NO_FILTER(H1) · 숫자(H2 — 신호 가격이 그 위면 롱만, 아래면 인버스만) · None(H2 인데 20일선 계산 불가 → 쉼)."""
    t_sig, t_in, t_grace, t_close = times(close_t)
    if not prev_close:
        return {"side": None, "ret": 0.0, "why": "전 거래일 마감 봉 없음(쉼)"}
    s = {b["t"]: b for b in sig_bars}.get(t_sig)
    if not s:
        return {"side": None, "ret": 0.0, "why": f"신호 봉({t_sig}) 없음(쉼)"}
    r = s["c"] / prev_close - 1
    if abs(r) * 100 < THRESH_PCT:
        return {"side": None, "ret": 0.0, "r": r, "why": f"등락 {r:+.2%} — {THRESH_PCT:g}% 미만(쉼)"}
    side = "long" if r > 0 else "inv"
    if ma is not NO_FILTER:
        if ma is None:
            return {"side": None, "ret": 0.0, "r": r, "why": f"{MA_DAYS}일선 계산 불가(분봉 부족, 쉼)"}
        if side == "long" and not s["c"] > ma:
            return {"side": None, "ret": 0.0, "r": r, "ma": ma, "why": f"오른 날이지만 {MA_DAYS}일선 아래(쉼)"}
        if side == "inv" and not s["c"] < ma:
            return {"side": None, "ret": 0.0, "r": r, "ma": ma, "why": f"내린 날이지만 {MA_DAYS}일선 위(쉼)"}
    pb = {b["t"]: b for b in (long_bars if side == "long" else inv_bars)}
    t_entry = next((t for t in sorted(pb) if t_in <= t <= t_grace), None)
    if t_entry is None:
        return {"side": side, "ret": 0.0, "r": r, "why": "상품 진입 봉 없음(쉼)"}
    entry = pb[t_entry]["o"]
    if t_close in pb:
        exit_px, how = pb[t_close]["c"], "마감 동시호가"
    else:
        last = [t for t in sorted(pb) if t_entry <= t <= t_close]
        exit_px, how = pb[last[-1]]["c"], f"마감 봉 없음 → {last[-1]} 종가"
    ret = (exit_px / entry - 1) - 2 * SIDE_COST
    return {"side": side, "ret": ret, "r": r, "entry": entry, "exit": exit_px, "t_entry": t_entry, "how": how}


def _load(minute_dir: Path, code: str, day: str) -> list[dict]:
    p = minute_dir / code / f"{day}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _close_px(bars: list[dict], close_t) -> float | None:
    b = {x["t"]: x for x in bars}.get(_hhmm(close_t))
    return b["c"] if b else None


def ma_before(day: str, all_dates: list[str], minute_dir: Path, calendar: Path, n: int = MA_DAYS,
              cache: dict | None = None) -> float | None:
    """day 직전 n 거래일의 마감 봉 종가 평균(분봉 원자료). 하루라도 없으면 None. cache: 날짜 → 마감 종가(한 실행 안에서 재사용)."""
    prev = [d for d in all_dates if d < day][-n:]
    if len(prev) < n:
        return None
    cache = {} if cache is None else cache
    for d in prev:
        if d not in cache:
            cache[d] = _close_px(_load(minute_dir, SIGNAL, d), MS.session_for(d, calendar).close)
    closes = [cache[d] for d in prev]
    return None if any(c is None for c in closes) else sum(closes) / n


def run(px: dict, upto: str, equity: float = EQUITY, minute_dir: Path = B.MINUTE_DIR,
        calendar: Path = MS.CALENDAR_FILE, ma_days: int | None = None) -> dict:
    """ANCHOR 부터 upto 까지 그림자 기록. 거래일 = KODEX200 일봉 날짜, 그날 분봉이 없으면 '분봉 없음'(곡선에 안 넣는다 — ORB 와 같다).
    ma_days=None 이면 H1, MA_DAYS 면 H2(20일선 방향 조건)."""
    all_dates = sorted(d for d in px.get(F.BASE, {}) if d <= upto)
    dates = L.calendar(px.get(F.BASE, {}), ANCHOR, upto)
    curve, done, missing, last = [(ANCHOR, equity)], [], [], None
    if not dates or dates[0] != ANCHOR:
        return {"curve": [], "trades": [], "missing": [], "last": None, "days": 0}
    nav, cache = equity, {}
    for prev, d in zip(dates, dates[1:]):
        if d < START:
            continue
        sig = _load(minute_dir, SIGNAL, d)
        if not sig:
            missing.append(d)
            continue
        close_t = MS.session_for(d, calendar).close
        prev_close = _close_px(_load(minute_dir, SIGNAL, prev), MS.session_for(prev, calendar).close)
        ma = NO_FILTER if ma_days is None else ma_before(d, all_dates, minute_dir, calendar, ma_days, cache)
        x = close_day(prev_close, sig, _load(minute_dir, LONG, d), _load(minute_dir, INV, d), close_t, ma)
        nav *= 1 + x["ret"]
        curve.append((d, nav))
        if "entry" in x:
            done.append({"date": d, "side": x["side"], "r": x["r"], "ret": x["ret"]})
        last = (d, x)
    return {"curve": curve, "trades": done, "missing": missing, "last": last, "days": len(curve) - 1}


def verdict(curve: list[tuple[str, float]], done: list[dict]) -> dict:
    """선언한 판정 — 기록일·완료 거래가 모자라면 판정하지 않는다."""
    n = max(0, len(curve) - 1)
    if n < JUDGE_DAYS or len(done) < JUDGE_MIN_TRADES:
        return {"judged": False, "why": f"기록 {n}/{JUDGE_DAYS}영업일 · 완료 거래 {len(done)}/{JUDGE_MIN_TRADES}"}
    vals = [v for _, v in curve]
    mdd = L.metrics([d for d, _ in curve], vals)["mdd"]
    checks = {"누적>0": vals[-1] > vals[0], f"MDD≤{MAX_MDD_PCT:g}%": mdd <= MAX_MDD_PCT,
              "거래당>0": statistics.fmean(x["ret"] for x in done) > 0}
    return {"judged": True, "pass": all(checks.values()), "checks": checks}
