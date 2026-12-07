"""I3 리그 — 챔피언(실전 I3)과 여러 계열의 도전자를 매일 같은 조건으로 기록하고, 선언된 승격 규칙으로 판정한다.

운용자(10-22): "매일매일 발전해야 한다" · "도전자를 계속 만들어 발전 — 약점은 줄이고 강점은 살려라" ·
"기본은 I3 로 꾸준히 벌면서 더 나은 알고리즘을 검증하며 보완" · "추세추종·단타 등 다양한 알고리즘을 가져와 경쟁".

    연구(사전선언·백테스트) ──▶ 리그 입장(주문 없음) ──매일 15:50 판단 뒤 기록──▶ 승격 규칙 충족
        ──▶ 텔레그램 '승격 후보' ──운용자 승인──▶ 실전(i3_core 교체 + 실전==검증 대조 테스트)

- **주문과 무관하다.** 별도 프로세스(i3_decide.cmd 가 판단 뒤 실행) — 실패해도 실전 판단·매매에 영향 없다.
  멤버 하나가 실패해도 나머지는 기록한다.
- 모든 멤버가 같은 조건: **실전 시작일**(state navs[0])에 같은 자산으로 출발, 신호는 과거부터 재생(워밍업),
  체결은 각 엔진의 검증 가정, 남는 돈은 i3_core.CASH(머니마켓). 챔피언 모델은 실계좌의 기준선이기도 하다.
- 결과: `data/i3/shadow.json`(최신·순위·승격 판정) · `data/i3/shadow_history.csv`(일별 1행).
  텔레그램: 매일 리그 순위 한 통 · 승격 조건을 처음 충족한 날(critical).

입장 규칙: ① 연구에서 사전선언으로 측정한 계열의 **선언 기본값**은 운용 가능하면 들어온다(운용자 결정 10-22).
② 결과를 보고 만든 새 설계(세대)는 `lab_challengers` 입장 조건(E1·E2·E3)을 통과해야 한다.
등록일을 남긴다 — 승격 판정은 등록일 이후 실전 데이터만 쓴다.
"""
from __future__ import annotations

import asyncio
import csv
import json
import os
import sys
from dataclasses import dataclass
from datetime import date, datetime, time as dtime, timedelta
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import i3_core as K  # noqa: E402
import lab_mix as X  # noqa: E402  — 계열 혼합 MIX-F 선언(12-04, 2027-01-04 등록)
import lab_reentry as R  # noqa: E402
import league_stats as S  # noqa: E402  — ㉔ 통계 조건(2027-01 점검부터 시행, 그 전엔 보고만)
import strategy_lab as L  # noqa: E402

DATA_DIR = _ROOT / "data" / "i3"
SHADOW_FILE = DATA_DIR / "shadow.json"
HISTORY_FILE = DATA_DIR / "shadow_history.csv"
AFTER_CLOSE = dtime(15, 35)
DIVERGE_PP = 0.10                # 위험 비중이 이만큼 다르면 '다르게 행동한 날'(I3 매매 밴드와 같은 값)
KOSPI = "^KS11"
NDQ = "133690"                   # TIGER 미국나스닥100

# ── 승격 규칙 (2026-10-22 선언 — 실전 데이터를 보기 전. 결과를 보고 고치면 무효) ──────────────
PROMO_MIN_DAYS = 120             # 실전 기록 최소 영업일(약 6개월)
PROMO_MIN_DIVERGE_DAYS = 20      # 챔피언과 다르게 행동한 날이 이만큼은 있어야 비교가 된다
PROMO_MARGIN_PP = 2.0            # 등록 이후 누적 수익 ≥ 챔피언 + 2%p
PROMO_MAX_MDD = 20.0             # 운용자 ① 그대로
PROMO_MDD_TOL_PP = 3.0           # 그리고 MDD ≤ 챔피언 MDD + 3%p
PROMO_CONSECUTIVE = 2            # 월간 점검에서 연속 충족 횟수(멤버가 많을수록 '운 좋은 1등'이 나온다)

# ── 리그 운영 규칙 (2026-10-22 운용자 확정 — 첫 실전 기록 전. 바꾸는 건 매년 1월 점검 때만) ──────────
RELEGATE_MDD = 25.0              # 등록 후 MDD 초과 → 즉시 탈락(위험)
RELEGATE_MIN_DAYS = 60           # 부진·중복 탈락은 등록 후 이만큼 지난 뒤(약 3개월)
RELEGATE_LAG_PP = 10.0           # 월간 점검: 등록 후 누적이 챔피언보다 이만큼 낮으면 탈락(부진)
DUP_CORR = 0.98                  # 월간 점검: 최근 DUP_WINDOW 일 일간 수익 상관 ≥ 이면 '중복 의심' **알림만**
DUP_WINDOW = 60                  # (10-22 구현 중 수정 — 첫 기록 전): 자동 탈락으로 하면 R1·R6(재진입 때만 다름)과
#                                  같은 시기에 둘 다 100% 보유인 계열(Faber·골든크로스)이 차이가 드러나기 전에 잘린다.
DOWN_RUNS = 5                    # 연속 실패(데이터 중단·상장폐지 등) 이만큼이면 탈락(운용 불가)
CAPACITY = 30                    # 정원(활성 멤버, 챔피언 포함). 10-22 운용자 결정으로 20→25 — 1월 점검 밖의 예외
#                                  (D5a 를 넣을 자리: "25개 늘리자 그럼") · 11-20 운용자 "리그정원을 30으로 늘리고 추가해줘"
#                                  → 25→30, 같은 방식의 예외(10세대 X10a 를 넣을 자리 — 24명이라 남은 자리가 1이었다)
MAX_NEW_PER_MONTH = 3            # 월 신규 등록 상한(창립 멤버 2026-10-22 제외)
INTAKE_EXCEPTIONS = {            # 월 상한 밖으로 들어온 멤버 — 운용자 결정만(규칙 변경이 아니라 건별 예외로 남긴다)
    "T6c": "운용자 예외(10-23): '6세대는 다음주에 바로 추가하자' — 10월 상한(저베타·퀄리티·D5a) 밖, 10-26 등록",
}
# 운용자 결정 탈락(12-03 "비슷하거나 성적이 안좋은 애들은 떨어트리고") — 규칙 밖 건별 결정. govern 의 탈락과 같은 길
# (league_status.retired)로 들어간다: 기록 보관 · 그날부터 돌리지 않음 · 같은 설정 재입장 없음. 근거는 성적이 아니라 **설계 닮음**:
# 2016-01~2026-12 를 멤버 규칙 그대로 다시 돌린 일간 수익 상관 ≥ DUP_CORR(리그의 중복 기준) — 최근 기록은 I3 계보가 모두 현금이라
# 상관 1.0 이어서 못 쓴다. 남기는 쪽 = 챔피언 · 먼저 등록 · 같은 날이면 이름순(duplicates() 와 같은 순서).
# 승격 통계 조건(S1)의 '함께 잰 도전자 수'에는 계속 센다(뺐다고 남은 멤버의 통과선이 낮아지지 않게).
OPERATOR_RETIRED = {
    "X10a": ("2026-12-03", "운용자 결정(12-03) 설계 닮은꼴 — 2016~ 일간 수익 상관 0.989 · 같은 비중인 날 98.9% vs I3(챔피언)"),
    "R6": ("2026-12-03", "운용자 결정(12-03) 설계 닮은꼴 — 2016~ 일간 수익 상관 0.990 · 같은 비중인 날 91.1% vs I3(챔피언)"),
    "V7a": ("2026-12-03", "운용자 결정(12-03) 설계 닮은꼴 — 2016~ 일간 수익 상관 0.987 · 같은 비중인 날 91.6% vs T6c(먼저 등록)"),
    "R1": ("2026-12-03", "운용자 결정(12-03) 설계 닮은꼴 — 2016~ 일간 수익 상관 0.990 · 같은 비중인 날 77.8% vs I1a"
                         "(같은 날 등록 → 이름순으로 I1a 남김)"),
}
FOUNDING_DATE = "2026-10-22"
CHAMPION_ALERT_MDD = 20.0        # 챔피언 실계좌 낙폭이 넘으면 긴급 점검(자동 교체 없음)
CHAMPION_ALERT_YEAR = -10.0      # 챔피언 실계좌 올해 수익이 이 아래면 긴급 점검
STATUS_FILE = DATA_DIR / "league_status.json"


# ── 공통: 실전 시작일부터의 그림자 실행 ──────────────────────────────────────────
def exposure(out: dict[str, float] | None) -> float:
    """위험 비중 = 현금 자리(머니마켓) 밖의 비중 합."""
    return sum(w for c, w in (out or {}).items() if c != K.CASH)


