"""Claude 뉴스 판단 N2 — 보합 없이 '오른다·내린다'를 고르게 (2026-12-03 사전 선언, 앞으로만).

왜 (운용자 12-03 "뉴스판단은 언제 판단하는거야? 계속 보류인거 같어" → "선언 초안을 만들어줘. 계속계속 발전을 하고 싶어")
  N1(`llm_news`, 11-25~)은 첫 7거래일(11-25~12-03) 전부 direction 0 이었다. 이유 칸은 매일 "방향 불확실 · 판단 유보" —
  하루 6%씩 움직이는 장에서 5일 '보합'을 예상한 게 아니라 **'모르겠다'를 0 칸에 넣은 것**이다(질문지에서 0 = "판단 어려움·보합"이
  한 칸). 이대로면 L1·L2 해당 날(각 15)이 안 차 판정이 미뤄지고, LLM-N1 은 거래가 없어 판정을 못 받는다.
  N1 은 선언 조건이라 바꾸지 않는다(바꾸면 그 날부터 다른 시험). **같은 날 · 같은 글로 질문만 바꾼 N2 를 나란히** 둔다 —
  0 칸을 없애 늘 한쪽을 고르게 하고, 얼마나 자신 있는지는 확신도(%) 칸으로 따로 받는다.
  N1 의 0 이 옳았는지(결과)는 보지 않고 정했다 — 7일 모두 0 이라는 **답의 모양**만 보고 정했다(판정 전 결과를 보지 않는 규칙 그대로).

조건 (N1 과 같은 것 — `llm_news` 의 함수를 그대로 쓴다)
  모델·깨끗함·인증  N1 그대로(MODEL 고정 · 도구·MCP·설정 없음 · 프로젝트 밖 폴더 · 구독 로그인만 `child_env`).
  넣는 글  N1 과 같은 규칙·같은 일지 파일. **질문 문단만 다르다**(build_prompt 의 question 자리) — 그 밖 글자는 N1 과 같다.
  언제     판단 배치에서 N1 **다음** 단계(같은 날 d 안 · 하루 한 번 · 거래일만 · 지난 날 안 채움 — `llm_news.record` 한 곳).
           N1 과 따로 부른다(세션 저장 없음) — N2 는 N1 의 답을 모른다.
  기록     `data/llm_news/n2.csv`(+ .bak) · 넣은 글 `inputs/<날짜>.n2.txt` · 답 원문 `inputs/<날짜>.n2.answer.json`.
  답       direction −1(내린다) · +1(오른다) — 0 없음(스키마가 막는다) · confidence 50~100(고른 쪽이 맞을 확률 %) ·
           risk 높음/보통/낮음(N1 과 같은 뜻) · reason.

가설 L3 (선언 — 판정일 전엔 결과를 보지 않는다: 그 전 실행은 오름·내림 날 수만 보여 준다)
  L3 N2 가 고른 방향이 뒤 5일(다음 날 시가 → 6일째 시가, ^KS11 — N1 과 같은 `llm_news.forward`)을 우연보다 잘 맞힌다.
판정일   N2 기록 JUDGE_DAYS(120)거래일(2027-06 무렵). 모자라면 기준을 낮추지 않고 미룬다.
통과(전부)
  ① 오름·내림 각각 ≥ MIN_EACH(15)일 — 늘 한쪽만 찍으면 그건 시장 기울기 시험이다.
  ② 적중률 ≥ 다수 쪽 기저율 + HIT_GAIN_PP(10)%p — '늘 많이 나온 쪽을 찍기'보다 10%p 이상(N1 과 같은 크기 잣대).
  ③ 구간 섞기 p ≤ P_MAX — 방향 열을 BLOCK(10)거래일 구간으로 잘라 순서만 DRAWS(10,000)번 섞었을 때(시드 SEED) 적중률이
     관측값 이상인 비율(N1 과 같은 우연 기준 — 뭉침·5일 겹침을 구간 안에 둔다). P_MAX = 0.05 ÷ 6 —
     뉴스 가설 묶음이 N1~N3 · L1~L2 · L3 여섯이 됐다(본페로니 단측 5%). N1 의 0.01 은 선언대로 둔다.
보고만   방향 × 뒤 5일 평균(비용 전) · 확신도 위 절반 날 vs 아래 절반 날 적중 · N1 이 0 이던 날의 N2 적중 · N1 이 0 아닌 날 일치율.
장부     `lab_trials` +1(L3). 공격형 리그 멤버 LLM-N2(이 판단으로 실제 굴린 기록)는 `lab_llm_fwd` 선언 · 장부 +1 따로.
통과하면  N1 과 같다 — 매매 판단에 넣는 것은 그 뒤에 운용자가 정한다.

사용:  python scripts/llm_news_n2.py            # 오늘 기록(판단 배치가 N1 다음에 부른다)
       python scripts/llm_news_n2.py --status   # 기록 수·오름·내림 날 수(결과 없음)
       python scripts/llm_news_n2.py --judge    # 기록 JUDGE_DAYS 이상일 때만 판정
"""
from __future__ import annotations

