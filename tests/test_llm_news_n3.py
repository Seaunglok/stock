"""Claude 장중 뉴스 판단 N3(llm_news_n3, 12-08 선언) — 실험 몫 종가매매의 판단.

묻는 순간까지의 장중 뉴스만 넣는지(뒤 시각 기사는 빠진다), 첫 줄·질문만 N1 과 다른지, 0·범위 밖 확신도·다른 모델을 받지
않는지, 하루 한 번(재실행은 같은 답)인지, L4 판정이 선언대로(종가 → 다음 날 시가)인지. 실제 경계: record 가 쓴 파일을 load 가 읽는다.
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
import market_journal as MJ  # noqa: E402

DAY = "2026-12-09"
NOW = datetime(2026, 12, 9, 14, 50, 20)


def _answer(direction=1, confidence=57, model=N.MODEL, **kw) -> str:
    j = {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 4200, "total_cost_usd": 0.17,
         "modelUsage": {model: {}},
         "structured_output": {"direction": direction, "confidence": confidence, "reason": " 반도체\n강세 "}}
    j.update(kw)
    return json.dumps(j, ensure_ascii=False)


def _item(t: datetime, title: str, link: str) -> dict:
    return {"pubDate": format_datetime(t.replace(tzinfo=None)), "title": f"<b>{title}</b>", "link": link}


def _morning(tmp_path: Path) -> Path:
    jd = tmp_path / "journal"
    jd.mkdir(parents=True, exist_ok=True)
    rec = {"date": DAY, "morning": {"news": [{"time": f"{DAY} 07:{i:02d}", "title": f"아침 기사 {i}"} for i in range(20)],
                                    "headlines": [{"time": f"{DAY} 08:20", "title": "대표 아침"}],
                                    "calendar": [{"date": "2026-12-10", "event": "FOMC"}]}}
    (jd / f"{DAY}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return jd


def _fetchers(fail_news=False, fail_dart=False):
    seen = {}

    async def news(start):
        seen["start"] = start
        if fail_news:
            raise RuntimeError("네이버 429")
        base = datetime.fromisoformat(f"{DAY} 09:00")
        items = [_item(base + timedelta(minutes=5 * i), f"장중 기사 {i}", f"l{i}") for i in range(60)]   # 09:00~13:55
        items += [_item(datetime.fromisoformat(f"{DAY} 15:10"), "마감 뒤 기사(미래)", "late"),
                  _item(datetime.fromisoformat(f"{DAY} 08:10"), "창 앞 기사", "early")]
        return {"코스피": items, "반도체": items[:5]}, []

    async def dart(day):
        if fail_dart:
            raise RuntimeError("DART 500")
        return [{"corp_name": "가나", "report_nm": "주요사항보고서(자기주식취득결정)"}]
    return news, dart, seen


def run(c):
    return asyncio.run(c)


# ── 모으기 · 넣는 글 ─────────────────────────────────────────────────────────
def test_collect_uses_news_until_ask_time_only(tmp_path):
    """★ 묻는 순간(14:50)까지의 장중 기사만 — 뒤 시각 기사·08:30 앞 기사는 빠진다. 원자료는 감사용으로 남는다."""
    news, dart, seen = _fetchers()
    rec = run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    titles = [x["title"] for x in rec["close"]["news"]]
    assert seen["start"] == datetime.fromisoformat(f"{DAY} 08:30")
    assert "마감 뒤 기사(미래)" not in titles and "창 앞 기사" not in titles and len(titles) == 60
    assert rec["close"]["news_window"][1] == str(NOW) and rec["close"]["dart"] and not rec["close"]["errors"]
    assert rec["morning"]["headlines"][0]["title"] == "대표 아침" and not rec["morning_missing"]
    assert json.loads((tmp_path / "snap" / f"{DAY}.json").read_text(encoding="utf-8"))["close"]["news"]


def test_collect_fails_without_news_but_survives_dart_failure(tmp_path):
    news, dart, _ = _fetchers(fail_news=True)
    with pytest.raises(RuntimeError):
        run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    news, dart, _ = _fetchers(fail_dart=True)
    rec = run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    assert rec["close"]["dart"] == [] and rec["close"]["errors"] and rec["close"]["news"]


def test_prompt_differs_from_n1_only_in_lead_and_question(tmp_path):
    news, dart, _ = _fetchers()
    rec = run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    n1, n = N.build_prompt(DAY, rec)
    n3, m = N.build_prompt(DAY, rec, N3.QUESTION, lead=N3.lead(DAY, NOW))
    first_n1, first_n3 = n1.split("\n", 1)[0], n3.split("\n", 1)[0]
    assert n3 == n1.replace(first_n1, first_n3, 1).replace(N.QUESTION, N3.QUESTION) and n == m
    assert "장중 14:50" in first_n3 and "장 마감 전" in first_n3 and "장 마감(15:30) 뒤" in first_n1
    assert "내일 장 시작 동시호가(09:00 시가)" in N3.QUESTION and "보합·판단 유보는 없다" in N3.QUESTION


def test_schema_has_no_flat_answer_and_command_stays_clean():
    props = N3.SCHEMA["properties"]
    assert props["direction"]["enum"] == [-1, 1] and set(N3.SCHEMA["required"]) == {"direction", "confidence", "reason"}
    cmd = N.command(N3.SCHEMA)
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == N3.SCHEMA
    for flag, val in (("--tools", ""), ("--setting-sources", ""), ("--model", N.MODEL)):
        assert cmd[cmd.index(flag) + 1] == val


@pytest.mark.parametrize("raw, why", [
    (_answer(direction=0), "형식"),
    (_answer(direction=True), "형식"),
    (_answer(confidence=49), "형식"),
    (_answer(confidence="60"), "형식"),
    (_answer(model="claude-sonnet-5-5"), "모델"),
    (_answer(is_error=True, subtype="error_max_turns"), "오류"),
])
def test_parse_rejects_flat_and_bad_answers(raw, why):
    with pytest.raises(ValueError, match=why):
        N3.parse_answer(raw)


# ── 기록 (writer → reader) ─────────────────────────────────────────────────
def test_record_once_per_day_and_rerun_reuses_answer(tmp_path):
    """★ 하루 한 번 — 재실행(마감 단계가 N3 실패 뒤 다시 돌 때 등)은 다시 묻지 않고 그 답. 넣은 글의 SHA256 이 남는다."""
    news, dart, _ = _fetchers()
    rec = run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    out, inp, calls = tmp_path / "n3.csv", tmp_path / "inputs", []

    def asker(prompt):
        calls.append(prompt)
        return {**N3.parse_answer(_answer(-1, 61)), "_raw": _answer(-1, 61)}
    r = N3.record(NOW, rec, out, inp, asker)
    row = N3.load(out)[0]
    assert r["reused"] is False and (row["direction"], row["confidence"]) == ("-1", "61") and list(row) == N3.COLS
    assert row["news_until"] == "14:50:20" and row["model"] == N.MODEL
    assert hashlib.sha256((inp / f"{DAY}.n3.txt").read_text(encoding="utf-8").encode("utf-8")).hexdigest() == row["input_sha256"]
    assert (inp / f"{DAY}.n3.answer.json").exists() and N3.QUESTION in calls[0]
    again = N3.record(NOW + timedelta(minutes=10), {}, out, inp, asker)
    assert again["reused"] is True and again["row"]["direction"] == -1 and len(calls) == 1


# ── 그림자 (12-11 운용자 "바꾸자" — 실계좌는 아침 9~10시, 종가매매는 그림자) ──────────────
class _Mkt:
    def __init__(self, days):
        self.days, self.asked = days, []

    async def recent(self, code):
        self.asked.append(code)
        return {d: {"open": 1.0, "close": 1.0} for d in self.days}


class _Notes(list):
    async def __call__(self, msg, critical=False):
        self.append((critical, msg))


def test_shadow_records_n3_through_the_real_file_and_places_no_order(tmp_path):
    """★ 그림자는 N3 를 묻고 n3.csv 에 남길 뿐 — 주문 길(broker)이 아예 없다. record 가 쓴 파일을 load 가 읽는다(실제 경계)."""
    news, dart, _ = _fetchers()
    rec = run(N3.collect(NOW, _morning(tmp_path), tmp_path / "snap", news, dart))
    out, inp, calls = tmp_path / "n3.csv", tmp_path / "inputs", []

    def asker(prompt):
        calls.append(prompt)
        return {**N3.parse_answer(_answer(1, 58)), "_raw": _answer(1, 58)}

    async def runner(now):
        return N3.record(now, rec, out, inp, asker)
    mkt, notes = _Mkt([DAY]), _Notes()
    r = run(N3.shadow(NOW, mkt, notes, runner))
    assert r == {"date": DAY, "direction": 1, "confidence": 58, "reused": False} and mkt.asked == [N3.ETF]
    assert N3.load(out)[0]["direction"] == "1" and len(calls) == 1
    crit, msg = notes[-1]
    assert not crit and "그림자" in msg and "주문 없음" in msg and "+1" in msg
    r2 = run(N3.shadow(NOW + timedelta(minutes=5), mkt, notes, runner))       # 재실행 — 다시 묻지 않는다
    assert r2["reused"] is True and len(calls) == 1


@pytest.mark.parametrize("days, crit", [(["2026-12-08"], False), ([], True)])
def test_shadow_does_not_ask_on_a_holiday_or_when_kiwoom_is_down(days, crit):
    """휴장(오늘 일봉 없음)이면 묻지 않는다(알림만) · 조회 실패(빈 응답)는 critical — 마감 단계와 같은 거래일 확인."""
    called = []

    async def runner(now):
        called.append(now)
        return {}
    notes = _Notes()
    r = run(N3.shadow(NOW, _Mkt(days), notes, runner))
    assert r == {"skip": "오늘 일봉 없음"} and not called and notes[-1][0] is crit


def test_shadow_failure_and_late_run_are_critical():
    async def boom(now):
        raise RuntimeError("claude 로그인 만료")
    notes = _Notes()
    r = run(N3.shadow(NOW, _Mkt([DAY]), notes, boom))
    assert "abort" in r and notes[-1][0] and "--shadow" in notes[-1][1]
    late = run(N3.shadow(datetime(2026, 12, 9, 15, 25), _Mkt([DAY]), notes, boom))
    assert late == {"skip": "늦음"} and notes[-1][0]


# ── 판정 잣대 ────────────────────────────────────────────────────────────────
def _bars(n=160, seed=3):
    rnd = random.Random(seed)
    d, out, px = date(2027, 1, 4), {}, 100.0
    while len(out) < n:
        if d.weekday() < 5:
            o = px * (1 + rnd.gauss(0, 0.01))
            c = o * (1 + rnd.gauss(0, 0.01))
            out[d.isoformat()] = {"open": o, "close": c}
            px = c
        d += timedelta(days=1)
    return out


def test_overnight_is_close_to_next_open():
    bars = _bars(5)
    ds = sorted(bars)
    on = N3.overnight(bars)
    assert set(on) == set(ds[:-1]) and on[ds[0]] == pytest.approx(bars[ds[1]]["open"] / bars[ds[0]]["close"] - 1)


def test_judge_passes_skill_and_fails_coin_and_one_side():
    bars = _bars()
    on = N3.overnight(bars)
    days = sorted(on)[:130]
    skill = [{"date": d, "direction": 1 if on[d] > 0 else -1, "confidence": 60} for d in days]
    assert N3.judge(skill, bars)["pass"] is True
    rnd = random.Random(9)
    coin = [{"date": d, "direction": rnd.choice((1, -1)), "confidence": 55} for d in days]
    assert N3.judge(coin, bars)["pass"] is False
    one = [{"date": d, "direction": 1, "confidence": 55} for d in days]
    assert N3.judge(one, bars)["pass"] is False                  # 늘 한쪽 — 오름·내림 각 15일 미만


def test_declared_constants_and_trial_ledger():
    assert N3.P_MAX == pytest.approx(0.05 / 7) and N3.JUDGE_DAYS == 120 and N3.START == "2026-12-09"
    assert T.total_through("scripts/llm_news_n3.py") == T.total_through("scripts/llm_news_n4.py") - 1   # 12-11 N4 L5 가 뒤에
