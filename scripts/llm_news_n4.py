"""Claude 아침 판단 N4 — 오늘 9시 시가 → 10시 방향 (2026-12-11 사전 선언, 앞으로만).

왜 (운용자 12-11): "종가매매는 우리나라와 안 맞는거 같어. 밤사이에 미국증시가 안좋으면 영향을 바로 받으니까 밤사이 정보를
  모아서 딱 9시-10시까지 매매를 하는게 좋을거 같은데" → 의견(밤 갭은 하루 분산의 41% · 그 사이 미국 장과 상관 0.69 —
  14:50 의 N3 는 모르는 미국 밤에 거는 질문 / 대신 밤사이 소식은 9시 시가에 이미 들어간다 — 맞힐 것은 첫 한 시간의 소화) →
  "바꾸자". 실험 몫 실계좌는 이 판단으로 아침 9~10시 매매(`exp_live --phase morning`), N3 종가매매는 그림자로.

조건
  모델·깨끗함·인증  N1 그대로(`llm_news` 함수 — MODEL 고정 · 도구·MCP·설정 없음 · 프로젝트 밖 폴더 · 구독 로그인만 `child_env`).
  언제     평일 장 시작 전 — 실험 몫 아침 단계(`exp_live --phase morning`, 예약작업 ExpMorning 08:40 = 개장 20분 전)가 부른다.
           하루 한 번(이미 답이 있으면 다시 묻지 않고 그 답) · 휴장일은 부르는 쪽이 거른다(일정 파일 closed). 지난 날은 못 채운다.
  넣는 글  N3 와 같은 모으기(`llm_news_n3.collect` — 그날 아침 일지(밤사이 뉴스 전날 15:30~08:30 · 대표 제목 · 일정) + 08:30~묻는
           순간 뉴스 + 주요사항보고 공시) + **숫자 두 줄**: [밤사이 미국](아침 일지의 S&P500·나스닥·필라델피아 반도체 등락 · VIX ·
           미국 10년물 · 원/달러) · [전 거래일 한국](코스피 등락 · 외국인·기관·개인 · 프로그램 — 아침 일지가 채운 확정 수급).
           N1~N3 는 숫자를 주지 않았다 — 운용자가 말한 '밤사이 정보'의 핵심이 미국 장 숫자라 넣는다(질문 문단에 붙인다).
           원자료 `data/llm_news/morning/<날짜>.json`.
  기록     `data/llm_news/n4.csv`(+ .bak) · 넣은 글 `inputs/<날짜>.n4.txt` · 답 원문 `inputs/<날짜>.n4.answer.json`.
  답       direction −1(내린다) · +1(오른다) — 0 없음(스키마가 막는다) · confidence 50~100 · reason.

가설 L5 (선언 — 판정일 전엔 결과를 보지 않는다: 그 전 실행은 오름·내림 날 수만 보여 준다)
  L5 N4 가 고른 방향이 그날 09:00 시가 → 10:00(KODEX200 069500 1분봉 — 09:00 봉 시가 → 10:00 봉 시가, 실험 몫이 실제로
     드는 구간)를 우연보다 잘 맞힌다.
판정일   N4 기록 JUDGE_DAYS(120)거래일(2027-06~07 무렵). 그 날 1분봉이 없으면 그날은 빠진다. 모자라면 기준을 낮추지 않고 미룬다.
통과(전부, N2·N3 와 같은 꼴)
  ① 오름·내림 각각 ≥ MIN_EACH(15)일  ② 적중률 ≥ 다수 쪽 기저율 + HIT_GAIN_PP(10)%p
  ③ 구간 섞기 p ≤ P_MAX — BLOCK(10)거래일 구간 · DRAWS(10,000)번 · 시드 SEED. P_MAX = 0.05 ÷ 8 — 뉴스 가설 묶음이
     N1~N3 · L1~L2 · L3 · L4 · L5 여덟이 됐다(본페로니 단측 5%). 앞 가설들의 문턱은 선언대로 둔다.
보고만   확신도 위 절반 vs 아래 절반 적중 · 같은 날 N3(전날 14:50 '오늘 시가' 판단)와 일치율 · 실험 몫 실계좌 손익(`data/exp/history.csv`).
꼬리표   (12-18 추가, 운용자 "기록해줘" — 보고만, 판정 조건·매매 규칙 아님) 12-16~18 −1 이 이어지고 12-18 미국 +3%·반도체 +8.6% 날
         인버스가 −1.95% 진 뒤. 날마다 **결과(9→10시 등락) 없이** 그날 판단의 자리만 `data/llm_news/n4_tags.csv` 에 남긴다:
           gap_pct  KODEX200 전 거래일 15:30 봉 종가 → 오늘 09:00 봉 시가(시가에 이미 들어간 밤사이 소식의 크기)
           stance   N4 방향이 갭과 같으면 '따라감' · 반대면 '거스름'(시가가 되돌린다는 데 건 날) · 갭 0 이면 '보합'
           us_side  N4 방향이 밤사이 S&P500 등락(아침 일지 — N4 가 본 숫자)과 '같음' · '반대' · '보합'
         판단 배치(15:50, 분봉 수집 뒤)가 `--tag` 로 아직 없는 날을 채운다(START 부터 — 결과가 없는 서술이라 지난 날도 채운다).
         꼬리표별 적중률은 판정 때만 본다(`tag_report`). 이것으로 규칙을 바꾸려면 그때 새 선언 + 그날부터 앞으로만.
장부     `lab_trials` +1(L5).
실계좌   판정 전부터 실험 몫(계좌 10% · 손실 한도 −15%)이 이 판단으로 매매한다 — 운용자 12-07·12-11 결정.
         과거로는 잴 수 없다(모델이 과거 결과를 안다 · 이 꼴의 아침 기록은 이날부터).

사용:  python scripts/llm_news_n4.py --status   # 기록 수·오름·내림 날 수·꼬리표 날 수(결과 없음)
       python scripts/llm_news_n4.py --judge    # 기록 JUDGE_DAYS 이상일 때만 판정
       python scripts/llm_news_n4.py --tag      # 꼬리표가 없는 날을 채운다(판단 배치 15:50)
       (묻기는 `exp_live --phase morning` 만 — 장 시작 전에만 뜻이 있다)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import llm_news as N  # noqa: E402  — N1: 넣는 글·깨끗한 명령·답 봉투 검사를 같이 쓴다
import llm_news_n2 as N2  # noqa: E402  — 구간 섞기·적중률(같은 꼴의 잣대)
import llm_news_n3 as N3  # noqa: E402  — 모으기·답 검사(같은 답 형식)
import market_journal as MJ  # noqa: E402
import market_session as MS  # noqa: E402  — 평일 휴장일(꼬리표의 전 거래일)

# ── 선언 ─────────────────────────────────────────────────────────────────────
DECLARED_ON = "2026-12-11"
START = "2026-12-14"                    # 첫 질문 — 실험 몫 아침 매매 첫날(월)
FILE = N.OUT_DIR / "n4.csv"
SNAP_DIR = N.OUT_DIR / "morning"
TAG = ".n4"
ETF = "069500"                          # 판정 수익 — KODEX200 1분봉 09:00 봉 시가 → 10:00 봉 시가
MINUTE_DIR = _ROOT / "data" / "minute"
BAR_IN, BAR_OUT = "0900", "1000"
COLS = N3.COLS                          # date · asked_at · model · direction · confidence · reason · n_titles · input_sha256 · news_until · cost · ms
SCHEMA = N3.SCHEMA                      # ±1 만 · 확신 50~100
QUESTION = """질문: 아래 글만 읽고 오늘 아침 코스피200 이 9시 시가에서 10시까지 오를지 내릴지 고르라 — 오늘 장 시작 동시호가(09:00 시가)에 사서 10:00 에 판다고 할 때의 등락.
  시가에는 밤사이 소식(미국 장·환율·밤사이 뉴스)이 이미 대부분 반영된다고 보고, 그 뒤 한 시간에 시가의 방향이 더 이어질지 거꾸로 되돌릴지를 판단한다.
  direction: +1 오른다 · -1 내린다 — 반드시 둘 중 하나를 고른다(보합·판단 유보는 없다). 확신이 낮아도 조금이라도 더 그럴듯한 쪽.
  confidence: 고른 쪽이 맞을 확률(%) — 50(반반) ~ 100. 확신이 낮으면 50 에 가깝게 적는다.
  reason: 판단의 핵심 근거 한두 문장(200자 이내)
