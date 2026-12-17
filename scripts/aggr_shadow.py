"""공격형 리그 — 공격형 트랙 멤버를 주문 없이 매일 기록 (2026-10-28, 운용자 결정).

운용자(10-28): 공격형 트랙은 리그 그림자 기록 2주 → 운용자 승인 시 실계좌 50만원, 트랙 −30% 정지.
I3 리그(i3_shadow)와 따로 둔다 — I3 리그는 입장 조건(E1~E3)·정원·월 상한이 있고, 공격형은 잣대가 다르다
(최대 낙폭 30%·"3년 동안 계속 번다").

  멤버  ORB-B1 · ORB-B2 (lab_orb 5분 시가 범위 돌파, 10-29 부터 저장 분봉으로)
        FEAR-V1 · FEAR-V2 · FEAR-K1 · FEAR-K2 (lab_fear 공포 매수, 10-28 종가 판단 → 10-29 시가 첫 체결)
        HH1 (lab_aggr_gen3 한미 반반 × 한국 2배 — **운용자 예외**(10-29 "넣어줘"), 10-29 종가 판단 → 10-30 시가 첫 체결)
        ORB-B3 (손절·익절을 KODEX200 가격으로, 11-11~) · FEAR-P1 · FEAR-P2 (공포 정점 뒤 매수, 11-10 판단 → 11-11 시가~)
        — 2주 기록의 약점에서 만든 변형(운용자 11-10 선택), 앞으로만
        FLOW-S1 (외국인 극단 순매도 뒤 인버스 20일, lab_flow_fwd, 11-24 신호~) · LLM-N1 (Claude 뉴스 판단 5일 양방향,
        lab_llm_fwd, 11-26 판단~ — 운용자 11-25 "바로 후보로") — 앞으로만 · LLM-N2 (같은 규칙, 신호만 보합 없는 N2 판단
        `llm_news_n2`, 12-03 판단~ — 운용자 12-03 "계속계속 발전을 하고 싶어") — 앞으로만
        CLOSE-H2 (마감 헤지 수요 따라가기 — 그날 ±1% 면 마지막 30분 같은 방향 + 20일선 방향 조건(위면 롱만·아래면 인버스만),
        lab_close_fwd, 12-01~ — 운용자 11-30 "넣어줘" → "조건이 더 붙어야지") · CLOSE-H3·H4·H5 (H2 + 문헌 조건 하나씩:
        거래량 많은 날 · 직전 30분 같은 방향 · 추세일 — 운용자 11-30 "논문이나 투자 대가들의 책들에서 나오는 조건") — 앞으로만.
        조건 없는 CLOSE-H1 은 11-30 저녁 기록 0일에 뺐다(운용자 "H1은 빼줘").
        **12-03 뺌(RETIRED, 운용자 "비슷하거나 성적이 안좋은 애들은 떨어트리고")**: ORB-B2·B3(B1 의 레버리지판, 상관 0.97·0.99,
        같은 구조 결함 — B1 이 대표) · FEAR-K2(11-06 정지선 넘음, K1 의 2배판). 기록은 history.csv 에 그대로.
        SCAN-S1 · SCAN-S2 (단타 대상 ETF 스캐너 — 비과세 국내 14 ETF 중 그날 첫 5분 상대 거래량 1위의 5분 고가 돌파, 손절만 다름:
        S1 ATR 10%(논문 그대로) · S2 범위 저가, lab_scan_fwd, 12-01 선언 — 운용자 "만들어줘") — 14 종목 분봉이 모인 날부터 앞으로만.
        THEME-S · THEME-N (주도 테마 대장주 10시 매수 — 대왕개미 홍인기 영상 규칙: 거래대금 상위 +4% 종목이 한 테마로 몰린 날 그
        테마 거래대금 1위를 10시에 사고 장 마감 청산, S 는 9시 50분 기관·프로그램 수급 확인 · N 은 수급 안 봄(대조),
        lab_theme_fwd + 10시 스냅샷 theme_snapshot, 12-01 선언 — 운용자 "단타공식 만들어줘") — 12-02 부터 앞으로만.
  조건  모두 50만원 출발. 판정은 각 lab 의 선언(ORB: 60영업일 누적>0·MDD≤30% / FEAR: lab_fear.verdict /
        HH1: ORB 와 같은 60영업일·누적>0·MDD≤30% — 입장 조건 P2·P3·P5 미달을 알고 넣었으니 앞으로의 기록만이 근거).

- **주문과 무관하다.** i3_decide.cmd 가 분봉 수집 뒤 실행(ORB 는 그날 분봉이 있어야 한다) — 실패해도 실전 판단·
  매매·I3 리그에 영향 없다. 멤버 하나가 실패해도 나머지는 기록한다.
- 결과: `data/aggr/shadow.json`(최신) · `data/aggr/history.csv`(일별 1행). 텔레그램 매일 한 줄.
- 그림자 최대 낙폭이 공격형 정지선(30%)을 처음 넘은 날 critical — 그 멤버는 실전 후보 자격을 잃는다(기록은 계속).
- ORB 는 분봉이 없는 거래일을 건너뛴다 → '분봉 없음'으로 따로 표시(조용히 빠지면 성적이 부풀거나 줄어든다).
  ORB 크기는 소수 주식 가정(lab_orb 그대로) — 정수 주식수 차이는 2주 점검 때 실체결로 확인한다.
"""
from __future__ import annotations

