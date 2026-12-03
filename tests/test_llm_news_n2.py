"""Claude 뉴스 판단 N2(llm_news_n2, 12-03 선언) — 보합 없는 질문·N1 불변·앞으로만 기록·L3 판정 잣대.

N1 과 같은 글(질문 문단만 다름)인지, 0·범위 밖 확신도·다른 모델을 받아들이지 않는지, N1 파일을 건드리지 않는지,
판정이 선언대로인지(실력 있는 방향은 통과, 동전 던지기·한쪽만 찍기는 탈락)를 본다. 실제 경계: record 가 쓴 파일을 load 가 읽는다.
"""
from __future__ import annotations

import hashlib
import json
import random
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import llm_news as N  # noqa: E402
import llm_news_n2 as N2  # noqa: E402
import market_journal as MJ  # noqa: E402
from test_llm_news import DAY, NOW, _journal  # noqa: E402  — N1 시험과 같은 가짜 일지


def _answer(direction=1, confidence=62, risk="보통", model=N.MODEL, **kw) -> str:
    j = {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 5000, "total_cost_usd": 0.18,
         "modelUsage": {model: {}},
         "structured_output": {"direction": direction, "confidence": confidence, "risk": risk, "reason": " 외국인\n매수 "}}
    j.update(kw)
    return json.dumps(j, ensure_ascii=False)


# ── 넣는 글 · 명령 ──────────────────────────────────────────────────────────
def test_prompt_differs_from_n1_only_in_the_question(tmp_path):
    rec = MJ.load_day(DAY, _journal(tmp_path))
    n1, n = N.build_prompt(DAY, rec)
    n2, m = N.build_prompt(DAY, rec, N2.QUESTION)
    assert n1 == N.build_prompt(DAY, rec, N.QUESTION)[0]                    # 기본값 = 11-25 선언 그대로
    assert n2 == n1.replace(N.QUESTION, N2.QUESTION) and n == m and n1 != n2
    assert "보합·판단 유보는 없다" in N2.QUESTION and "0 판단 어려움" not in N2.QUESTION


def test_n1_input_on_real_day_is_byte_identical():
    """★ 옛 길 vs 새 길(실데이터): 고친 build_prompt 로 다시 만든 N1 글의 SHA256 = 그날 기록한 값(N1 시험 조건 불변)."""
    rows = [r for r in N.load() if (MJ.JOURNAL_DIR / f"{r['date']}.json").exists()]
    day = next((r for r in reversed(rows) if r["date"] == "2026-12-03"), None)
    if day is None:
        pytest.skip("실데이터(12-03 일지·N1 기록) 없음")
    p, _ = N.build_prompt(day["date"], MJ.load_day(day["date"]))
    assert hashlib.sha256(p.encode("utf-8")).hexdigest() == day["input_sha256"]


def test_schema_has_no_flat_answer_and_command_stays_clean():
    props = N2.SCHEMA["properties"]
    assert props["direction"]["enum"] == [-1, 1] and 0 not in props["direction"]["enum"]
    assert (props["confidence"]["minimum"], props["confidence"]["maximum"]) == (50, 100)
    assert set(N2.SCHEMA["required"]) == {"direction", "confidence", "risk", "reason"}
    cmd = N.command(N2.SCHEMA)
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == N2.SCHEMA
    assert N.command() == N.command(N.SCHEMA) and json.loads(N.command()[N.command().index("--json-schema") + 1]) == N.SCHEMA
    for flag, val in (("--tools", ""), ("--setting-sources", ""), ("--model", N.MODEL)):
        assert cmd[cmd.index(flag) + 1] == val


# 진짜 자식 프로세스 — 환경에 API 인증 변수가 보이면 과금 오류로 답한다(N1 시험과 같은 모양, N2 답 형식)
_FAKE = (
    "import os, json, sys; sys.stdin.read(); "
    f"leak = [k for k in {N.API_AUTH_ENV!r} if k in os.environ]; "
    "print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': bool(leak), "
    "'result': ('Credit balance is too low ' + ','.join(leak)) if leak else '', "
    f"'modelUsage': {{{N.MODEL!r}: {{}}}}, 'total_cost_usd': 0.17, 'duration_ms': 1, "
    "'structured_output': {'direction': -1, 'confidence': 55, 'risk': '보통', 'reason': 'ok'}}))"
)