import argparse
import random
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import llm_news as N  # noqa: E402  — N1: 넣는 글·깨끗한 명령·기록 규칙·뒤 5일 정의를 같이 쓴다
import market_journal as MJ  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
DECLARED_ON = "2026-12-03"
START = "2026-12-03"                    # 선언 커밋 뒤 첫 질문(그날 일지 그대로 — 그날 안에만 묻는 규칙 안)
FILE = N.OUT_DIR / "n2.csv"
TAG = ".n2"                             # inputs/<날짜>.n2.txt · .n2.answer.json — N1 파일과 섞이지 않게
COLS = ["date", "asked_at", "model", "direction", "confidence", "risk", "reason", "n_titles", "input_sha256",
        "cost_usd", "duration_ms"]
SCHEMA = {"type": "object",
          "properties": {"direction": {"type": "integer", "enum": [-1, 1]},
                         "confidence": {"type": "integer", "minimum": 50, "maximum": 100},
                         "risk": {"type": "string", "enum": ["높음", "보통", "낮음"]},
                         "reason": {"type": "string"}},
          "required": ["direction", "confidence", "risk", "reason"], "additionalProperties": False}
QUESTION = """질문: 아래 글만 읽고 다음 5거래일 코스피가 오를지 내릴지 고르라 — 내일 시가에 사서 6거래일째 시가에 판다고 할 때의 등락.
  direction: +1 오른다 · -1 내린다 — 반드시 둘 중 하나를 고른다(보합·판단 유보는 없다). 확신이 낮아도 조금이라도 더 그럴듯한 쪽.
  confidence: 고른 쪽이 맞을 확률(%) — 50(반반) ~ 100. 확신이 낮으면 50 에 가깝게 적는다.
  risk: 그 5거래일 안에 코스피가 크게(-5% 이상) 빠질 위험 — 높음 · 보통 · 낮음
  reason: 판단의 핵심 근거 한두 문장(200자 이내)
가격 차트·수급 숫자는 따로 주지 않는다(제목에 든 것만 본다)."""

JUDGE_DAYS = N.JUDGE_DAYS               # 120 — N1 과 같다
MIN_EACH = N.MIN_EVENTS                 # 15 — N1 의 해당 날 하한과 같다
HIT_GAIN_PP = N.HIT_GAIN_PP             # 10 — N1 과 같다
N_NEWS_HYP = 6                          # N1~N3 · L1~L2 · L3
P_MAX = 0.05 / N_NEWS_HYP               # ≈ 0.0083
BLOCK = N.BLOCK                         # 10
DRAWS = N.DRAWS                         # 10,000
SEED = 20261203


