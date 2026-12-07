"""계열 혼합 MIX-F — 선언한 섞는 규칙이 코드와 같은가(합성 곡선만)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import i3_shadow as S  # noqa: E402
import lab_mix as X  # noqa: E402


def test_weights_equal_per_family_then_per_member_and_champion_joins_its_lineage():
    w = X.target_weights({"I3": "I3", "I1a": "I3 계보", "MA60": "지수 추세", "RSI2": "단기 역추세", "볼린저": "단기 역추세"})
    assert abs(sum(w.values()) - 1) < 1e-12
    assert abs(w["I3"] - 1 / 3 / 2) < 1e-12 and abs(w["I1a"] - 1 / 3 / 2) < 1e-12    # I3 는 I3 계보로 합쳐 3계열
    assert abs(w["MA60"] - 1 / 3) < 1e-12 and abs(w["RSI2"] - 1 / 6) < 1e-12


def test_real_league_has_15_families_today():
    fam = {m.name: m.family for m in S.MEMBERS if m.name not in S.OPERATOR_RETIRED and m.name != S.MIX}
    assert len({X.family_of(f) for f in fam.values()}) == 15


def test_curve_drifts_within_month_and_rebalances_on_new_month_with_cost():
    days = ["2027-01-04", "2027-01-05", "2027-02-01"]
    navs = {"A": {"2027-01-04": 100.0, "2027-01-05": 200.0, "2027-02-01": 200.0},
            "B": {"2027-01-04": 100.0, "2027-01-05": 100.0, "2027-02-01": 100.0}}
    fam = {"A": "가", "B": "나"}
    got = X.mix_curve(navs, fam, days, 1000.0, cost_fn=lambda d: 0.01)
    assert got[0][1] == 1000.0                                   # 첫 배분 비용 없음
    assert abs(got[1][1] - 1500.0) < 1e-9                        # A 두 배 → 500×2 + 500
    assert abs(got[1][2]["A"] - 2 / 3) < 1e-12                   # 달 안에선 흐른다
    # 2월 첫날: 1000 ↔ 500 → 750·750 로, 옮긴 금액 250 × 1% = 2.5
    assert abs(got[2][1] - 1497.5) < 1e-9 and abs(got[2][2]["A"] - 0.5) < 1e-12


def test_missing_value_holds_last_and_retired_member_drops_out_next_month():
    days = ["2027-01-04", "2027-01-05", "2027-02-01"]
    navs = {"A": {"2027-01-04": 100.0, "2027-02-01": 110.0},          # 01-05 값 없음 → 마지막 값
            "B": {"2027-01-04": 100.0, "2027-01-05": 120.0, "2027-02-01": 120.0}}
    got = X.mix_curve(navs, {"A": "가", "B": "나"}, days, 1000.0,
                      active=lambda m, d: not (m == "B" and d >= "2027-01-20"))
    assert abs(got[1][1] - (500 + 600)) < 1e-9
    assert set(got[2][2]) == {"A"} and abs(got[2][1] - (550 + 600)) < 1e-9   # B 탈락 → 2월부터 A 만


# ── 리그 연결(12-07) — 실제 writer(i3_shadow.append_history) → reader(mix_result) ───────────────────────────
_SMALL = ("I3", "MA60", "듀얼모멘텀", "RSI2", "볼린저", "MIX-F")      # 4계열: I3 계보 · 지수 추세 · 모멘텀 · 단기 역추세(2명)


def _members():
    return tuple(m for m in S.MEMBERS if m.name in _SMALL)


def _row(day, vals, ws=None):
    row = {"date": day}
    for n, v in vals.items():
        row[f"{S.slug(n)}_nav"] = v
        row[f"{S.slug(n)}_w"] = "" if (ws or {}).get(n) is None else ws[n]
    return row


def _day(path, day, vals, status=None, ws=None):
    """그날 리그처럼: 오늘 행으로 MIX-F 를 계산하고, MIX-F 값을 붙여 기록 파일에 쓴다."""
    row = _row(day, vals, ws)
    r = S.mix_result(row, status or {}, day, path, _members())
    row[f"{S.slug(S.MIX)}_nav"] = r["curve"][-1][1]
    S.append_history(row, path)
    return r


def test_mix_member_is_registered_forward_only_and_never_runs_alone():
    m = next(x for x in S.MEMBERS if x.name == S.MIX)
    assert S.MIX == X.NAME == "MIX-F" and m.registered == X.REGISTER_ON == "2027-01-04" and m.codes == ()
    assert S.DISPLAY[S.MIX] == "계열 혼합(MIX-F)"
    assert S.pending(m, "2026-12-31") and not S.pending(m, "2027-01-04")
    assert not any(S.pending(x, "2026-10-22") for x in S.MEMBERS if x.name != S.MIX)   # 다른 멤버는 그대로
    assert S.run_league({}, "2026-10-22", 1.0, "2027-01-04", (m,)) == {}             # 리그 실행기는 건너뛴다
    try:
        m.run({}, "2026-10-22", 1.0, "2027-01-04")
        raise AssertionError("혼자 돌면 안 된다")
    except RuntimeError:
        pass
    assert sum(1 for x in S.MEMBERS if x.registered[:7] == "2027-01") == 1             # 1월 신규 3 중 1


def test_mix_starts_at_champion_value_drifts_and_does_not_rewrite_the_past(tmp_path, monkeypatch):
    """★ 출발 = 등록일 챔피언 자산 · 달 안엔 흐름 · 다음 날 다시 계산해도 지난 값 그대로 · 같은 날 재실행은 그날만 바뀐다."""
    monkeypatch.setattr(S.L, "side_cost", lambda taxed, sell, day=None, *a, **k: 0.001)
    p = tmp_path / "h.csv"
    S.append_history(_row("2027-01-02", {"I3": 90, "MA60": 50}), p)                 # 등록 전 행은 안 쓴다
    flat = {"I3": 100, "MA60": 100, "듀얼모멘텀": 100, "RSI2": 100, "볼린저": 100}
    r1 = _day(p, "2027-01-04", flat)
    assert r1["curve"] == [("2027-01-04", 100)] and r1["trade_days"] == ["2027-01-04"]
    r2 = S.mix_result(_row("2027-01-05", dict(flat, MA60=110)), {}, "2027-01-05", p, _members())
    assert r2["curve"][0] == r1["curve"][0] and r2["nav_hist"]["2027-01-05"] == 102.5      # 1/4 × 10%
    r2b = _day(p, "2027-01-05", dict(flat, MA60=120))                                    # 같은 날 다시(값이 바뀌어도)
    assert r2b["curve"][0] == r1["curve"][0] and r2b["nav_hist"]["2027-01-05"] == 105.0
    r2x = S.mix_result(_row("2027-01-05", {k: v for k, v in flat.items() if k != "MA60"}), {}, "2027-01-05", p, _members())
    assert r2x["nav_hist"]["2027-01-05"] == 100.0       # 재실행에서 MA60 칸이 비면 옛 같은 날 행(120)이 아니라 전날 값
    r2c = _day(p, "2027-01-05", dict(flat, MA60=110))
    assert r2c["nav_hist"]["2027-01-05"] == 102.5 and [d for d, _ in r2c["curve"]] == ["2027-01-04", "2027-01-05"]
    # 2월 첫 실행 — 재조정: 25·27.5·25·12.5·12.5 → 25.625·25.625·25.625·12.8125·12.8125, 옮긴 금액 1.875 × (매수+매도 0.2%)
    r3 = _day(p, "2027-02-01", dict(flat, MA60=110))
    assert abs(r3["nav_hist"]["2027-02-01"] - (102.5 - 1.875 * 0.002)) < 1e-9
    assert r3["trade_days"] == ["2027-01-04", "2027-02-01"]
    assert r3["nav_hist"]["2027-01-05"] == r2c["nav_hist"]["2027-01-05"]                 # 지난 값 불변


def test_mix_empty_cell_holds_last_value_and_risk_weight_skips_unknown(tmp_path):
    p = tmp_path / "h.csv"
    flat = {"I3": 100, "MA60": 100, "듀얼모멘텀": 100, "RSI2": 100, "볼린저": 100}
    ws = {"I3": 0.0, "MA60": 1.0, "듀얼모멘텀": 1.0, "RSI2": None, "볼린저": 0.0}       # RSI2 비중 모름
    _day(p, "2027-01-04", flat, ws=ws)
    gap = {"I3": 100, "MA60": 100, "RSI2": 100, "볼린저": 100}                           # 듀얼모멘텀 칸 비었다(오류·시차)
    r = _day(p, "2027-01-05", gap, ws=ws)
    assert r["nav_hist"]["2027-01-05"] == 100.0                                           # 마지막 값 그대로(수익 0)
    # 아는 멤버 비중 0.25+0.25+0.25+0.125 = 0.875 중 위험 0.5 → 0.5/0.875
    assert abs(r["w_hist"]["2027-01-05"] - 0.5 / 0.875) < 1e-12 and r["w"] == r["w_hist"]["2027-01-05"]


def test_retired_members_give_the_same_answer_the_next_day(tmp_path, monkeypatch):
    """★ 탈락한 날의 재조정 — 규칙 탈락(govern)은 그날 돌고 나서 정해지므로 그날 대상(다음 날 다시 계산해도 같은 답),
    운용자 결정 탈락('decided')은 그날 돌지 않으므로 그날부터 빠진다. 빠진 멤버 몫은 다음 재조정까지 마지막 값."""
    monkeypatch.setattr(S.L, "side_cost", lambda taxed, sell, day=None, *a, **k: 0.001)
    p = tmp_path / "h.csv"
    flat = {"I3": 100, "MA60": 100, "듀얼모멘텀": 100, "RSI2": 100, "볼린저": 100}
    _day(p, "2027-01-04", flat)
    _day(p, "2027-01-29", dict(flat, MA60=120))                                           # 105 = 25·30·25·12.5·12.5
    feb = {"I3": 100, "MA60": 120, "듀얼모멘텀": 100, "RSI2": 100}                          # 볼린저는 운용자 결정으로 안 돌았다
    op = {"retired": {"볼린저": {"date": "2027-02-01", "decided": "2027-01-29", "reason": "시험"}}}
    live = _day(p, "2027-02-01", feb, status=op)                                          # 그날 MA60 은 아직 탈락 전
    # 4계열 1/4 씩(단기 역추세는 RSI2 혼자): 25·30·25·12.5·12.5(볼린저) → 26.25 × 4, 옮긴 금액 (1.25+3.75+1.25+13.75+12.5)/2
    moved = (1.25 + 3.75 + 1.25 + 13.75 + 12.5) / 2
    assert abs(live["nav_hist"]["2027-02-01"] - (105 - moved * 0.002)) < 1e-9
    both = {"retired": dict(op["retired"], MA60={"date": "2027-02-01", "reason": "위험: 시험"})}   # govern 이 그날 뺌
    nxt = S.mix_result(_row("2027-02-02", {"I3": 100, "듀얼모멘텀": 100, "RSI2": 110}), both, "2027-02-02", p,
                       _members())
    t = live["nav_hist"]["2027-02-01"]
    assert nxt["nav_hist"]["2027-02-01"] == t                                            # 다음 날도 같은 답
    assert abs(nxt["nav_hist"]["2027-02-02"] - t * 1.025) < 1e-9     # RSI2 몫 1/4 × 10% · MA60 몫은 마지막 값 그대로