def test_ask_uses_subscription_only_with_real_child(tmp_path, monkeypatch):
    """★ N2 도 구독 로그인으로만(.env 키가 자식에게 안 넘어간다) — 실제 자식 프로세스로."""
    for k in N.API_AUTH_ENV:
        monkeypatch.setenv(k, "x")
    monkeypatch.setattr(N, "RUN_DIR", tmp_path / "cwd")
    monkeypatch.setattr(N, "command", lambda schema=None: [sys.executable, "-c", _FAKE])
    a = N2.ask("글")
    assert (a["direction"], a["confidence"], a["risk"]) == (-1, 55, "보통") and "_raw" in a


@pytest.mark.parametrize("raw, why", [
    (_answer(direction=0), "형식"),                     # ★ 보합(0)은 받지 않는다 — 이 시험의 핵심
    (_answer(direction=2), "형식"),
    (_answer(direction=True), "형식"),
    (_answer(confidence=49), "형식"),
    (_answer(confidence=101), "형식"),
    (_answer(confidence="60"), "형식"),
    (_answer(risk="매우 높음"), "형식"),
    (_answer(model="claude-sonnet-5-5"), "모델"),       # 다른 모델 — 대체하지 않는다
    (_answer(is_error=True, subtype="error_max_turns"), "오류"),
])
def test_parse_rejects_flat_and_bad_answers(raw, why):
    """★ 일부러 깨뜨린다 — 이상한 답은 기록하지 않고 실패로(그날은 빈 날)."""
    with pytest.raises(ValueError, match=why):
        N2.parse_answer(raw)


def test_parse_accepts_good_answer():
    a = N2.parse_answer(_answer(direction=-1, confidence=50, risk="높음"))
    assert a == {"direction": -1, "confidence": 50, "risk": "높음", "reason": "외국인 매수", "cost_usd": 0.18,
                 "duration_ms": 5000}


# ── 기록 (writer → reader) ─────────────────────────────────────────────────
def test_record_forward_only_and_keeps_n1_files_apart(tmp_path):
    """★ 오늘만 · 하루 한 번 · 거래일만(N1 과 같은 규칙) · N1 의 줄·글 파일을 건드리지 않는다."""
    jd, inp = _journal(tmp_path), tmp_path / "inputs"
    n1_out, n2_out = tmp_path / "daily.csv", tmp_path / "n2.csv"
    N.record(NOW, journal_dir=jd, out=n1_out, inputs=inp, asker=lambda p: N.parse_answer(
        json.dumps({"subtype": "success", "modelUsage": {N.MODEL: {}},
                    "structured_output": {"direction": 0, "risk": "보통", "reason": "n1"}})))
    n1_before = (n1_out.read_bytes(), (inp / f"{DAY}.txt").read_bytes())
    calls = []

    def asker(prompt):
        calls.append(prompt)
        return {**N2.parse_answer(_answer(direction=-1, confidence=58)), "_raw": _answer(direction=-1, confidence=58)}
    r = N2.record(NOW, journal_dir=jd, out=n2_out, inputs=inp, asker=asker)
    row = N2.load(n2_out)[0]
    assert r["row"]["direction"] == -1 and row["direction"] == "-1" and row["confidence"] == "58"
    assert list(row) == N2.COLS and row["model"] == N.MODEL and row["date"] == DAY
    assert hashlib.sha256((inp / f"{DAY}.n2.txt").read_text(encoding="utf-8").encode("utf-8")).hexdigest() \
        == row["input_sha256"]
    assert N2.QUESTION in calls[0] and N.QUESTION not in calls[0]
    assert (inp / f"{DAY}.n2.answer.json").exists()
    assert (n1_out.read_bytes(), (inp / f"{DAY}.txt").read_bytes()) == n1_before        # N1 파일 그대로
    assert "이미 답" in N2.record(NOW, journal_dir=jd, out=n2_out, inputs=inp, asker=asker)["skip"] and len(calls) == 1
    assert "지난 날" in N2.record(NOW, day="2026-11-25", journal_dir=jd, out=n2_out, inputs=inp, asker=asker)["skip"]
    hd = _journal(tmp_path / "hol", day="2026-11-27", trading=False)
    assert "휴장" in N2.record(NOW + timedelta(days=1), journal_dir=hd, out=n2_out, inputs=inp, asker=asker)["skip"]


