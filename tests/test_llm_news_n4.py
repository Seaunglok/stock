"""Claude 아침 판단 N4(llm_news_n4, 12-11 선언) — 실험 몫 아침 매매(9시 시가 → 10시)의 판단.

첫 줄·질문만 N1 과 다르고 질문 끝에 숫자 두 줄(밤사이 미국 · 전 거래일 한국)이 붙는지, 아침 일지가 없으면 묻지 않는지,
하루 한 번인지, L5 판정이 선언대로(KODEX200 1분봉 09:00 봉 시가 → 10:00 봉 시가)인지. 실제 경계: record 가 쓴 파일을 load 가 읽는다.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import random
import sys
from datetime import date, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts"), str(Path(__file__).parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_trials as T  # noqa: E402
import llm_news as N  # noqa: E402
import llm_news_n3 as N3  # noqa: E402
import llm_news_n4 as N4  # noqa: E402

DAY, PREV = "2026-12-14", "2026-12-11"
NOW = datetime(2026, 12, 14, 8, 40, 30)
OV = {"^GSPC": {"date": "2026-12-11", "close": 7100.0, "chg_pct": -1.84}, "^IXIC": {"date": "2026-12-11", "close": 23500.0, "chg_pct": -2.31},
      "^VIX": {"date": "2026-12-11", "close": 24.6, "chg_pct": 18.0}, "USD/KRW": {"date": "2026-12-11", "close": 1462.0, "chg_pct": 0.4}}
KOSPI = {"지수": 5083.2, "등락(%)": -5.01, "단위": "억원", "외국인": -26_400.0, "기관": 3_100.0, "개인": 21_900.0}
PROGRAM = {"전체": -1_250_000.0, "단위": "백만원"}


def run(c):
    return asyncio.run(c)


def _answer(direction=1, confidence=57, model=N.MODEL) -> str:
    return json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 5100, "total_cost_usd": 0.18,
                       "modelUsage": {model: {}},
                       "structured_output": {"direction": direction, "confidence": confidence, "reason": "갭 하락 뒤 되돌림"}},
                      ensure_ascii=False)


def _journal(tmp_path: Path, morning=True) -> Path:
    jd = tmp_path / "journal"
    jd.mkdir(parents=True, exist_ok=True)
    (jd / f"{PREV}.json").write_text(json.dumps({"date": PREV, "close": {"kospi": KOSPI, "program": PROGRAM}},
                                                ensure_ascii=False), encoding="utf-8")
    rec = {"date": DAY}
    if morning:
        rec["morning"] = {"overseas": OV, "overseas_asof": PREV,
                          "news": [{"time": f"{DAY} 07:{i:02d}", "title": f"밤사이 기사 {i}"} for i in range(20)],
                          "headlines": [{"time": f"{DAY} 08:20", "title": "뉴욕증시 급락"}], "calendar": []}
    (jd / f"{DAY}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return jd


def _fetchers():
    async def news(start):
        items = [{"pubDate": format_datetime(datetime.fromisoformat(f"{DAY} 08:3{i}")), "title": f"<b>장전 기사 {i}</b>",
                  "link": f"l{i}"} for i in range(5)]                                  # 08:30~08:34 — 묻기(08:40:30) 전
        items.append({"pubDate": format_datetime(datetime.fromisoformat(f"{DAY} 09:10")), "title": "개장 뒤 기사(미래)",
                      "link": "late"})
        return {"코스피": items}, []

    async def dart(day):
        return []
    return news, dart


def _asker(calls, d=1, c=58):
    def f(prompt):
        calls.append(prompt)
        return {**N4.parse_answer(_answer(d, c)), "_raw": _answer(d, c)}
    return f


# ── 넣는 글 ─────────────────────────────────────────────────────────────────
def test_prompt_is_n1_with_morning_lead_question_and_two_number_lines(tmp_path):
    """★ N1 글 짜기 그대로 · 첫 줄은 '장 시작 전' · 질문은 9시 시가 → 10시 + 숫자 두 줄(아침 일지 텔레그램 요약과 같은 문구)."""
    jd = _journal(tmp_path)
    news, dart = _fetchers()
    rec = run(N3.collect(NOW, jd, tmp_path / "snap", news, dart))
    n4, n = N4.build(DAY, NOW, rec, jd)
    n1, m = N.build_prompt(DAY, rec)
    first1, first4 = n1.split("\n", 1)[0], n4.split("\n", 1)[0]
    q = N4.QUESTION + "\n\n" + N4.numbers(DAY, rec["morning"], jd)
    assert n4 == n1.replace(first1, first4, 1).replace(N.QUESTION, q) and n == m
    assert "장 시작 전 08:40" in first4 and "개장 뒤 기사(미래)" not in n4 and "장전 기사 4" in n4
    assert "[밤사이 미국(12-11)] S&P500 -1.8% · 나스닥 -2.3% · VIX 24.60 · 원/달러 1,462" in n4
    assert "[전 거래일 한국(12-11)] 코스피 5,083(-5.01%) · 외국인 -2.64조 · 기관 +3,100억 · 개인 +2.19조 · 프로그램 -1.25조" in n4
    assert "9시 시가에서 10시까지" in N4.QUESTION and "보합·판단 유보는 없다" in N4.QUESTION


def test_no_morning_journal_means_no_question(tmp_path):
    """밤사이 정보가 이 질문의 핵심 — 아침 일지가 없으면 Claude 를 부르지 않고 예외(실험 몫은 그날 현금 + critical)."""
    jd = _journal(tmp_path, morning=False)
    news, dart = _fetchers()
    calls = []
    with pytest.raises(ValueError, match="아침 일지"):
        run(N4.run(NOW, tmp_path / "n4.csv", jd, tmp_path / "snap", tmp_path / "inputs", _asker(calls), news, dart))
    assert not calls and not (tmp_path / "n4.csv").exists()


def test_parse_rejects_flat_answer():
    with pytest.raises(ValueError):
        N4.parse_answer(_answer(direction=0))
    assert N4.SCHEMA["properties"]["direction"]["enum"] == [-1, 1]


# ── 기록 (writer → reader) ─────────────────────────────────────────────────
def test_run_records_once_per_day_through_the_real_file(tmp_path):
    """★ 하루 한 번 — 재실행은 다시 묻지 않고 그 답. 넣은 글의 SHA256 · 답 원문이 남는다."""
    jd = _journal(tmp_path)
    news, dart = _fetchers()
    out, inp, calls = tmp_path / "n4.csv", tmp_path / "inputs", []
    r = run(N4.run(NOW, out, jd, tmp_path / "snap", inp, _asker(calls, -1, 63), news, dart))
    row = N4.load(out)[0]
    assert r["reused"] is False and (row["direction"], row["confidence"]) == ("-1", "63") and list(row) == N4.COLS
    assert row["news_until"] == "08:40:30" and row["model"] == N.MODEL
    assert hashlib.sha256((inp / f"{DAY}.n4.txt").read_text(encoding="utf-8").encode("utf-8")).hexdigest() == row["input_sha256"]
    assert (inp / f"{DAY}.n4.answer.json").exists() and (tmp_path / "snap" / f"{DAY}.json").exists()
    again = run(N4.run(NOW + timedelta(minutes=5), out, jd, tmp_path / "snap", inp, _asker(calls), news, dart))
    assert again["reused"] is True and again["row"]["direction"] == -1 and len(calls) == 1


# ── 판정 잣대 ────────────────────────────────────────────────────────────────
def _minutes(tmp_path: Path, n=150, seed=5) -> tuple[Path, dict]:
    rnd, d, out = random.Random(seed), date(2027, 1, 4), {}
    md = tmp_path / "minute" / N4.ETF
    md.mkdir(parents=True)
    while len(out) < n:
        if d.weekday() < 5:
            o9 = 100 * (1 + rnd.gauss(0, 0.01))
            o10 = o9 * (1 + rnd.gauss(0, 0.012))
            bars = [{"t": "0900", "o": o9}, {"t": "0901", "o": o9}, {"t": "1000", "o": o10}]
            (md / f"{d.isoformat()}.json").write_text(json.dumps(bars), encoding="utf-8")
            out[d.isoformat()] = o10 / o9 - 1
        d += timedelta(days=1)
    (md / "2027-12-31.json").write_text(json.dumps([{"t": "0900", "o": 1.0}]), encoding="utf-8")   # 10:00 봉 없음 → 빠진다
    return tmp_path / "minute", out


def test_first_hour_is_nine_open_to_ten_open(tmp_path):
    md, want = _minutes(tmp_path, n=5)
    got = N4.first_hour(md)
    assert set(got) == set(want) and all(got[d] == pytest.approx(want[d]) for d in want)


def test_judge_passes_skill_and_fails_coin_and_one_side(tmp_path):
    md, _ = _minutes(tmp_path)
    fwd = N4.first_hour(md)
    days = sorted(fwd)[:130]
    skill = [{"date": d, "direction": 1 if fwd[d] > 0 else -1, "confidence": 60} for d in days]
    assert N4.judge(skill, fwd)["pass"] is True
    rnd = random.Random(9)
    coin = [{"date": d, "direction": rnd.choice((1, -1)), "confidence": 55} for d in days]
    assert N4.judge(coin, fwd)["pass"] is False
    assert N4.judge([{"date": d, "direction": 1, "confidence": 55} for d in days], fwd)["pass"] is False


def test_report_before_judge_day_shows_counts_only(tmp_path):
    rows = [{"date": f"2026-12-{14 + i}", "direction": 1, "confidence": 55} for i in range(3)]
    s = N4.report(rows, allow_judge=True, tags=[])
    assert "판정 전" in s and "오름 3일" in s and "적중" not in s


# ── 꼬리표 (12-18 — 결과 없이 판단의 자리만, 보고만) ─────────────────────────
def _tag_world(tmp_path: Path, days: dict, us: dict, closed=("2026-12-25",)) -> tuple[Path, Path, Path]:
    """days: 날짜 → (09:00 봉 시가, 15:30 봉 종가, 10:00 봉 시가) · us: 날짜 → 아침 일지 S&P500 등락."""
    md = tmp_path / "minute" / N4.ETF
    md.mkdir(parents=True)
    for d, (o9, c, o10) in days.items():
        (md / f"{d}.json").write_text(json.dumps([{"t": "0900", "o": o9, "c": o9}, {"t": "1000", "o": o10, "c": o10},
                                                  {"t": "1530", "o": c, "c": c}]), encoding="utf-8")
    jd = tmp_path / "journal"
    jd.mkdir()
    for d, pct in us.items():
        (jd / f"{d}.json").write_text(json.dumps({"date": d, "morning": {"overseas": {"^GSPC": {"chg_pct": pct}}}}),
                                      encoding="utf-8")
    cal = tmp_path / "calendar.json"
    cal.write_text(json.dumps([{"date": d, "closed": True, "event": "휴장"} for d in closed]), encoding="utf-8")
    return tmp_path / "minute", jd, cal


def test_tags_record_gap_stance_and_us_side_through_the_real_file(tmp_path):
    """★ 갭 = 전 거래일 15:30 종가 → 오늘 09:00 시가. 갭과 같은 쪽 '따라감' · 반대 '거스름' · 미국과 '같음'·'반대'.
    성탄절(금) 휴장이면 12-28(월)의 전 거래일은 12-24. 재실행은 다시 쓰지 않는다. 10:00 봉(결과)은 꼬리표를 바꾸지 않는다."""
    md, jd, cal = _tag_world(tmp_path, {"2026-12-17": (100.0, 102.0, 101.0), "2026-12-18": (105.06, 104.0, 99.0),
                                        "2026-12-24": (104.0, 110.0, 104.0), "2026-12-28": (107.8, 108.0, 120.0)},
                             {"2026-12-18": 3.19, "2026-12-28": -0.5})
    rows = [{"date": "2026-12-18", "direction": "-1"}, {"date": "2026-12-28", "direction": "-1"}]
    out, now = tmp_path / "n4_tags.csv", datetime(2026, 12, 28, 16, 0)
    res = N4.update_tags(now, rows, out, md, jd, cal)
    got = {t["date"]: t for t in N4.load_tags(out)}
    assert [t["date"] for t in res["added"]] == ["2026-12-18", "2026-12-28"] and not res["waiting"]
    a, b = got["2026-12-18"], got["2026-12-28"]
    assert (a["prev_day"], a["gap_pct"], a["stance"], a["us_side"]) == ("2026-12-17", "3.0", "거스름", "반대")
    assert (b["prev_day"], b["gap_pct"], b["stance"], b["us_side"]) == ("2026-12-24", "-2.0", "따라감", "같음")
    assert list(a) == N4.TAG_COLS and not {"hit", "fwd", "ret"} & set(N4.TAG_COLS)
    again = N4.update_tags(now, rows, out, md, jd, cal)
    assert again == {"added": [], "waiting": []} and len(N4.load_tags(out)) == 2


def test_tags_wait_instead_of_using_an_older_day(tmp_path):
    """일부러 깨뜨림 ① 전 거래일 분봉이 없으면(수집 실패) 더 앞 날 종가로 대신하지 않고 기다린다
    ② 오늘 분봉이 아직 없으면(15:50 전) 기다린다 ③ 일정 파일이 깨졌으면 예외(휴장일을 모르면 전 거래일을 잘못 잡는다)."""
    md, jd, cal = _tag_world(tmp_path, {"2026-12-14": (100.0, 100.0, 100.0), "2026-12-16": (98.0, 99.0, 97.0)}, {})
    rows = [{"date": "2026-12-16", "direction": "1"}, {"date": "2026-12-17", "direction": "1"}]
    out = tmp_path / "n4_tags.csv"
    res = N4.update_tags(datetime(2026, 12, 17, 16, 0), rows, out, md, jd, cal)
    assert res == {"added": [], "waiting": ["2026-12-16", "2026-12-17"]} and not out.exists()
    assert "분봉 기다림" in N4.tag_text(res)
    cal.write_text("{깨짐", encoding="utf-8")
    with pytest.raises(ValueError):
        N4.update_tags(datetime(2026, 12, 17, 16, 0), rows, out, md, jd, cal)


def test_decide_batch_tags_after_minutes_without_changing_rc():
    """판단 배치가 오늘 분봉을 모은 뒤에 꼬리표를 붙인다 — 그 결과가 배치 RC 를 바꾸지 않는다."""
    txt = (_ROOT / "scripts" / "i3_decide.cmd").read_text(encoding="utf-8")
    i_min, i_tag, i_end = txt.index("collect_i3_minutes.py"), txt.index("llm_news_n4.py --tag"), txt.index("exit /b %RC%")
    assert i_min < i_tag < i_end and "set RC" not in txt[i_tag:i_end]


def test_tag_counts_before_judge_and_hit_split_only_at_judge(tmp_path):
    """판정 전 보고는 꼬리표 날 수만(결과 없음) · 꼬리표별 적중률은 판정 때 `tag_report` 로만."""
    rows = [{"date": d, "direction": dr, "confidence": 55} for d, dr in
            (("2026-12-14", 1), ("2026-12-15", -1), ("2026-12-16", -1), ("2026-12-17", -1))]
    tags = [{"date": "2026-12-14", "stance": "따라감", "us_side": "같음"}, {"date": "2026-12-15", "stance": "따라감", "us_side": "같음"},
            {"date": "2026-12-16", "stance": "따라감", "us_side": "같음"}, {"date": "2026-12-17", "stance": "거스름", "us_side": "반대"}]
    s = N4.report(rows, allow_judge=False, tags=tags)
    assert "갭 따라감 3일 · 거스름 1일 · 미국과 반대 1일" in s and "적중" not in s and "hit" not in s
    fwd = {"2026-12-14": 0.004, "2026-12-15": 0.002, "2026-12-16": -0.003, "2026-12-17": -0.006}
    rep = N4.tag_report(rows, fwd, tags)
    assert rep["stance:따라감"] == {"n": 3, "hit": round(2 / 3, 3)} and rep["stance:거스름"] == {"n": 1, "hit": 1.0}
    assert rep["us_side:반대"] == {"n": 1, "hit": 1.0}


def test_declared_constants_and_trial_ledger():
    assert N4.P_MAX == pytest.approx(0.05 / 8) and N4.JUDGE_DAYS == 120 and N4.START == "2026-12-14"
    assert N4.DECLARED_ON == "2026-12-11" and (N4.BAR_IN, N4.BAR_OUT, N4.ETF) == ("0900", "1000", "069500")
    assert T.total_through("scripts/llm_news_n4.py") == T.total_through("scripts/llm_news_n3.py") + 1
    assert T.total_through("scripts/lab_morning_exit.py") == T.total_through("scripts/llm_news_n4.py") + 6   # 12-14 출구 6개가 뒤에
