"""12세대 폭 추력 재진입 — 선언한 정의가 코드와 같은가(합성 자료만 — 실제 폭 자료로 신호를 계산하지 않는다, 측정 전)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_challengers as CH  # noqa: E402
import lab_gen12 as G  # noqa: E402
import lab_holdout as H  # noqa: E402
import market_breadth as MB  # noqa: E402

DAYS = [f"D{k:04d}" for k in range(40)]


def _ratio(gap: str | None = None) -> dict[str, float]:
    """앞 15일 30% · 그 뒤 95% — 이동평균은 k=19 에 처음 61.5% 를 넘는다(0.3 + 0.065 × 5 = 0.625)."""
    r = {d: (0.30 if k < 15 else 0.95) for k, d in enumerate(DAYS)}
    if gap:
        del r[gap]
    return r


def test_declared_numbers_are_zweig_original():
    assert (G.ZBT_N, G.ZBT_SPAN, G.ZBT_LOW, G.ZBT_HIGH) == (10, 10, 0.40, 0.615)
    assert G.HOLD == 20 and G.LAG == 0 and G.GAP_MAX == 0
    assert G.E12_BULL_GAIN_PP == 1.0 and G.E12_FAIL_TOL == 1 and G.FAIL_DAYS == 60
    assert G.E12_END < "2026-01-01" and G.REGISTER_ON == "2027-01-04"


def test_thrust_days_follow_the_declaration():
    # 이동평균 < 40% 인 마지막 날 k=15(0.365) → 앞 10일 안에 그날이 드는 k=19..25 가 추력 날
    assert G.thrust_days(_ratio(), DAYS) == DAYS[19:26]
    assert G.events(DAYS[19:26], DAYS) == [DAYS[19]]


def test_a_missing_day_in_any_window_means_no_thrust():
    # D0012 가 빠지면 k=12..21 이동평균이 없고, 그 뒤 날들의 앞 10일 창에 빈 값이 든다 → 추력 없음(조용히 만들지 않는다)
    assert G.thrust_days(_ratio(gap="D0012"), DAYS) == []
    assert G.breadth_gaps(_ratio(gap="D0012"), DAYS, "D0000", "D0039") == ["D0012"]


def test_confirm_window_is_hold_days_including_the_thrust_day():
    assert G.confirm_days([DAYS[2]], DAYS, hold=3) == {DAYS[2]: True, DAYS[3]: True, DAYS[4]: True}
    assert G.confirm_days([DAYS[38]], DAYS, hold=5) == {DAYS[38]: True, DAYS[39]: True}


def test_ratio_reader_takes_market_breadth_writer_output(tmp_path):
    out = tmp_path / "kospi.csv"
    MB._save({"2020-03-24": {"n": 900, "up": 866, "down": 33, "flat": 1},
              "2020-03-25": {"n": 900, "up": 0, "down": 0, "flat": 900}}, out)
    r = G.load_ratios(out)
    assert r == {"2020-03-24": 866 / 899}                  # 보합 제외 · 상승+하락 0 인 날은 없는 날


def _downtrend_with_bounce() -> dict[str, dict]:
    """200 → 100 으로 150일 내리고 10일 반등 — 반등 끝은 20일 고점이지만 120일선 아래."""
    closes = [200 - 100 * k / 149 for k in range(150)] + [100 + 1.5 * j for j in range(1, 11)]
    return {f"X{k:04d}": {"close": c} for k, c in enumerate(closes)}


def _weights(bars: dict, **kw) -> list[float]:
    m, lb = H.I3_DEFAULT
    t = CH.i3x(bars, bars, "A", None, m, lb, **kw)
    w, out = 0.0, []
    for i, d in enumerate(sorted(bars)):
        r = t(i, d, 1.0)
        if r is not None:
            w = r.get("A", 0.0)
        out.append(w)
    return out


def test_breadth_confirm_lets_reentry_through_below_the_120_day_line():
    bars = _downtrend_with_bounce()
    plain = _weights(bars)
    assert plain[0] > 0 and plain[-1] == 0.0                      # I3: 120일선 아래라 다시 안 들어간다
    assert _weights(bars, reentry_breadth={}) == plain            # 확인 없는 날은 I3 그대로
    conf = {d: True for d in sorted(bars)[150:]}
    w = _weights(bars, reentry_breadth=conf)
    assert w[:150] == plain[:150] and w[-1] > 0                   # 추력 확인 + 20일 고점 → 재진입