def shadow_target(inner, start: str, equity: float, needs_nav: bool = True):
    """inner 를 과거부터 재생하되 start 전에는 자산을 equity 로 고정해 넣고 매매하지 않는다
    → start 일에 '실전 시작일에 새로 출발한' 상태. start 일엔 그날의 목표 비중을 강제로 낸다(실전의 첫 판단과 같다)."""
    desired: dict = {"out": None, "w": None, "hist": {}, "trade_days": set()}

    def target(i: int, d: str, nav: float):
        r = inner(i, d, equity if d < start else nav) if needs_nav else inner(i, d)
        if r is not None:
            desired["out"] = r
            desired["w"] = exposure(r)
        if d < start:
            return None
        desired["hist"][d] = desired["w"] or 0.0
        out = desired["out"] if d == start else r
        if out is not None:
            desired["trade_days"].add(d)
        return out
    target.desired = desired
    return target


def cash_fill(inner):
    """비중 합이 1 보다 작으면 나머지를 현금 자리(머니마켓)에 — 모든 멤버의 놀고 있는 돈을 같은 조건으로."""
    def target(*a):
        r = inner(*a)
        if r is None:
            return None
        out = dict(r)
        rest = 1.0 - sum(out.values())
        if rest > 1e-9:
            out[K.CASH] = out.get(K.CASH, 0.0) + rest
        return out
    return target


def remap(inner, mapping: dict[str, str]):
    """연구 코드의 현금 종목(153130 등)을 리그 현금 자리로 바꿔 낸다."""
    def target(*a):
        r = inner(*a)
        if r is None:
            return None
        out: dict[str, float] = {}
        for c, w in r.items():
            out[mapping.get(c, c)] = out.get(mapping.get(c, c), 0.0) + w
        return out
    return target


def next_weekday(d: str) -> str:
    x = date.fromisoformat(d) + timedelta(days=1)
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x.isoformat()


def _calendar(data: dict, upto: str) -> list[str]:
    return sorted(d for d in data[K.BASE] if K.REPLAY_START <= d <= upto)


def _pack(res: L.SimResult, t, start: str, equity: float) -> dict:
    pts = [(d, v) for d, v in zip(res.dates, res.curve) if d >= start]
    return {"curve": [(d, round(v)) for d, v in pts], "w_hist": dict(t.desired["hist"]),
            "trade_days": sorted(t.desired["trade_days"]), "nav_hist": dict(pts), "w": t.desired["w"] or 0.0}


def std_run(build: Callable[[dict, list[str]], tuple], i3_style: bool = True):
    """build(data, dates) → (자산 코드들, target, needs_nav[, 체결 방식]) 인 연구 함수를 리그 실행기로.
    체결 방식 'SAME_CLOSE' 면 신호 낸 날 종가 체결(RSI2 처럼 원전이 종가 매매인 것).
    비용(12-01 날짜별 비용표): 다음 날 시가 체결이면 I3 방식 값, 종가 체결이거나 i3_style=False(공격형 리그 HH1)면 '기타'."""
    def run(data: dict, start: str, equity: float, upto: str) -> dict:
        import lab_exec_timing as T
        dates = _calendar(data, upto)
        codes, inner, needs_nav, *rest = build(data, dates)
        fill = rest[0] if rest else None
        t = shadow_target(inner, start, equity, needs_nav)
        assets = {c: L.Asset(c, T.fill_bars(data[c], fill) if fill else data[c]) for c in codes}
        res = L.simulate(assets, dates, t, equity, pass_nav=True, i3_style=i3_style and not fill)
        return _pack(res, t, start, equity)
    return run


# ── 멤버 정의 ────────────────────────────────────────────────────────────────
def _b_i3(mode: str):
    def build(data, dates):
        return (K.BASE, K.CASH), R.i3r(data[K.BASE], data[KOSPI], K.BASE, K.CASH, K.M, K.LOOKBACK, mode), True
    return build


def _b_spec(module: str, table: str, spec: str):
    """세대별 선언 SPECS 표(`module.table[spec]`)의 한 줄을 lab_challengers 일반형 i3x 에 그대로 얹는다 — 다시 구현하지 않는다.
    R6 = lab_challengers.SPECS · T6c = lab_gen6.SPECS6(선언 1406001) · V7a = lab_gen7.SPECS7(선언 ef2d207).
    (11-12 리팩터링: 세대마다 SPECS 출처만 다른 빌더를 하나씩 만들던 것을 합쳤다. import 는 실행 때 — 리그 모듈을 가볍게.)"""
    def build(data, dates):
        import importlib
        import lab_challengers as CH
        specs = getattr(importlib.import_module(module), table)
        return ((K.BASE, K.CASH),
                CH.i3x(data[K.BASE], data[KOSPI], K.BASE, K.CASH, K.M, K.LOOKBACK, **specs[spec]), True)
    return build


def _b_d5a(data, dates):
    """5세대 D5a — lab_gen5 선언(c9f5dfd) 그대로: I3 × 남는 돈은 방어 자산 TSMOM. 연구의 현금(153130)만 리그 현금 자리로."""
    import lab_classics as C
    import lab_gen5 as G5
    ends = month_ends_live(sorted(data[K.BASE]))
    t = G5.combine(data[K.BASE], data[KOSPI], C.tsmom({a: data[a] for a in G5.DEF3}, ends))
    return (K.BASE, *G5.DEF3, K.CASH), remap(t, {G5.CASH: K.CASH}), True


def _b_i1a(data, dates):
    import lab_dd_control as I
    t = I.reentry_confirmed(data[K.BASE], data[KOSPI], K.BASE, *I.I1_DEFAULT, K.CASH)
    return (K.BASE, K.CASH), t, False


def _b_ma60(data, dates):
    import lab_index_candidates as A
    return (K.BASE, K.CASH), cash_fill(A.ma_filter(data[KOSPI], A.DEFAULT_MA, K.BASE)), False


def _b_dual(data, dates):
    import lab_index_candidates as A
    t, nxt = A.dual_momentum({c: data[c] for c in (K.BASE, NDQ, "114260")}, A.DEFAULT_DM)
    ext = dates + [next_weekday(dates[-1])]           # 오늘이 월말인지는 다음 영업일로 판단(평일 근사)
    nxt.update(zip(ext, ext[1:]))
    return (K.BASE, NDQ, "114260", K.CASH), cash_fill(t), False


def _b_alloc(data, dates):
    import lab_buffett as B
    px = B.Prices({c: data[c] for c in B.D_ASSETS})
    t = B.strat_d(px, dates + [next_weekday(dates[-1])], *B.D_DEFAULT)
    return (*B.D_ASSETS, K.CASH), cash_fill(remap(t, {B.CASH_ETF: K.CASH})), False


def _run_half_half(data: dict, start: str, equity: float, upto: str) -> dict:
    """KODEX200 I3(KOSPI 추세) 절반 + 나스닥100 I3(자기 추세) 절반, 각자 낙폭 예산 — 재조정 없음."""
    def sleeve(asset, regime):
        def build(d, dates):
            return (asset, K.CASH), R.i3r(d[asset], d[regime], asset, K.CASH, K.M, K.LOOKBACK, "I3"), True
        return std_run(build)(data, start, equity / 2, upto)
    kr, us = sleeve(K.BASE, KOSPI), sleeve(NDQ, NDQ)
    us_nav = us["nav_hist"]
    curve = [(d, v + us_nav.get(d, 0)) for d, v in kr["curve"]]
    w_hist = {d: (kr["w_hist"].get(d, 0) + us["w_hist"].get(d, 0)) / 2 for d in kr["w_hist"]}
    return {"curve": curve, "w_hist": w_hist, "trade_days": sorted(set(kr["trade_days"]) | set(us["trade_days"])),
            "nav_hist": dict(curve), "w": (kr["w"] + us["w"]) / 2}


def trend_cost_fn(d: str) -> tuple[float, float] | None:
    """추세추종(주식) 체결가 계수 (매수 × , 매도 ×) — 비용표 적용일 뒤만('기타' + 매도세). 그 전엔 None = 옛 Costs 그대로(12-01)."""
    import cost_table as CT
    if not CT.active(d):
        return None
    return 1 + CT.side_rate(d, None, False, True), 1 - CT.side_rate(d, None, True, True)