import asyncio
import csv
import json
import statistics
import sys
from datetime import datetime, time as dtime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import lab_close_fwd as CW  # noqa: E402  — 마감 헤지 수요 따라가기(CLOSE-H2~H5, 11-30 선언, 12-01 부터 앞으로만)
import lab_fear as F  # noqa: E402
import lab_flow_fwd as FW  # noqa: E402  — 외국인 극단 순매도 뒤 인버스 20일(아이디어 10번, 11-23 선언, 11-24 신호부터 앞으로만)
import lab_llm_fwd as LW  # noqa: E402  — Claude 뉴스 판단 5일 양방향(LLM-N1, 11-25 선언, 11-26 판단부터 앞으로만)
import lab_orb as B  # noqa: E402
import lab_scan_fwd as SC  # noqa: E402  — 단타 대상 ETF 스캐너(SCAN-S1·S2, 12-01 선언, 14 종목 분봉이 모인 날부터 앞으로만)
import lab_theme_fwd as TH  # noqa: E402  — 주도 테마 대장주 10시 매매(THEME-S·N, 12-01 선언, 12-02 부터 앞으로만)
import league_stats as S  # noqa: E402  — ㉔ S2: 판정은 각 lab 선언 그대로, '실계좌 재검토 자격'에만 통계 조건(2027-01~)
import strategy_lab as L  # noqa: E402

DATA_DIR = _ROOT / "data" / "aggr"
SHADOW_FILE = DATA_DIR / "shadow.json"
HISTORY_FILE = DATA_DIR / "history.csv"
AFTER_CLOSE = dtime(15, 35)
EQUITY = F.F_EQUITY
STOP_PCT = F.F_MAX_MDD_PCT
KOSPI, VIX = "^KS11", "^VIX"
NDQ = "133690"
DAILY = (F.BASE, F.LONGS["2"], F.CASH, NDQ, FW.INV)
HH_START = "2026-10-29"
EXCEPTIONS = {   # 입장 조건 밖으로 들어온 멤버 — 운용자 결정만(I3 리그 INTAKE_EXCEPTIONS 와 같은 방식)
    "HH1": "운용자 예외(10-29): '넣어줘' — 3세대 P2(연 16.5% < 21.75%)·P3·P5 미달. 연수익÷MDD 0.85~1.13 · "
           "P4(롤링 3년 > 0) 첫 통과라 앞으로의 기록으로 본다. 1998~ 장기 MDD 26.4%·3년 최악 −24.6% 를 알고 넣음",
}
ALL_MEMBERS = (tuple(f"ORB-{v}" for v in B.VARIANTS) + F.MEMBERS + ("HH1", FW.NAME, LW.NAME, LW.NAME_N2)
               + tuple(n for n, _ in CW.VARIANTS)
               + tuple(n for n, _ in SC.VARIANTS) + tuple(n for n, _ in TH.VARIANTS))
