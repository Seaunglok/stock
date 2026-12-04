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
    fam = {m.name: m.family for m in S.MEMBERS if m.name not in S.OPERATOR_RETIRED}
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