def _run_trend(data: dict, start: str, equity: float, upto: str) -> dict:
    """종료한 대형주 추세추종 — 라이브 설정 그대로(trend_paper 와 같은 엔진), 같은 자산으로 실전 시작일 출발."""
    os.environ.setdefault("TREND_BT_EQUITY", str(int(equity)))
    import backtest_trend_portfolio as P
    import trend_paper as TP
    from backtest_walkforward import Costs
    from src.mcp_servers.trend_mcp import costs as C
    cfg, k = TP.live_cfg()
    # 날짜별 유니버스(12-07): 그날 쓰던 스냅샷의 상위 100 — 새 스냅샷은 받은 다음 날부터, 지난 날짜는 그때 목록 그대로
    dates, _b, _c, _o = P.load_ohlcv(TP.DATA_START, upto, 100, dated_since=start)
    win = [d for d in dates if d >= start]
    if not win:
        return {"curve": [(start, round(equity))], "w_hist": {}, "trade_days": [], "nav_hist": {start: equity}, "w": None}
    P._SIG_MEMO.clear()
    # end 는 위 _load 와 같은 값(upto)으로 — 다르면 캐시 키가 달라 100종목을 다시 받는다(10-22 리팩터에서 발견)
    res = P.simulate(TP.DATA_START, upto, 100, cfg, Costs(C.TAX_BPS, C.FEE_BPS, C.SLIPPAGE_BPS),
                     P.Sizing(mode="notional", position_pct=k["position_pct"]), k["max_pos"], 0,
                     "partial" in k["exits"], P.sector_map(), hard_stop_pct=k["hard_stop"],
                     rank_mode=k["rank_mode"], regime_ma=k["regime_ma"], breadth_min=k["breadth_min"],
                     exits=k["exits"], sim_from=start, sim_to=dates[-1], cost_fn=trend_cost_fn, dated_since=start)
    scale = equity / P.START_EQUITY                   # 다른 예탁으로 이미 로드됐으면 비율로 맞춘다
    curve = [(d, round(v * scale)) for d, v in zip(win, res.equity_curve)]
    return {"curve": curve, "w_hist": {}, "trade_days": [], "nav_hist": dict(curve), "w": None}


# ── 고전·펀드·논문·GitHub (lab_classics — 원 출처 파라미터 그대로) ─────────────────────────
def month_ends_live(days: list[str]) -> set[str]:
    """월말 영업일 — 마지막 날(오늘)은 다음 평일로 판단(매일 재실행에도 결과가 흔들리지 않게)."""
    import lab_classics as C
    nxt = next_weekday(days[-1])
    return C.month_ends(days + [nxt]) - {nxt}


def _b_classic(name: str):
    def build(data, dates):
        import lab_classics as C
        k = data[K.BASE]
        ends = month_ends_live(sorted(k))
        qends = {d for d in ends if int(d[5:7]) in (3, 6, 9, 12)}
        one = (K.BASE, K.CASH)
        table = {
            "FABER10": (one, C.faber10(k, K.BASE, ends), None),
            "TSMOM": ((*C.TSMOM_ASSETS, K.CASH), C.tsmom({a: data[a] for a in C.TSMOM_ASSETS}, ends), None),
            "VOLMGD": (one, C.volmgd(k, K.BASE, ends), None),
            "ALLWTHR": ((*C.AW_WEIGHTS, K.CASH), C.all_weather(qends), None),
            "TURTLE55": (one, C.turtle(k, K.BASE), None),
            "RSI2": (one, C.rsi2(k, K.BASE), "SAME_CLOSE"),
            "BOLLMR": (one, C.bollinger_mr(k, K.BASE), None),
            "GCROSS": (one, C.golden_cross(k, K.BASE), None),
        }
        codes, t, fill = table[name]
        return codes, cash_fill(t), False, fill
    return build


def _run_vbreak(data: dict, start: str, equity: float, upto: str) -> dict:
    """래리 윌리엄스 변동성 돌파(k=0.5) — 고가·저가가 필요해 OHLC 를 따로 쓴다. 출발일엔 사지 않는다."""
    import lab_classics as C
    ohlc = data[f"ohlc:{K.BASE}"]
    dates = _calendar(data, upto)
    d, v, _, buys = C.vbreak_curve(ohlc, data[K.CASH], dates, equity, start=start, no_trade_on_start=True)
    curve = [(x, round(y)) for x, y in zip(d, v)]
    bset = set(buys)
    w_hist = {x: (1.0 if x in bset else 0.0) for x in d}
    return {"curve": curve, "w_hist": w_hist, "trade_days": sorted(bset), "nav_hist": dict(curve),
            "w": w_hist.get(d[-1], 0.0) if d else 0.0}


def _run_factor(kind: str):
    """AQR 팩터(lab_factors) — 대형주 100 은 '추세추종' 멤버와 같은 로드 키라 캐시를 같이 쓴다(추가 로드 0).
    고르는 종목은 그 월말에 쓰던 스냅샷의 상위 100(날짜별 유니버스, 12-07)."""
    def run(data: dict, start: str, equity: float, upto: str) -> dict:
        import contextlib
        import io
        import backtest_trend_portfolio as P
        import lab_factors as F
        import trend_paper as TP
        with contextlib.redirect_stdout(io.StringIO()):
            _d, bars, _c, _o = P.load_ohlcv(TP.DATA_START, upto, 100, dated_since=start)
        sched = P.dated_schedule(100, start)

        def universe_on(d: str):
            return P.dated_on(sched, d)
        ends = month_ends_live(sorted(data[K.BASE]))
        inner = (F.bab_target(bars, data[KOSPI], ends, universe_on=universe_on) if kind == "BAB"
                 else F.qmj_target(bars, F.load_fund(), ends, universe_on=universe_on))
        # 종목 시세(FDR 날짜표 기준)는 15:50 에 하루 늦다 — KODEX 달력(오늘까지)으로 돌리면 오늘 칸이 가격 없이 0 이 되고
        # 기준일만 '오늘'로 보였다(10-23 저베타·퀄리티 0.00%). 시세가 있는 날까지만 돌려 기준일을 정직하게(추세추종과 같게).
        last = max((max(b) for b in bars.values() if b), default="")
        dates = [d for d in _calendar(data, upto) if d <= last]
        if not dates or dates[-1] < start:
            return {"curve": [(start, round(equity))], "w_hist": {}, "trade_days": [], "nav_hist": {start: equity},
                    "w": None}
        t = shadow_target(cash_fill(inner), start, equity, needs_nav=False)
        assets = {c: L.Asset(c, b, True) for c, b in bars.items()}
        assets[K.CASH] = L.Asset(K.CASH, data[K.CASH])
        res = L.simulate(assets, dates, t, equity, pass_nav=True)
        return _pack(res, t, start, equity)
    return run


@dataclass(frozen=True)
class Member:
    name: str
    family: str
    registered: str
    admitted: str
    note: str
    codes: tuple[str, ...]
    run: Callable[[dict, str, float, str], dict]


