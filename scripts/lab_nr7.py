"""좁은 날 돌파(NR7) — 최근 7일 중 하루 폭이 가장 좁았던 날 다음 날만 변동성 돌파 (2026-12-04, 사전 선언 · 측정 전).

운용자(12-04) "23번으로 진행해줘" — 아이디어 장부 23번(12-03 적음). 공격형 트랙, 발굴 판정대(시험 횟수 장부 통과선).

근거 (장부 23번 네 칸 — 측정 전에 적은 것)
-----------------------------------------
  출처   Crabel 1990 『Day Trading with Short Term Price Patterns and Opening Range Breakout』 — NR7(7일 중 가장 좁은 날).
  왜     변동성은 줄었다가 커진다 — 좁은 범위 안에서 되파는 쪽·변동성을 판 쪽이 커지는 날에 밀린다. 우리 ORB 진단(12-03 — 매일
         하면 잡음에 털리고 손실의 60% 가 비용)에 맞춰 매매일을 약 1/7 로 줄인다.
  실행   KODEX200 1배, 롱만. 체결은 리그 '변동성돌파'(`lab_classics.vbreak_curve`)와 같다 — 숫자를 새로 고르지 않는다.
  자료   KODEX200 고가·저가는 FDR 3,000거래일 한계로 2014-07-29 부터(12-04 확인 — 장부의 '2002~' 는 틀렸다) →
         앞 구간은 코스피 지수 고가·저가(1996-12~, 12-04 형식 점검: 시가 = 전날 종가인 날 거의 없음)로 잰다.
  이미 아는 것: 같은 체결의 '매일' 변동성 돌파(VBREAK k 0.5)는 2015~2026 KODEX200 에서 비용 뒤 −11%(비용 0 이면 +14%,
         `lab_classics`). NR7 날만의 성적은 아직 모른다 — 이 판정대는 '좁은 날 다음 날만'이 다른가를 잰다.

선언 (측정 전 — 결과를 보고 고치면 무효, 같은 숫자로 다시 재지 않는다)
-------------------------------------------------------------------
  NR7 날    d−1 의 폭(고가 − 저가)이 그 앞 6거래일(d−7~d−2) 폭 모두보다 **작다**(같으면 아님) — Crabel NR7, NR_N 7.
  N1 매매   d−1 이 NR7 이면 d 에: 기준 = d 시가 + K(0.5 — VBREAK 와 같다) × (d−1 폭). d 고가 ≥ 기준이면 max(시가, 기준)에 사서
            d+1 시가에 판다(하룻밤). 롱만. 안 산 날은 현금(이자 0 — 보수적으로).
  비용      매수·매도 각각 strategy_lab.side_cost(False, …, 체결일) — `vbreak_curve` 와 같은 길(지수 구간도 ETF 를 샀다고 보고 같은 비용).
  한 거래 수익 r = d+1 시가 × (1 − 매도 비용) ÷ (매수가 × (1 + 매수 비용)) − 1.
  구간      S1 코스피 지수 2001-01-02 ~ 2014-07-28 · S2 KODEX200 2014-07-29 ~ 2026-10-21(미공개 끝) — 겹치지 않는다.
            NR7 판단에 앞 7일이 필요하므로 각 구간 첫 7거래일은 매매 없음(구간 안의 자료만).
  통과(전부) T1 두 구간 합친 r 평균의 t ≥ hurdle_t(lab_trials 누적 — 이 행까지)
            T2 S1·S2 각각 r 평균 > 0(비용 뒤)
            T3 S1·S2 각각 거래 ≥ MIN_TRADES(30) — 모자라면 판정 불가 = 탈락
  통과하면  공격형 리그에 **앞으로만** 등록(NR7-B1, 50만원, KODEX200 — 실계좌 없음, 11-10 결정). 떨어지면 기록만 — 7·0.5·하룻밤을
            바꾼 변형(NR4·k 다른 값·장 마감 청산·인버스 쪽)은 이 결과를 본 뒤라 과거로 판정하지 않는다.
  시험 장부 +1.
같이 보고만 하는 것: 구간별 거래 수·평균·승률·비용 0 평균 · 같은 구간 '매일' 돌파(VBREAK)와 'NR7 아닌 날' 돌파의 한 거래 평균 ·
  S2 를 복리로 이은 연수익·최대 낙폭(현금 이자 0) · 해마다 거래 수.

결과 (9e27935 선언대로 1회, 기준 수정 없음 — 12-04 22:38) — **T1·T2 미달로 탈락**
                       거래   한 거래 평균(비용 뒤)  승률   t     | 비용 0    | 보고만 매일 돌파 · NR7 아닌 날
  S1 코스피 2001~2014   250      −0.066%          50%  −0.77  | +0.164%  | +0.027% · +0.044%
  S2 KODEX200 2014~     257      −0.208%          40%  −2.70  | +0.022%  | −0.127% · −0.107%
  합침                  507      −0.138%          45%  −2.40  (통과선 +3.54)
  보고만 S2 복리(현금 이자 0) 누적 −42.6% · 연 −4.44% · 최대 낙폭 44.8% · 해마다 11~26거래.
읽는 법
  · 좁은 날 다음 날이 더 좋지 않았다 — 비용 뒤 S1 은 NR7 −0.066% vs NR7 아닌 날 +0.044% 로 오히려 낮고, S2 는 비용 0 에서도 +0.02%.
  · 매매일을 1/7 로 줄여도 **한 거래당 비용(왕복 약 0.23%)은 그대로** — 한 거래의 몫이 비용보다 작으면 횟수를 줄여도 손실은 준
    만큼만 준다. ORB 진단의 '손실 60% 가 비용'은 매매 수가 아니라 한 거래 몫의 문제였다.
  · S2(2014~)는 돌파 매수 자체가 비용 0 에서도 거의 0 — KODEX200 하룻밤 돌파 계열은 이 구간에 몫이 없다(리그 변동성돌파의
    최근 +16.6% 는 앞으로의 32일 기록이라 이 판정과 별개).
  · 다시 재지 않는다 — NR4·k·청산 시각·인버스 쪽 변형은 이 결과를 본 뒤라 과거로 판정하지 않는다.
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import strategy_lab as L  # noqa: E402
import lab_classics as C  # noqa: E402
import lab_trials as TR  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME = "NR7-B1"
DECLARED_ON = "2026-12-04"
NR_N = 7
K = C.VB_K                                   # 0.5 — 리그 '변동성돌파'와 같다
S1 = ("^KS11", "2001-01-02", "2014-07-28")
S2 = ("069500", "2014-07-29", "2026-10-21")
MIN_TRADES = 30
SOURCE = "scripts/lab_nr7.py"


def is_nr(ohlc: dict, days: list[str], k: int, n: int = NR_N) -> bool:
    """days[k] 의 폭이 그 앞 n−1 일 폭 모두보다 작은가(같으면 아님) — days[k−n+1..k] 가 다 있어야."""
    if k < n - 1:
        return False
    rng = [ohlc[d]["high"] - ohlc[d]["low"] for d in days[k - n + 1:k + 1]]
    return all(rng[-1] < x for x in rng[:-1])


def trades(ohlc: dict, start: str, end: str, k: float = K, only_nr: bool | None = True,
           costs: bool = True) -> list[tuple[str, float]]:
    """[(매수일, 한 거래 수익)] — start~end 안의 자료만. only_nr: True NR7 다음 날만 · False NR7 아닌 날만 · None 매일."""
    days = [d for d in sorted(ohlc) if start <= d <= end]
    out = []
    for j in range(1, len(days) - 1):
        d, p, nx = days[j], days[j - 1], days[j + 1]
        nr = is_nr(ohlc, days, j - 1)
        if (only_nr is True and not nr) or (only_nr is False and (nr or j - 1 < NR_N - 1)):
            continue
        b, pb = ohlc[d], ohlc[p]
        level = b["open"] + k * (pb["high"] - pb["low"])
        if b["high"] < level:
            continue
        buy = max(b["open"], level)
        cb = L.side_cost(False, False, d) if costs else 0.0
        cs = L.side_cost(False, True, nx) if costs else 0.0
        out.append((d, ohlc[nx]["open"] * (1 - cs) / (buy * (1 + cb)) - 1))
    return out


def tstat(xs: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / len(xs) ** 0.5) if sd > 0 else None


def verdict(r1: list[float], r2: list[float], hurdle: float) -> list[tuple[str, bool]]:
    t = tstat(r1 + r2)
    return [("T1", t is not None and t >= hurdle),
            ("T2", bool(r1) and bool(r2) and statistics.mean(r1) > 0 and statistics.mean(r2) > 0),
            ("T3", len(r1) >= MIN_TRADES and len(r2) >= MIN_TRADES)]


def _row(name: str, xs: list[float]) -> str:
    if not xs:
        return f"  {name:22} 거래 0"
    t = tstat(xs)
    return (f"  {name:22} 거래 {len(xs):>5} · 평균 {statistics.mean(xs) * 100:+.3f}% · 승률 "
            f"{sum(x > 0 for x in xs) / len(xs):.0%} · t {t if t is None else round(t, 2)}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    hurdle = TR.hurdle_t(TR.total_through(SOURCE))
    data = {S1[0]: C.load_ohlc(S1[0], "1996-01-01", C.END), S2[0]: C.load_ohlc(S2[0], "2010-01-01", C.END)}
    res = {}
    for code, a, b in (S1, S2):
        o = data[code]
        res[code] = {"nr": trades(o, a, b), "gross": trades(o, a, b, costs=False),
                     "all": trades(o, a, b, only_nr=None), "non": trades(o, a, b, only_nr=False)}
    r1 = [x for _, x in res[S1[0]]["nr"]]
    r2 = [x for _, x in res[S2[0]]["nr"]]
    print("=" * 100)
    print(f"좁은 날 돌파(NR7) — NR{NR_N} 다음 날 시가 + {K} × 전날 폭 돌파 매수 → 다음 날 시가 · 통과선 t {hurdle:.2f}")
    for code, a, b in (S1, S2):
        x = res[code]
        print(f"[{code} {a}~{b}]")
        print(_row("NR7 다음 날(판정)", [v for _, v in x["nr"]]))
        print(_row("  같은 거래 비용 0", [v for _, v in x["gross"]]))
        print(_row("보고만 매일 돌파", [v for _, v in x["all"]]))
        print(_row("보고만 NR7 아닌 날", [v for _, v in x["non"]]))
        years: dict[str, int] = {}
        for d, _ in x["nr"]:
            years[d[:4]] = years.get(d[:4], 0) + 1
        print("    해마다 거래: " + " ".join(f"{y[2:]}:{n}" for y, n in sorted(years.items())))
    nav, peak, mdd = 1.0, 1.0, 0.0
    for _, v in res[S2[0]]["nr"]:
        nav *= 1 + v
        peak = max(peak, nav)
        mdd = max(mdd, 1 - nav / peak)
    from datetime import date
    yrs = (date.fromisoformat(S2[2]) - date.fromisoformat(S2[1])).days / 365.25
    print(f"  보고만 S2 복리(현금 이자 0): 누적 {(nav - 1) * 100:+.1f}% · 연 {(nav ** (1 / yrs) - 1) * 100:+.2f}% · "
          f"거래 사이 최대 낙폭 {mdd * 100:.1f}%")
    print(_row("두 구간 합침(판정)", r1 + r2))
    checks = verdict(r1, r2, hurdle)
    ok = all(x for _, x in checks)
    print("=" * 100)
    print(f"  {NAME}: " + " · ".join(f"{c}{'O' if x else 'X'}" for c, x in checks)
          + f" → {'공격형 리그 앞으로만 등록' if ok else '탈락'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