# 운용자 결정으로 뺀 멤버(12-03 "비슷하거나 성적이 안좋은 애들은 떨어트리고") — 그날부터 돌리지 않는다. history.csv 의 옛 열·기록은
# 그대로 둔다(append_history 는 있던 열을 지우지 않는다). 각 lab 선언(VARIANTS·MEMBERS)은 고치지 않는다 — 선언은 선언대로 남긴다.
# S2 통과선(멤버 수 본페로니)은 뺀 멤버까지 센다(ALL_MEMBERS) — 규칙 밖으로 뺀 것이 남은 멤버의 통과선을 낮추지 않게.
RETIRED = {
    "ORB-B2": ("2026-12-03", "ORB-B1 의 레버리지판 — 일간 수익 상관 0.97, 같은 구조 결함(손절폭 0.68% < 하루 폭 4.2% · "
                             "손실의 60% 가 비용). B1(논문 원 규칙)이 01-25 판정까지 대표"),
    "ORB-B3": ("2026-12-03", "ORB-B2 와 일간 수익 상관 0.99(B1 0.97) — 같은 구조 결함, B1 이 대표"),
    "FEAR-K2": ("2026-12-03", "11-06 정지선(그림자 최대 낙폭 30%)을 넘어 실전 후보 자격 상실(최대 낙폭 40.8%) · "
                              "FEAR-K1 의 2배판(일간 수익 상관 0.999)"),
}
MEMBERS = tuple(n for n in ALL_MEMBERS if n not in RETIRED)
# Notion 표시 이름(「풀네임(줄임말)」) — 멤버를 늘리면 여기 함께(테스트가 빠짐을 잡는다) + Notion 공격형 리그 멤버DB 1행.
# 11-12 리팩터링: 전엔 i3_notion_sync.AGGR_DISPLAY 에 따로 있었다(지금은 그 이름이 이것을 가리킨다).
DISPLAY = {
    "ORB-B1": "시가 범위 돌파 KODEX200(ORB-B1)",
    "ORB-B2": "시가 범위 돌파 레버리지(ORB-B2)",
    "ORB-B3": "시가 범위 돌파 KODEX200 기준 손절(ORB-B3)",
    "FEAR-V1": "공포 매수 VIX·KODEX200(FEAR-V1)",
    "FEAR-V2": "공포 매수 VIX·레버리지(FEAR-V2)",
    "FEAR-K1": "공포 매수 KOSPI 변동성·KODEX200(FEAR-K1)",
    "FEAR-K2": "공포 매수 KOSPI 변동성·레버리지(FEAR-K2)",
    "FEAR-P1": "공포 정점 뒤 매수 KODEX200(FEAR-P1)",
    "FEAR-P2": "공포 정점 뒤 매수 레버리지(FEAR-P2)",
    "HH1": "한미 반반 × 한국 2배(HH1)",
    FW.NAME: "외국인 극단 순매도 뒤 인버스 20일(FLOW-S1)",
    LW.NAME: "Claude 뉴스 판단 5일 양방향(LLM-N1)",
    LW.NAME_N2: "Claude 뉴스 판단 보합 없음 5일 양방향(LLM-N2)",
    CW.NAME_H2: "마감 헤지 수요 따라가기 20일선 방향(CLOSE-H2)",
    CW.NAME_H3: "마감 헤지 수요 20일선 + 거래량 많은 날(CLOSE-H3)",
    CW.NAME_H4: "마감 헤지 수요 20일선 + 직전 30분 같은 방향(CLOSE-H4)",
    CW.NAME_H5: "마감 헤지 수요 20일선 + 추세일(CLOSE-H5)",
    SC.NAME_S1: "단타 대상 ETF 스캐너 상대 거래량 1위 돌파·ATR 손절(SCAN-S1)",
    SC.NAME_S2: "단타 대상 ETF 스캐너 상대 거래량 1위 돌파·범위 저가 손절(SCAN-S2)",
    TH.NAME_S: "주도 테마 대장주 10시 매수·9시 50분 수급 확인(THEME-S)",
    TH.NAME_N: "주도 테마 대장주 10시 매수·수급 확인 없음(THEME-N)",
}


# ── 멤버 실행 ────────────────────────────────────────────────────────────────
def orb_run(variant: str, dates: list[str], upto: str, equity: float = EQUITY, replay=B.replay) -> dict:
    """변형의 시작일~upto 저장 분봉으로 날마다 lab_orb. curve 첫 점 = 시작 전 마지막 거래일(출발 자금) —
    B1·B2 는 ANCHOR(10-28), B3 는 11-10."""
    rows = replay(variant, B.B_START, upto)
    before = [d for d in dates if d < B.start_of(variant)]
    nav, curve = equity, [(before[-1] if before else F.ANCHOR, equity)]
    for d, r in rows:
        nav *= 1 + r["ret"]
        curve.append((d, nav))
    seen = {d for d, _ in rows}
    missing = [d for d in dates if B.start_of(variant) <= d <= upto and d not in seen]
    return {"curve": curve, "last": rows[-1] if rows else None, "missing": missing, "days": len(rows)}


