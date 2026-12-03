"""I3 리그 멤버끼리 **설계상** 얼마나 닮았나 — 긴 과거(2016~)를 멤버 규칙 그대로 다시 돌린 일간 수익 상관 · 같은 비중인 날 비율.

12-03 운용자 "비슷하거나 성적이 안좋은 애들은 떨어트리고" → 닮은꼴 4명(`i3_shadow.OPERATOR_RETIRED`)을 고른 근거를 다시 낼 수 있게 남긴다.
성적(수익·낙폭)은 보지 않는다 — 입장 때 이미 잰 in-sample 이고, 닮음만 묻는다. 최근 리그 기록은 쓰지 않는다
(12-03 기준 I3 계보 13명이 모두 현금이라 상관 1.0 — 정보 없음).

  기준   리그 중복 기준 DUP_CORR(0.98) 그대로. 남기는 쪽 = 챔피언 · 먼저 등록 · 같은 날이면 이름순(duplicates() 와 같다).
  자료   FDR 일봉(연구 캐시, 보관소·키움 안 씀 — 읽기만). 한국 ETF 는 FDR 3,000거래일(2014-09~)이라 2016-01 부터.
         현금 자리 488770 은 2024-08 상장 — 그 전 현금일은 수익 0 으로 돈다(두 멤버 모두 현금인 날은 상관에 거의 영향 없음).
  제외   종목 바스켓 멤버(추세추종·저베타·퀄리티) — 무겁고 질문 밖.

12-03 결과(2,677거래일): I3–R6 0.990(같은 비중 91.1%) · R1–I1a 0.990(77.8%) · I3–X10a 0.989(98.9%) · T6c–V7a 0.987(91.6%) ·
  R6–X10a 0.980 · I3–V7a 0.980 — 그다음 I3–T6c 0.978 · R1–R6 0.972 … I3 와 가장 먼 쪽은 볼린저 0.124 · RSI2 0.183.

실행: python scripts/league_similarity.py [시작일] [끝일]
"""
from __future__ import annotations

import statistics as stt
import sys
from itertools import combinations
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import i3_shadow as S  # noqa: E402
import lab_classics as C  # noqa: E402
import strategy_lab as L  # noqa: E402

START, END = "2016-01-04", "2026-12-03"
SKIP = {"추세추종", "저베타", "퀄리티"}
MIN_DAYS = 250


def load(members, end: str) -> dict:
    data = {}
    for c in sorted({c for m in members for c in m.codes}):
        data[c] = (C.load_ohlc(c.split(":", 1)[1], "2010-01-01", end) if c.startswith("ohlc:")
                   else L.load_bars(c, "2010-01-01", end))
    return data


def pairs(res: dict) -> list[tuple[float, str, str, int, float]]:
    """[(상관, a, b, 공통 일수, 같은 비중인 날 비율)] 상관 높은 순. 같은 비중 = 위험 비중 차 < 0.10(리그 DIVERGE_PP)."""
    ok = {n: r for n, r in res.items() if "curve" in r}
    rets = {n: S._daily_rets(r["curve"]) for n, r in ok.items()}
    w = {n: r.get("w_hist", {}) for n, r in ok.items()}
    out = []
    for a, b in combinations(ok, 2):
        common = sorted(set(rets[a]) & set(rets[b]))
        if len(common) < MIN_DAYS:
            continue
        xa, xb = [rets[a][d] for d in common], [rets[b][d] for d in common]
        if stt.pstdev(xa) == 0 or stt.pstdev(xb) == 0:
            continue
        wd = sorted(set(w[a]) & set(w[b]))
        same = (sum(1 for d in wd if abs((w[a][d] or 0) - (w[b][d] or 0)) < S.DIVERGE_PP) / len(wd)) if wd else float("nan")
        out.append((stt.correlation(xa, xb), a, b, len(common), same))
    return sorted(out, reverse=True)


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    start, end = (argv + [START, END])[:2] if argv else (START, END)
    members = tuple(m for m in S.MEMBERS if m.name not in SKIP)
    res = S.run_league(load(members, end), start, 10_000_000.0, end, members)
    for n, r in res.items():
        if "error" in r:
            print("오류", n, r["error"])
    rows = pairs(res)
    print(f"기간 {start} ~ {end} · 중복 기준 상관 ≥ {S.DUP_CORR}")
    for c, a, b, n, same in rows:
        if c >= S.DUP_CORR - 0.03:
            print(f"  {'★' if c >= S.DUP_CORR else ' '} {a:10s} {b:10s} 상관 {c:.3f} · 같은 비중 {100 * same:5.1f}% (n={n})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