CHAMPION = "I3"
_D = "2026-10-22"
_OP = "운용자 결정(10-22): 연구한 계열 선언 기본값으로 경쟁"
MEMBERS: tuple[Member, ...] = (
    Member("I3", "I3", _D, "챔피언(실전)", "재진입 확인 엔진 × 낙폭 예산", (K.BASE, K.CASH, KOSPI), std_run(_b_i3("I3"))),
    Member("R1", "I3 계보", _D, "운용자 결정(10-22): 그림자 기록", "8차: 재진입 리셋 — 강세장 강점·연속 실패 약점",
           (K.BASE, K.CASH, KOSPI), std_run(_b_i3("R1"))),
    Member("R6", "I3 계보", _D,
           "운용자 예외(10-22): 입장 조건 E2(강세장 +1%p)를 0.2%p 차로 못 넘음 — 규칙 밖 결정으로 입장",
           "3세대: 1년 1회 리셋 + KOSPI 250일선 상승 때만 — 학습에서 위험은 I3 와 같고 연 +0.5%p",
           (K.BASE, K.CASH, KOSPI), std_run(_b_spec("lab_challengers", "SPECS", "R6"))),
    Member("I1a", "I3 계보", _D, _OP, "5차: I3 의 엔진만(낙폭 예산 없음)", (K.BASE, K.CASH, KOSPI), std_run(_b_i1a)),
    Member("MA60", "지수 추세", _D, _OP, "1차 A: KODEX200 ⇔ KOSPI>MA60", (K.BASE, K.CASH, KOSPI), std_run(_b_ma60)),
    Member("듀얼모멘텀", "모멘텀", _D, _OP, "1차 C: 월말 KODEX200·나스닥100·국고채3년 12개월 수익 비교",
           (K.BASE, NDQ, "114260", K.CASH, KOSPI), std_run(_b_dual)),
    Member("자산배분", "자산배분", _D, _OP, "2차 D: 5자산 역변동성 + 변동성 목표 12%(월말)",
           ("069500", "133690", "148070", "132030", "138230", K.CASH, KOSPI), std_run(_b_alloc)),
    Member("한미반반", "자산배분", _D, _OP, "ETF 비교: KODEX200 I3 + 나스닥100 I3 반반(재조정 없음)",
           (K.BASE, NDQ, K.CASH, KOSPI), _run_half_half),
    Member("추세추종", "종목 추세추종", _D, _OP, "06~10월 실전 운용 후 종료한 대형주 추세추종(라이브 설정 그대로)",
           (K.BASE, KOSPI), _run_trend),
)
_CL = "운용자 결정(10-22): 고전·펀드·논문·GitHub 알고리즘, 원 출처 파라미터 그대로(lab_classics b09a202)"
_TS = ("069500", "133690", "148070", "132030", "138230")
_AW = ("069500", "148070", "114260", "132030")
MEMBERS = MEMBERS + (
    Member("Faber10", "논문 추세", _D, _CL, "Faber(2007) 월말 10개월선", (K.BASE, K.CASH, KOSPI), std_run(_b_classic("FABER10"))),
    Member("TSMOM", "논문 모멘텀", _D, _CL, "Moskowitz·Ooi·Pedersen(2012) 5자산 12개월, 롱온리",
           (*_TS, K.CASH, KOSPI), std_run(_b_classic("TSMOM"))),
    Member("변동성관리", "논문 변동성", _D, _CL, "Moreira·Muir(2017) 1/전월분산, 상한 1",
           (K.BASE, K.CASH, KOSPI), std_run(_b_classic("VOLMGD"))),
    Member("올웨더", "펀드 자산배분", _D, _CL, "브리지워터 올웨더 대중판 30/40/15/15 분기 재조정",
           (*_AW, K.CASH, KOSPI), std_run(_b_classic("ALLWTHR"))),
    Member("터틀", "추세 돌파", _D, _CL, "터틀 시스템2 55/20(종가 돈치안)", (K.BASE, K.CASH, KOSPI), std_run(_b_classic("TURTLE55"))),
    Member("RSI2", "단기 역추세", _D, _CL, "Connors(2009) 200일선 위 RSI(2)<10, 종가 매매",
           (K.BASE, K.CASH, KOSPI), std_run(_b_classic("RSI2"))),
    Member("볼린저", "단기 역추세", _D, _CL, "볼린저 20일 2σ 역추세", (K.BASE, K.CASH, KOSPI), std_run(_b_classic("BOLLMR"))),
    Member("골든크로스", "추세", _D, _CL, "50/200일선", (K.BASE, K.CASH, KOSPI), std_run(_b_classic("GCROSS"))),
    Member("변동성돌파", "단타", _D, _CL, "래리 윌리엄스 k=0.5, 돌파 매수 → 다음 날 시가 매도",
           (K.BASE, K.CASH, KOSPI, f"ohlc:{K.BASE}"), _run_vbreak),
)
_AQR = "리그 정책 ①(외부 알고리즘 원 출처 규칙 롱온리판, lab_factors 선언 8a69f6d) — 운용자 '남은 일 진행'(10-22)"
MEMBERS = MEMBERS + (
    Member("저베타", "펀드 팩터(AQR)", "2026-10-23", _AQR, "Frazzini·Pedersen(2014) BAB 롱온리 — 베타 하위 20종목",
           (K.BASE, K.CASH, KOSPI), _run_factor("BAB")),
    Member("퀄리티", "펀드 팩터(AQR)", "2026-10-23", _AQR, "Asness 외(2019) QMJ 롱온리 — 수익성·안전성 상위 20종목",
           (K.BASE, K.CASH, KOSPI), _run_factor("QMJ")),
)
_DEF3 = ("148070", "132030", "138230")          # 국고채10년·금·달러 = lab_gen5.DEF3 (테스트가 같은지 확인)
MEMBERS = MEMBERS + (
    Member("D5a", "I3 계보", "2026-10-23",
           "운용자 예외(10-22): 입장 조건 G3(미공개 ≥ I3 −1%p)만 미달 — 규칙 밖 결정으로 입장, 정원 20→25 도 같은 결정",
           "5세대: I3 × 남는 돈은 국고채10년·금·달러 중 12개월 수익 > 0 인 것에 1/3씩 — 학습에서 위험은 I3 와 같고 연 +1.6%p",
           (K.BASE, *_DEF3, K.CASH, KOSPI), std_run(_b_d5a)),
)
MEMBERS = MEMBERS + (
    Member("T6c", "I3 계보", "2026-10-26",
           "6세대 입장 조건 E1·G2·G3·G6 전부 통과(lab_gen6 선언 1406001 → 측정). 선언은 11-02 등록이었으나 "
           "운용자 예외(10-23)로 10-26 — 10월 신규 상한 밖(INTAKE_EXCEPTIONS)",
           "6세대: 낙폭 예산 배수를 KOSPI 250일선 방향으로 — 상승 8 · 그 외 4. 학습 연 13.8%·MDD 18.6%(I3 12.6%·19.8%), "
           "단 6월 갭 급락 −11.5%(I3 −10.5%)",
           (K.BASE, K.CASH, KOSPI), std_run(_b_spec("lab_gen6", "SPECS6", "T6c"))),
)
MEMBERS = MEMBERS + (
    Member("V7a", "I3 계보", "2026-11-02",
           "7세대 입장 조건 E1·G2·G3·G6·E7 전부 통과(lab_gen7 선언 ef2d207 → 측정). 단 G3(미공개) 여유 0.1%p",
           "7세대: T6c + 변동성 브레이크(배수 × min(1, σ252/σ20), 하한 2). 학습 연 13.2%·MDD 16.5%·6월 갭 −10.3% "
           "(T6c 13.8%·18.6%·−11.5%), 대신 미공개 −3.6%·박스권 4.2%",
           (K.BASE, K.CASH, KOSPI), std_run(_b_spec("lab_gen7", "SPECS7", "V7a"))),
)


def _b_value(data, dates):
    """「가치저변동」 — lab_value_etf 선언(525b308) 그대로: I3 엔진을 KODEX 200가치저변동(223190) 자기 가격으로."""
    import lab_value_etf as VE
    return VE.build(data, dates)


_VE_ADMIT = ("lab_jkp 선언(fb77fa5) '통과하면 그 팩터 ETF 로 I3 엔진을 돌리는 도전자를 리그에 앞으로만' → 가치 통과(33e666d) · "
             "등록 선언 lab_value_etf(525b308) — 운용자 '진행하자'(11-18)·'진행 해줘'(11-19)")
MEMBERS = MEMBERS + (
    Member("가치저변동", "외부 팩터(JKP 가치)", "2026-11-20", _VE_ADMIT,
           "KODEX 200가치저변동(223190, 코스피200 가치+저변동) × I3 엔진을 그 ETF 가격으로(재진입 국면 KOSPI>MA120 그대로). "
           "보고만 재생 2015-07~ 연 12.7%·MDD 21.6%(I3 12.0%·19.9%)",
           ("223190", K.CASH, KOSPI), std_run(_b_value)),
)


def _b_x10a(data, dates):
    """「X10a」 — lab_gen10 선언 그대로: I3 엔진의 이탈폭만 진입·새 고점 때 20일 변동성에 비례(10~20%)."""
    import lab_gen10 as G10
    return G10.build(data, dates)


MEMBERS = MEMBERS + (
    Member("X10a", "I3 계보", "2026-11-23",
           "운용자 결정(11-20): '리그정원을 30으로 늘리고 추가해줘' — 백로그 ㉕, 2026 국면을 보고 떠올려 과거 판정 없이 "
           "앞으로만(lab_gen10 선언). 11월 신규 3번째(월 상한 안)",
           "10세대: 엔진 이탈폭 = 10% × clip(σ20 ÷ 15.6%, 1, 2) — 진입·새 고점 때 다시 잡는다. 좁히지 않는다(ATR 트레일 교훈), "
           "상한 20%(MDD 한도). 재진입·낙폭 예산·현금은 I3 그대로",
           (K.BASE, K.CASH, KOSPI), std_run(_b_x10a)),
)


