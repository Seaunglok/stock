"""12세대 — 폭 추력 재진입: 시장 전체가 한꺼번에 오르는 때를 재진입의 시장 확인에 더한다 (2026-12-04, 사전 선언 · 측정 전).

운용자(12-03) "점검 날짜는 언제야? 비슷하거나 성적이 안좋은 애들은 떨어트리고 다음 선수들을 아이디어 내야지" → 아이디어 장부
21번 → "진행해줘"(거래소 정보데이터시스템 가입·`.env`) → 2001~ 자료 다 모임(12-04 20:42) → "바로 시작".

진단 (부모 I3 — 이미 적어 둔 우리 진단, 폭 자료를 보기 **전**. 자료는 형식만 점검했다 — 날짜 순서·합계·종목 수)
---------------------------------------------------------------------------------------------------
  · I3 계보의 가장 큰 약점은 V자 반등 뒤 **늦은 재진입** — 재진입의 시장 확인(KOSPI > 120일선)이 바닥에서 한참 뒤에 켜진다.
    2020 코로나 바닥(03-19) 뒤 I3 재진입은 2020-05-26(9세대 진단). 9세대 F9b(120일선 **또는** 외국인 수급)는 일찍 들어갔지만
    2018·2022 하락장 반등에 몰려 실패 재진입 6(I3 3) — 하락 추세 속 외국인 순매수는 거짓 신호였다.
  · 폭 추력은 '많이 오른 하루'가 아니라 **열흘 동안 거의 모든 종목이 오르는** 드문 사건이다 — 투매가 끝나고 매도 압력이 사라질 때
    넓게 한꺼번에 오른다(Zweig 1986 『Winning on Wall Street』). 늦게 되사는 쪽(공포에 판 쪽)이 그 오름을 놓친다.
    하락장 반등은 대개 소수 대형주가 끌어 폭이 좁다 — F9b 의 거짓 신호를 피할 수 있나가 이 설계의 가설이다.
  · 근거는 미국(NYSE) 문헌뿐 — 한국에서의 증거는 우리가 모른다. 숫자(10일·40%·61.5%)는 **원문 그대로** 쓰고 한국에 맞춰 고르지
    않는다(`lab_classics` 와 같은 원칙 — 고르면 시험 횟수가 는다).

선언 (측정 전 — 결과를 보고 고치면 무효, 같은 숫자로 다시 재지 않는다)
-------------------------------------------------------------------
  폭        그날 코스피 상장 전 종목(그날 상장분 — 나중에 상장폐지된 종목 포함, 생존편향 없음)의 상승 ÷ (상승 + 하락), 보합 제외.
            자료 data/market_breadth/kospi.csv(`market_breadth.py`, 거래소 날짜별 전 종목 시세, 2001-01-02~).
  폭 추력   Zweig(1986): 폭의 ZBT_N(10)일 단순 이동평균이 ZBT_HIGH(61.5%)를 넘은 날 T 에, 그 앞 ZBT_SPAN(10)거래일(T−10~T−1)
            안에 이동평균이 ZBT_LOW(40%) 아래였던 날이 있으면 T 는 추력 날. 조건을 만족하는 날마다 추력이다(연달아 만족하면
            확인이 그만큼 이어진다). 이동평균 창이나 앞 10일 창에 폭 자료가 빈 날이 있으면 그날은 추력 아님.
  확인      추력 날 T 부터 HOLD(20 = 엔진 재진입의 20일 고점 n 그대로)거래일 동안(T 포함) 재진입의 시장 확인을 켠다.
  B12a      재진입 = 20일 고점 + (KOSPI > 120일선 **또는** 폭 추력 확인). 이탈(−10%)·낙폭 예산·m·바닥·밴드·현금 자리는 I3 그대로
            (`lab_challengers.i3x(reentry_breadth=…)`).
  시각      판단일 d 의 폭은 d 의 것(LAG 0). 운용은 15:50 판단 때 키움 ka20001(그날 상승·하락 종목 수 — 12-03 거래소 값과 상승
            732·하락 147 이 같았다)로 받는다 → 검증 = 운용. 통과하면 등록 전에 키움 15:50 값 ↔ 거래소 값을 5거래일 대조한다.
  자료 없음  2001 전(장기 스트레스 1998~2000)은 폭 확인 없음 = I3 그대로.
  측정 가드  BREADTH_START ~ 미공개 끝(END) KOSPI 거래일(FDR ^KS11) 중 폭 자료가 없는 날이 GAP_MAX(0)개를 넘으면 **측정하지
            않는다**(빈 날은 조용히 I3 로 돌아가 결과가 I3 처럼 보인다 — 9세대와 같은 가드).
  입장 조건(전부): I3 대비 E1·G2·G3·G6 — 6~11세대와 같은 `lab_gen6.verdict`(모든 세대 공통 잣대라 2026 이 든 구간 그대로).
            E12 겨눈 약점 — 9세대 F9b 와 같은 숫자(새로 고르지 않는다): 강세장 연수익 ≥ I3 + 1.0%p **그리고** 실패 재진입 ≤ I3 + 1.
            단 **2026 은 빼고 잰다**: 강세장 2019-01-02~2025-12-31 · 재진입도 2025-12-31 까지 들어간 것 — 2026 의 V자(04-14 재진입)는
            이 아이디어를 떠올리기 전부터 보며 이야기한 구간이다(장부 21번 12-03 '2026 구간은 판정에 안 쓴다').
            실패 재진입 = 재진입 후 FAIL_DAYS(60)영업일 안에 재진입 때보다 낮은 KODEX200 가격으로 이탈(9세대 정의 그대로).
  통과하면  I3 리그 등록 REGISTER_ON 2027-01-04(1월 신규 — 12월은 M11a 한 자리로 끝, 운용자 '1자리'). 실전 현금 자리 488770.
            떨어지면 기록만 — 10·40·61.5·20 을 바꿔 다시 재지 않는다. 지수이동평균판(StockCharts 식) 같은 변형도 이 결과를 본 뒤면
            결과를 보고 만든 것이 된다.
  시험 장부 +1(누적 123 → 통과선 t 3.54 — 이 판정대는 t 로 판정하지 않아 기록만).
같이 보고만 하는 것: 박스권 · 미공개 · 6월 사례 · 장기 MDD · 폭 추력 사건(연달아 만족한 날은 한 번) · 재진입 목록(I3 에만 / B12a 에만)
  · 장기(1998~, 지수) 재진입 목록 — 2001-09 · 2003 · 2008-10~2009 · 2011 · 2020 같은 V자에서 며칠 앞당겼나.

12세대 결과 (4f5ec9e 선언대로 1회, 기준 수정 없음 — 12-04 22:09) — **G2·E12 미달로 탈락**
        연수익   MDD   최악   박스권  강세장 강세~25 미공개 6월 사례 장기MDD 재진입 실패~25 매매
  I3    12.61%  19.8%  −6.1%   6.2%  15.6%   9.9%  −2.7%  −10.5%   31.2%   10     1    355
  B12a  12.63%  18.4%  −8.5%   6.2%  15.6%   9.9%  −2.7%  −10.6%   31.2%   11     2    363   E1 O · G2 X · G3 O · G6 O · E12 X
  보고만  폭 추력 14번(2001~2026-10): 2002-07-11 · 2007-08-31 · 2008-11-07 · 2009-03-17 · 2011-10-12 · 2019-04-11 · 2019-06-13 ·
         2019-08-21 · 2020-03-31 · 2021-09-03 · 2021-12-14 · 2023-01-16 · 2025-04-21 · 2025-04-23(연달아 만족한 날은 첫날)
         재진입(KODEX200): I3 에만 2019-09-20 · 2020-05-26 / B12a 에만 2019-09-04 · 2020-04-10 · 2021-12-24
         장기(지수): I3 에만 2011-12-05 · 2019-09-20 · 2020-05-26 / B12a 에만 2011-10-17 · 2019-06-19 · 2019-09-04 · 2020-04-09
  결과 뒤 진단(보고만, 판정 불변): 연도별 I3 → B12a — 2019 −6.1 → −2.8% · 2020 +30.7 → +35.0% · 2021 −2.3 → −2.9% ·
         2022 −4.1 → −8.6%. 재진입 때 비중 2020-04-10 0.47(낙폭 예산이 바닥 근처라 작다) · 2021-12-24 0.52 → 2022-01-27 0 이탈.
읽는 법
  · 겨눈 약점은 정확히 맞혔다 — 2020 재진입이 05-26 → **04-10(6주 앞당김)**, 2011·2019 도 앞당김. 폭 추력은 2009-03·2020-03·
    2025-04 바닥을 짚었다.
  · 그러나 이득이 작다: 큰 하락 직후라 **낙폭 예산이 비중을 절반 아래로 묶어**(04-10 비중 0.47) 앞당긴 6주의 몫이 2020 +4.3%p 에
    그쳤다. 그리고 **2021-12-14 추력이 2022 하락장 입구의 거짓 신호** — 12-24 재진입 → 한 달 만에 이탈, 2022 −4.1 → −8.6%(최악연도
    −8.5%). 2019·2020 의 이득(+7.6%p)을 2022 가 거의 지워 2019~2025 강세장 연수익이 같다(9.9%).
  · MDD 는 1.4%p 줄었다(19.8 → 18.4%) — G2 는 2%p 를 요구(또는 연 +1%p). F9b 보다 거짓 신호는 훨씬 적다(실패 +1 vs +3).
  · 다시 재지 않는다 — 10·40·61.5·20 이나 '추력 + 낙폭 예산 풀기'처럼 이 결과를 보고 떠올린 변형은 과거로 판정하지 않는다.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import strategy_lab as L  # noqa: E402
import lab_challengers as CH  # noqa: E402
import lab_dd_control as I  # noqa: E402
import lab_gen4 as G4  # noqa: E402
import lab_gen6 as G6  # noqa: E402
import lab_gen9 as G9  # noqa: E402
import lab_holdout as H  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME = "B12a"
DECLARED_ON = "2026-12-04"
REGISTER_ON = "2027-01-04"
BREADTH_FILE = _ROOT / "data" / "market_breadth" / "kospi.csv"
BREADTH_START = "2001-01-02"
ZBT_N = 10                          # 폭 이동평균 — Zweig 원문
ZBT_SPAN = 10                       # '10거래일 안에' — Zweig 원문
ZBT_LOW = 0.40                      # 원문
ZBT_HIGH = 0.615                    # 원문
HOLD = 20                           # 엔진 재진입의 20일 고점 n 그대로
LAG = 0                             # 15:50 판단 때 그날 값(키움 ka20001)
GAP_MAX = 0
FAIL_DAYS = CH.TIGHT_DAYS           # 60 — 9세대 정의
E12_END = "2025-12-31"              # 2026 은 빼고 잰다
E12_BULL = (L.PERIODS["강세장"][0], E12_END)
E12_BULL_GAIN_PP = CH.E2_BULL_GAIN_PP   # 1.0 — F9b 와 같다
E12_FAIL_TOL = 1                        # F9b 와 같다
EQUITY, END, BASE, CASH = G4.EQUITY, G4.END, G4.BASE, G4.CASH


# ── 폭 ───────────────────────────────────────────────────────────────────────
def load_ratios(path: Path = BREADTH_FILE) -> dict[str, float]:
    """{날짜: 상승 ÷ (상승 + 하락)} — 상승 + 하락이 0 인 날은 없는 날."""
    out: dict[str, float] = {}
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            up, dn = int(r["up"]), int(r["down"])
            if up + dn > 0:
                out[r["date"]] = up / (up + dn)
    return out


def breadth_gaps(ratio: dict[str, float], days: list[str], start: str = BREADTH_START, end: str = END) -> list[str]:
    """start~end KOSPI 거래일 중 폭 자료가 없는 날."""
    return [d for d in days if start <= d <= end and d not in ratio]


def thrust_days(ratio: dict[str, float], days: list[str], n: int = ZBT_N, span: int = ZBT_SPAN,
                low: float = ZBT_LOW, high: float = ZBT_HIGH) -> list[str]:
    """days = KOSPI 거래일(오름차순). 폭 n일 이동평균 > high 이고 앞 span 거래일 안에 < low 가 있던 날 — 그날까지의 값만."""
    ma: list[float | None] = []
    for k in range(len(days)):
        win = days[k - n + 1:k + 1] if k + 1 >= n else None
        ma.append(None if win is None or any(x not in ratio for x in win) else sum(ratio[x] for x in win) / n)
    out = []
    for k, d in enumerate(days):
        if k < span or ma[k] is None or ma[k] <= high:
            continue
        prev = ma[k - span:k]
        if any(v is None for v in prev):
            continue
        if min(prev) < low:
            out.append(d)
    return out


def confirm_days(thrusts: list[str], days: list[str], hold: int = HOLD) -> dict[str, bool]:
    """추력 날부터 hold 거래일(그날 포함) 동안 확인."""
    pos = {d: k for k, d in enumerate(days)}
    out: dict[str, bool] = {}
    for t in thrusts:
        k = pos[t]
        for d in days[k:k + hold]:
            out[d] = True
    return out


def events(thrusts: list[str], days: list[str]) -> list[str]:
    """연달아 만족한 추력 날은 첫날 하나로(보고용)."""
    pos = {d: k for k, d in enumerate(days)}
    out, last = [], None
    for t in thrusts:
        if last is None or pos[t] != pos[last] + 1:
            out.append(t)
        last = t
    return out


# ── 측정 ─────────────────────────────────────────────────────────────────────
def measure(spec: dict, kodex, cash, ks, dates, long_dates) -> dict:
    """`lab_gen6.measure` 와 같은 길 + E12 강세장(2026 뺀) 구간."""
    m, lb = H.I3_DEFAULT
    res = L.simulate({BASE: L.Asset(BASE, kodex), CASH: L.Asset(CASH, cash)}, dates,
                     CH.i3x(kodex, ks, BASE, CASH, m, lb, **spec), EQUITY, pass_nav=True)
    lr = L.simulate({"IDX": L.Asset("IDX", ks)}, long_dates, CH.i3x(ks, ks, "IDX", None, m, lb, **spec),
                    0.0, pass_nav=True)
    out = G4.spans(res)
    out["E12강세장"] = L.slice_metrics(res, *E12_BULL)
    out["장기"] = L.metrics(lr.dates, lr.curve)
    out["trades"] = res.trades
    return out


def long_entries(spec: dict, ks: dict, long_dates: list[str]) -> list[str]:
    """장기(지수) 재생에서 비중이 0 → 양수가 된 날(보고용)."""
    m, lb = H.I3_DEFAULT
    t = CH.i3x(ks, ks, "IDX", None, m, lb, **spec)
    log: list[tuple[str, float]] = []

    def wrap(i, d, nav):
        r = t(i, d, nav)
        if r is not None:
            log.append((d, r.get("IDX", 0.0)))
        return r
    L.simulate({"IDX": L.Asset("IDX", ks)}, long_dates, wrap, 0.0, pass_nav=True)
    out, prev = [], None
    for d, w in log:
        if prev == 0 and w > 0:
            out.append(d)
        prev = w
    return out


def verdict(r: dict, ref: dict) -> list[tuple[str, bool]]:
    checks = G6.verdict(r, ref)
    ok = (r["E12강세장"]["cagr"] >= ref["E12강세장"]["cagr"] + E12_BULL_GAIN_PP
          and r["fails"] <= ref["fails"] + E12_FAIL_TOL)
    checks.append(("E12", ok))
    return checks


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    kodex = L.load_bars(BASE, "2014-01-01", END)
    cash = L.load_bars(CASH, "2014-01-01", END)
    ks = L.load_bars("^KS11", "1996-01-01", END)
    ratio = load_ratios()
    kdays = sorted(ks)
    gaps = breadth_gaps(ratio, kdays)
    extra = [d for d in ratio if BREADTH_START <= d <= END and d not in ks]
    if len(gaps) > GAP_MAX:
        print(f"측정 안 함 — 폭 자료 빈 날 {len(gaps)}개 > {GAP_MAX}: {gaps[:5]}{' …' if len(gaps) > 5 else ''}"
              f" (market_breadth.py 로 채운 뒤 다시)")
        return 2
    thr = thrust_days(ratio, kdays)
    conf = confirm_days(thr, kdays)
    dates = [d for d in L.calendar(kodex, L.FULL[0], END) if d in cash]
    long_dates = L.calendar(ks, *I.LONG_STRESS)
    specs = {"I3": CH.SPECS["I3"], NAME: {"reset": "none", "reentry_breadth": conf}}
    M = {}
    for n, s in specs.items():
        r = measure(s, kodex, cash, ks, dates, long_dates)
        r["stints"] = G9.stints(s, kodex, cash, ks, dates)
        r["fails"] = G9.failures([x for x in r["stints"] if x[0] <= E12_END], kodex, dates, FAIL_DAYS)
        r["long_entries"] = long_entries(s, ks, long_dates)
        M[n] = r
    ev = events([t for t in thr if t <= END], kdays)
    print("=" * 118)
    print(f"12세대 폭 추력 재진입 — {dates[0]}~{dates[-1]}, 예탁 {EQUITY:,.0f}원 · 폭 {ZBT_N}일 평균 {ZBT_LOW:.0%} 아래 → "
          f"{ZBT_SPAN}일 안에 {ZBT_HIGH:.1%} 위 · 확인 {HOLD}일 · 폭 자료 {len(ratio)}일(거래일 밖 {len(extra)}일)")
    print(f"  {'':5}{'연수익':>8}{'MDD':>7}{'최악':>7}{'박스권':>8}{'강세장':>8}{'강세~25':>8}{'미공개':>8}{'6월 사례':>9}"
          f"{'장기MDD':>9}{'재진입':>7}{'실패~25':>8}{'매매':>6}")
    for n, r in M.items():
        print(f"  {n:5}{r['전체']['cagr']:>7.2f}%{r['전체']['mdd']:>6.1f}%{r['전체']['worst_year']:>+6.1f}%"
              f"{r['박스권']['cagr']:>7.1f}%{r['강세장']['cagr']:>7.1f}%{r['E12강세장']['cagr']:>7.1f}%"
              f"{r['미공개']['total']:>+7.1f}%{r['사례']['total']:>+8.1f}%{r['장기']['mdd']:>8.1f}%"
              f"{len(r['stints']):>6}{r['fails']:>7}{r['trades']:>6}")
    print("=" * 118)
    print(f"  보고만 폭 추력 {len(ev)}번(연달아 만족한 날은 첫날): {ev}")
    base = {a for a, _ in M["I3"]["stints"]}
    mine = {a for a, _ in M[NAME]["stints"]}
    print(f"  보고만 재진입(KODEX200 구간): I3 에만 {sorted(base - mine)} · {NAME} 에만 {sorted(mine - base)}")
    lb0, lb1 = set(M["I3"]["long_entries"]), set(M[NAME]["long_entries"])
    print(f"  보고만 장기(지수) 재진입: I3 에만 {sorted(lb0 - lb1)}")
    print(f"                           {NAME} 에만 {sorted(lb1 - lb0)}")
    checks = verdict(M[NAME], M["I3"])
    ok = all(x for _, x in checks)
    print(f"  {NAME}: " + " · ".join(f"{c}{'O' if x else 'X'}" for c, x in checks)
          + f" → {'리그 입장(' + REGISTER_ON + ' 등록)' if ok else '탈락'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
