"""lab_morning_stop — 손절·목표 선이 선언대로인가(가짜 1분봉 · 측정 전에 잠근다, 12-14)."""
import lab_morning_stop as S
import lab_trials as T


def _bars(closes: dict[int, float], n: int = 130, base: float = 100.0) -> dict[int, dict]:
    out, prev = {}, base
    for k in range(n):
        c = closes.get(k, prev)
        out[k] = {"o": prev, "h": max(prev, c), "l": min(prev, c), "c": c}
        prev = c
    return out


def test_stop_and_target_sell_next_open():
    b = _bars({10: 98.9, 11: 98.6})                                 # 시가 100 → 10분 종가 −1.1% (−1.5% 선엔 안 닿음)
    assert S.exit_lines(b, 0.010, None) == (b[11]["o"], 11, "stop")
    assert S.exit_lines(b, 0.015, None) == (b[60]["o"], 60, "time")
    b = _bars({20: 100.6, 21: 100.7})
    assert S.exit_lines(b, None, 0.005) == (b[21]["o"], 21, "target")
    assert S.exit_lines(b, None, 0.010) == (b[60]["o"], 60, "time")


def test_lines_from_entry_not_running_high_and_not_before_check_from():
    b = _bars({2: 98.0, 3: 100.0})                                  # 2분에 −2% 였다가 5분 전에 돌아옴
    assert S.exit_lines(b, 0.010, None) == (b[60]["o"], 60, "time")  # 09:05 전엔 보지 않는다
    b = _bars({10: 103.0, 11: 101.5})                               # 올랐다 내려와도 시가 기준이면 손절 아님
    assert S.exit_lines(b, 0.010, None)[2] == "time"


def test_first_hit_wins_and_intrabar_ignored():
    b = _bars({7: 100.6, 8: 98.0})
    assert S.exit_lines(b, 0.010, 0.005) == (b[8]["o"], 8, "target")
    b = _bars({})
    b[30] = {"o": 100.0, "h": 103.0, "l": 97.0, "c": 100.0}         # 봉 안에서만 튄 값은 실전이 못 본다
    assert S.exit_lines(b, 0.010, 0.005)[2] == "time"


def test_judge_rules():
    def res(stops, tgts):
        c = {}
        for n, d in {**stops, **tgts}.items():
            c[n] = {"D": d[0], "D_first": d[1], "D_second": d[2]}
        return {"cand": c}
    # 손절: 허용(−1bp) 안 가장 좁은 선 · 목표: 세 조건
    j = S.judge(res({"S10": (-0.0003, 0, 0), "S15": (-0.00005, 0, 0), "S20": (0.0, 0, 0)},
                    {"P05": (0.0002, 0.0001, 0.0003), "P10": (0.0004, 0.0005, -0.0001), "P15": (0.0001, 0.0001, 0.0001)}))
    assert j["stop"] == "S15" and j["stop_within_tol"] and j["target"] == "P05"
    # 허용 안에 든 선이 없으면 가장 넓은 S20(운용자가 선을 두기로 함) · 목표 통과 없으면 None
    j = S.judge(res({"S10": (-0.001, 0, 0), "S15": (-0.0005, 0, 0), "S20": (-0.0002, 0, 0)},
                    {"P05": (-0.0001, 0, 0), "P10": (0.0002, 0.0001, 0.0001), "P15": (-0.0002, 0, 0)}))
    assert j["stop"] == "S20" and not j["stop_within_tol"] and j["target"] is None


def test_trial_ledger_row():
    assert T.total_through(S.TRIAL_SOURCE) == T.total_through("scripts/lab_morning_exit.py") + 6