def _run_m11a(data: dict, start: str, equity: float, upto: str) -> dict:
    """「M11a」 — lab_gen11 선언 그대로: KODEX200(KOSPI 확인)·미국 S&P500(H)·금(H)을 1/3씩, 몫마다 I3 엔진(`G11.sleeve_target`),
    매년 첫 거래일 1/3 로 재조정(`G11.combine_n`). 현금 자리는 리그 공통(머니마켓)."""
    import lab_gen11 as G11
    sleeves = []
    n = len(G11.SLEEVES)
    part = float(int(round(equity)) // n)
    shares = [round(equity) - part * (n - 1)] + [part] * (n - 1)   # 정수 금액으로 나눠 합이 출발 자산과 같게(남는 원은 첫 몫)
    for (asset, reg), eq in zip(G11.SLEEVES.items(), shares):
        def build(d, dates, asset=asset, reg=reg):
            return (asset, K.CASH), G11.sleeve_target(d[asset], d[reg], asset, K.CASH), True
        sleeves.append(std_run(build)(data, start, eq, upto))
    comb = G11.combine_n([([d for d, _ in s["curve"]], [v for _, v in s["curve"]]) for s in sleeves],
                         cost_fn=lambda d: L.side_cost(False, False, d))    # 재조정 = '기타'(12-01 비용표)
    curve = list(zip(comb.dates, comb.curve))
    w_hist = {}
    for d in comb.dates:                                       # 위험 비중 = 몫 자산으로 가중한 몫 비중
        num = den = 0.0
        for s in sleeves:
            v, w = s["nav_hist"].get(d), s["w_hist"].get(d)
            if v is not None and w is not None:
                num, den = num + v * w, den + v
        if den > 0:
            w_hist[d] = num / den
    ws = [s["w"] for s in sleeves if s["w"] is not None]
    return {"curve": curve, "w_hist": w_hist, "trade_days": sorted({d for s in sleeves for d in s["trade_days"]}),
            "nav_hist": dict(curve), "w": (sum(ws) / len(ws)) if ws else None}


MEMBERS = MEMBERS + (
    Member("M11a", "I3 계보", "2026-12-01",
           "운용자 예외(11-23): '넣어줘' — 11세대(lab_gen11 선언 6476629 → 결과 ecd61fe) 입장 조건 G2 미달(연 8.48% vs I3 12.61%, "
           "MDD 10.5% vs 19.8%) — 규칙 밖 결정으로 입장. 12월 신규 1(운용자 '1자리')",
           "11세대: KODEX200·미국 S&P500(H, 219480)·금(H, 132030) 1/3씩, 몫마다 I3 엔진(미국·금은 자기 120일선), 매년 1/3 재조정 — "
           "한 시장(반도체 두 종목) 집중을 나누기로. 장기(2001~) MDD 13.5%(I3 28.4%)",
           (K.BASE, "219480", "132030", K.CASH, KOSPI), _run_m11a),
)


MIX = X.NAME                     # "MIX-F" — 다른 멤버의 그날 기록을 합치는 멤버(혼자 돌지 않는다)


def _run_mix_alone(data: dict, start: str, equity: float, upto: str) -> dict:
    raise RuntimeError("MIX-F 는 다른 멤버의 그날 기록을 합친다 — run_league 가 아니라 mix_result 로 계산한다")


MEMBERS = MEMBERS + (
    Member(MIX, "계열 혼합", X.REGISTER_ON,
           "운용자 결정(12-04): '후보들의 장점을 섞어서 구성하는거는 어때?' → '지금 진행해줘' — lab_mix 선언(bb6ce52), "
           "과거 판정 없이 앞으로만. 1월 신규 1",
           "리그 멤버를 설계 계열(family)마다 같은 비중 · 계열 안 같은 비중, 매달 첫 리그 실행일 재조정(옮긴 금액 × 비용). "
           "리그가 날마다 기록한 멤버 자산을 합친 근사 — 주문·정수 주식수 없음",
           (), _run_mix_alone),
)
# Notion 표시 이름 — 운용자(10-22): "노션에서는 줄임말을 풀네임(줄임말)로". 영문이 들어간 멤버는 여기에 있어야 한다
# (테스트가 빠짐을 잡는다). 멤버를 등록할 때 MEMBERS 와 같은 자리에서 함께 고친다(11-12 리팩터링 — 전엔 i3_notion_sync 에 있었다).
DISPLAY = {
    "I3": "방어형 ETF 자동매매(I3)",
    "R1": "재진입 리셋(R1)",
    "R6": "1년 1회 리셋·250일선 상승 때만(R6)",
    "I1a": "재진입 확인 엔진만(I1a)",
    "MA60": "KOSPI 60일 이동평균(MA60)",
    "Faber10": "파버 10개월 이동평균(Faber10)",
    "TSMOM": "시계열 모멘텀(TSMOM)",
    "RSI2": "2일 상대강도지수(RSI2)",
    "D5a": "방어 자산 추세 현금 자리(D5a)",
    "T6c": "장기 추세 연동 예산 배수 8/4(T6c)",
    "V7a": "추세 연동 배수 + 변동성 브레이크(V7a)",
    "X10a": "변동성 비례 이탈폭(X10a)",
    "M11a": "세 시장 나눠 담기 KODEX200·미국 S&P500·금(M11a)",
    "MIX-F": "계열 혼합(MIX-F)",
}


# ── 데이터 점검 (운용자 10-22: "이번엔 백테스트 제대로 하는 거지?") ───────────────────────
AUDIT_TOL = 0.005                # 장기 이력(FDR)과 키움 원자료가 겹치는 날 종가 차이 한도 — 실전 판단과 같은 값


def audit_sources(hist: dict, recent: dict, upto: str) -> float | None:
    """겹치는 날(오늘 제외 최근 20일) 시가·종가 최대 상대 차이. 겹치는 날이 5일 미만이면 None."""
    common = sorted(d for d in recent if d in hist and d < upto)[-20:]
    if len(common) < 5:
        return None
    return max(abs(recent[d][f] / hist[d][f] - 1) for d in common for f in ("open", "close")
               if hist[d].get(f) and recent[d].get(f))


def audit_gaps(audit: dict[str, float | None]) -> list[str]:
    """대조하지 못한 출처(키움 최근 일봉이 없거나 겹치는 날 5일 미만). 11-09 사고: 키움 인증 실패로 전부 None 이었는데
    '대조 통과'로 기록됐다 — 대조를 못 한 것은 통과가 아니다."""
    return sorted(c for c, x in audit.items() if x is None)


def run_league(data: dict, start: str, equity: float, upto: str,
               members: tuple[Member, ...] = MEMBERS) -> dict[str, dict]:
    """멤버별 결과. 실패한 멤버는 {'error': ...} 로 남기고 나머지는 계속한다.
    MIX-F 는 여기서 돌리지 않는다 — 다른 멤버의 그날 기록이 나온 뒤 main_async 가 mix_result 로 계산한다."""
    out = {}
    for m in members:
        if m.name == MIX:
            continue
        try:
            out[m.name] = m.run(data, start, equity, upto)
        except Exception as e:                     # 리그는 기록용 — 한 멤버 실패가 전체를 막지 않는다
            out[m.name] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    return out


def pending(m: Member, upto: str) -> bool:
    """등록일 전이라 아직 계산·기록·운영 규칙이 모두 없는 멤버 — 앞으로만 기록하는 MIX-F(등록 2027-01-04)만.
    (다른 멤버는 코드에 넣은 날부터 실전 시작일 재생으로 기록하고, 승격·탈락만 등록일부터 본다.)"""
    return m.name == MIX and upto < m.registered


def _num(v) -> float | None:
    return None if v in ("", None) else float(v)


def mix_result(today_row: dict, status: dict, upto: str, path: Path | None = None,
               members: tuple[Member, ...] | None = None) -> dict:
    """「MIX-F」(lab_mix 선언 12-04) — 리그가 날마다 기록한 멤버 자산(`shadow_history.csv`, 등록일 이후 행)과 오늘 행을
    `lab_mix.mix_curve` 그대로 섞는다 → 멤버 결과와 같은 모양 {curve, w_hist, trade_days, nav_hist, w}.
    선언이 정하지 않은 연결 세부(12-07, 성적을 보기 전 — MIX-F 기록은 아직 하루도 없다):
      · 자료 = 그날 기록한 값(스냅숏). 다시 재생하지 않으니 지난 값이 바뀌지 않는다(앞으로만). 하루 늦는 멤버(저베타·퀄리티·
        추세추종)는 그 행에 적힌 값(전 거래일 값) 그대로 — 선언의 '빈 값 → 마지막 값', 그 몫의 수익은 하루 늦게 들어온다.
      · 출발 = 등록일 이후 첫 행, 출발 자산 = 그 행의 챔피언(I3) 그림자 자산 — 리그 표의 '시작 대비' 숫자를 다른 멤버와 나란히
        놓기 위해(등록 전 몫은 챔피언과 같다고 본다). 승격·탈락은 등록일 뒤만 보므로 판정과는 무관하다.
      · 재조정일 d 의 대상 = 등록일 ≤ d · 탈락 전 · 그날까지 기록이 있는 멤버(MIX-F 자신 제외). 규칙 탈락(govern)은 그날 돌고 난 뒤
        정해지므로 그날까지 대상, 운용자 결정 탈락('decided')은 그날 돌지 않으므로 그 전날까지 — 다음 날 다시 계산해도 같은 답.
      · 비용 = 옮긴 금액 × (매수 + 매도 편도), 체결일 비용표 '기타'(`strategy_lab.side_cost` — M11a 재조정과 같은 값).
      · 위험 비중 = Σ 가치 비중 × 멤버 w — w 를 모르는 멤버(종목형 추세추종)는 빼고 아는 멤버끼리 다시 나눈다(다르게 행동한 날 셈에만 쓴다)."""
    path = path or HISTORY_FILE
    members = members or MEMBERS
    me = next(m for m in members if m.name == MIX)
    others = [m for m in members if m.name != MIX]
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if me.registered <= r.get("date", "") < upto]
    rows.append(dict(today_row, date=upto))
    ck = f"{slug(CHAMPION)}_nav"
    while rows and _num(rows[0].get(ck)) is None:            # 챔피언 값이 있는 첫 행부터
        rows.pop(0)
    if not rows:
        raise ValueError("챔피언 기록이 없어 출발 자산을 정할 수 없다")
    navs: dict[str, dict[str, float]] = {m.name: {} for m in others}
    ws: dict[str, dict[str, float]] = {m.name: {} for m in others}
    for r in rows:
        for m in others:
            v, w = _num(r.get(f"{slug(m.name)}_nav")), _num(r.get(f"{slug(m.name)}_w"))
            if v is not None and v > 0:
                navs[m.name][r["date"]] = v
            if w is not None:
                ws[m.name][r["date"]] = w
    regs = {m.name: m.registered for m in others}
    retired = (status or {}).get("retired") or {}

    def active(name: str, d: str) -> bool:
        if regs[name] > d:
            return False
        r = retired.get(name)
        return r is None or d < r["date"] or (d == r["date"] and "decided" not in r)

    def cost(d: str) -> float:
        return L.side_cost(False, False, d) + L.side_cost(False, True, d)

    days = [r["date"] for r in rows]
    out = X.mix_curve(navs, {m.name: m.family for m in others}, days, _num(rows[0][ck]), active, cost)
    w_hist, last_w = {}, {}
    for d, _, shares in out:
        for n in ws:
            if d in ws[n]:
                last_w[n] = ws[n][d]
        known = {n: s for n, s in shares.items() if n in last_w}
        den = sum(known.values())
        if den > 0:
            w_hist[d] = sum(s * last_w[n] for n, s in known.items()) / den
    curve = [(d, round(v)) for d, v, _ in out]
    rebal = [d for i, d in enumerate(days) if i == 0 or d[:7] != days[i - 1][:7]]
    return {"curve": curve, "w_hist": w_hist, "trade_days": rebal, "nav_hist": {d: v for d, v, _ in out},
            "w": w_hist.get(days[-1])}