def orb_verdict(curve: list[tuple[str, float]]) -> dict:
    n = max(0, len(curve) - 1)
    if n < B.B_JUDGE_DAYS:
        return {"judged": False, "why": f"기록 {n}/{B.B_JUDGE_DAYS}영업일"}
    vals = [v for _, v in curve]
    mdd = L.metrics([d for d, _ in curve], vals)["mdd"]
    checks = {"누적>0": vals[-1] > vals[0], f"MDD≤{B.B_MAX_MDD_PCT:g}%": mdd <= B.B_MAX_MDD_PCT}
    return {"judged": True, "pass": all(checks.values()), "checks": checks}


def hh1_run(px: dict, upto: str, equity: float = EQUITY, start: str = HH_START) -> dict:
    """HH1 — lab_aggr_gen3 선언 기본 그대로: 한국 절반 = G1(122630, KODEX200·KOSPI 로 판단, m 3·바닥 30%),
    미국 절반 = 나스닥100 I3(자기 120일선), 매년 첫 거래일 50:50 재조정(비용 차감). 현금 자리는 머니마켓(리그 공통).
    엔진·예산은 i3_shadow.std_run 으로 과거부터 재생하고 start 일에 새로 출발(I3 리그 한미반반과 같은 기계)."""
    import i3_shadow as SH
    import lab_aggr_gen2 as G2
    import lab_aggr_gen3 as G3

    def kr(d, dates):
        return (G3.LEV2, F.CASH), G2.make_target("G1", G3.DEFAULT, d[F.BASE], d[KOSPI], G3.LEV2, F.CASH), True

    def us(d, dates):
        return (NDQ, F.CASH), G3.us_target("i3", d[NDQ], NDQ, F.CASH), True
    if upto < start:
        return {"curve": [], "w_kr": None, "w_us": None}
    # 공격형 리그 — 비용은 날짜별 비용표 '기타'(12-01, i3_style=False · 재조정도 '기타')
    a = SH.std_run(kr, i3_style=False)(px, start, equity / 2, upto)
    b = SH.std_run(us, i3_style=False)(px, start, equity / 2, upto)
    r = G3.combine(L.SimResult(dates=[d for d, _ in a["curve"]], curve=[v for _, v in a["curve"]]),
                   L.SimResult(dates=[d for d, _ in b["curve"]], curve=[v for _, v in b["curve"]]),
                   cost_fn=lambda d: L.side_cost(False, False, d))
    return {"curve": list(zip(r.dates, r.curve)), "w_kr": a["w"], "w_us": b["w"]}


def _record(curve: list[tuple[str, float]], equity: float) -> dict:
    if not curve:
        return {"nav": round(equity), "ret": 0.0, "mdd": 0.0, "asof": None}
    vals = [v for _, v in curve]
    mdd = L.metrics([d for d, _ in curve], vals)["mdd"] if len(vals) > 1 else 0.0
    return {"nav": round(vals[-1]), "ret": round((vals[-1] / equity - 1) * 100, 3), "mdd": round(mdd, 3),
            "asof": curve[-1][0]}


def excess_rets(curve: list[tuple[str, float]], cash: dict[str, dict]) -> list[float]:
    """멤버 곡선의 이웃한 두 점 사이 수익 − 같은 두 날 사이 현금 자리(488770) 종가 수익. 현금 종가가 없는 구간은 뺀다
    (분봉 없는 날을 건너뛴 ORB 곡선도 같은 두 날로 맞춘다)."""
    out = []
    for (d0, v0), (d1, v1) in zip(curve, curve[1:]):
        c0, c1 = cash.get(d0, {}).get("close"), cash.get(d1, {}).get("close")
        if v0 > 0 and c0 and c1:
            out.append((v1 / v0 - 1) - (c1 / c0 - 1))
    return out