def test_record_failure_leaves_no_row(tmp_path):
    jd, out = _journal(tmp_path), tmp_path / "n2.csv"
    with pytest.raises(ValueError):
        N2.record(NOW, journal_dir=jd, out=out, inputs=tmp_path / "in",
                  asker=lambda p: N2.parse_answer(_answer(direction=0)))
    assert N2.load(out) == []


# ── 판정 잣대 ────────────────────────────────────────────────────────────────
def _market(n_days=140, seed=1):
    rng = random.Random(seed)
    days, d = [], date(2026, 12, 3)
    while len(days) < n_days:
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    px, bars = 1000.0, {}
    for dd in days:
        px *= 1 + rng.gauss(0.0003, 0.01)
        bars[dd] = {"open": px, "close": px}
    return days, bars


def _rows(days, dirs):
    return [{"date": d, "direction": str(s), "confidence": "60"} for d, s in zip(days[:N2.JUDGE_DAYS], dirs)]


def test_judge_passes_skill_and_fails_coin_and_one_sided():
    """★ 뒤 5일 방향을 80% 맞히면 통과(p ≤ P_MAX), 동전 던지기·늘 '오른다'는 탈락(한쪽만이면 섞어도 같아 p = 1)."""
    days, kospi = _market()
    fwd = N.forward(kospi)
    rng = random.Random(5)
    use = [d for d in days if d in fwd][:N2.JUDGE_DAYS]
    skill = [(1 if fwd[d] > 0 else -1) * (1 if rng.random() < 0.8 else -1) for d in use]
    res = N2.judge(_rows(use, skill), kospi)
    assert res["pass"] and res["p"] <= N2.P_MAX and res["hit"] - res["base"] >= N2.HIT_GAIN_PP / 100, res
    coin = [rng.choice((-1, 1)) for _ in use]
    assert not N2.judge(_rows(use, coin), kospi)["pass"]
    up = N2.judge(_rows(use, [1] * len(use)), kospi)
    assert not up["pass"] and up["down"] == 0 and up["p"] == 1.0


def test_p_max_counts_six_news_hypotheses():
    assert N2.N_NEWS_HYP == 6 and N2.P_MAX == pytest.approx(0.05 / 6) and N2.P_MAX < N.P_MAX
    assert (N2.JUDGE_DAYS, N2.MIN_EACH, N2.HIT_GAIN_PP, N2.BLOCK, N2.DRAWS) == (120, 15, 10.0, 10, 10_000)


def test_report_does_not_look_before_judge_day():
    rows = [{"date": f"2026-12-{i:02d}", "direction": "1" if i % 3 else "-1", "confidence": "60"} for i in range(3, 13)]
    txt = N2.report(rows, allow_judge=True)
    assert "판정 전" in txt and "오름 6일 · 내림 4일" in txt and "hit" not in txt


def test_trials_ledger_adds_l3_and_member():
    import lab_trials as T
    assert T.total_through("scripts/llm_news_n2.py") == T.total_through("scripts/lab_theme_fwd.py") + 1
    assert T.total_through("scripts/lab_llm_fwd.py#N2") == T.total_through("scripts/llm_news_n2.py") + 1
    row = [r for r in T.TRIALS if r[3] == "scripts/llm_news_n2.py"]
    assert len(row) == 1 and row[0][0] == N2.DECLARED_ON == N2.START