def run_models(base: dict, kospi: dict, cash: dict, start: str, equity: float, upto: str,
               models: dict[str, str] | None = None) -> dict:
    """I3 계보만 빠르게(테스트·진단용) — {이름: i3r mode}."""
    data = {K.BASE: base, KOSPI: kospi, K.CASH: cash}
    models = models or {"I3": "I3", "R1": "R1"}
    return {n: std_run(_b_i3(mode))(data, start, equity, upto) for n, mode in models.items()}


def promotion(champ: dict, chal: dict, since: str, n_tests: int | None = None) -> dict:
    """등록일(since) 이후만 잘라 선언된 승격 규칙으로 판정. ok = 10-22 선언 다섯 조건.
    n_tests 가 있으면 ㉔ 통계 조건 S1(`league_stats` — 도전자 − 챔피언 일간 차이 수익의 확률적 샤프 z)을 'stat' 으로 붙인다.
    S1 을 판정에 쓰는 것은 govern(2027-01 점검부터) — 여기서는 계산만."""
    cc = [(d, v) for d, v in champ["curve"] if d >= since]
    xc = [(d, v) for d, v in chal["curve"] if d >= since]
    if len(cc) < 2 or len(xc) < 2:
        return {"days": len(xc), "ok": False, "checks": {}}
    cm = L.metrics([d for d, _ in cc], [v for _, v in cc])
    xm = L.metrics([d for d, _ in xc], [v for _, v in xc])
    if chal.get("w_hist"):
        diverge = sum(1 for d, w in chal["w_hist"].items()
                      if d >= since and abs(w - champ["w_hist"].get(d, 0.0)) >= DIVERGE_PP)
    else:
        diverge = len(xc)                          # 비중을 모르는 계열(종목형) — 늘 다르게 행동한 것으로
    checks = {
        f"기록 ≥ {PROMO_MIN_DAYS}일": len(xc) >= PROMO_MIN_DAYS,
        f"다르게 행동한 날 ≥ {PROMO_MIN_DIVERGE_DAYS}": diverge >= PROMO_MIN_DIVERGE_DAYS,
        f"누적 ≥ 챔피언 +{PROMO_MARGIN_PP:g}%p": xm["total"] >= cm["total"] + PROMO_MARGIN_PP,
        f"MDD ≤ {PROMO_MAX_MDD:g}%": xm["mdd"] <= PROMO_MAX_MDD,
        f"MDD ≤ 챔피언 +{PROMO_MDD_TOL_PP:g}%p": xm["mdd"] <= cm["mdd"] + PROMO_MDD_TOL_PP,
    }
    out = {"days": len(xc), "diverge_days": diverge, "ret": round(xm["total"], 3), "champ_ret": round(cm["total"], 3),
           "mdd": round(xm["mdd"], 3), "champ_mdd": round(cm["mdd"], 3), "checks": checks, "ok": all(checks.values())}
    if n_tests:
        out["stat"] = S.edge_stat(S.paired(S.daily_rets(chal["curve"], since), S.daily_rets(champ["curve"], since)),
                                  n_tests)
    return out


def n_challengers(members, retired, res: dict) -> int:
    """그 점검에서 함께 재는 도전자 수(통계 조건의 N) — 챔피언·탈락·기록 없는 멤버 제외, 최소 1.
    운용자 결정으로 뺀 멤버(OPERATOR_RETIRED)는 계속 센다 — 규칙 밖으로 뺀 것이 남은 멤버의 통과선을 낮추지 않게(12-03)."""
    return max(1, sum(1 for m in members if m.name != CHAMPION
                      and (m.name in OPERATOR_RETIRED
                           or (m.name not in retired and "curve" in res.get(m.name, {})))))


def apply_operator_retired(status: dict, upto: str) -> tuple[dict, list[tuple[str, bool]]]:
    """OPERATOR_RETIRED 중 결정일이 upto 이하이고 아직 탈락 목록에 없는 멤버를 넣는다 → (새 status, 처음 넣은 날의 알림).
    리그를 돌리기 **전에** 부른다 — 그날부터 그 멤버는 돌리지 않는다."""
    st = json.loads(json.dumps(status or {}))
    st.setdefault("retired", {})
    msgs = []
    for name, (decided, why) in OPERATOR_RETIRED.items():
        if decided <= upto and name not in st["retired"]:
            st["retired"][name] = {"date": upto, "decided": decided, "reason": why}
            msgs.append((f"🚪 [I3 리그] {name} 탈락 — {why} (기록은 보관, 같은 설정 재입장 없음)", False))
    return st, msgs


# ── 리그 운영: 탈락·승격 연속·중복·챔피언 점검 (순수 함수 — 테스트로 일부러 깨뜨린다) ─────────────
def _since(curve: list, since: str) -> list:
    return [(d, v) for d, v in curve if d >= since]


def relegation(champ: dict, chal: dict, since: str, review: bool) -> str | None:
    """탈락 사유 하나(없으면 None). 위험은 매일, 부진은 월간 점검 + 최소 체류 뒤."""
    xc = _since(chal["curve"], since)
    if len(xc) < 2:
        return None
    xm = L.metrics([d for d, _ in xc], [v for _, v in xc])
    if xm["mdd"] > RELEGATE_MDD:
        return f"위험: 등록 후 MDD {xm['mdd']:.1f}% > {RELEGATE_MDD:g}%"
    if not review or len(xc) < RELEGATE_MIN_DAYS:
        return None
    cc = _since(champ["curve"], since)
    if len(cc) < 2:
        return None
    cm = L.metrics([d for d, _ in cc], [v for _, v in cc])
    if xm["total"] < cm["total"] - RELEGATE_LAG_PP:
        return f"부진: 등록 후 {xm['total']:+.1f}% < 챔피언 {cm['total']:+.1f}% − {RELEGATE_LAG_PP:g}%p"
    return None


def _daily_rets(curve: list) -> dict[str, float]:
    return {b[0]: b[1] / a[1] - 1 for a, b in zip(curve, curve[1:]) if a[1] > 0}


def duplicates(results: dict, regs: dict[str, str]) -> list[tuple[str, str, float]]:
    """[(탈락할 이름, 남길 이름, 상관)] — 둘 다 최소 체류를 채웠고 최근 DUP_WINDOW 일 일간 수익 상관 ≥ DUP_CORR.
    먼저 들어온 쪽(같으면 이름순 앞)을 남긴다. 챔피언은 탈락시키지 않는다."""
    import statistics as stt
    names = [n for n, r in results.items() if "curve" in r]
    rets = {n: _daily_rets(results[n]["curve"]) for n in names}
    out, gone = [], set()
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a in gone or b in gone:
                continue
            common = sorted(set(rets[a]) & set(rets[b]))[-DUP_WINDOW:]
            if len(common) < DUP_WINDOW:
                continue
            xa, xb = [rets[a][d] for d in common], [rets[b][d] for d in common]
            if stt.pstdev(xa) == 0 or stt.pstdev(xb) == 0:
                continue
            c = stt.correlation(xa, xb)
            if c >= DUP_CORR:
                keep, drop = sorted((a, b), key=lambda n: (n != CHAMPION, regs.get(n, ""), n))
                out.append((drop, keep, round(c, 4)))
                gone.add(drop)
    return out


def champion_alert(navs: list[list]) -> str | None:
    """실계좌(챔피언) 제1원칙 점검 — 최고 대비 낙폭 · 올해 수익. 자동 교체는 하지 않는다."""
    if len(navs) < 2:
        return None
    peak, mdd = navs[0][1], 0.0
    for _, v in navs:
        peak = max(peak, v)
        mdd = max(mdd, (peak - v) / peak * 100)
    year = navs[-1][0][:4]
    first = next((v for d, v in navs if d[:4] == year), navs[0][1])
    ytd = (navs[-1][1] / first - 1) * 100
    if mdd > CHAMPION_ALERT_MDD:
        return f"실계좌 최고 대비 낙폭 {mdd:.1f}% > {CHAMPION_ALERT_MDD:g}%"
    if ytd < CHAMPION_ALERT_YEAR:
        return f"실계좌 올해 수익 {ytd:+.1f}% < {CHAMPION_ALERT_YEAR:+g}%"
    return None


