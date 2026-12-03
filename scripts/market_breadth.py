"""코스피 상승·하락 종목 수 이력 — 아이디어 장부 21 「폭 추력 재진입」(I3 계보 12세대 후보)의 자료 (2026-12-03).

운용자 12-03: "진행해줘" → 키움은 오늘 것만 준다(ka20001 rising·stdns·fall, 일별 ka20009 엔 없음) → 거래소 정보데이터시스템
날짜별 전 종목 시세(pykrx `get_market_ohlcv(날짜, market="KOSPI")`)로 받는다. **KRX 로그인 필요** — `.env` `KRX_ID`·`KRX_PW`
(12-03 운용자 가입·저장. 값은 출력하지 않는다).

  자료   그날 상장된 코스피 종목 전부(그 뒤 상장폐지된 종목 포함 — 생존편향 없음). 종목별 등락률 부호로 센다.
  대조   12-03 거래소 상승 732·하락 147 = 키움 ka20001 rising 732·fall 147(정확히 같다). 보합은 거래소 56 · 키움 30 —
         차이 26 = 거래 없는 종목(거래소 935 − 키움 거래형성 909). 그래서 폭 비율은 **상승 ÷ (상승 + 하락)**(보합 빼고)로 쓴다.
         날짜 표본: 2020-03-25 상승 866·하락 33(급반등일) · 2008-10-24 상승 41·하락 843(폭락일).
  거래일 FDR ^KS11 일봉 날짜(연구 캐시). 그날 거래소 응답이 비면 실패로 센다(휴장으로 믿지 않는다 — 규칙 5).
  저장   `data/market_breadth/kospi.csv`(date, n, up, down, flat) — 하루 1행, 있는 날은 건너뛴다(이어 받기).
         20일마다 `atomic_io.write_csv` 로 저장 — 중간에 PC 가 꺼져도 다음 실행이 이어 받는다.
  실행   예약작업 `MarketBreadth`(매일 18:30 · `scripts/market_breadth.cmd`) — 처음엔 2001~ 채우기(약 6,400일, 하루 1초 남짓),
         끝나면 매일 그날 1행. 연속 MAX_FAIL 번 실패하면 멈추고 텔레그램 「⚠️ [폭]」(로그인 만료·거래소 차단 등).

**연구 규칙**: 이 파일은 자료만이다. 폭 추력 신호·재진입 성적은 사전 선언(`lab_gen12`)을 커밋하기 **전엔 계산하지 않는다**.
"""
from __future__ import annotations

import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402

OUT = _ROOT / "data" / "market_breadth" / "kospi.csv"
COLS = ["date", "n", "up", "down", "flat"]
START = "2001-01-02"
SLEEP = 1.0                      # 거래소에 부담을 주지 않게 하루 1초
SAVE_EVERY = 20
MAX_FAIL = 3


def count_row(day: str, changes) -> dict | None:
    """종목별 등락률(숫자 목록) → 한 행. 종목이 없으면 None(실패)."""
    xs = [float(x) for x in changes]
    if not xs:
        return None
    up, down = sum(x > 0 for x in xs), sum(x < 0 for x in xs)
    return {"date": day, "n": len(xs), "up": up, "down": down, "flat": len(xs) - up - down}


def load(path: Path = OUT) -> dict[str, dict]:
    import csv
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {r["date"]: r for r in csv.DictReader(f)}


def missing_days(trading: list[str], have: dict, start: str = START, upto: str | None = None) -> list[str]:
    return [d for d in sorted(trading) if d >= start and (upto is None or d <= upto) and d not in have]


def backfill(days: list[str], fetch: Callable[[str], dict | None], out: Path = OUT,
             sleep: Callable[[float], None] = time.sleep, pause: float = SLEEP) -> dict:
    """빠진 날을 차례로 받아 붙인다 → {"added", "failed"(마지막 연속 실패 날들), "stopped"}.
    MAX_FAIL 번 연속 실패면 멈춘다(그때까지 받은 것은 저장). 하루 실패는 건너뛰고 다음 실행이 다시 받는다."""
    have = load(out)
    added, fails, stopped = 0, [], False
    for i, d in enumerate(days):
        try:
            row = fetch(d)
        except Exception as e:  # noqa: BLE001 — 거래소 응답 오류는 실패 1회로 센다
            row, why = None, f"{type(e).__name__}: {str(e)[:80]}"
        else:
            why = "빈 응답"
        if row is None:
            fails.append(f"{d}({why})")
            if len(fails) >= MAX_FAIL:
                stopped = True
                break
        else:
            have[d] = row
            added += 1
            fails = []
            if added % SAVE_EVERY == 0:
                _save(have, out)
        if i + 1 < len(days):
            sleep(pause)
    if added:
        _save(have, out)
    return {"added": added, "failed": fails, "stopped": stopped}


def _save(rows: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    AIO.write_csv(out, COLS, (dict({k: rows[d].get(k, "") for k in COLS}, date=d) for d in sorted(rows)))


def krx_fetch(day: str) -> dict | None:
    """거래소 날짜별 전 종목 시세 → 한 행. pykrx 는 KRX_ID·KRX_PW 로 로그인한다(.env)."""
    from pykrx import stock
    df = stock.get_market_ohlcv(day.replace("-", ""), market="KOSPI")
    if df is None or len(df) == 0 or "등락률" not in df.columns:
        return None
    return count_row(day, df["등락률"].tolist())


def trading_days(upto: str) -> list[str]:
    import strategy_lab as L
    return sorted(L.load_bars("^KS11", "2000-01-01", upto))


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    now = datetime.now()
    upto = (now.date() if now.hour >= 18 else date.fromordinal(now.date().toordinal() - 1)).isoformat()
    days = missing_days(trading_days(upto), load(), START, upto)
    print(f"[폭] {now:%Y-%m-%d %H:%M} 빠진 날 {len(days)}개 ({days[0] if days else '-'} ~ {days[-1] if days else '-'})")
    if not days:
        return 0
    res = backfill(days, krx_fetch)
    total = len(load())
    print(f"[폭] 붙임 {res['added']} · 전체 {total}일 · 실패 {res['failed']}")
    if res["stopped"]:
        import asyncio
        from ops_base import notify
        asyncio.run(notify(f"⚠️ [폭] 코스피 상승·하락 종목 수 받기 멈춤 — 연속 {MAX_FAIL}번 실패: {', '.join(res['failed'])} "
                           f"(붙인 날 {res['added']} · 전체 {total}일). 거래소 로그인(.env KRX_ID·KRX_PW) 확인 — 다음 실행이 이어 받는다"))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
