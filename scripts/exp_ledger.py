"""실험 몫 장부 읽기 — I3 자산에서 실험 몫 현금을 빼기 위한 최소 모듈 (2026-12-08).

12-07 운용자 결정(공격형 트랙 11-10 '실계좌 투입 안 함'을 뒤집음 — "계획만 3달 6달 걸리는 거는 아니라고 생각해"):
계좌의 10% 를 **실험 몫**으로 떼어 실제로 굴린다. 12-08 저녁 운용자 "단타이기 때문에 하루를 넘으면 안돼" → 종가매매
(장중 Claude 판단 → 종가 동시호가 매수 → 다음 날 시가 동시호가 매도). 실행은 `exp_live.py`.

I3 자산 = 추정예탁자산 − I3 밖 보유(SK이노베이션 · 실험 몫 ETF) − **실험 몫 현금(이 장부의 cash)**.
실험 몫 ETF(CODES)는 I3 밖 보유라 저절로 빠지지만, 낮 동안의 현금(아침에 팔고 종가에 사기 전)·정수 주식 뒤 남는 현금·
멈춘 뒤 현금은 계좌 현금에 섞인다. 이걸 안 빼면 I3 가 실험 몫 돈으로 KODEX200 을 사고, 낙폭 예산이 실험 몫 손익을
I3 의 것으로 본다.

**정산 전(unsettled)** — 실험 몫이 주문을 낸 뒤 체결을 장부에 옮기기 전. 그사이 계좌(보유·현금)와 장부 현금이 어긋나
I3 가 실험 몫 돈을 제 손익·입출금으로 볼 수 있다 → 예외(I3 가 멈춘다, 0 으로 믿지 않는 규칙과 같은 길).
예외 하나: **오늘 아침 매도(open_sell)는 I3 매매 단계가 읽어도 된다** — 시가 동시호가 매도는 09:00 에 체결되고 I3 매매는
08:50 잔고로 수량을 정하므로 그 순간 계좌와 장부가 맞다(I3 매매가 실험 몫 매도와 같은 배치에서 그 사이에 돈다).

i3_live 가 이 파일만 import 한다(exp_live 는 i3_live 를 import — 순환을 피한다).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import atomic_io as AIO

_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = _ROOT / "data" / "exp"
STATE_FILE = DATA_DIR / "state.json"
# 실험 몫 전용 종목 — I3(069500 · 488770)와 계좌에서 섞이지 않는다. 롱은 KODEX200 과 같은 지수의 TIGER 200.
LONG = "102110"       # TIGER 200
INV = "114800"        # KODEX 인버스
CODES = (LONG, INV)
OPEN_SELL = "open_sell"
MORNING = "morning"   # 12-11~ 아침 9~10시 매매(08:55 시가 매수 → 10:00 매도 → 10:01 정산)
SAME_DAY_OK = (OPEN_SELL, MORNING)    # I3 매매 단계(08:50)가 그날 정산 전이어도 읽어도 되는 것


class Unsettled(ValueError):
    """실험 몫 주문을 장부에 아직 옮기지 않았다 — I3 는 이 상태에서 실험 몫 현금을 믿지 않는다."""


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


def save(st: dict, path: Path = STATE_FILE) -> None:
    """실험 몫 장부 쓰기(원자적 + .bak) — **기본 경로가 실험 몫 장부**다. 12-08 저녁 손으로 장부를 옮기다 `i3_live.save_state`
    를 경로 없이 불러 I3 장부(data/i3/state.json)를 실험 몫 장부로 덮어썼다(3분 만에 state.bak 에서 되돌림 — 그사이 읽은 단계 없음).
    exp_live 는 이 함수만 쓴다."""
    if Path(path).resolve().parent.name == "i3":
        raise ValueError(f"실험 몫 장부를 I3 폴더에 쓰려 함: {path}")
    st["updated"] = datetime.now().isoformat(timespec="seconds")
    AIO.write_text(Path(path), json.dumps(st, ensure_ascii=False, indent=2), keep_bak=True)


def reserved_cash(path: Path = STATE_FILE, open_sell_ok_on: str | None = None) -> float:
    """I3 자산에서 뺄 실험 몫 현금(원). 실험 몫이 없으면 0. 체결가 추정이 섞이면 수십 원 음수일 수 있어 그대로 돌려준다.
    정산 전이면 Unsettled — 단 open_sell_ok_on(오늘 날짜, I3 매매 단계만 준다)과 같은 날의 아침 매도·아침 매매(SAME_DAY_OK)는
    괜찮다. 아침 매매(12-11): 08:55 시가 매수 주문은 09:00 에 체결되기 전엔 계좌·장부가 맞다 — I3 매매는 08:50 에 시작하며 읽는다.
    09:00 체결 뒤(10:01 정산 전)에 읽으면 장부 현금이 아직 줄지 않아 I3 자산이 산 금액만큼 작게 잡힌다(덜 사는 쪽 — 보수적)."""
    st = load(path)
    u = st.get("unsettled")
    if u and not (open_sell_ok_on and u.get("kind") in SAME_DAY_OK and u.get("date") == open_sell_ok_on):
        raise Unsettled(f"실험 몫 주문 정산 전({u.get('kind')} {u.get('date')} {u.get('at', '')}) — "
                        f"`python scripts\\exp_live.py --phase settle` 뒤 다시")
    return float(st.get("cash", 0.0))