def is_review_day(status: dict, upto: str) -> bool:
    """그 달 첫 리그 실행(= 첫 영업일 판단 뒤)이 월간 점검. 같은 달 두 번 하지 않는다."""
    return status.get("last_review", "")[:7] != upto[:7]


def govern(status: dict, res: dict, members, upto: str, live_navs: list[list]) -> tuple[dict, list[tuple[str, bool]]]:
    """운영 규칙을 오늘 결과에 적용 → (새 status, [(알림 문구, critical)]). status 는 append-only 성격으로 쌓는다."""
    st = json.loads(json.dumps(status or {}))
    st.setdefault("retired", {})
    st.setdefault("errors", {})
    st.setdefault("promo_streak", {})
    st.setdefault("reviews", {})
    msgs: list[tuple[str, bool]] = []
    regs = {m.name: m.registered for m in members}
    active = [m for m in members if m.name not in st["retired"]]
    champ = res.get(CHAMPION, {})

    def retire(name, reason):
        st["retired"][name] = {"date": upto, "reason": reason}
        msgs.append((f"🚪 [I3 리그] {name} 탈락 — {reason} (기록은 보관, 같은 설정 재입장 없음)", False))

    for m in active:                                   # 운용 불가
        if m.name == CHAMPION:
            continue
        if "error" in res.get(m.name, {}):
            st["errors"][m.name] = st["errors"].get(m.name, 0) + 1
            if st["errors"][m.name] >= DOWN_RUNS:
                retire(m.name, f"운용 불가: {DOWN_RUNS}회 연속 실패 ({res[m.name]['error'][:60]})")
        else:
            st["errors"][m.name] = 0
    review = is_review_day(st, upto)
    if "curve" in champ:
        for m in active:
            if m.name == CHAMPION or m.name in st["retired"] or "curve" not in res.get(m.name, {}):
                continue
            why = relegation(champ, res[m.name], m.registered, review)
            if why:
                retire(m.name, why)
    if review:
        alive = {m.name: res[m.name] for m in active if m.name not in st["retired"] and "curve" in res.get(m.name, {})}
        long_enough = {n: r for n, r in alive.items()
                       if len(_since(r["curve"], regs[n])) >= RELEGATE_MIN_DAYS or n == CHAMPION}
        dups = duplicates(long_enough, regs)
        for drop, keep, c in dups:
            msgs.append((f"🔁 [I3 리그] 중복 의심 — {drop} ↔ {keep} 최근 {DUP_WINDOW}일 일간 수익 상관 {c:.3f} "
                         f"(자동 탈락 안 함: 같은 국면에선 다른 설계도 같게 움직인다 — 운용자 판단)", False))
        cands, held = [], []
        if "curve" in champ:
            n_tests = n_challengers(active, st["retired"], res)
            for m in active:
                if m.name == CHAMPION or m.name in st["retired"] or "curve" not in res.get(m.name, {}):
                    continue
                p = promotion(champ, res[m.name], max(m.registered, champ["curve"][0][0]), n_tests)
                ok = p["ok"]
                if ok and S.in_force(upto) and not p["stat"]["pass"]:     # ㉔ S1 — 기존 다섯은 충족, 통계 미달 → 보류
                    ok = False
                    held.append(m.name)
                    msgs.append((f"⏸️ [I3 리그] {m.name} 승격 조건(기존 다섯)은 충족 — 통계 미달로 보류·기록 연장 "
                                 f"({p['stat']['why']}, 함께 잰 도전자 {n_tests}명 기준)", False))
                st["promo_streak"][m.name] = st["promo_streak"].get(m.name, 0) + 1 if ok else 0
                if st["promo_streak"][m.name] >= PROMO_CONSECUTIVE:
                    cands.append(m.name)
        for n in cands:
            msgs.append((f"🏆 [I3 리그] {n} 승격 후보 — 월간 점검 {PROMO_CONSECUTIVE}회 연속 승격 조건 충족. "
                         f"운용자 승인 전엔 챔피언을 바꾸지 않는다(실행 가능성·실전==검증 대조 먼저).", True))
        n_active = sum(1 for m in members if m.name not in st["retired"])
        st["reviews"][upto[:7]] = {"date": upto, "active": n_active, "retired_total": len(st["retired"]),
                                   "candidates": cands, "stat_held": held,
                                   "duplicate_suspects": [[a, b, c] for a, b, c in dups]}
        st["last_review"] = upto
        if n_active > CAPACITY:
            msgs.append((f"⚠️ [I3 리그] 활성 멤버 {n_active} > 정원 {CAPACITY} — 신규 등록 중지", False))
    why = champion_alert(live_navs)
    if why:
        msgs.append((f"⛔ [I3] 챔피언 긴급 점검 — {why}. 자동 교체 없음, 운용자 판단 필요", True))
    return st, msgs


def slug(name: str) -> str:
    """멤버 이름 → history 열 이름 앞머리(공개 — Notion 동기화가 쓴다)."""
    return name.lower()


_slug = slug   # 옛 이름(11-12 리팩터링 전 호출 호환)


def history_cols() -> list[str]:
    names = [m.name for m in MEMBERS]
    return ["date", "live_nav"] + [f"{_slug(n)}_nav" for n in names] + [f"{_slug(n)}_w" for n in names]


def append_history(row: dict, path: Path = HISTORY_FILE) -> None:
    """같은 날짜 행은 바꿔 쓴다(하루 두 번 돌아도 1행). 멤버가 늘면 열도 는다(옛 행은 빈칸)."""
    cols = history_cols()
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            cols = cols + [c for c in (rd.fieldnames or []) if c not in cols]
            rows = [r for r in rd if r.get("date") != row["date"]]
    rows.append({k: row.get(k, "") for k in cols})
    rows.sort(key=lambda r: r["date"])
    AIO.write_csv(path, cols, rows)


async def _load_data(today: str) -> tuple[dict, dict, dict]:
    """멤버가 쓰는 종목: 장기 이력 FDR + 최근·오늘 일봉 키움(실전 판단과 같은 출처).
    두 출처를 겹치는 날로 대조한 결과(audit)도 돌려준다 — 어긋나면 그날 리그 기록은 믿을 수 없다.
    hints = 어긋남이 분배금 반영 시차 모양인 종목 → 설명(`i3_live.basis_step`, 11-25 — 알림에만 붙는다)."""
    import i3_live as LV
    import lab_classics as C
    m = LV.KiwoomMarket()
    codes = sorted({c for mb in MEMBERS for c in mb.codes})
    data, audit, hints = {}, {}, {}
    for c in codes:
        if c == KOSPI:
            hist, rec = await m.kospi_bars(), await m.recent("KOSPI")
        elif c.startswith("ohlc:"):
            code = c.split(":", 1)[1]
            hist, rec = (C.load_ohlc(code, "2010-01-01", today, archive=True),
                         await m.recent(code))   # 실전과 같은 조회(고가·저가 포함)
        else:
            hist = L.load_bars(c, "2010-01-01", today, archive=True)     # 앞쪽은 일봉 보관소(11-24 ⑮)
            try:
                rec = await m.recent(c)
            except Exception:
                rec = {}
        audit[c] = audit_sources(hist, rec, today)
        if audit[c] is not None and audit[c] > AUDIT_TOL:
            hints[c] = LV.basis_step(hist, rec, today, AUDIT_TOL)
        data[c] = {**hist, **rec}
    return data, audit, hints


def summary_line(rec: dict) -> str:
    """텔레그램 한 통 — 시작일 대비 수익 순위."""
    rows = [(n, v) for n, v in rec["models"].items() if "ret" in v]
    rows.sort(key=lambda x: -x[1]["ret"])
    body = " · ".join(f"{'👑' if n == CHAMPION else ''}{n} {v['ret']:+.2f}%"
                      + (f"({v['asof'][5:]} 기준)" if v.get("asof") and v["asof"] != rec["asof"] else "")
                      for n, v in rows)
    errs = [n for n, v in rec["models"].items() if "error" in v]
    tail = f" · 오류 {', '.join(errs)}" if errs else ""
    return (f"🏟️ [I3 리그] {rec['asof']} (시작 {rec['start']} 대비) 실계좌 {rec['live']['ret']:+.2f}% | "
            f"{body}{tail} — 도전자는 주문 없음")