def with_stat(rec: dict, curve: list[tuple[str, float]], cash: dict[str, dict], upto: str) -> dict:
    """㉔ S2 — 초과 수익의 확률적 샤프 z(공격형 멤버 수로 본페로니)를 붙이고, 판정이 났으면 '실계좌 재검토 자격'을 적는다.
    판정(verdict) 자체는 각 lab 선언 그대로 둔다."""
    st = S.edge_stat(excess_rets(curve, cash), len(ALL_MEMBERS))      # 뺀 멤버도 센다(12-03 RETIRED)
    rec["stat"] = st
    v = rec.get("verdict") or {}
    if v.get("judged"):
        v["real_money_ok"] = bool(v.get("pass")) and (st["pass"] or not S.in_force(upto))
        if v.get("pass") and not v["real_money_ok"]:
            v["hold_reason"] = f"판정 통과 · 통계 미달 — 실계좌 재검토 전 기록 연장({st['why']})"
    return rec


def vs_summary(rows: list[dict], what: str) -> dict:
    """같은 날 비교 요약(**보고만** — 12-17 운용자 "두군데 모두 넣어줘", 유튜브 판정 `lab_triple_ma` 의 E2 셈. 판정과 무관).
    rows = [{'pick': 고른 것 수익, 'twin': 같은 날 다른 것 평균, …}] — 둘 다 있는 날만 센다. t = 차이 평균 ÷ (표준편차 ÷ √n)."""
    xs = [(r["pick"], r["twin"]) for r in rows if r.get("pick") is not None and r.get("twin") is not None]
    out = {"what": what, "n": len(xs), "pick": None, "twin": None, "diff": None, "t": None,
           "no_close": sum(1 for r in rows if r.get("no_close"))}
    if not xs:
        return out
    d = [a - b for a, b in xs]
    out.update(pick=statistics.fmean(a for a, _ in xs), twin=statistics.fmean(b for _, b in xs), diff=statistics.fmean(d))
    if len(d) >= 2 and statistics.stdev(d) > 0:
        out["t"] = out["diff"] / (statistics.stdev(d) / len(d) ** 0.5)
    return out


VS_WHAT_SCAN = "같은 날 오른 범위·거래대금 기준 통과한 다른 ETF 에 같은 진입·손절·청산·크기(상대 거래량 무관) — 고른 날마다"
VS_WHAT_THEME = "10시 가격 → 그날 종가(1배·손절 없이·비용 뺌): 고른 대장 vs 같은 날 다른 강한 종목(+4% 이상·상한가 근처 뺌) 평균"


