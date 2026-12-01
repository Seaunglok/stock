"""날짜별 비용표 — 체결 비용 보정 선언(`lab_cost_calib`, 2026-11-30)의 적용 코드 (2026-12-01, 운용자 "제안 내용 진행해줘").

왜 12월에
---------
  선언은 "적용 코드는 2027-01 에 따로 만든다" 였다. 1월 첫 주(새해 첫 거래일 10:00 개장 · 리그 통계 조건 S1 시행 · 월간 점검이
  겹친다)에 두 리그의 비용 경로를 급히 고치지 않도록 **미리 만들어 시험해 두고, 1월 첫 리그 실행이 스스로 켠다.**
  선언의 숫자·조건은 그대로다 — 이 모듈은 값을 정하지 않고 `lab_cost_calib.table` 이 낸 값을 날짜와 함께 적어 두고 꺼내 줄 뿐이다.

무엇
----
  표 `data/i3/cost_table.json` = {"entries": [항목, ...], "checked": ["2027-01", ...]}
    항목 = {"from": 점검일, "sample_upto": 점검 전날, "made": 시각, "bp": {"069500:buy": …, "069500:sell": …, "488770:…": …,
            "기타": 13.0}, "how": {…}}
  · `review(day)` — **그 달 첫 리그 실행**(`i3_shadow`, `FIRST_REVIEW` 2027-01 부터)에 `lab_cost_calib.table(upto=점검 전날)`
    을 불러 값이 바뀌었으면 항목 한 줄을 더한다. 같은 달엔 다시 하지 않는다(`checked`). 표본을 점검 **전날까지**로 자르는 것은
    배치 순서(리그가 분봉 수집보다 먼저 돈다)와 무관하게 같은 값이 나오게 하려는 것.
  · `side_bp(day, code, sell, taxed, i3_style)` — 그날 매매의 편도 비용(bp). **day 가 어느 항목의 from 보다 뒤일 때만** 그 항목
    (선언: "새 비용은 적용일 뒤 매매에만") — 그 전 매매는 옛 가정(`trend_mcp.costs`: 수수료 1.5 + 슬리피지 10, 주식 매도세)과
    **같은 식**으로 낸다 → 지난 리그 기록·지난 판정은 한 푼도 바뀌지 않는다(옛 길 vs 새 길 대조 차이 0 으로 확인).
  · 표의 069500·488770 값은 i3_style=True(I3 방식 — 08:50 동시호가 매도 · 개장 + 5분 30초 지정가 매수, 백테스트에선 다음 날 시가
    체결) 일 때만. 그 밖(다른 종목 · 종가 체결 RSI2 · 장중 돌파 변동성돌파·ORB · 공격형 리그 전체)은 '기타'(A + 10 = 13.0bp) — 선언 그대로.
    주식 거래세는 옛 값 그대로 더한다. 표에 그 종목 값이 없으면(분봉 없음) '기타'.

안전장치(일부러 깨뜨려 확인 — tests/test_cost_table.py)
  · 표 파일이 깨졌거나 형식이 틀리면 `CostTableError` — 리그는 그날 기록하지 않고 critical(조용히 옛 비용으로 돌지 않는다).
  · 표는 없는데 `.bak` 만 있으면 같은 오류(사라진 표를 '아직 없음'으로 믿지 않는다 — state.json 과 같은 규칙).
  · 점검 계산이 실패하면 그 달은 '점검함'으로 적지 않는다 → 다음 실행이 다시 한다(그동안의 매매는 직전 항목으로, 알림은 critical).
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
from src.mcp_servers.trend_mcp import costs as C  # noqa: E402

TABLE_FILE = _ROOT / "data" / "i3" / "cost_table.json"
FIRST_REVIEW = "2027-01"             # = lab_cost_calib.FIRST_REVIEW (시험이 같은지 본다 — 여기서 import 하면 무거워진다)
OTHER = "기타"
ROUND_BP = 3

_CACHE: dict[str, list[dict]] = {}


class CostTableError(RuntimeError):
    """비용표를 믿을 수 없다 — 그날 리그 기록을 멈춘다."""


def reset() -> None:
    _CACHE.clear()


def _read(path: Path) -> dict:
    if not path.exists():
        if AIO.bak_of(path).exists():
            raise CostTableError(f"{path.name} 없음 · {AIO.bak_of(path).name} 만 있음 — 표가 사라졌다(복구: .bak 확인 → 복사)")
        return {"entries": [], "checked": []}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise CostTableError(f"{path.name} 읽기 실패: {type(e).__name__}: {e}") from e
    ents = doc.get("entries") if isinstance(doc, dict) else None
    if not isinstance(ents, list) or not isinstance(doc.get("checked", []), list):
        raise CostTableError(f"{path.name} 형식이 틀렸다(entries·checked 목록이 아님)")
    for x in ents:
        if not (isinstance(x, dict) and isinstance(x.get("from"), str) and isinstance(x.get("bp"), dict)
                and isinstance(x["bp"].get(OTHER), (int, float))):
            raise CostTableError(f"{path.name} 항목 형식이 틀렸다: {str(x)[:120]}")
    if [x["from"] for x in ents] != sorted(x["from"] for x in ents):
        raise CostTableError(f"{path.name} 항목이 날짜순이 아니다")
    return doc


def entries(path: Path | None = None) -> list[dict]:
    """표 항목(날짜순). 한 프로세스에서 한 번 읽는다(`review` 가 쓰면 갱신)."""
    p = Path(path or TABLE_FILE)
    key = str(p)
    if key not in _CACHE:
        _CACHE[key] = _read(p)["entries"]
    return _CACHE[key]


def entry_for(day: str, path: Path | None = None) -> dict | None:
    """day 매매에 쓰는 항목 — from 이 day 보다 **앞**인 것 중 마지막. 없으면 None(옛 가정)."""
    for x in reversed(entries(path)):
        if day > x["from"]:
            return x
    return None


def active(day: str | None, path: Path | None = None) -> bool:
    return day is not None and entry_for(day, path) is not None


def legacy_bp(sell: bool, taxed: bool) -> float:
    """옛 가정 — `strategy_lab.side_cost` 와 같은 식(부동소수까지 같게)."""
    return C.FEE_BPS + C.SLIPPAGE_BPS + (C.TAX_BPS if (taxed and sell) else 0.0)


def side_bp(day: str | None, code: str | None = None, sell: bool = False, taxed: bool = False,
            i3_style: bool = False, path: Path | None = None) -> float:
    """그날 매매 편도 비용(bp)."""
    e = entry_for(day, path) if day is not None else None
    if e is None:
        return legacy_bp(sell, taxed)
    tax = C.TAX_BPS if (taxed and sell) else 0.0
    key = f"{code}:{'sell' if sell else 'buy'}"
    if i3_style and key in e["bp"]:
        return float(e["bp"][key]) + tax
    return float(e["bp"][OTHER]) + tax


def side_rate(day: str | None, code: str | None = None, sell: bool = False, taxed: bool = False,
              i3_style: bool = False, path: Path | None = None) -> float:
    return side_bp(day, code, sell, taxed, i3_style, path) / 10_000.0


def other_rate(day: str | None, sell: bool = False) -> float:
    """'기타'(ETF, 세금 없음) — 공격형 리그·장중 매매·재조정. 적용 전엔 옛 11.5bp."""
    return side_rate(day, None, sell, False, False)


# ── 월간 점검 ────────────────────────────────────────────────────────────────
def _row(day: str, upto: str, tbl: dict, now: str) -> dict:
    bp, how = {}, {}
    for (code, side), v in tbl.items():
        if code == OTHER:
            bp[OTHER] = round(float(v["bp"]), ROUND_BP)
            how[OTHER] = f"A {v['A']:g} + {v['B']['how']}"
            continue
        key = f"{code}:{side}"
        if v["bp"] is None:                              # 분봉이 없어 못 잰 종목 → '기타'(선언: 가정 그대로)
            how[key] = f"{v['B']['how']} → 기타"
            continue
        bp[key] = round(float(v["bp"]), ROUND_BP)
        how[key] = (f"A {v['A']:g} + B {v['B']['bp']:.2f}({v['B']['how']})"
                    f" + C {v['C']['bp']:.2f}({v['C']['how']})")
    return {"from": day, "sample_upto": upto, "made": now, "declared": "lab_cost_calib 2026-11-30", "bp": bp, "how": how}


def review(day: str, path: Path | None = None, table_fn: Callable[..., dict] | None = None,
           now: datetime | None = None) -> dict | None:
    """그 달 첫 실행이면 비용표를 다시 잰다 → 값이 바뀌었으면 새 항목(반환), 아니면 None. FIRST_REVIEW 전·이미 한 달은 None.
    계산이 실패하면 예외 그대로(그 달을 '점검함'으로 적지 않는다 — 다음 실행이 다시 한다)."""
    p = Path(path or TABLE_FILE)
    month = day[:7]
    if month < FIRST_REVIEW:
        return None
    doc = _read(p)
    if month in doc.get("checked", []):
        return None
    if table_fn is None:
        import lab_cost_calib as CAL
        table_fn = CAL.table
    upto = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    row = _row(day, upto, table_fn(upto=upto), (now or datetime.now()).isoformat(timespec="seconds"))
    ents = list(doc["entries"])
    changed = not ents or ents[-1]["bp"] != row["bp"]
    if changed:
        ents.append(row)
    AIO.write_text(p, json.dumps({"entries": ents, "checked": list(doc.get("checked", [])) + [month]},
                                 ensure_ascii=False, indent=2), keep_bak=True)
    _CACHE[str(p)] = ents
    return row if changed else None


def summary(row: dict) -> str:
    """알림 한 줄 — 069500 매수 · 매도 · 488770 매수 · 매도 · 기타."""
    b = row["bp"]
    parts = [f"{k.replace(':buy', ' 매수').replace(':sell', ' 매도')} {v:.2f}" for k, v in b.items() if k != OTHER]
    return " · ".join(parts + [f"기타 {b[OTHER]:.2f}"]) + "bp"
