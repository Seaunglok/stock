"""Claude 장중 뉴스 판단 N3 — 오늘 종가 → 내일 시가 방향 (2026-12-08 사전 선언, 앞으로만).

왜 (운용자 12-08 저녁, 실험 몫 첫 매매 전): "들어갈 결정을 언제하는지 나올 결정을 언제하는지가 중요하고, 단타이기 때문에
  하루를 넘으면 안돼. 그리고 종가매매를 할지 9시 초반장 매매를 할지도 정해야" → 실험 몫을 **종가매매**(오늘 종가 동시호가 매수 →
  내일 시가 동시호가 매도)로 바꾸고, 판단 질문도 **보유 기간에 맞춘 새 질문**으로(운용자 선택). N2 는 '다음 5거래일'을
  묻는다 — 하룻밤 매매와 기간이 맞지 않는다. N1·N2 는 선언 조건이라 그대로 둔다(같은 배치에서 계속 기록).

조건
  모델·깨끗함·인증  N1 그대로(`llm_news` 함수 — MODEL 고정 · 도구·MCP·설정 없음 · 프로젝트 밖 폴더 · 구독 로그인만 `child_env`).
  언제     평일 장중 — 실험 몫 마감 단계(`exp_live --phase close`, 예약작업 ExpClose 14:50 = 마감 40분 전)가 부른다.
           그날 안 · 하루 한 번(이미 답이 있으면 다시 묻지 않고 그 답을 쓴다) · 거래일만(키움에 오늘 KODEX200 일봉이 있을 때 —
           부르는 쪽이 본다). 장중에 묻는 것이라 지난 날은 채울 수 없다.
  넣는 글  N1 과 같은 규칙(`llm_news.build_prompt`) — 그날 아침 일지(밤사이 뉴스·대표 제목·일정) + **묻는 순간까지** 받은 장중 뉴스
           (08:30~, 일지와 같은 키워드·같은 개수 상한) + 그때까지 들어온 주요사항보고 공시. 첫 줄만 '장중 HH:MM · 장 마감 전'.
           받은 원자료는 `data/llm_news/intraday/<날짜>.json`(감사용 — 같은 글을 다시 만들 수 있다).
  기록     `data/llm_news/n3.csv`(+ .bak) · 넣은 글 `inputs/<날짜>.n3.txt` · 답 원문 `inputs/<날짜>.n3.answer.json`.
  답       direction −1(내린다) · +1(오른다) — 0 없음(스키마가 막는다) · confidence 50~100 · reason.

가설 L4 (선언 — 판정일 전엔 결과를 보지 않는다: 그 전 실행은 오름·내림 날 수만 보여 준다)
  L4 N3 가 고른 방향이 그날 종가 → 다음 거래일 시가(KODEX200 069500 — 실험 몫이 실제로 드는 구간)를 우연보다 잘 맞힌다.
판정일   N3 기록 JUDGE_DAYS(120)거래일(2027-06 무렵). 모자라면 기준을 낮추지 않고 미룬다.
통과(전부, N2 와 같은 꼴)
  ① 오름·내림 각각 ≥ MIN_EACH(15)일  ② 적중률 ≥ 다수 쪽 기저율 + HIT_GAIN_PP(10)%p
  ③ 구간 섞기 p ≤ P_MAX — BLOCK(10)거래일 구간 · DRAWS(10,000)번 · 시드 SEED. P_MAX = 0.05 ÷ 7 — 뉴스 가설 묶음이
     N1~N3 · L1~L2 · L3 · L4 일곱이 됐다(본페로니 단측 5%). N1 의 0.01 · N2 의 0.05÷6 은 선언대로 둔다.
보고만   확신도 위 절반 날 vs 아래 절반 날 적중 · 같은 날 N2 와 일치율 · 실험 몫 실계좌 손익(`data/exp/history.csv`).
장부     `lab_trials` +1(L4).
실계좌   판정 전부터 실험 몫(계좌 10% · 손실 한도 −15%)이 이 판단으로 매매한다 — 운용자 12-07·12-08 결정(몫 크기·한도로 위험을
         묶고 실제로 배운다). 과거로는 잴 수 없다(모델이 과거 결과를 안다 · 장중 뉴스 기록은 이날부터).
         → **12-11 운용자 "바꾸자": 실계좌는 아침 9~10시 매매(N4)로, N3 종가매매는 그림자로**(14:50 판단만 기록 · 주문 없음 —
         `--shadow`, 예약작업 ExpClose). 이유: 밤 갭은 하루 분산의 41% · 그 사이 미국 장과 상관 0.69(2015~2025) — 14:50 엔
         모르는 미국 밤에 거는 질문. 가설 L4 · 판정일은 그대로(그림자 기록으로 잰다).

사용:  python scripts/llm_news_n3.py --status   # 기록 수·오름·내림 날 수(결과 없음)
       python scripts/llm_news_n3.py --judge    # 기록 JUDGE_DAYS 이상일 때만 판정
       python scripts/llm_news_n3.py --shadow   # 그림자 — 14:50 묻고 기록만(예약작업 ExpClose · 12-11~)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import llm_news as N  # noqa: E402  — N1: 넣는 글·깨끗한 명령·답 봉투 검사를 같이 쓴다
import llm_news_n2 as N2  # noqa: E402  — 구간 섞기·적중률(같은 꼴의 잣대)
import market_journal as MJ  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
DECLARED_ON = "2026-12-08"
START = "2026-12-09"                    # 첫 질문 — 실험 몫 종가매매 첫날
FILE = N.OUT_DIR / "n3.csv"
SNAP_DIR = N.OUT_DIR / "intraday"
TAG = ".n3"
ETF = "069500"                          # 판정 수익 — KODEX200 종가 → 다음 거래일 시가
COLS = ["date", "asked_at", "model", "direction", "confidence", "reason", "n_titles", "input_sha256", "news_until",
        "cost_usd", "duration_ms"]
SCHEMA = {"type": "object",
          "properties": {"direction": {"type": "integer", "enum": [-1, 1]},
                         "confidence": {"type": "integer", "minimum": 50, "maximum": 100},
                         "reason": {"type": "string"}},
          "required": ["direction", "confidence", "reason"], "additionalProperties": False}
QUESTION = """질문: 아래 글만 읽고 오늘 종가에서 내일 아침 시가까지 코스피200 이 오를지 내릴지 고르라 — 오늘 장 마감 동시호가(15:30 종가)에 사서 내일 장 시작 동시호가(09:00 시가)에 판다고 할 때의 등락.
  direction: +1 오른다 · -1 내린다 — 반드시 둘 중 하나를 고른다(보합·판단 유보는 없다). 확신이 낮아도 조금이라도 더 그럴듯한 쪽.
  confidence: 고른 쪽이 맞을 확률(%) — 50(반반) ~ 100. 확신이 낮으면 50 에 가깝게 적는다.
  reason: 판단의 핵심 근거 한두 문장(200자 이내)