지금은 장 시작 전이다 — 오늘 시가·장중의 일은 모른다. 숫자는 아래 [밤사이 미국]·[전 거래일 한국] 두 줄만 주고, 나머지는 제목에 든 것만 본다."""

JUDGE_DAYS = N.JUDGE_DAYS               # 120
MIN_EACH = N.MIN_EVENTS                 # 15
HIT_GAIN_PP = N.HIT_GAIN_PP             # 10
N_NEWS_HYP = 8                          # N1~N3 · L1~L2 · L3 · L4 · L5
P_MAX = 0.05 / N_NEWS_HYP               # = 0.00625
BLOCK = N.BLOCK                         # 10
DRAWS = N.DRAWS                         # 10,000
SEED = 20261211

# 꼬리표(12-18 — 보고만, 위 docstring '꼬리표')
TAGS_FILE = N.OUT_DIR / "n4_tags.csv"
TAG_COLS = ["date", "direction", "prev_day", "prev_close", "open_0900", "gap_pct", "stance", "us_pct", "us_side", "tagged_at"]
CLOSE_BAR = "1530"                      # 전 거래일 종가 = 그날 1분봉 15:30 봉(마감 동시호가) 종가
US_KEY = "^GSPC"                        # 밤사이 미국 = 아침 일지의 S&P500 등락(N4 글의 첫 숫자)


def lead(day: str, at: datetime) -> str:
    wd = N.WEEKDAY[datetime.fromisoformat(day).weekday()]
    return f"날짜: {day}({wd}) — 한국 장 시작 전 {at:%H:%M}(오늘 시가는 아직 모른다), 그때까지 나온 글."


def numbers(day: str, morning: dict, journal_dir: Path = MJ.JOURNAL_DIR) -> str:
    """숫자 두 줄 — 아침 일지의 밤사이 미국 · 전 거래일 한국 확정 수급(텔레그램 아침 요약과 같은 문구)."""
    us_day = str(morning.get("overseas_asof") or "-")
    prev = MJ.prev_journal_day(day, journal_dir)
    prev_close = MJ.load_day(prev, journal_dir).get("close") if prev else None
    return (f"[밤사이 미국({us_day[5:] or '-'})] {MJ.overseas_text(morning.get('overseas') or {}) or '조회 실패'}\n"
            f"[전 거래일 한국({(prev or '-')[5:]})] {MJ.flows_text(prev_close)}")


def build(day: str, at: datetime, rec: dict, journal_dir: Path = MJ.JOURNAL_DIR) -> tuple[str, int]:
    """넣을 글 — N1 의 글 짜기(`build_prompt`)에 첫 줄(장 시작 전)과 질문(+ 숫자 두 줄)만 바꿔 넣는다."""
    q = QUESTION + "\n\n" + numbers(day, rec.get("morning") or {}, journal_dir)
    return N.build_prompt(day, rec, q, lead=lead(day, at))


# ── 묻기 ─────────────────────────────────────────────────────────────────────
def parse_answer(raw: str) -> dict:
    return N3.parse_answer(raw)          # 같은 답 형식 — 0·범위 밖 확신도·다른 모델은 ValueError


def ask(prompt: str, run=subprocess.run) -> dict:
    return N.ask(prompt, run=run, cmd=N.command(SCHEMA), parse=parse_answer)


# ── 기록 ─────────────────────────────────────────────────────────────────────
def load(path: Path = FILE) -> list[dict]:
    return N.load(path)


def record(now: datetime, rec: dict, out: Path = FILE, inputs: Path = N.INPUTS, asker=ask,
           journal_dir: Path = MJ.JOURNAL_DIR) -> dict:
    """오늘 N4 한 줄 → {'row': 줄, 'reused': bool}. 이미 오늘 답이 있으면 다시 묻지 않고 그 답. 실패는 예외."""
    day = now.strftime("%Y-%m-%d")
    rows = load(out)
    old = next((r for r in rows if r["date"] == day), None)
    if old:
        return {"row": {**old, "direction": int(old["direction"]), "confidence": int(old["confidence"])}, "reused": True}
    prompt, n = build(day, now, rec, journal_dir)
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


async def run(now: datetime, out: Path = FILE, journal_dir: Path = MJ.JOURNAL_DIR, snap_dir: Path = SNAP_DIR,
              inputs: Path = N.INPUTS, asker=ask, fetch_news=None, fetch_dart=None) -> dict:
    """실험 몫 아침 단계가 부르는 한 번 — 오늘 답이 있으면 그대로, 없으면 모아서 묻는다."""
    day = now.strftime("%Y-%m-%d")
    if any(r["date"] == day for r in load(out)):
        return record(now, {}, out, inputs, asker, journal_dir)
    rec = await N3.collect(now, journal_dir, snap_dir, fetch_news, fetch_dart)
    if rec.get("morning_missing"):           # 밤사이 정보가 핵심 — 없으면 묻지 않는다(빈 글로 묻지 않는 규칙과 같다)
        raise ValueError("아침 일지(밤사이 미국·뉴스)가 없다 — 묻지 않는다")
    return record(now, rec, out, inputs, asker, journal_dir)


def counts(rows: list[dict]) -> tuple[int, int]:
    return N2.counts(rows)


# ── 꼬리표 (12-18 — 결과 없이 판단의 자리만. 보고만) ──────────────────────────────
def _bars(day: str, minute_dir: Path = MINUTE_DIR, code: str = ETF) -> dict:
    f = Path(minute_dir) / code / f"{day}.json"
    return {b.get("t"): b for b in json.loads(f.read_text(encoding="utf-8"))} if f.exists() else {}


def prev_trading_day(day: str, closed: set[str]) -> str:
    """day 앞의 마지막 평일 중 휴장일(일정 파일 closed)이 아닌 날. 그날 분봉이 없다고 더 앞 날로 넘어가지 않는다."""
    d = date.fromisoformat(day) - timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in closed:
        d -= timedelta(days=1)
    return d.isoformat()


def _side(direction: int, x: float, same: str, other: str) -> str:
    return "보합" if x == 0 else (same if direction * x > 0 else other)


def tag_row(r: dict, closed: set[str], now: datetime, minute_dir: Path = MINUTE_DIR,
            journal_dir: Path = MJ.JOURNAL_DIR) -> dict | None:
    """N4 한 줄 → 꼬리표 한 줄. 오늘 09:00 봉이나 전 거래일 15:30 봉이 없으면 None(아직 못 붙인다 — 다른 날로 대신하지 않는다)."""
    day, d = r["date"], int(r["direction"])
    prev = prev_trading_day(day, closed)
    o9 = (_bars(day, minute_dir).get(BAR_IN) or {}).get("o")
    pc = (_bars(prev, minute_dir).get(CLOSE_BAR) or {}).get("c")
    if not o9 or not pc:
        return None
    gap = o9 / pc - 1
    us = (((MJ.load_day(day, journal_dir).get("morning") or {}).get("overseas") or {}).get(US_KEY) or {}).get("chg_pct")
    return {"date": day, "direction": d, "prev_day": prev, "prev_close": pc, "open_0900": o9,
            "gap_pct": round(gap * 100, 3), "stance": _side(d, gap, "따라감", "거스름"),
            "us_pct": "" if us is None else round(float(us), 3),
            "us_side": "" if us is None else _side(d, float(us), "같음", "반대"),
            "tagged_at": now.strftime("%Y-%m-%dT%H:%M:%S")}


def load_tags(path: Path = TAGS_FILE) -> list[dict]:
    return N.load(path)


def update_tags(now: datetime, rows: list[dict] | None = None, out: Path = TAGS_FILE, minute_dir: Path = MINUTE_DIR,
                journal_dir: Path = MJ.JOURNAL_DIR, calendar: Path = MS.CALENDAR_FILE) -> dict:
    """N4 기록 중 꼬리표가 없는 날을 채운다 → {'added': [줄], 'waiting': [날짜]}. 이미 붙인 날은 다시 쓰지 않는다.
    일정 파일이 깨졌으면 예외(휴장일을 모르면 전 거래일을 잘못 잡는다)."""
    rows = load() if rows is None else rows
    old = load_tags(out)
    have = {t["date"] for t in old}
    closed = MS.closed_days(calendar)
    added, waiting = [], []
    for r in rows:
        if r["date"] in have or r.get("direction") in (None, ""):
            continue
        t = tag_row(r, closed, now, minute_dir, journal_dir)
        if t:
            added.append(t)
        else:
            waiting.append(r["date"])
    if added:
        AIO.write_csv(out, TAG_COLS, sorted(old + [{k: t.get(k, "") for k in TAG_COLS} for t in added],
                                            key=lambda t: t["date"]), keep_bak=True)
    return {"added": added, "waiting": waiting}


def tag_counts(tags: list[dict]) -> str:
    """판정 전에도 보이는 날 수만(결과 없음)."""
    n = {k: sum(t.get("stance") == k for t in tags) for k in ("따라감", "거스름")}
    us = sum(t.get("us_side") == "반대" for t in tags)
    return f"갭 따라감 {n['따라감']}일 · 거스름 {n['거스름']}일 · 미국과 반대 {us}일" if tags else ""


# ── 판정 (JUDGE_DAYS 전엔 결과를 보지 않는다) ──────────────────────────────────
def first_hour(minute_dir: Path = MINUTE_DIR, code: str = ETF) -> dict[str, float]:
    """날짜 → 그날 09:00 봉 시가에서 10:00 봉 시가까지 수익(1분봉 파일 `data/minute/<코드>/<날짜>.json`). 봉이 없는 날은 뺀다."""
    out = {}
    for f in sorted((Path(minute_dir) / code).glob("????-??-??.json")):
        by = {b.get("t"): b for b in json.loads(f.read_text(encoding="utf-8"))}
        a, b = by.get(BAR_IN), by.get(BAR_OUT)
        if a and b and a.get("o") and b.get("o"):
            out[f.stem] = b["o"] / a["o"] - 1
    return out


def judge(rows: list[dict], fwd: dict[str, float]) -> dict:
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


def side_report(rows: list[dict], fwd: dict[str, float], n3_rows: list[dict]) -> dict:
    use = [r for r in rows if r["date"] in fwd]
    if not use:
        return {}
    by_c = sorted(use, key=lambda r: int(r["confidence"]))
    half = len(by_c) // 2

    def hit(rs):
        return round(sum(int(r["direction"]) * fwd[r["date"]] > 0 for r in rs) / len(rs), 3) if rs else None
    days = sorted(r["date"] for r in n3_rows)
    n3_for = {}                          # N4 날 d ← 그 전 거래일 14:50 의 N3(밤 → d 시가 판단)
    for r in use:
        prev = [d for d in days if d < r["date"]]
        if prev:
            n3_for[r["date"]] = next(int(x["direction"]) for x in n3_rows if x["date"] == prev[-1])
    both = [r for r in use if r["date"] in n3_for]
    agree = round(sum(n3_for[r["date"]] == int(r["direction"]) for r in both) / len(both), 3) if both else None
    return {"signed_mean_pct": round(statistics.fmean(int(r["direction"]) * fwd[r["date"]] for r in use) * 100, 3),
            "hit_conf_low": hit(by_c[:half]), "hit_conf_high": hit(by_c[half:]), "agree_with_prev_n3": agree,
            "n3_days": len(both)}


def tag_report(rows: list[dict], fwd: dict[str, float], tags: list[dict]) -> dict:
    """보고만(판정 때만) — 꼬리표 값마다 날 수·적중률. 통과 조건 아님."""
    by = {t["date"]: t for t in tags}
    use = [r for r in rows if r["date"] in fwd and r["date"] in by]
    out = {}
    for key in ("stance", "us_side"):
        for v in sorted({by[r["date"]].get(key, "") for r in use} - {""}):
            rs = [r for r in use if by[r["date"]].get(key) == v]
            out[f"{key}:{v}"] = {"n": len(rs),
                                 "hit": round(sum(int(r["direction"]) * fwd[r["date"]] > 0 for r in rs) / len(rs), 3)}
    return out


def report(rows: list[dict], allow_judge: bool, tags: list[dict] | None = None) -> str:
    n = len(rows)
    up, down = counts(rows)
    tags = load_tags() if tags is None else tags
    conf = [int(r["confidence"]) for r in rows if r.get("confidence") not in (None, "")]
    head = (f"오름 {up}일 · 내림 {down}일" + (f" · 확신 평균 {statistics.fmean(conf):.0f}%" if conf else "")
            + (f" · {tag_counts(tags)}" if tags else ""))
    if n < JUDGE_DAYS or not allow_judge:
        return f"[llm_news_n4] 기록 {n}/{JUDGE_DAYS}거래일 — 판정 전(결과는 보지 않는다) · {head}"
    fwd = first_hour()
    res = judge(rows, fwd)
    return (f"[llm_news_n4] 판정({n}거래일) L5 {'통과' if res['pass'] else '탈락'} {res} · "
            f"보고만 {side_report(rows, fwd, N3.load())} · 꼬리표 {tag_report(rows, fwd, tags)}")


def tag_text(res: dict) -> str:
    lines = [f"[n4_tags] {t['date']} 갭 {t['gap_pct']:+.2f}% · N4 {t['direction']:+d} → {t['stance']}"
             + (f" · 미국 {t['us_pct']:+.2f}% {t['us_side']}" if t["us_pct"] != "" else " · 미국 숫자 없음")
             for t in res["added"]]
    if res["waiting"]:
        lines.append(f"[n4_tags] 분봉 기다림(09:00 봉 또는 전 거래일 15:30 봉 없음): {', '.join(res['waiting'])}")
    return "\n".join(lines) or "[n4_tags] 새로 붙일 날 없음"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true", help="기록 수·오름·내림 날 수만")
    ap.add_argument("--judge", action="store_true", help=f"기록이 {JUDGE_DAYS}거래일 이상일 때만 판정한다")
    ap.add_argument("--tag", action="store_true", help="꼬리표가 없는 날을 채운다(결과 없음 — 판단 배치)")
    args = ap.parse_args(argv)
    if args.tag:
        print(tag_text(update_tags(datetime.now())))
        return 0
    print(report(load(), args.judge))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