# ── 묻기 ─────────────────────────────────────────────────────────────────────
def parse_answer(raw: str) -> dict:
    """N2 답 검사 — 0·범위 밖 확신도·다른 모델은 ValueError(기록하지 않는다 · 대체하지 않는다)."""
    j, a = N.envelope(raw)
    d, c, r, why = a.get("direction"), a.get("confidence"), a.get("risk"), a.get("reason")
    if (not isinstance(d, int) or isinstance(d, bool) or d not in (-1, 1)
            or not isinstance(c, int) or isinstance(c, bool) or not 50 <= c <= 100
            or r not in ("높음", "보통", "낮음") or not isinstance(why, str)):
        raise ValueError(f"답 형식 오류: {a}")
    return {"direction": d, "confidence": c, "risk": r, "reason": " ".join(why.split())[:300],
            "cost_usd": round(float(j.get("total_cost_usd") or 0), 4), "duration_ms": int(j.get("duration_ms") or 0)}


def ask(prompt: str, run=subprocess.run) -> dict:
    return N.ask(prompt, run=run, cmd=N.command(SCHEMA), parse=parse_answer)


# ── 기록 ─────────────────────────────────────────────────────────────────────
def load(path: Path = FILE) -> list[dict]:
    return N.load(path)


def record(now: datetime, day: str | None = None, journal_dir: Path = MJ.JOURNAL_DIR, out: Path = FILE,
           inputs: Path = N.INPUTS, asker=ask) -> dict:
    """오늘(d) N2 한 줄 — 규칙은 `llm_news.record` 그대로(오늘만 · 하루 한 번 · 거래일만)."""
    return N.record(now, day, journal_dir, out, inputs, asker, question=QUESTION, cols=COLS, tag=TAG)


def counts(rows: list[dict]) -> tuple[int, int]:
    d = [int(r["direction"]) for r in rows if r.get("direction") not in (None, "")]
    return d.count(1), d.count(-1)


# ── 판정 (JUDGE_DAYS 전엔 결과를 보지 않는다) ──────────────────────────────────
def hit_rate(dirs: list[int], x: list[float]) -> float:
    return sum((d * v) > 0 for d, v in zip(dirs, x)) / len(x)


def block_p(dirs: list[int], x: list[float], block: int = BLOCK, draws: int = DRAWS, seed: int = SEED) -> float | None:
    """구간 섞기 — 방향 열을 block 구간으로 잘라 순서만 draws 번 섞어 적중률이 관측값 이상인 비율(≥ 1/(draws+1)).
    오름·내림 수와 구간 안의 뭉침은 그대로, 수익 열은 건드리지 않는다. 늘 한쪽만 찍었으면 섞어도 같아 p = 1."""
    if not x or len(x) < 2 * block:
        return None
    obs = hit_rate(dirs, x)
    blocks = [dirs[i:i + block] for i in range(0, len(dirs), block)]
    rng = random.Random(seed)
    hits = 0
    for _ in range(draws):
        rng.shuffle(blocks)
        if hit_rate([d for b in blocks for d in b], x) >= obs:
            hits += 1
    return (hits + 1) / (draws + 1)


def judge(rows: list[dict], kospi: dict) -> dict:
    fwd = N.forward(kospi)
    use = [r for r in rows if r["date"] in fwd and r.get("direction") not in (None, "")]
    dirs, x = [int(r["direction"]) for r in use], [fwd[r["date"]] for r in use]
    res: dict = {"n": len(use), "up": dirs.count(1), "down": dirs.count(-1)}
    if not use:
        return {**res, "pass": False}
    hit = hit_rate(dirs, x)
    base = max(sum(v > 0 for v in x), sum(v < 0 for v in x)) / len(x)
    res.update(hit=round(hit, 3), base=round(base, 3), p=block_p(dirs, x))
    res["pass"] = (res["up"] >= MIN_EACH and res["down"] >= MIN_EACH and (hit - base) * 100 >= HIT_GAIN_PP
                   and res["p"] is not None and res["p"] <= P_MAX)
    return res


