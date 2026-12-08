"""실험 몫 장부 읽기 — I3 자산에서 실험 몫 현금을 빼기 위한 최소 모듈 (2026-12-08).

12-07 운용자 결정(공격형 트랙 11-10 '실계좌 투입 안 함'을 뒤집음 — "계획만 3달 6달 걸리는 거는 아니라고 생각해"):
계좌의 10% 를 **실험 몫**으로 떼어 공격형 리그 멤버 하나(1호 LLM-N2)를 실제로 따라 한다. 실행은 `exp_live.py`.

I3 자산 = 추정예탁자산 − I3 밖 보유(SK이노베이션 · 실험 몫 ETF) − **실험 몫 현금(이 장부의 cash)**.
실험 몫 ETF(CODES)는 I3 밖 보유라 저절로 빠지지만, 정수 주식 뒤 남는 현금·갈아탈 때의 현금·멈춘 뒤 현금은 계좌 현금에
섞인다. 이걸 안 빼면 I3 가 실험 몫 돈으로 KODEX200 을 사고, 낙폭 예산이 실험 몫 손익을 I3 의 것으로 본다.

i3_live 가 이 파일만 import 한다(exp_live 는 i3_live 를 import — 순환을 피한다).
"""
from __future__ import annotations

import json
from pathlib import Path

import atomic_io as AIO

_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = _ROOT / "data" / "exp"
STATE_FILE = DATA_DIR / "state.json"
# 실험 몫 전용 종목 — I3(069500 · 488770)와 계좌에서 섞이지 않는다. 롱은 그림자(069500)와 같은 지수의 TIGER 200.
LONG = "102110"       # TIGER 200
INV = "114800"        # KODEX 인버스(그림자와 같은 종목)
CODES = (LONG, INV)


def load(path: Path = STATE_FILE) -> dict:
    """장부. 없으면 {}(실험 몫 없음). .bak 만 있거나 깨졌으면 예외 — 0 으로 믿지 않는다(I3 판단·매매가 멈춘다)."""
    path = Path(path)
    if not path.exists():
        if AIO.bak_of(path).exists():
            raise FileNotFoundError(f"{path.name} 없음 · {AIO.bak_of(path).name} 있음 — 실험 몫 현금을 0 으로 믿지 않는다"
                                    f"(.bak 확인 뒤 복구)")
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict):
        raise ValueError(f"{path} 형식 오류")
    return d


def reserved_cash(path: Path = STATE_FILE) -> float:
    """I3 자산에서 뺄 실험 몫 현금(원). 실험 몫이 없으면 0. 체결가 추정이 섞이면 수십 원 음수일 수 있어 그대로 돌려준다."""
    return float(load(path).get("cash", 0.0))