def run_members(px: dict, upto: str, equity: float = EQUITY, replay=B.replay) -> dict:
    dates = L.calendar(px[F.BASE], F.ANCHOR, upto)
    cash = px.get(F.CASH, {})
    out: dict[str, dict] = {}
    for v in B.VARIANTS:
        name = f"ORB-{v}"
        if name in RETIRED:
            continue
        try:
            r = orb_run(v, dates, upto, equity, replay)
            last = r["last"]
            today = None
            if last and last[0] == upto:
                x = last[1]
                today = (f"{'인버스' if x['side'] == 'inv' else '롱'} {x['how']} {x['ret'] * 100:+.2f}%"
                         if "size" in x else x.get("why", "쉼"))
            out[name] = with_stat({**_record(r["curve"], equity), "days": r["days"], "missing": r["missing"],
                                   "today": today, "verdict": orb_verdict(r["curve"])}, r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001 — 한 멤버 실패가 리그 전체를 멈추지 않게
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    for name in F.MEMBERS:
        if name in RETIRED:
            continue
        sig, lv = name[-2], name[-1]
        try:
            r = F.run(px, sig, lv, upto, F.ANCHORS[sig], equity)
            out[name] = with_stat({**_record(r["curve"], equity), "entries": r["entries"], "held": len(r["held"]),
                                   "on_today": r["on_today"],
                                   "verdict": F.verdict(r["curve"], r["held"], px[F.BASE], r["dates"])},
                                  r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    try:
        r = hh1_run(px, upto, equity)
        today = (None if r["w_kr"] is None else f"한국2배 {r['w_kr']:.0%}·나스닥 {r['w_us']:.0%}")
        out["HH1"] = with_stat({**_record(r["curve"], equity), "today": today, "exception": EXCEPTIONS["HH1"],
                                "verdict": orb_verdict(r["curve"])}, r["curve"], cash, upto)
    except Exception as e:          # noqa: BLE001
        out["HH1"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        r = FW.run(px, upto, equity=equity)
        out[FW.NAME] = with_stat({**_record(r["curve"], equity), "trades": len(r["trades"]), "signals": r["signals"],
                                  "today": "인버스 보유(외국인 극단 매도 뒤 20일)" if r["on_today"] else None,
                                  "verdict": FW.verdict(r["curve"], r["trades"])}, r["curve"], cash, upto)
    except Exception as e:          # noqa: BLE001
        out[FW.NAME] = {"error": f"{type(e).__name__}: {e}"}
    for name, runner, n_records in ((LW.NAME, lambda: LW.run(px, upto, equity=equity), lambda: len(LW.N.load())),
                                    (LW.NAME_N2, lambda: LW.run_n2(px, upto, equity=equity), lambda: len(LW.N2.load()))):
        try:                        # N1 = 11-25 질문 그대로 · N2 = 보합 없는 질문(12-03) — 매매 규칙은 같다
            r = runner()
            held = {1: "KODEX200 보유(Claude 긍정 뒤 5일)", -1: "인버스 보유(Claude 부정 뒤 5일)"}.get(r["on_today"])
            out[name] = with_stat({**_record(r["curve"], equity), "trades": len(r["trades"]), "signals": r["signals"],
                                   "today": held, "verdict": LW.verdict(r["curve"], r["trades"], n_records())},
                                  r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    for name, cond in CW.VARIANTS:      # H2 = 20일선 방향 · H3~H5 = H2 + 문헌 조건 하나씩(운용자 11-30)
        try:
            r = CW.run(px, upto, equity=equity, ma_days=CW.MA_DAYS, cond=cond)
            today = None
            if r["last"] and r["last"][0] == upto:
                x = r["last"][1]
                today = (f"{'롱' if x['side'] == 'long' else '인버스'} 등락 {x['r']:+.1%} → {x['ret'] * 100:+.2f}%"
                         if "entry" in x else x.get("why", "쉼"))
            out[name] = with_stat({**_record(r["curve"], equity), "days": r["days"], "trades": len(r["trades"]),
                                   "missing": r["missing"], "today": today,
                                   "verdict": CW.verdict(r["curve"], r["trades"])}, r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    for name, mode in SC.VARIANTS:      # S1 = ATR 10% 손절(논문 그대로) · S2 = 범위 저가 손절(같은 저자 2023)
        try:
            r = SC.run(px, upto, mode, equity=equity)
            today = None
            if r["last"] and r["last"][0] == upto:
                x = r["last"][1]
                today = (f"{x['code']} 상대 거래량 {x['rel']:.1f}배 · {x['how']} {x['ret'] * 100:+.2f}%"
                         if "entry" in x else x.get("why", "쉼"))
            out[name] = with_stat({**_record(r["curve"], equity), "days": r["days"], "trades": len(r["trades"]),
                                   "missing": r["missing"], "warm": len(r["warm"]), "today": today,
                                   "verdict": SC.verdict(r["curve"], r["trades"]),
                                   "vs_random": vs_summary(r["vs"], VS_WHAT_SCAN)}, r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    for name, with_flow in TH.VARIANTS:  # S = 9시 50분 기관·프로그램 수급 확인(영상 그대로) · N = 수급 안 봄(대조)
        try:
            r = TH.run(px, upto, with_flow, equity=equity)
            today = None
            if r["last"] and r["last"][0] == upto:
                x = r["last"][1]
                today = (f"{x['name']}({x['code']}) 테마 {x['group']}종목 · {x['flow'] + ' · ' if x.get('flow') else ''}"
                         f"{x['how']} {x['ret'] * 100:+.2f}%" if "entry" in x else x.get("why", "쉼"))
            out[name] = with_stat({**_record(r["curve"], equity), "days": r["days"], "trades": len(r["trades"]),
                                   "missing": r["missing"], "today": today,
                                   "verdict": TH.verdict(r["curve"], r["trades"]),
                                   "vs_random": vs_summary(r["vs"], VS_WHAT_THEME)}, r["curve"], cash, upto)
        except Exception as e:      # noqa: BLE001
            out[name] = {"error": f"{type(e).__name__}: {e}"}
    return out


def theme_alert(models: dict, upto: str) -> str | None:
    """THEME 의 그날 10시 스냅샷 파일이 아예 없으면(예약작업이 안 돌았다 — PC 가 늦게 켜짐 등) 한 줄. 스냅샷이 실패·늦음이면
    theme_snapshot 이 그 시각에 이미 알렸다."""
    why = (models.get(TH.NAME_S) or {}).get("today")
    if why == "10시 스냅샷 없음":
        return (f"⚠️ [공격형 리그] {upto} 테마 10시 스냅샷 파일 없음 — THEME-S·N 오늘 기록은 '모름'"
                f"(예약작업 ThemeSnapshot · 10시에 PC 켜짐 확인, 장중 값이라 다시 못 받는다)")
    return None


def stop_alerts(models: dict, stopped: dict, upto: str) -> tuple[dict, list[str]]:
    """그림자 최대 낙폭이 정지선을 **처음** 넘은 멤버만 알린다(매일 반복하지 않는다)."""
    stopped = dict(stopped)
    msgs = []
    for n, v in models.items():
        if "mdd" in v and v["mdd"] > STOP_PCT and n not in stopped:
            stopped[n] = upto
            msgs.append(f"⛔ [공격형 리그] {n} 그림자 최대 낙폭 {v['mdd']:.1f}% > 정지선 {STOP_PCT:g}% — "
                        f"실전 후보 자격 상실(기록은 계속)")
    return stopped, msgs


def retire_notes(prev: dict, upto: str) -> tuple[dict, list[str]]:
    """RETIRED 를 shadow.json 에 남기고(언제 뺐나), 처음 빠진 날만 한 줄 알린다(매일 반복하지 않는다)."""
    out = dict(prev)
    msgs = []
    for n, (decided, why) in RETIRED.items():
        if decided <= upto and n not in out:
            out[n] = {"date": upto, "decided": decided, "reason": why}
            msgs.append(f"🚪 [공격형 리그] {n} 뺌 — 운용자 결정({decided}): {why} (기록은 history.csv 에 보관)")
    return out, msgs


def summary_line(rec: dict) -> str:
    rows = [(n, v) for n, v in rec["models"].items() if "ret" in v]
    rows.sort(key=lambda x: -x[1]["ret"])
    g = rec.get("gauges") or {}
    gauge = (f"VIX {g.get('vix')} · KOSPI 변동성 {g.get('kospi_vol')}%" if g else "")
    if rec["asof"] < B.B_START:
        plan = [n for n in F.MEMBERS if rec["models"].get(n, {}).get("on_today")]
        return (f"🥊 [공격형 리그] {rec['asof']} 기록 준비 — {B.B_START} 부터 · {gauge} · 내일 시가: "
                + (f"{', '.join(plan)} 매수" if plan else "공포 매수 없음(현금)")
                + " — 주문 없음")
    body = " · ".join(f"{n} {v['ret']:+.2f}%" + (f"[{v['today']}]" if v.get("today") else "")
                      + ("🔥" if v.get("on_today") else "") for n, v in rows)
    errs = [n for n, v in rec["models"].items() if "error" in v]
    miss = sorted({d for v in rec["models"].values() for d in v.get("missing", [])})
    tail = (f" · 오류 {', '.join(errs)}" if errs else "") + (f" · 분봉 없음 {', '.join(miss)}" if miss else "")
    return (f"🥊 [공격형 리그] {rec['asof']} (시작 {B.B_START}, 50만원) {gauge} | {body}{tail} "
            f"— 🔥=내일 공포 매수 보유 · 주문 없음")


def append_history(row: dict, path: Path = HISTORY_FILE) -> None:
    """같은 날짜 행은 바꿔 쓴다(하루 두 번 돌아도 1행)."""
    cols = ["date"] + [f"{n.lower()}_nav" for n in MEMBERS]
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rd = csv.DictReader(f)
            cols = cols + [c for c in (rd.fieldnames or []) if c not in cols]
            rows = [r for r in rd if r.get("date") != row["date"]]
    rows.append({k: row.get(k, "") for k in cols})
    rows.sort(key=lambda r: r["date"])
    AIO.write_csv(path, cols, rows)


# ── 실행 ─────────────────────────────────────────────────────────────────────
async def _load(today: str) -> tuple[dict, dict, dict]:
    """일봉: 장기 FDR + 최근·오늘 키움(실전·I3 리그와 같은 출처, 겹치는 날 대조). VIX 는 FDR 만.
    한국 ETF 앞쪽은 일봉 보관소(`bar_archive`, 11-25 — HH1 이 122630·133690 을 2015 부터 재생한다, I3 리그와 같은 이유).
    hints = 대조가 어긋난 종목 중 분배금 반영 시차 모양인 것 → 설명(`i3_live.basis_step`, 알림에만)."""
    import i3_live as LV
    from i3_shadow import AUDIT_TOL, audit_sources
    m = LV.KiwoomMarket()
    px, audit, hints = {}, {}, {}
    for c in DAILY + (KOSPI,):
        if c == KOSPI:
            hist, rec = await m.kospi_bars(), await m.recent("KOSPI")
        else:
            hist = L.load_bars(c, "2010-01-01", today, archive=True)
            try:
                rec = await m.recent(c)
            except Exception:
                rec = {}
        audit[c] = audit_sources(hist, rec, today)
        if audit[c] is not None and audit[c] > AUDIT_TOL:
            hints[c] = LV.basis_step(hist, rec, today, AUDIT_TOL)
        px[c] = {**hist, **rec}
    px[VIX] = L.load_bars(VIX, "2010-01-01", today)
    return px, audit, hints


async def main_async(now: datetime) -> int:
    from ops_base import notify
    from i3_shadow import AUDIT_TOL
    today = now.strftime("%Y-%m-%d")
    if today < F.ANCHOR:
        print(json.dumps({"skip": f"{F.ANCHOR} 전"}, ensure_ascii=False))
        return 0
    px, audit, hints = await _load(today)
    base, kospi = px[F.BASE], px[KOSPI]
    upto = (today if now.time() >= AFTER_CLOSE and today in base and today in kospi
            else max(d for d in base if d < today))
    if upto < F.ANCHOR:
        print(json.dumps({"skip": f"{F.ANCHOR} 종가 전"}, ensure_ascii=False))
        return 0
    from i3_shadow import audit_gaps
    bad = {c: x for c, x in audit.items() if x is not None and x > AUDIT_TOL}
    gaps = audit_gaps(audit)
    import cost_table as CT
    try:                        # 날짜별 비용표(12-01) — 점검은 I3 리그가 한다, 여기선 읽기만. 못 읽으면 기록하지 않는다
        CT.entries()
    except CT.CostTableError as e:
        await notify(f"⛔ [공격형 리그] 비용표를 믿을 수 없다 — 오늘 기록 안 함: {e}", critical=True)
        return 1
    prev = json.loads(SHADOW_FILE.read_text(encoding="utf-8")) if SHADOW_FILE.exists() else {}
    models = run_members(px, upto)
    stopped, msgs = stop_alerts(models, prev.get("stopped") or {}, upto)
    retired, gone_msgs = retire_notes(prev.get("retired") or {}, upto)
    msgs = gone_msgs + msgs
    rec = {"asof": upto, "start": B.B_START, "equity": round(EQUITY), "gauges": F.gauges(px, upto),
           "models": models, "stopped": stopped, "retired": retired,
           "audit": {c: (None if x is None else round(x, 6)) for c, x in audit.items()},
           "audit_ok": not bad and not gaps, "audit_gaps": gaps}
    AIO.write_text(SHADOW_FILE, json.dumps(rec, ensure_ascii=False, indent=2))
    row = {"date": upto}
    for n, v in models.items():
        if "nav" in v:
            row[f"{n.lower()}_nav"] = v["nav"]
    append_history(row)
    print(json.dumps(rec, ensure_ascii=False, indent=2))
    if bad:
        await notify("⛔ [공격형 리그] 데이터 출처 불일치 — 오늘 기록은 믿을 수 없다: "
                         + ", ".join(f"{c} {x:.2%}" + (f"({hints[c]})" if hints.get(c) else "")
                                     for c, x in bad.items()), critical=True)
    import bar_archive as BA
    if BA.ERRORS:
        await notify("⚠️ [공격형 리그] 일봉 보관소를 못 붙였다 — 이 종목은 FDR 이력(최근 3,000거래일)만으로 기록: "
                     + " · ".join(f"{k} {v}" for k, v in BA.ERRORS.items()))
    if gaps:
        await notify("⛔ [공격형 리그] 원자료 대조 불가 — 키움 최근 일봉을 못 받았다: " + ", ".join(gaps)
                         + " (인증·IP·서버 확인)", critical=True)
    await notify(summary_line(rec))
    for text in msgs:
        await notify(text, critical=True)
    t_msg = theme_alert(models, upto)
    if t_msg:
        await notify(t_msg)
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    return asyncio.run(main_async(datetime.now()))


if __name__ == "__main__":
    raise SystemExit(main())