def side_report(rows: list[dict], kospi: dict, n1_rows: list[dict]) -> dict:
    """보고만 — 방향 × 뒤 5일 평균 · 확신도 위/아래 절반 적중 · N1 과의 관계."""
    fwd = N.forward(kospi)
    use = [r for r in rows if r["date"] in fwd]
    if not use:
        return {}
    sx = [int(r["direction"]) * fwd[r["date"]] for r in use]
    by_c = sorted(use, key=lambda r: int(r["confidence"]))
    half = len(by_c) // 2

    def hit(rs):
        return round(sum(int(r["direction"]) * fwd[r["date"]] > 0 for r in rs) / len(rs), 3) if rs else None
    n1 = {r["date"]: int(r["direction"]) for r in n1_rows if r.get("direction") not in (None, "")}
    on_zero = [r for r in use if n1.get(r["date"]) == 0]
    both = [r for r in use if n1.get(r["date"], 0) != 0]
    agree = (round(sum((n1[r["date"]] > 0) == (int(r["direction"]) > 0) for r in both) / len(both), 3) if both else None)
    return {"signed_mean_pct": round(statistics.fmean(sx) * 100, 3), "hit_conf_low": hit(by_c[:half]),
            "hit_conf_high": hit(by_c[half:]), "hit_when_n1_zero": hit(on_zero), "n1_zero_n": len(on_zero),
            "agree_with_n1": agree, "n1_nonzero_n": len(both)}


def report(rows: list[dict], allow_judge: bool) -> str:
    n = len(rows)
    up, down = counts(rows)
    conf = [int(r["confidence"]) for r in rows if r.get("confidence") not in (None, "")]
    head = f"오름 {up}일 · 내림 {down}일" + (f" · 확신 평균 {statistics.fmean(conf):.0f}%" if conf else "")
    if n < JUDGE_DAYS or not allow_judge:
        return f"[llm_news_n2] 기록 {n}/{JUDGE_DAYS}거래일 — 판정 전(결과는 보지 않는다) · {head}"
    import strategy_lab as L
    kospi = L.load_bars("^KS11", rows[0]["date"], "9999-12-31")
    res = judge(rows, kospi)
    return (f"[llm_news_n2] 판정({n}거래일) L3 {'통과' if res['pass'] else '탈락'} {res} · "
            f"보고만 {side_report(rows, kospi, N.load())}")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="기록 수·오름·내림 날 수만")
    ap.add_argument("--judge", action="store_true", help=f"기록이 {JUDGE_DAYS}거래일 이상일 때만 판정한다")
    args = ap.parse_args(argv)
    if args.status or args.judge:
        print(report(load(), args.judge))
        return 0
    import asyncio
    from ops_base import notify
    now = datetime.now()
    if now.strftime("%Y-%m-%d") < START:
        print(f"[llm_news_n2] 건너뜀 — {START} 전")
        return 0
    try:
        r = record(now)
    except Exception as e:                       # 기록 실패는 그날 빈 날 — 같은 날 안에 다시 돌리면 채워진다
        msg = (f"⚠️ [Claude 뉴스 판단 N2] {now:%m-%d} 기록 실패 — {str(e)[:300]}. 오늘 안에 "
               f"`python scripts\\llm_news_n2.py` 를 다시 돌리면 기록된다(다음 날엔 묻지 않는다 — 앞으로만)")
        print(msg)
        asyncio.run(notify(msg))
        return 1
    if "skip" in r:
        print(f"[llm_news_n2] 건너뜀 — {r['skip']}")
        return 0
    row, n = r["row"], len(load())
    word = "오른다" if row["direction"] > 0 else "내린다"
    print(f"[llm_news_n2] {row['date']} direction {row['direction']:+d}({word}) · 확신 {row['confidence']}% · "
          f"risk {row['risk']} · 제목 {row['n_titles']} · ${row['cost_usd']} · {row['reason']}")
    print(report(load(), False))
    asyncio.run(notify(f"🤖 [Claude 뉴스 판단 N2 · 보합 없음] {row['date'][5:]} — 다음 5거래일 코스피 {word}"
                       f"({row['direction']:+d}) · 확신 {row['confidence']}% · 큰 하락 위험 {row['risk']} · {row['reason']} "
                       f"(기록 {n}/{JUDGE_DAYS} — 판정 전, 결과는 보지 않는다)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
