"""계열 혼합 MIX-F — 리그 멤버를 설계 계열마다 같은 비중으로 섞는다 (2026-12-04, 사전 선언 · 앞으로만).

운용자(12-04) "후보들의 장점을 섞어서 구성하는거는 어때?" → 답: 결과를 보고 '장점'을 고르면 과적합(이미 일어난 일을 맞춘다 —
I3 격자 고르기만으로 PBO 0.6~0.7, ㉘) → 섞는 규칙을 **성적을 보지 않고** 먼저 정해 앞으로만 기록하자 → "지금 진행해줘".

왜 (누가 손해 — 장부 규칙 1 의 네 칸)
--------------------------------------
  · 리그 멤버는 서로 다른 국면에서 번다(추세·역추세·자산배분·팩터·단타). 어느 계열이 다음에 이길지 미리 모른다 — 그걸 아는 척
    한 계열에 몰면 그 계열이 지는 국면을 통째로 맞는다. 섞으면 낙폭이 준다(M11a 세 시장: 학습 MDD 19.8 → 10.5%, 장기 28.4 → 13.5%).
  · 문헌: 1/N 이 표본 밖에서 최적화한 비중을 잘 못 이긴다(DeMiguel·Garlappi·Uppal 2009 RFS) — 비중을 고르지 않는 것이 핵심.
  · 실행: 각 멤버의 그림자 곡선을 비중대로 합친다(주문 없음). 자료: 리그가 매일 쓰는 멤버 자산(`data/i3/shadow_history.csv`).

선언 (성적을 보기 전 — 비중을 결과로 고르지 않는다)
---------------------------------------------------
  대상     그날 활성인 I3 리그 멤버 전부(챔피언 포함, MIX-F 자신·탈락 멤버 제외). 새 멤버는 등록 뒤 첫 재조정부터 들어온다.
  계열     멤버의 `family` 이름표 그대로(등록 때 붙인 설계 이름 — 성적과 무관). 단 챔피언 'I3' 는 'I3 계보' 에 합친다(FAMILY_MERGE —
           같은 엔진을 두 계열로 세지 않는다). 12-04 기준 15계열.
  비중     계열마다 같은 비중(1/계열 수), 계열 안에서는 멤버마다 같은 비중. 매달 첫 리그 실행일(월간 점검과 같은 날)에 되돌린다 —
           그 사이엔 멤버 자산을 따라 흐른다.
  비용     재조정 때 옮긴 금액 × (매수 + 매도 편도 비용, 체결일 비용표 `strategy_lab.side_cost`) — `lab_gen11.combine_n` 과 같은 셈.
  빈 값    그날 자산이 없는 멤버(자료 시차 — 저베타·퀄리티 하루 늦음)는 마지막 값 그대로(그날 수익 0). 탈락한 멤버 몫은 다음 재조정까지
           마지막 값 그대로(현금처럼) — 그때 남은 멤버로 다시 나눈다.
  위험 비중 w = Σ(멤버 가치 비중 × 멤버 w) — 리그의 '다르게 행동한 날' 셈에 쓴다.
  근사     멤버 곡선을 비중대로 합친 값이다 — 실제로는 계열 몫(예탁의 1/15 ≈ 24만원)에 정수 주식수가 걸려 더 거칠다(규칙 2).
           승격 심사까지 가면 그때 실제 예탁·정수 주식수로 다시 재고, 그 전엔 리그 기록으로만 본다.
  입장     **과거 판정 없이 앞으로만**(X10a 와 같은 길 — 멤버들이 같은 과거 자료로 입장했으니 혼합의 과거 성적은 시험이 못 된다).
           운용자 결정(12-04 "지금 진행해줘"). 등록 REGISTER_ON 2027-01-04(1월 신규 3 중 1). 리그 코드 연결은 12월 안에 옛 길·새 길
           대조 뒤(작업 규칙 4) — 이 선언은 규칙만 고정한다.
  판정     리그 규칙 그대로(승격 120영업일·다르게 행동 20일·누적 +2%p·MDD ≤ 20%·통계 S1 · 탈락 MDD > 25% 등).
  시험 장부 +1(앞으로만도 결국 판정하므로 센다).

연결 (2026-12-07, MIX-F 기록 0일 — 규칙은 위 그대로)
----------------------------------------------------
  `i3_shadow.mix_result` 가 리그의 다른 멤버를 다 돌린 뒤 그날 기록(`shadow_history.csv`)과 오늘 값으로 `mix_curve` 를 부른다.
  등록일 전엔 `i3_shadow.pending` — 계산·기록·운영 규칙 모두 없음. 선언이 정하지 않은 세부(출발 자산·탈락한 날·위험 비중)는
  `mix_result` docstring 과 [리그 문서](../docs/2026-10-22-i3-league.md) 「다음 세대 후보」에.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME = "MIX-F"
DECLARED_ON = "2026-12-04"
REGISTER_ON = "2027-01-04"
FAMILY_MERGE = {"I3": "I3 계보"}


def family_of(family: str) -> str:
    return FAMILY_MERGE.get(family, family)


def target_weights(members: dict[str, str]) -> dict[str, float]:
    """{멤버: 계열} → {멤버: 비중} — 계열마다 같은 비중, 계열 안에서 같은 비중."""
    fams: dict[str, list[str]] = {}
    for m, f in members.items():
        fams.setdefault(family_of(f), []).append(m)
    if not fams:
        return {}
    out = {}
    for ms in fams.values():
        for m in ms:
            out[m] = 1.0 / len(fams) / len(ms)
    return out


def mix_curve(navs: dict[str, dict[str, float]], family: dict[str, str], days: list[str], start_nav: float,
              active: Callable[[str, str], bool] | None = None,
              cost_fn: Callable[[str], float] | None = None) -> list[tuple[str, float, dict[str, float]]]:
    """[(날짜, 혼합 자산, 가치 비중)] — days 첫날과 매달 첫날에 재조정.
    navs = {멤버: {날짜: 자산}} · family = {멤버: 계열} · active(멤버, 날짜) → 그날 대상인가(없으면 모두) ·
    cost_fn(날짜) → 옮긴 금액 1원당 비용(매수 + 매도 편도 — 없으면 0)."""
    last: dict[str, float] = {}
    units: dict[str, float] = {}
    out = []
    prev = None
    for d in days:
        for m, s in navs.items():
            if d in s:
                last[m] = s[d]
        vals = {m: u * last[m] for m, u in units.items()}
        total = sum(vals.values()) if units else start_nav
        if prev is None or d[:7] != prev[:7]:
            elig = {m: f for m, f in family.items() if m in last and (active is None or active(m, d))}
            w = target_weights(elig)
            if w:
                if units:                                   # 첫 배분은 비용 없음 — 멤버 곡선이 이미 자기 매수 비용을 뺐다
                    moved = sum(abs(vals.get(m, 0.0) - total * w.get(m, 0.0)) for m in set(vals) | set(w)) / 2
                    total -= moved * (cost_fn(d) if cost_fn else 0.0)
                units = {m: total * x / last[m] for m, x in w.items()}
                vals = {m: total * x for m, x in w.items()}
        out.append((d, total, {m: v / total for m, v in vals.items()} if total > 0 else {}))
        prev = d
    return out
