"""모든 시험 공통 — 날짜별 비용표(`cost_table`, 12-01)를 실제 data/i3/cost_table.json 에서 떼어 놓는다.

2027-01 점검 뒤엔 실제 표가 생긴다 → 날짜가 그 뒤인 합성 자료 시험이 실제 표 값에 따라 흔들리지 않게,
기본은 '표 없음'(옛 가정). 표를 쓰는 시험은 monkeypatch 로 자기 표를 넣는다(tests/test_cost_table.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cost_table as CT  # noqa: E402


@pytest.fixture(autouse=True)
def _no_real_cost_table(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(CT, "TABLE_FILE", tmp_path_factory.getbasetemp() / "no_cost_table" / "cost_table.json")
    CT.reset()
    yield
    CT.reset()