지금은 장중이다 — 오늘 남은 시간·오늘 밤(미국 장 등)의 일은 모른다. 가격 차트·수급 숫자는 따로 주지 않는다(제목에 든 것만 본다)."""

JUDGE_DAYS = N.JUDGE_DAYS               # 120
MIN_EACH = N.MIN_EVENTS                 # 15
HIT_GAIN_PP = N.HIT_GAIN_PP             # 10
N_NEWS_HYP = 7                          # N1~N3 · L1~L2 · L3 · L4
P_MAX = 0.05 / N_NEWS_HYP               # ≈ 0.0071
BLOCK = N.BLOCK                         # 10
DRAWS = N.DRAWS                         # 10,000
SEED = 20261208


def lead(day: str, at: datetime) -> str:
    wd = N.WEEKDAY[datetime.fromisoformat(day).weekday()]
    return f"날짜: {day}({wd}) — 한국 장중 {at:%H:%M}(장 마감 전 — 오늘 종가는 아직 모른다), 그때까지 나온 글."


# ── 넣는 글 모으기 ───────────────────────────────────────────────────────────
async def collect(now: datetime, journal_dir: Path = MJ.JOURNAL_DIR, snap_dir: Path = SNAP_DIR,
                  fetch_news=None, fetch_dart=None) -> dict:
    """묻는 순간까지의 글 → {'morning': 아침 일지, 'close': 장중 뉴스·공시·일정}(build_prompt 가 읽는 꼴).
    장중 뉴스를 못 받으면 예외(빈 글로 묻지 않는다). 공시만 실패하면 빈 목록 + errors 에 남기고 계속(N1 일지와 같다)."""
    day = now.strftime("%Y-%m-%d")
    fetch_news = fetch_news or MJ.fetch_news
    fetch_dart = fetch_dart or MJ.fetch_dart
    morning = MJ.load_day(day, journal_dir).get("morning") or {}
    start = datetime.fromisoformat(f"{day} {MJ.CLOSE_FROM}")
    by_kw, capped = await fetch_news(start)
    news = MJ.news_in_window(by_kw, start, now)
    errors = []
    try:
        dart = await fetch_dart(day)
    except Exception as e:  # noqa: BLE001
        dart = []
        errors.append(f"공시({MJ._err(e)})")
    close = {"collected_at": now.isoformat(timespec="seconds"), "news": news, "headlines": MJ.pick_headlines(news),
             "news_capped": capped, "news_window": [str(start), str(now)], "dart": dart,
             "calendar": morning.get("calendar") or MJ.calendar_events(day, MJ._manual_calendar()), "errors": errors}
    rec = {"morning": morning, "close": close, "morning_missing": not morning}
    snap_dir.mkdir(parents=True, exist_ok=True)
    AIO.write_text(snap_dir / f"{day}.json", json.dumps(rec, ensure_ascii=False, indent=1, default=str))
    return rec


# ── 묻기 ─────────────────────────────────────────────────────────────────────
def parse_answer(raw: str) -> dict:
    """N3 답 검사 — 0·범위 밖 확신도·다른 모델은 ValueError(기록하지 않는다 · 대체하지 않는다)."""
    j, a = N.envelope(raw)
    d, c, why = a.get("direction"), a.get("confidence"), a.get("reason")
    if (not isinstance(d, int) or isinstance(d, bool) or d not in (-1, 1)
            or not isinstance(c, int) or isinstance(c, bool) or not 50 <= c <= 100 or not isinstance(why, str)):
        raise ValueError(f"답 형식 오류: {a}")
    return {"direction": d, "confidence": c, "reason": " ".join(why.split())[:300],
            "cost_usd": round(float(j.get("total_cost_usd") or 0), 4), "duration_ms": int(j.get("duration_ms") or 0)}


def ask(prompt: str, run=subprocess.run) -> dict:
    return N.ask(prompt, run=run, cmd=N.command(SCHEMA), parse=parse_answer)


# ── 기록 ─────────────────────────────────────────────────────────────────────
def load(path: Path = FILE) -> list[dict]:
    return N.load(path)


def record(now: datetime, rec: dict, out: Path = FILE, inputs: Path = N.INPUTS, asker=ask) -> dict:
    """오늘 N3 한 줄 → {'row': 줄, 'reused': bool}. 이미 오늘 답이 있으면 다시 묻지 않고 그 답(재실행해도 같은 판단).
    거래일 여부는 부르는 쪽(exp_live)이 키움 일봉으로 본다. 실패는 예외."""
    day = now.strftime("%Y-%m-%d")
    rows = load(out)
    old = next((r for r in rows if r["date"] == day), None)
    if old:
        return {"row": {**old, "direction": int(old["direction"]), "confidence": int(old["confidence"])}, "reused": True}
    prompt, n = N.build_prompt(day, rec, QUESTION, lead=lead(day, now))
    sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    inputs.mkdir(parents=True, exist_ok=True)
    AIO.write_text(inputs / f"{day}{TAG}.txt", prompt)
    a = dict(asker(prompt))
    raw = a.pop("_raw", None)
    if raw:
        AIO.write_text(inputs / f"{day}{TAG}.answer.json", raw)
    win = ((rec.get("close") or {}).get("news_window") or [None, None])[1] or ""
    row = {"date": day, "asked_at": now.strftime("%Y-%m-%dT%H:%M:%S"), "model": N.MODEL, "n_titles": n,
           "input_sha256": sha, "news_until": str(win)[11:19], **a}
    rows = sorted(rows + [{k: row.get(k, "") for k in COLS}], key=lambda r: r["date"])
    AIO.write_csv(out, COLS, rows, keep_bak=True)
    return {"row": row, "reused": False}


async def run(now: datetime, out: Path = FILE) -> dict:
    """실험 몫 마감 단계가 부르는 한 번 — 오늘 답이 있으면 그대로, 없으면 모아서 묻는다."""
    day = now.strftime("%Y-%m-%d")
    if any(r["date"] == day for r in load(out)):
        return record(now, {}, out)
    return record(now, await collect(now), out)


SHADOW_LATE = (15, 20)                  # 이보다 늦으면 '장 마감 전' 질문이 아니다 — 묻지 않는다


async def shadow(now: datetime, market, notify, runner=None) -> dict:
    """그림자 — 14:50 N3 판단만 기록하고 주문은 내지 않는다 (2026-12-11 운용자 "바꾸자": 실험 몫 실계좌는 아침 9~10시
    매매로, 종가매매는 그림자로). 거래일 확인은 실험 몫 마감 단계와 같은 길(키움에 오늘 KODEX200 일봉이 있나 — 휴장이면 묻지 않는다).
    market.recent(code) → {날짜: 봉} · notify(msg, critical=False) · runner(now) → {'row','reused'}(기본 `run`)."""
    day = now.strftime("%Y-%m-%d")
    if (now.hour, now.minute) > SHADOW_LATE:
        await notify(f"⚠️ [N3 그림자] {day} {now:%H:%M} — 장 마감 전 질문이 아니라 묻지 않는다", critical=True)
        return {"skip": "늦음"}
    recent = await market.recent(ETF)
    if day not in (recent or {}):
        crit = not recent
        await notify(f"{'⛔' if crit else 'ℹ️'} [N3 그림자] {day} 키움에 오늘 KODEX200 일봉이 "
                     f"{'없다(조회 실패) — 묻지 않음' if crit else '없다 — 휴장이면 정상'}", critical=crit)
        return {"skip": "오늘 일봉 없음"}
    try:
        res = await (runner or run)(now)
    except Exception as e:      # noqa: BLE001
        await notify(f"⛔ [N3 그림자] {day} Claude N3 실패 — {type(e).__name__}: {str(e)[:200]} · "
                     f"15:20 전이면 `python scripts\\llm_news_n3.py --shadow` 재실행", critical=True)
        return {"abort": f"N3 실패 — {type(e).__name__}"}
    r = res["row"]
    side = int(r["direction"])
    await notify(f"[N3 그림자] {day} 오늘 종가 → 내일 시가 {side:+d}({'오른다' if side > 0 else '내린다'} · 확신 {r['confidence']}%) "
                 f"— 주문 없음 · {str(r.get('reason', ''))[:80]}")
    return {"date": day, "direction": side, "confidence": r["confidence"], "reused": res["reused"]}


def counts(rows: list[dict]) -> tuple[int, int]:
    return N2.counts(rows)


# ── 판정 (JUDGE_DAYS 전엔 결과를 보지 않는다) ──────────────────────────────────
def overnight(bars: dict) -> dict[str, float]:
    """날짜 d → d 종가에서 다음 거래일 시가까지 수익."""
    ds = sorted(bars)
    return {a: bars[b]["open"] / bars[a]["close"] - 1 for a, b in zip(ds, ds[1:])
            if bars[a].get("close") and bars[b].get("open")}


def judge(rows: list[dict], bars: dict) -> dict:
    fwd = overnight(bars)
    use = [r for r in rows if r["date"] in fwd and r.get("direction") not in (None, "")]
    dirs, x = [int(r["direction"]) for r in use], [fwd[r["date"]] for r in use]
    res: dict = {"n": len(use), "up": dirs.count(1), "down": dirs.count(-1)}
    if not use:
        return {**res, "pass": False}
    hit = N2.hit_rate(dirs, x)
    base = max(sum(v > 0 for v in x), sum(v < 0 for v in x)) / len(x)
    res.update(hit=round(hit, 3), base=round(base, 3), p=N2.block_p(dirs, x, BLOCK, DRAWS, SEED))
    res["pass"] = (res["up"] >= MIN_EACH and res["down"] >= MIN_EACH and (hit - base) * 100 >= HIT_GAIN_PP
                   and res["p"] is not None and res["p"] <= P_MAX)
    return res


def side_report(rows: list[dict], bars: dict, n2_rows: list[dict]) -> dict:
    fwd = overnight(bars)
    use = [r for r in rows if r["date"] in fwd]
    if not use:
        return {}
    by_c = sorted(use, key=lambda r: int(r["confidence"]))
    half = len(by_c) // 2

    def hit(rs):
        return round(sum(int(r["direction"]) * fwd[r["date"]] > 0 for r in rs) / len(rs), 3) if rs else None
    n2 = {r["date"]: int(r["direction"]) for r in n2_rows if r.get("direction") not in (None, "")}
    both = [r for r in use if r["date"] in n2]
    agree = round(sum(n2[r["date"]] == int(r["direction"]) for r in both) / len(both), 3) if both else None
    return {"signed_mean_pct": round(statistics.fmean(int(r["direction"]) * fwd[r["date"]] for r in use) * 100, 3),
            "hit_conf_low": hit(by_c[:half]), "hit_conf_high": hit(by_c[half:]), "agree_with_n2": agree,
            "n2_same_days": len(both)}


def report(rows: list[dict], allow_judge: bool) -> str:
    n = len(rows)
    up, down = counts(rows)
    conf = [int(r["confidence"]) for r in rows if r.get("confidence") not in (None, "")]
    head = f"오름 {up}일 · 내림 {down}일" + (f" · 확신 평균 {statistics.fmean(conf):.0f}%" if conf else "")
    if n < JUDGE_DAYS or not allow_judge:
        return f"[llm_news_n3] 기록 {n}/{JUDGE_DAYS}거래일 — 판정 전(결과는 보지 않는다) · {head}"
    import strategy_lab as L
    bars = L.load_bars(ETF, rows[0]["date"], "9999-12-31")
    res = judge(rows, bars)
    return (f"[llm_news_n3] 판정({n}거래일) L4 {'통과' if res['pass'] else '탈락'} {res} · "
            f"보고만 {side_report(rows, bars, N2.load())}")


async def _shadow_main() -> int:
    """예약작업 ExpClose(14:50) — 그날 장 시간의 '마감 40분 전'까지 기다렸다가(장 시간이 바뀐 날) 그림자 N3."""
    import asyncio
    from datetime import timedelta
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    import i3_live as IL
    import market_session as MS
    from ops_base import notify
    now = datetime.now()
    ses, _soon, _err = IL.session_today(now.strftime("%Y-%m-%d"))
    if now.time() < ses.close_ask_at:
        secs = MS.wait_seconds(now, ses.close_ask_at, timedelta(hours=2))
        if secs is None:
            print(f"[N3 그림자] {ses.close_ask_at:%H:%M} 보다 2시간 넘게 일찍 — 기다리지 않는다")
            return 0
        await asyncio.sleep(secs)
        now = datetime.now()
    res = await shadow(now, IL.KiwoomMarket(), notify)
    print(json.dumps(res, ensure_ascii=False, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="기록 수·오름·내림 날 수만")
    ap.add_argument("--judge", action="store_true", help=f"기록이 {JUDGE_DAYS}거래일 이상일 때만 판정한다")
    ap.add_argument("--shadow", action="store_true", help="그림자 — 14:50 N3 판단만 기록(주문 없음, 12-11~)")
    args = ap.parse_args(argv)
    if args.shadow:
        import asyncio
        return asyncio.run(_shadow_main())
    print(report(load(), args.judge))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
