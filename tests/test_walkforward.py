"""워크포워드 하니스 자체의 회귀 — 2026-08-28.

이 하니스는 "측정이 조용히 틀리는 것"을 막으려고 만들었다. 그러니 하니스의 안전장치가
실제로 발동하는지를 먼저 잠가야 한다. 안전장치가 죽어 있으면 없느니만 못하다 —
통과했다는 사실이 근거로 쓰이기 때문이다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import walkforward_trend as W  # noqa: E402


class _FakeRes:
    def __init__(self, n_days, entry_dates=()):
        self.n_days = n_days
        self.entry_dates = list(entry_dates)


def _dates(*years):
    """연도별 영업일 근사 — 각 연도 250일."""
    out = []
    for y in years:
        for i in range(250):
            out.append(f"{y}-{(i // 21) + 1:02d}-{(i % 21) + 1:02d}")
    return sorted(out)


# ─── 폴드 경계 ────────────────────────────────────────────────────────────────
def test_folds_never_overlap():
    """★ 학습 종료 < 검증 시작. 겹치면 그 순간 워크포워드가 아니다."""
    folds = W._folds(_dates(2015, 2016, 2017, 2018, 2019, 2020, 2021), 4, 1)
    assert folds, "폴드가 하나도 안 만들어졌다"
    W._assert_folds(folds)                       # 예외 없이 통과해야
    for tr_lo, tr_hi, te_lo, te_hi in folds:
        assert tr_hi < te_lo


def test_assert_folds_rejects_overlap():
    """겹치는 폴드를 넣으면 반드시 실패해야 한다(안전장치 생존 확인)."""
    with pytest.raises(AssertionError, match="겹친다|경계"):
        W._assert_folds([("2015-01-01", "2019-12-31", "2019-01-01", "2019-12-31")])


def test_assert_folds_rejects_reversed():
    with pytest.raises(AssertionError):
        W._assert_folds([("2019-01-01", "2015-12-31", "2020-01-01", "2020-12-31")])


def test_folds_roll_forward_by_test_years():
    folds = W._folds(_dates(2015, 2016, 2017, 2018, 2019, 2020, 2021), 4, 1)
    tests = [f[2][:4] for f in folds]
    assert tests == sorted(tests), "검증구간이 시간순이 아니다"
    assert len(set(tests)) == len(tests), "같은 검증구간이 두 번 쓰였다"


# ─── 구간 truncation (2026-08-27 결함) ────────────────────────────────────────
def test_assert_window_catches_truncation():
    """★ `--start` 무시로 구간이 조용히 잘리던 결함의 재발 방지."""
    ds = _dates(2020, 2021)
    with pytest.raises(AssertionError, match="영업일 불일치"):
        W._assert_window(_FakeRes(120), "2020-01-01", "2021-12-31", ds, "테스트")


def test_assert_window_passes_when_exact():
    ds = _dates(2020, 2021)
    n = sum(1 for d in ds if "2020-01-01" <= d <= "2021-12-31")
    W._assert_window(_FakeRes(n), "2020-01-01", "2021-12-31", ds, "테스트")


def test_assert_window_rejects_too_short():
    ds = _dates(2020)
    with pytest.raises(AssertionError, match="너무 짧다"):
        W._assert_window(_FakeRes(10), "2020-01-01", "2020-01-10", ds, "테스트")


# ─── 학습/검증 누수 ───────────────────────────────────────────────────────────
def test_assert_no_leak_catches_out_of_window_entry():
    """★ 검증구간 밖에서 진입한 거래가 섞이면 실패해야 한다."""
    res = _FakeRes(250, ["2020-06-01", "2019-12-30"])
    with pytest.raises(AssertionError, match="구간 밖 진입"):
        W._assert_no_leak(res, "2020-01-01", "2020-12-31", "테스트")


def test_assert_no_leak_passes_when_clean():
    W._assert_no_leak(_FakeRes(250, ["2020-06-01", "2020-11-20"]),
                      "2020-01-01", "2020-12-31", "테스트")


# ─── 선택 규칙 ────────────────────────────────────────────────────────────────
def test_select_is_deterministic_and_picks_best():
    a, b, c = W.GRID[0], W.GRID[1], W.GRID[2]
    scored = [(a, {"n": 5, "mar": 0.10}), (b, {"n": 5, "mar": 0.30}), (c, {"n": 5, "mar": 0.20})]
    assert W.select(scored, "mar")[0] is b
    # 순서를 섞어도 같은 답 — 재현 가능해야 한다
    assert W.select(list(reversed(scored)), "mar")[0] is b


def test_select_breaks_ties_by_declared_order():
    """동점이면 **사전 선언 순서**(GRID)가 이긴다 — 결과가 재현 가능해야 하므로."""
    a, b = W.GRID[0], W.GRID[3]
    picked = W.select([(b, {"n": 5, "mar": 0.2}), (a, {"n": 5, "mar": 0.2})], "mar")[0]
    assert picked is a, "동점 처리에 순서 의존성이 있다 — 실행마다 답이 달라진다"


def test_select_handles_empty_and_nan():
    """거래 0건·NaN·inf 후보가 섞여도 터지지 않고 정상 후보를 고른다."""
    a, b, c = W.GRID[0], W.GRID[1], W.GRID[2]
    scored = [(a, {"n": 0}), (b, {"n": 3, "mar": float("nan")}), (c, {"n": 4, "mar": 0.05})]
    assert W.select(scored, "mar")[0] is c


def test_select_picks_least_bad_when_all_negative():
    """학습구간이 전부 손실이어도 규칙대로 고른다 — 실제 운용의 그 시점 판단과 같다."""
    a, b = W.GRID[0], W.GRID[1]
    assert W.select([(a, {"n": 5, "mar": -0.5}), (b, {"n": 5, "mar": -0.1})], "mar")[0] is b


# ─── 격자 무결성 ──────────────────────────────────────────────────────────────
def test_grid_includes_live_configuration():
    """★ 현행 라이브 구성이 후보에 없으면 '개선했다'는 주장의 기준점이 사라진다."""
    live = [c for c in W.GRID if set(c.exits) == {"partial", "trail", "ma", "hold"}]
    assert live, "현행 사다리가 후보 격자에 없다"
    assert any(c.max_pos == 5 for c in live), "현행 슬롯 수(5) 구성이 없다"


def test_grid_labels_unique():
    labels = [c.label for c in W.GRID]
    assert len(labels) == len(set(labels)), "라벨 중복 — 선택 결과 집계가 어긋난다"


def test_grid_is_small_enough():
    """후보가 많을수록 학습구간 과적합이 커진다 — 격자 크기를 의식적으로 제한한다."""
    assert len(W.GRID) <= 12, f"후보 {len(W.GRID)}개 — 격자를 늘리려면 근거를 문서에 남길 것"


def test_grid_is_frozen():
    """Candidate 가 불변이어야 실행 중 조용히 바뀌지 않는다."""
    with pytest.raises(Exception):
        W.GRID[0].max_pos = 99


# ─── 벤치마크 ────────────────────────────────────────────────────────────────
def test_benchmark_equal_weight_math():
    """동일가중 보유 수익률이 산술평균으로 계산되는지."""
    dates = ["2020-01-01", "2020-06-01", "2020-12-31"]
    bars = {
        "A": {d: {"close": v} for d, v in zip(dates, [100.0, 110.0, 120.0])},   # +20%
        "B": {d: {"close": v} for d, v in zip(dates, [50.0, 45.0, 40.0])},      # -20%
    }
    assert W._benchmark(bars, dates, "2020-01-01", "2020-12-31") == pytest.approx(0.0)


def test_benchmark_ignores_stocks_without_data():
    dates = ["2020-01-01", "2020-12-31"]
    bars = {"A": {d: {"close": v} for d, v in zip(dates, [100.0, 150.0])}, "B": {}}
    assert W._benchmark(bars, dates, "2020-01-01", "2020-12-31") == pytest.approx(50.0)


def test_benchmark_empty_window_is_zero():
    assert W._benchmark({}, ["2020-01-01"], "2021-01-01", "2021-12-31") == 0.0


# ─── 판정 기준 (2026-08-28 사용자 선언: "위험이 절반이면 채택") ────────────────
def test_criteria_are_module_constants():
    """★ 기준이 코드 상수여야 git 이력이 '사후에 안 고쳤다'는 증거가 된다."""
    assert W.MDD_RATIO == 0.5, "선언된 '위험 절반'이 바뀌었다 — 변경은 문서에 근거를 남길 것"
    assert 0 < W.MIN_WIN_YEARS <= 1


# ─── 곡선 이어붙이기 ──────────────────────────────────────────────────────────
def test_stitch_compounds_across_folds():
    """★ 폴드는 직전 폴드가 끝난 자산에서 출발해야 한다(복리)."""
    f1 = [100.0, 110.0]          # +10%
    f2 = [50.0, 60.0]            # +20% (스케일 무관)
    out = W._stitch([f1, f2])
    assert out[0] == pytest.approx(100.0)
    assert out[-1] == pytest.approx(100.0 * 1.10 * 1.20)


def test_stitch_skips_degenerate_folds():
    assert W._stitch([[100.0], [], [100.0, 120.0]])[-1] == pytest.approx(120.0)


def test_stitch_empty_is_empty():
    assert W._stitch([]) == []


def test_stitch_preserves_intra_fold_shape():
    """폴드 내부의 오르내림이 보존돼야 MDD 를 잴 수 있다."""
    out = W._stitch([[100.0, 80.0, 120.0]])
    assert out == pytest.approx([100.0, 80.0, 120.0])


# ─── MDD ─────────────────────────────────────────────────────────────────────
def test_mdd_basic():
    assert W._mdd([100.0, 150.0, 75.0, 200.0]) == pytest.approx(50.0)


def test_mdd_monotonic_rise_is_zero():
    assert W._mdd([100.0, 110.0, 120.0]) == pytest.approx(0.0)


def test_mdd_spans_fold_boundary():
    """★ 폴드 경계를 넘는 연속 하락이 하나의 큰 낙폭으로 잡혀야 한다.

    폴드별 MDD 평균을 쓰면 -20%/-20% 두 개의 작은 낙폭으로 보이지만,
    운용자가 실제로 겪는 것은 -36% 한 번이다.
    """
    f1 = [100.0, 80.0]       # 폴드1: -20%
    f2 = [100.0, 80.0]       # 폴드2: 다시 -20%
    stitched = W._stitch([f1, f2])
    assert W._mdd(stitched) == pytest.approx(36.0)   # 1 - 0.8*0.8
    assert W._mdd(f1) == pytest.approx(20.0)         # 폴드별로 보면 20% 에 불과


def test_mdd_empty_is_zero():
    assert W._mdd([]) == 0.0


# ─── CAGR ────────────────────────────────────────────────────────────────────
def test_cagr_one_year():
    assert W._cagr([100.0, 120.0], 252) == pytest.approx(20.0, abs=0.01)


def test_cagr_two_years_annualizes():
    assert W._cagr([100.0, 144.0], 504) == pytest.approx(20.0, abs=0.01)


def test_cagr_guards_bad_input():
    assert W._cagr([100.0], 252) == 0.0
    assert W._cagr([100.0, 120.0], 0) == 0.0


# ─── 벤치마크 일별 곡선 ───────────────────────────────────────────────────────
def test_benchmark_curve_is_daily_and_starts_at_100():
    dates = ["2020-01-01", "2020-06-01", "2020-12-31"]
    bars = {"A": {d: {"close": v} for d, v in zip(dates, [100.0, 120.0, 150.0])}}
    c = W._benchmark_curve(bars, dates, "2020-01-01", "2020-12-31")
    assert len(c) == 3
    assert c[0] == pytest.approx(100.0)
    assert c[-1] == pytest.approx(150.0)


def test_benchmark_curve_carries_forward_on_missing_day():
    """거래 없는 날은 직전 값을 유지 — 곡선에 구멍이 나면 MDD 가 왜곡된다."""
    dates = ["2020-01-01", "2020-06-01", "2020-12-31"]
    bars = {"A": {dates[0]: {"close": 100.0}, dates[2]: {"close": 90.0}}}
    c = W._benchmark_curve(bars, dates, "2020-01-01", "2020-12-31")
    assert len(c) == 3 and c[1] == pytest.approx(100.0)


def test_benchmark_curve_mdd_matches_underlying():
    dates = ["2020-01-01", "2020-06-01", "2020-12-31"]
    bars = {"A": {d: {"close": v} for d, v in zip(dates, [100.0, 60.0, 90.0])}}
    assert W._mdd(W._benchmark_curve(bars, dates, "2020-01-01", "2020-12-31")) == pytest.approx(40.0)


# ─── 노출 축 (2026-08-28 2차) ─────────────────────────────────────────────────
def test_exposure_is_global_not_in_grid():
    """★ 노출은 **후보 격자에 없어야** 한다.

    노출은 학습으로 찾을 전략 파라미터가 아니라 운용자의 위험 선호다. 격자에 넣으면
    폴드마다 위험 선호를 다시 고르게 되고(과적합), MAR 이 노출에 거의 불변이라
    그 선택은 사실상 난수가 된다.
    """
    exposures = {c.max_pos * c.position_pct for c in W.GRID}
    assert exposures == {100.0}, f"격자에 노출 축이 섞였다: {sorted(exposures)}"
    assert hasattr(W, "EXPOSURE"), "전역 노출 배수가 없다"


def test_exposure_default_is_full():
    assert W.EXPOSURE == 1.0


# ─── 진입 타점 A/B (2026-10-12 선언) ──────────────────────────────────────────
def test_entry_ab_baseline_is_the_live_grid():
    """★ 기준점 A 가 GRID 와 다르면 '현행보다 낫다'의 기준이 현행이 아니게 된다."""
    assert W.ENTRY_PROCEDURES[W.ENTRY_BASELINE] is W.GRID
    assert all(c.entry == "pullback" for c in W.GRID), "GRID 에 돌파가 섞였다 — 연간 재선택이 바뀐다"


def test_entry_ab_breakout_menus_change_only_the_entry():
    """돌파 메뉴는 GRID 의 청산·슬롯을 그대로 복제하고 진입만 바꿔야 한다(다른 변수 고정)."""
    for menu, mode in ((W.GRID_B20, "breakout20"), (W.GRID_B55, "breakout55")):
        assert len(menu) == len(W.GRID)
        for base, c in zip(W.GRID, menu):
            assert c.entry == mode
            assert (c.exits, c.max_pos, c.position_pct, c.exit_ma, c.hard_stop, c.max_hold) == \
                   (base.exits, base.max_pos, base.position_pct, base.exit_ma, base.hard_stop, base.max_hold)


def test_entry_ab_menu_b_is_union_and_labels_unique():
    b = W.ENTRY_PROCEDURES["B"]
    assert set(b) == set(W.GRID) | set(W.GRID_B20) | set(W.GRID_B55)
    labels = [c.label for c in b]
    assert len(labels) == len(set(labels)), "라벨 중복 — 절차별 선택 집계가 어긋난다"


def test_candidate_entry_reaches_the_simulator_config():
    """★ Candidate.entry 가 TrendConfig 까지 전달되지 않으면 '돌파' 4개 절차가 전부 눌림을 잰다."""
    assert W._cfg(W.GRID_B20[0]).entry_mode == "breakout20"
    assert W._cfg(W.GRID_B55[0]).entry_mode == "breakout55"
    assert W._cfg(W.GRID[0]).entry_mode == "pullback"


def test_select_accepts_procedure_grid():
    """B 메뉴의 후보는 GRID 에 없다 — 선택이 GRID.index 로 터지면 안 되고, 동점은 그 메뉴 순서."""
    b = W.ENTRY_PROCEDURES["B"]
    x, y = b[-1], b[0]
    assert W.select([(x, {"n": 5, "mar": 0.9}), (y, {"n": 5, "mar": 0.1})], "mar", b)[0] is x
    assert W.select([(x, {"n": 5, "mar": 0.5}), (y, {"n": 5, "mar": 0.5})], "mar", b)[0] is y


def test_entry_ab_criteria_are_declared_constants():
    """★ 측정 전 선언값 — 바뀌면 git 이력에 남는다."""
    assert (W.ENTRY_MAR_MARGIN, W.ENTRY_MDD_SLACK_PP, W.ENTRY_MIN_FOLD_WIN_RATIO) == (0.10, 3.0, 0.60)


_BENCH = {"mdd": 45.0, "mar": 0.58}
_BASE = {"mdd": 18.0, "mar": 0.96, "wins": 7}
_BASE_FOLDS = [10.0, 20.0, -5.0, 30.0, 15.0, 5.0, 25.0, 12.0]


def _good_challenger():
    return {"mdd": 19.0, "mar": 1.10, "wins": 7}, [f + 2.0 for f in _BASE_FOLDS]


def test_judge_entry_passes_a_clear_improvement():
    chal, folds = _good_challenger()
    rows = W.judge_entry(_BASE, chal, _BENCH, _BASE_FOLDS, folds)
    assert all(ok for _, ok, _ in rows), rows


@pytest.mark.parametrize("breaker, failed", [
    (lambda c, f: (dict(c, mar=1.05), f), "② MAR 개선"),              # 개선 폭 0.09 < 0.10
    (lambda c, f: (dict(c, mdd=21.5), f), "③ MDD 상한"),              # 18 + 3 초과
    (lambda c, f: (c, [b + (2.0 if i < 4 else -1.0) for i, b in enumerate(_BASE_FOLDS)]), "④ 폴드 우위"),
    (lambda c, f: (dict(c, mdd=23.0, mar=1.10), f), "① 절대 기준"),   # 벤치 MDD 절반(22.5) 초과
    (lambda c, f: (dict(c, wins=4), f), "① 절대 기준"),               # 플러스 4/8 < 60%
])
def test_judge_entry_each_criterion_actually_fails(breaker, failed):
    """★ 규칙 3 — 기준을 하나씩 **일부러 깨뜨려** 그 기준이 실제로 떨어지는지 확인한다."""
    chal, folds = breaker(*_good_challenger())
    rows = {name: ok for name, ok, _ in W.judge_entry(_BASE, chal, _BENCH, _BASE_FOLDS, folds)}
    assert rows[failed] is False, rows


def test_judge_entry_fold_win_requires_strictly_better():
    """A 와 같은 수익인 폴드는 '나은 폴드'가 아니다."""
    chal, _ = _good_challenger()
    rows = {n: ok for n, ok, _ in W.judge_entry(_BASE, chal, _BENCH, _BASE_FOLDS, list(_BASE_FOLDS))}
    assert rows["④ 폴드 우위"] is False


def test_judge_entry_rejects_mismatched_folds():
    chal, folds = _good_challenger()
    with pytest.raises(ValueError):
        W.judge_entry(_BASE, chal, _BENCH, _BASE_FOLDS, folds[:-1])


def test_curve_stats_matches_summary_math():
    """_entry_ab 의 지표가 기존 _summary 와 같은 공식이어야 A 가 독립 실행과 같은 숫자가 된다."""
    curve = [100.0, 150.0, 75.0, 200.0]
    s = W._curve_stats(curve, 504)
    assert s["mdd"] == pytest.approx(W._mdd(curve))
    assert s["cagr"] == pytest.approx(W._cagr(curve, 504))
    assert s["mar"] == pytest.approx(s["cagr"] / s["mdd"])
    assert s["total"] == pytest.approx(100.0)


# ─── 하니스 기본값이 안전한 쪽인가 (2026-08-28 리팩터) ────────────────────────
def test_pit_universe_is_default_on():
    """★ 생존편향은 +0.4~0.6%p 로 **측정된** 값이다. 기본이 편향된 쪽이면 안 된다."""
    import backtest_trend as BT
    assert BT.V_PIT_UNIVERSE is True, "무플래그 백테스트가 생존편향 포함 유니버스로 돈다"


def test_backtest_equity_default_warns():
    """★ 조용한 1억 기본값 금지 — 계좌 크기가 결과를 바꾼다(정수 주식수 제약)."""
    import backtest_trend_portfolio as P
    if P.BT_EQUITY_IS_DEFAULT:
        assert P.warn_if_default_equity(), "예탁금 미지정인데 경고 문구가 비어 있다"
    else:
        assert P.warn_if_default_equity() == ""


def test_all_cli_help_strings_are_formattable():
    """argparse 는 help 를 %% 포맷한다 — `%` 하나면 --help 전체가 터진다.

    2026-08-28: 세 개의 help 에 이스케이프가 빠져 `--help` 가 항상 예외였다.
    """
    import subprocess
    import sys as _s
    for script in ("backtest_trend.py", "backtest_trend_portfolio.py",
                   "walkforward_trend.py", "trend_paper.py"):
        r = subprocess.run([_s.executable, str(_ROOT / "scripts" / script), "--help"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        assert r.returncode == 0, f"{script} --help 실패:\n{r.stderr[-400:]}"
