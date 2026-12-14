"""lab_morning_exit — 출구 계산이 선언대로인가(가짜 1분봉 · 측정 전에 잠근다, 12-14)."""
import json
from datetime import time as dtime

import lab_morning_exit as X


def _bars(closes: dict[int, float], n: int = 130, base: float = 100.0) -> dict[int, dict]:
    """개장 뒤 분 → 봉. closes 에 없는 분은 직전 값 그대로, 시가 = 직전 종가(0 분은 base)."""
    out, prev = {}, base
    for k in range(n):
        c = closes.get(k, prev)
        out[k] = {"o": prev, "h": max(prev, c), "l": min(prev, c), "c": c}
        prev = c
    return out


def test_rising_never_triggers():
    b = _bars({k: 100 + k * 0.01 for k in range(130)})
    assert X.exit_trail(b, 0.003, 5, 60) == X.exit_base(b) == (b[60]["o"], 60)
    assert X.exit_trail(b, 0.003, 59, 120) == (b[120]["o"], 120)


def test_trail_sells_next_bar_open_after_close_below():
    closes = {k: 100.0 for k in range(10)}
    closes.update({10: 101.0, 11: 100.6, 12: 100.5})        # 101 → 100.6 = −0.396%
    b = _bars(closes)
    assert X.exit_trail(b, 0.003, 5, 60) == (b[12]["o"], 12)
    assert X.exit_trail(b, 0.005, 5, 60) == (b[60]["o"], 60)  # 0.5% 까지는 안 내려왔다


def test_no_sale_before_check_from():
    b = _bars({2: 99.0})                                       # 들어간 값 100 → 2분에 −1%
    assert X.exit_trail(b, 0.005, 5, 60) == (b[6]["o"], 6)     # 5분 봉 종가에서 처음 보고 6분 시가
    assert X.exit_trail(b, 0.005, 59, 120) == (b[60]["o"], 60)  # L: 10시에 이미 내려와 있으면 10시(BASE 와 같다)


def test_high_uses_closes_not_bar_highs():
    b = _bars({})
    b[20] = {"o": 100.0, "h": 105.0, "l": 100.0, "c": 100.0}  # 봉 안에서만 튄 고가는 실전이 못 본다
    assert X.exit_trail(b, 0.003, 5, 60) == (b[60]["o"], 60)


def test_missing_next_bar_uses_following_and_gap_limit(tmp_path, monkeypatch):
    closes = {k: 100.0 for k in range(10)}
    closes[10] = 99.0
    b = _bars(closes)
    del b[11]
    assert X.exit_trail(b, 0.005, 5, 60) == (b[12]["o"], 12)
    # day_bars: 개장 봉이 없거나 개장+120 근처 봉이 없으면 표본에서 뺀다
    monkeypatch.setattr(X, "MINUTE_DIR", tmp_path)
    (tmp_path / "069500").mkdir()
    rows = [{"t": f"{9 + (k // 60):02d}{k % 60:02d}", "o": 1, "h": 1, "l": 1, "c": 1} for k in range(0, 130)]
    (tmp_path / "069500" / "2026-11-02.json").write_text(json.dumps(rows), encoding="utf-8")
    assert X.day_bars("069500", "2026-11-02", dtime(9, 0)) is not None
    (tmp_path / "069500" / "2026-11-03.json").write_text(json.dumps(rows[1:]), encoding="utf-8")
    assert X.day_bars("069500", "2026-11-03", dtime(9, 0)) is None
    (tmp_path / "069500" / "2026-11-04.json").write_text(json.dumps(rows[:100]), encoding="utf-8")
    assert X.day_bars("069500", "2026-11-04", dtime(9, 0)) is None
    # 수능처럼 10:00 개장이면 10:00 봉이 0분
    assert X.day_bars("069500", "2026-11-02", dtime(10, 0)) is None   # 10:00+120 = 12:00 봉 없음
