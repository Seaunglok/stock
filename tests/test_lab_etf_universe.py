"""단타 대상 ETF 거르기(lab_etf_universe, 12-01 선언) — 상수 · 종류 판별 · 기준 종목과만 묶기(사슬 안 번짐) · 대표 고르기."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_etf_universe as U  # noqa: E402
import lab_trials as T  # noqa: E402


def test_declaration():
    assert (U.MIN_VALUE_EOK, U.LIQ_DAYS, U.CORR_DAYS, U.MIN_CORR_DAYS, U.DUP_CORR) == (100.0, 20, 120, 60, 0.95)
    assert set(U.CATS_IN) == {1, 2, 3, 4, 5} and set(U.CATS_OUT) == {6, 7}
    assert not [r for r in T.TRIALS if r[3] == "scripts/lab_etf_universe.py"]      # 수익을 보지 않는다 — 시험 장부 밖


def test_kind():
    assert U.kind("KODEX 200") == "long"
    assert U.kind("KODEX 레버리지") == "lev" and U.kind("TIGER 반도체TOP10레버리지") == "lev"
    assert U.kind("KODEX 인버스") == "inv" and U.kind("KODEX 200선물인버스2X") == "inv"


def test_group_compares_with_anchor_only():
    """A~B 0.96 · B~C 0.96 · A~C 0.90 — 사슬이면 셋이 한 묶음이 되지만 기준(A)과만 비교하므로 C 는 따로."""
    c = {frozenset("AB"): 0.96, frozenset("BC"): 0.96, frozenset("AC"): 0.90, frozenset("AD"): -0.99,
         frozenset("BD"): -0.95, frozenset("CD"): -0.9}
    corr = lambda a, b: c.get(frozenset((a, b)))  # noqa: E731
    assert U.group(list("ABCD"), corr) == [["A", "B", "D"], ["C"]]                  # 인버스(D)는 |상관|으로 같은 묶음
    assert U.group(list("AB"), lambda a, b: None) == [["A"], ["B"]]                 # 겹치는 날 부족 → 따로


def test_pick():
    mem = [{"code": "1", "name": "KODEX 200선물인버스2X", "kind": "inv", "value_eok": 900.0},
           {"code": "2", "name": "KODEX 인버스", "kind": "inv", "value_eok": 300.0},
           {"code": "3", "name": "KODEX 레버리지", "kind": "lev", "value_eok": 800.0},
           {"code": "4", "name": "TIGER 200", "kind": "long", "value_eok": 200.0},
           {"code": "5", "name": "KODEX 200", "kind": "long", "value_eok": 700.0}]
    p = U.pick(mem)
    assert p["long"]["code"] == "5" and p["inv"]["code"] == "2" and p["lev"]["code"] == "3"   # 인버스는 1배 우선
    assert U.pick(mem[:1])["inv"]["code"] == "1" and U.pick(mem[:1])["long"] is None
