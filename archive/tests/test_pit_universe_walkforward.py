"""시점별(PIT) 유니버스 — 워크포워드 배선·판정 (2026-10-21).

[보관 2026-11-30] tests/test_pit_universe.py 의 워크포워드(`walkforward_trend`) 부분 — 그 스크립트와 함께 archive/ 로 옮겼다.
남는 쪽(포트폴리오 하니스 `backtest_trend_portfolio`·`backtest_dynamic` 의 PIT 시험)은 tests/test_pit_universe.py 에 그대로.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import backtest_trend_portfolio as P  # noqa: E402
import walkforward_trend as W  # noqa: E402
from backtest_walkforward import Costs  # noqa: E402


# ─── 워크포워드 배선·판정 ──────────────────────────────────────────────────────
def test_walkforward_defaults_to_pit():
    """★ 기본이 소급(생존편향)이면 안 된다 — 10-21 에 스냅샷 하나로 MAR 0.30 이 움직였다."""
    assert W.PIT_POOL == 350
    assert (W.PIT_ROBUST_MAR_TOL, W.PIT_ROBUST_MDD_TOL_PP) == (0.10, 2.0)   # 측정 전 선언값


def test_run_passes_pit_settings_to_simulator(monkeypatch):
    """★ 설정이 simulate 까지 안 가면 '시점별 검증'이 실제론 소급 검증이다."""
    seen = {}

    class _R:
        n_days = 1

    def fake_sim(*a, **kw):
        seen.update(kw)
        return _R()
    monkeypatch.setattr(P, "simulate", fake_sim)
    monkeypatch.setattr(P, "pmetrics", lambda res, n: {})
    monkeypatch.setattr(W, "SNAPSHOT", "20261021")
    W._run(W.GRID[0], "2020-01-01", "2020-12-31", Costs(0, 0, 0), {})
    assert seen["pit_pool"] == 350 and seen["snapshot"] == "20261021"


def test_benchmark_curve_respects_codes():
    ds = ["2020-01-01", "2020-12-31"]
    bars = {"A": {d: {"close": v} for d, v in zip(ds, [100.0, 150.0])},
            "B": {d: {"close": v} for d, v in zip(ds, [100.0, 50.0])}}
    assert W._benchmark_curve(bars, ds, ds[0], ds[1])[-1] == pytest.approx(100.0)
    assert W._benchmark_curve(bars, ds, ds[0], ds[1], frozenset({"A"}))[-1] == pytest.approx(150.0)


def test_bench_codes_are_first_day_top(monkeypatch):
    """시점별 벤치마크 = 검증구간 **첫날**의 상위 TOP_N(그날 살 수 있던 것)."""
    ds = ["2020-01-02", "2020-06-01"]
    bars = {"A": {ds[0]: {"close": 100.0}, ds[1]: {"close": 1.0}},
            "B": {ds[0]: {"close": 1.0}, ds[1]: {"close": 100.0}}}
    monkeypatch.setattr(W, "TOP_N", 1)
    monkeypatch.setattr(W, "SNAPSHOT", "t")
    P._SHARES[W._load_key()] = {"A": 1, "B": 1}
    assert W._bench_codes(bars, ds, "2020-01-01", "2020-12-31") == {"A"}


def test_benchmark_is_kodex200_buy_and_hold(monkeypatch):
    """★ 10-21 결정 — 벤치마크는 실제로 살 수 있는 KODEX200. 구 동일가중은 너무 쉬웠다."""
    import strategy_lab as L
    assert W.BENCHMARK == "kodex200"
    ds = ["2020-01-02", "2020-01-03", "2020-01-06"]
    monkeypatch.setattr(L, "load_bars", lambda code, s, e: {
        "2020-01-03": {"open": 100.0, "close": 100.0}, "2020-01-06": {"open": 100.0, "close": 130.0}})
    c = W._bench_curve({}, ds, ds[0], ds[-1])
    assert len(c) == len(ds), "전략 곡선과 길이가 다르면 MDD·연도 비교가 어긋난다"
    assert c[-1] == pytest.approx(130.0)


def test_ew_benchmark_still_available(monkeypatch):
    ds = ["2020-01-02", "2020-12-31"]
    bars = {"A": {d: {"close": v} for d, v in zip(ds, [100.0, 150.0])}}
    monkeypatch.setattr(W, "BENCHMARK", "ew")
    monkeypatch.setattr(W, "PIT_POOL", 0)
    assert W._bench_curve(bars, ds, ds[0], ds[1])[-1] == pytest.approx(150.0)


def _res(mar, mdd, ok=True):
    return {"s": {"mar": mar, "mdd": mdd}, "pass": ok}


def test_judge_robust_passes_small_difference():
    assert all(ok for _, ok, _ in W.judge_robust(_res(0.80, 20.0), _res(0.75, 21.5)))


@pytest.mark.parametrize("b, failed", [
    (_res(0.65, 20.0), "MAR 차이"),     # 0.15 > 0.10 — 10-21 소급 하니스는 0.30 이었다
    (_res(0.80, 22.5), "MDD 차이"),     # 2.5%p > 2.0
])
def test_judge_robust_each_criterion_fails(b, failed):
    """★ 규칙 3 — 허용폭을 일부러 넘겨 그 기준이 실제로 떨어지는지."""
    rows = {n: ok for n, ok, _ in W.judge_robust(_res(0.80, 20.0), b)}
    assert rows[failed] is False


@pytest.mark.parametrize("robust, current, expected", [
    (True, True, "CONTINUE"),
    (True, False, "HALT"),
    (False, True, "HALT"),     # ★ 하니스가 흔들리면 결과가 좋아도 근거가 없다
    (False, False, "HALT"),
])
def test_decide(robust, current, expected):
    assert W.decide(robust, current) == expected
