"""분봉 수집 — 응답 파싱과 '줄어드는 덮어쓰기 금지' 합치기."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import collect_i3_minutes as M  # noqa: E402
import kiwoom_read as KR  # noqa: E402

UNIVERSE = _ROOT / "data" / "etf_universe" / "2026-12-01.json"


def test_parse_rows_groups_by_day_ascending():
    rows = [{"cntr_tm": "20261022090200", "cur_prc": "+101", "open_pric": "100", "high_pric": "102",
             "low_pric": "-99", "trde_qty": "5"},
            {"cntr_tm": "20261022090100", "cur_prc": "100", "open_pric": "", "high_pric": "", "low_pric": "", "trde_qty": "1"},
            {"cntr_tm": "20261021153000", "cur_prc": "98"}, {"cntr_tm": "bad"}]
    out = M.parse_rows(rows)
    assert list(out) == ["2026-10-22", "2026-10-21"] or set(out) == {"2026-10-22", "2026-10-21"}
    assert [b["t"] for b in out["2026-10-22"]] == ["0901", "0902"]
    assert out["2026-10-22"][1] == {"t": "0902", "o": 100.0, "h": 102.0, "l": 99.0, "c": 101.0, "v": 5.0}
    assert out["2026-10-22"][0]["o"] == 100.0                      # 빈 시가 → 종가로


def test_merge_never_shrinks(tmp_path):
    full = [{"t": f"09{m:02d}", "o": 1, "h": 1, "l": 1, "c": 1, "v": 1} for m in range(10)]
    assert M.merge_save("X", "2026-10-21", full, tmp_path) == (0, 10)
    part = full[5:]                                                 # 다음 날 응답엔 앞부분이 잘려 있다
    assert M.merge_save("X", "2026-10-21", part, tmp_path) == (10, 10)
    saved = json.loads((tmp_path / "X" / "2026-10-21.json").read_text(encoding="utf-8"))
    assert len(saved) == 10 and saved[0]["t"] == "0900"


def test_codes_core_first_no_duplicates():
    assert M.CODES[:len(M.CORE_CODES)] == M.CORE_CODES            # 실전·리그가 읽는 8개가 먼저
    assert len(M.CODES) == len(set(M.CODES)) == 31 and len(M.SCAN_CODES) == 23
    assert all(len(c) == 6 for c in M.CODES)


def test_scan_codes_are_universe_representatives():
    """거르기 결과(writer) → 수집 목록(reader): 25묶음 대표(1배 롱)가 모두 모이고, 새로 넣은 23은 묶음 순서 그대로."""
    import pytest
    if not UNIVERSE.exists():
        pytest.skip("거르기 결과 파일 없음(data/ 는 git 밖)")
    groups = json.loads(UNIVERSE.read_text(encoding="utf-8"))["groups"]
    reps = [g["long"]["code"] for g in groups]
    assert len(reps) == 25 and set(reps) <= set(M.CODES)
    assert tuple(c for c in reps if c not in M.CORE_CODES) == M.SCAN_CODES


def test_merge_save_follows_out_dir_at_call_time(monkeypatch, tmp_path):
    """깨뜨리기(12-01): 기본값이 import 때 묶여 있으면 OUT_DIR 을 바꿔 끼워도 실제 data/minute 에 쓴다(실제로 그렇게 썼다)."""
    monkeypatch.setattr(M, "OUT_DIR", tmp_path)
    M.merge_save("X", "2026-12-01", [{"t": "0900", "o": 1, "h": 1, "l": 1, "c": 1, "v": 1}])
    assert (tmp_path / "X" / "2026-12-01.json").exists()


def _rows(*days):
    """키움 ~900봉 응답처럼 전날과 오늘이 섞인 행(기본 11-30·12-01, 하루 1봉)."""
    return [{"cntr_tm": f"{d}090000", "cur_prc": "100", "trde_qty": "1"} for d in (days or ("20261130", "20261201"))]


def test_failed_code_is_alerted_and_others_saved(monkeypatch, tmp_path):
    import asyncio
    from datetime import datetime

    async def rows(code):
        if code == "0148J0":
            return [], KR.Result({}, "fail", "rc=1 조회 오류")
        return _rows(), KR.Result({}, "ok", "정상")
    monkeypatch.setattr(KR, "minute_rows", rows)
    monkeypatch.setattr(M, "OUT_DIR", tmp_path)
    monkeypatch.setattr(M, "THEME_DIR", tmp_path / "theme")        # 실제 data/theme 의 그날 스냅샷이 끼어들지 않게
    sent = []

    async def notify(msg, critical=False):
        sent.append((critical, msg))
    rep = asyncio.run(M.run(datetime(2026, 12, 1, 15, 52), notify=notify))
    assert rep["0148J0"]["error"] and rep["069500"]["days"] == {"2026-12-01": 1, "2026-11-30": 1}
    assert len(sent) == 1 and sent[0][0] is False
    assert "31종목 중 못 받음 1 — 0148J0" in sent[0][1] and "조회 오류" in sent[0][1]
    assert (tmp_path / "360750" / "2026-12-01.json").exists() and not (tmp_path / "0148J0").exists()


def test_empty_ok_and_missing_today_are_alerted(monkeypatch, tmp_path):
    """깨뜨리기(12-01 실측): 키움은 없는 종목코드(999999)에 오류 없이 빈 목록을 준다 — '오류 없음'을 '받았음'으로 믿지 않는다."""
    import asyncio
    from datetime import datetime

    async def rows(code):
        if code == "999999" or code == "0080G0":
            return [], KR.Result({}, "ok", "정상")                  # 오류 없이 빈 응답
        if code == "466920":
            return _rows("20261130"), KR.Result({}, "ok", "정상")    # 어제 것만 — 오늘 봉 없음
        return _rows(), KR.Result({}, "ok", "정상")
    monkeypatch.setattr(KR, "minute_rows", rows)
    monkeypatch.setattr(M, "OUT_DIR", tmp_path)
    monkeypatch.setattr(M, "THEME_DIR", tmp_path / "theme")
    sent = []

    async def notify(msg, critical=False):
        sent.append(msg)
    asyncio.run(M.run(datetime(2026, 12, 1, 15, 52), notify=notify))
    assert len(sent) == 1
    assert "봉 0개 1 — 0080G0" in sent[0] and "오늘 봉 없음 1 — 466920" in sent[0] and "못 받음" not in sent[0]
    sent.clear()
    asyncio.run(M.run(datetime(2026, 12, 1, 14, 0), notify=notify))  # 장중 — 오늘 봉은 아무도 저장 안 함
    assert len(sent) == 1 and "오늘 봉 없음" not in sent[0] and "봉 0개 1 — 0080G0" in sent[0]


def test_no_alert_when_all_ok_and_alert_failure_keeps_report(monkeypatch, tmp_path):
    import asyncio
    from datetime import datetime

    async def ok(code):
        return _rows(), KR.Result({}, "ok", "정상")
    monkeypatch.setattr(KR, "minute_rows", ok)
    monkeypatch.setattr(M, "OUT_DIR", tmp_path)
    monkeypatch.setattr(M, "THEME_DIR", tmp_path / "theme")
    sent = []

    async def notify(msg, critical=False):
        sent.append(msg)
    asyncio.run(M.run(datetime(2026, 12, 1, 15, 52), notify=notify))
    assert sent == []

    async def bad(code):
        return [], KR.Result({}, "ip", "8050")

    async def broken(msg, critical=False):
        raise RuntimeError("텔레그램 안 됨")
    monkeypatch.setattr(KR, "minute_rows", bad)
    rep = asyncio.run(M.run(datetime(2026, 12, 1, 15, 52), notify=broken))
    assert set(rep) == set(M.CODES) and all(v["error"] for v in rep.values())


def test_theme_leader_and_peer_are_collected_that_day(monkeypatch, tmp_path):
    """10시 스냅샷(writer)이 고른 대장·대형주를 그날 수집(reader)이 더 받는다 — 못 받으면 같은 알림에 든다. 깨진 파일은 빈 목록."""
    import asyncio
    from datetime import datetime
    theme = tmp_path / "theme"
    theme.mkdir()
    (theme / "2026-12-01.json").write_text(json.dumps({"status": "ok", "pick": {"leader": "100010", "peer": "100040"}}),
                                           encoding="utf-8")

    async def rows(code):
        if code == "100040":
            return [], KR.Result({}, "fail", "rc=1 조회 오류")
        return _rows(), KR.Result({}, "ok", "정상")
    monkeypatch.setattr(KR, "minute_rows", rows)
    monkeypatch.setattr(M, "OUT_DIR", tmp_path / "minute")
    monkeypatch.setattr(M, "THEME_DIR", theme)
    sent = []

    async def notify(msg, critical=False):
        sent.append(msg)
    rep = asyncio.run(M.run(datetime(2026, 12, 1, 15, 52), notify=notify))
    assert set(rep) == set(M.CODES) | {"100010", "100040"} and rep["100010"]["days"]["2026-12-01"] == 1
    assert (tmp_path / "minute" / "100010" / "2026-12-01.json").exists()
    assert len(sent) == 1 and "33종목 중 못 받음 1 — 100040" in sent[0]
    (theme / "2026-12-02.json").write_text("{깨짐", encoding="utf-8")
    assert M.theme_codes("2026-12-02") == [] and M.theme_codes("2026-12-03") == []