async def cost_review(upto: str, notify=None, review=None) -> list[tuple[str, bool]] | None:
    """날짜별 비용표(`cost_table`, 12-01) — 2027-01 부터 그 달 첫 실행에 `lab_cost_calib` 선언대로 다시 잰다.
    반환: 알림 [(문구, critical)] · 표를 못 읽으면 None(오늘 리그를 기록하지 않는다 — 조용히 옛 비용으로 돌지 않는다).
    점검 계산이 실패하면 critical 하나를 남기고 직전 표로 기록한다(그 달은 '점검함'으로 적히지 않아 다음 실행이 다시 한다)."""
    import cost_table as CT
    if notify is None:
        from ops_base import notify
    msgs: list[tuple[str, bool]] = []
    try:
        row = (review or CT.review)(upto)
        if row is not None:
            msgs.append((f"💸 [I3 리그] 비용표 {upto[:7]} 점검 — {CT.summary(row)} "
                         f"({row['from']} 뒤 매매부터 · 11-30 선언 lab_cost_calib, 지난 기록은 그대로)", False))
    except CT.CostTableError:
        pass                                   # 아래 entries() 가 같은 오류로 멈춘다
    except Exception as e:                     # noqa: BLE001 — 점검 실패는 알리고 직전 표로
        msgs.append((f"⛔ [I3 리그] 비용표 {upto[:7]} 점검 실패 — 직전 표로 기록, 다음 실행이 다시 잰다: "
                     f"{type(e).__name__}: {str(e)[:160]}", True))
    try:
        CT.entries()
    except CT.CostTableError as e:
        await notify(f"⛔ [I3 리그] 비용표를 믿을 수 없다 — 오늘 리그 기록 안 함: {e}", critical=True)
        return None
    return msgs


async def main_async(now: datetime) -> int:
    import i3_live as LV
    from ops_base import notify
    st = LV.load_state()
    navs = st.get("navs") or []
    if not navs:
        print(json.dumps({"skip": "실전 자산 이력 없음 — 첫 판단 전"}, ensure_ascii=False))
        return 0
    start, equity = navs[0][0], float(navs[0][1])
    today = now.strftime("%Y-%m-%d")
    data, audit, hints = await _load_data(today)
    bad = {c: x for c, x in audit.items() if x is not None and x > AUDIT_TOL}
    gaps = audit_gaps(audit)
    if bad:
        await notify("⛔ [I3 리그] 데이터 출처 불일치 — 오늘 리그 기록은 믿을 수 없다: "
                         + ", ".join(f"{c} {x:.2%}" + (f"({hints[c]})" if hints.get(c) else "")
                                     for c, x in bad.items()), critical=True)
    if gaps:
        await notify("⛔ [I3 리그] 원자료 대조 불가 — 키움 최근 일봉을 못 받았다: " + ", ".join(gaps)
                         + " (인증·IP·서버 확인 — 11-09 8050 사고). 오늘 기록은 대조 없이 FDR 만으로 했다", critical=True)
    import bar_archive as BA
    if BA.ERRORS:
        await notify("⚠️ [I3 리그] 일봉 보관소를 못 붙였다 — 이 종목은 FDR 이력(최근 3,000거래일)만으로 기록: "
                     + " · ".join(f"{k} {v}" for k, v in BA.ERRORS.items()))
    base, kospi = data[K.BASE], data[KOSPI]
    # 장중엔 오늘 일봉이 미완성 — 15:35 전이면 어제까지만 본다
    upto = (today if now.time() >= AFTER_CLOSE and today in base and today in kospi
            else max(d for d in base if d < today))
    cost_msgs = await cost_review(upto)
    if cost_msgs is None:
        return 1
    status = json.loads(STATUS_FILE.read_text(encoding="utf-8")) if STATUS_FILE.exists() else {}
    status, op_msgs = apply_operator_retired(status, upto)          # 12-03 운용자 결정 — 돌리기 전에
    cost_msgs = cost_msgs + op_msgs
    retired = set((status.get("retired") or {}).keys())
    live = tuple(m for m in MEMBERS if m.name not in retired and not pending(m, upto))
    res = run_league(data, start, equity, upto, live)
    if any(m.name == MIX for m in live):                          # 다른 멤버의 오늘 값이 나온 뒤에(기록 행과 같은 값)
        pre = {}
        for n, r in res.items():
            if "curve" in r:
                pre[f"{_slug(n)}_nav"] = r["curve"][-1][1]
                pre[f"{_slug(n)}_w"] = "" if r["w"] is None else round(r["w"], 4)
        try:
            res[MIX] = mix_result(pre, status, upto)
        except Exception as e:                     # 한 멤버 실패가 리그를 막지 않는다(run_league 와 같다)
            res[MIX] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    champ = res[CHAMPION]
    live_nav = float(navs[-1][1])
    promo = {}
    models = {}
    n_tests = n_challengers(MEMBERS, retired, res)
    for mb in MEMBERS:
        if mb.name in retired:
            models[mb.name] = {"retired": status["retired"][mb.name], "family": mb.family}
            continue
        if pending(mb, upto):
            models[mb.name] = {"pending": mb.registered, "family": mb.family, "note": mb.note}
            continue
        r = res[mb.name]
        if "error" in r:
            models[mb.name] = {"error": r["error"], "family": mb.family}
            continue
        last = r["curve"][-1]
        mdd = L.metrics([d for d, _ in r["curve"]], [v for _, v in r["curve"]])["mdd"] if len(r["curve"]) > 1 else 0.0
        models[mb.name] = {"family": mb.family, "nav": last[1], "asof": last[0],
                           "ret": round((last[1] / equity - 1) * 100, 3), "mdd": round(mdd, 3),
                           "w": None if r["w"] is None else round(r["w"], 4),
                           "registered": mb.registered, "admitted": mb.admitted, "note": mb.note}
        if mb.name != CHAMPION and "error" not in champ:
            promo[mb.name] = promotion(champ, r, max(start, mb.registered), n_tests)   # stat = ㉔ S1(2027-01 전엔 보고만)
    rec = {"asof": upto, "start": start, "equity": round(equity),
           "live": {"nav": round(live_nav), "ret": round((live_nav / equity - 1) * 100, 3), "date": navs[-1][0]},
           "models": models, "promotion": promo,
           "audit": {c: (None if x is None else round(x, 6)) for c, x in audit.items()},
           "audit_ok": not bad and not gaps, "audit_gaps": gaps}
    AIO.write_text(SHADOW_FILE, json.dumps(rec, ensure_ascii=False, indent=2))
    row = {"date": upto, "live_nav": round(live_nav) if navs[-1][0] == upto else ""}
    for n, v in models.items():
        if "nav" in v:
            row[f"{_slug(n)}_nav"], row[f"{_slug(n)}_w"] = v["nav"], "" if v["w"] is None else v["w"]
    append_history(row)
    new_status, msgs = govern(status, res, tuple(m for m in MEMBERS if not pending(m, upto)), upto, navs)
    msgs = cost_msgs + msgs
    AIO.write_text(STATUS_FILE, json.dumps(new_status, ensure_ascii=False, indent=2))
    print(json.dumps(rec, ensure_ascii=False, indent=2))
    await notify(weekly_table(rec) if now.weekday() == 4 else summary_line(rec))
    for text, critical in msgs:
        await notify(text, critical=critical)
    snap_msg = await refresh_universe(now)                    # 기록을 다 쓴 뒤 — 실패해도 오늘 기록은 남았다
    if snap_msg:
        await notify(snap_msg)
    return 0


async def refresh_universe(now: datetime, cache_dir: Path | None = None) -> str | None:
    """그 달 유니버스 스냅샷이 없으면 받는다(12-07, 운용자 "갱신해야지") — 「추세추종」·「저베타」·「퀄리티」가 고르는
    KOSPI 시총 상위 100. 받은 날 **다음 날부터** 쓰이므로(`backtest_dynamic.dated_on`) 오늘 기록과 무관하다.
    → 받으면 바뀐 종목 한 줄 · 못 받으면 알림 한 줄(그 달 파일이 없으니 다음 실행이 다시) · 이번 달에 이미 있으면 None."""
    import universe_snapshot as U
    day = now.strftime("%Y-%m-%d")
    if U.newest_day(cache_dir)[:7] >= day[:7]:
        return None
    return U.summary(await U.refresh(day, cache_dir))


def weekly_table(rec: dict) -> str:
    """매주 금요일 — 상세 순위표(등록 후 수익·MDD·위험 비중)."""
    rows = [(n, v) for n, v in rec["models"].items() if "ret" in v]
    rows.sort(key=lambda x: -x[1]["ret"])
    lines = [f"📊 [I3 리그 주간] {rec['asof']} · 실계좌 {rec['live']['ret']:+.2f}% (시작 {rec['start']})"]
    for i, (n, v) in enumerate(rows, 1):
        w = "-" if v.get("w") is None else f"{v['w']:.0%}"
        lag = f" ({v['asof'][5:]} 기준)" if v.get("asof") and v["asof"] != rec["asof"] else ""   # 데이터가 늦은 멤버
        lines.append(f"{i:>2}. {'👑' if n == CHAMPION else ''}{n} {v['ret']:+.2f}%{lag} · MDD {v['mdd']:.1f}% · 비중 {w}")
    gone = [n for n, v in rec["models"].items() if "retired" in v]
    if gone:
        lines.append("탈락: " + ", ".join(gone))
    return "\n".join(lines)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    return asyncio.run(main_async(datetime.now()))


if __name__ == "__main__":
    raise SystemExit(main())
