"""거래소 날짜별 전 종목 시세 보관 — 연구용, 상장폐지 종목 포함(생존편향 없음) (2026-12-17).

운용자(12-17) 유튜브 「테스타의 이평선 3개로 1000억을 번 주식 매매법」 → "진행해줘" — 아이디어 장부 25(`lab_triple_ma`)의 자료.
앱(Claude 앱)이 만든 백테스트는 네이버 일봉 = **지금 상장된 종목만**이라 그 사이 상장폐지된 종목이 빠진다(앱도 인정한 약점).
거래소의 날짜별 전 종목 시세에는 **그날 상장돼 있던 종목이 다** 들어 있다 — 뒤에 상장폐지된 종목도.

  자료    pykrx `전종목시세`(거래소 정보데이터시스템 [12001] MDCSTAT01501, mktId ALL) — 코스피·코스닥·코넥스 전부.
          가격은 **수정 안 한 원 가격** + 전일 대비(부호 있음) → 기준가 = 종가 − 대비. 기준가가 전날 종가와 다르면 액면분할·
          권리락 같은 일이 있었던 날(수정 계수는 읽는 쪽 `lab_triple_ma` 가 만든다 — 여기는 원자료만).
          **KRX 로그인 필요**(`.env` KRX_ID·KRX_PW — 12-03 운용자 가입). pykrx 가 로그인할 때 ID 를 찍어서 그 출력을 가린다.
  휴장    거래소는 휴장일에도 빈 응답이 아니라 전 종목을 '등락 구분 0'으로 준다(12-17 확인: 2025-01-01·2024-12-31·
          2025-01-28·2014-12-31). → 등락 구분이 1~5 인 종목이 있고 거래량 합 > 0 인 날만 거래일로 저장, 아니면 휴장 목록
          `_closed.csv`. 응답이 아예 비거나 오류면 실패(휴장으로 믿지 않는다 — 규칙 5).
  대조    끝에 FDR ^KS11 달력과 맞춰 본다 — 달력에 있는데 휴장으로 분류된 날·달력에 없는데 거래일인 날을 찍는다(보고만).
  저장    `docs_cache/lab/krx_daily/{YYYY}/{YYYY-MM-DD}.csv`(연구 캐시 — 커밋 안 함, 지우면 다시 받는다) · 하루 1파일 ·
          있으면 건너뛴다(이어 받기). `atomic_io.write_csv`.
  실행    한 번만 예약작업으로(`KrxDailyBackfill`, `krx_daily.cmd`) — 2014-08-01~어제 평일 약 3,200일 × 1.5초 ≈ 80분.
          연속 MAX_FAIL 번 실패면 멈추고 텔레그램 「⚠️ [거래소 시세]」 — 다음 실행이 이어 받는다.
          **18:30 `MarketBreadth` 와 겹치지 않게**(같은 KRX ID — 중복 로그인이면 서로 세션을 끊는다).

**연구 규칙**: 이 파일은 자료만이다. 신호·성적은 사전 선언(`lab_triple_ma`)을 커밋하기 **전엔 계산하지 않는다**.
"""
from __future__ import annotations

import contextlib
import io
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402

OUT = _ROOT / "docs_cache" / "lab" / "krx_daily"
CLOSED = OUT / "_closed.csv"
START = "2014-08-01"                 # 2015-01 첫 신호에 75일선 + 20일 거래대금이 필요하다
SLEEP = 1.0                          # 거래소에 부담을 주지 않게(MarketBreadth 와 같다)
MAX_FAIL = 3
COLS = ["code", "name", "market", "sect", "open", "high", "low", "close", "chg", "rate",
        "volume", "value", "mktcap", "shares"]
_SRC = {"code": "ISU_SRT_CD", "name": "ISU_ABBRV", "market": "MKT_NM", "sect": "SECT_TP_NM",
        "open": "TDD_OPNPRC", "high": "TDD_HGPRC", "low": "TDD_LWPRC", "close": "TDD_CLSPRC",
        "chg": "CMPPREVDD_PRC", "rate": "FLUC_RT", "volume": "ACC_TRDVOL", "value": "ACC_TRDVAL",
        "mktcap": "MKTCAP", "shares": "LIST_SHRS"}
_NUM = {"open", "high", "low", "close", "chg", "volume", "value", "mktcap", "shares"}


def path_of(day: str, root: Path = OUT) -> Path:
    return root / day[:4] / f"{day}.csv"


def _num(x) -> str:
    """'1,234' → '1234' · '-1,234' → '-1234' · '-'·'' → ''(값 없음)."""
    s = str(x).strip().replace(",", "")
    if s in ("", "-", "nan", "None"):
        return ""
    return s


def classify(records: list[dict]) -> tuple[str, list[dict]]:
    """거래소 응답 행(원래 칸 이름) → ("trade", 저장할 행) · ("closed", []) · ("empty", []).

    거래일 = 등락 구분(FLUC_TP_CD)이 1~5 인 종목이 하나라도 있고 거래량 합 > 0. 휴장일은 전 종목이 '0'이다."""
    if not records:
        return "empty", []
    moved = any(str(r.get("FLUC_TP_CD", "")).strip() in {"1", "2", "3", "4", "5"} for r in records)
    vol = sum(int(_num(r.get("ACC_TRDVOL", "")) or 0) for r in records)
    if not moved or vol <= 0:
        return "closed", []
    rows = []
    for r in records:
        row = {}
        for k, src in _SRC.items():
            v = r.get(src, "")
            row[k] = _num(v) if (k in _NUM or k == "rate") else str(v).strip()
        rows.append(row)
    return "trade", rows


def krx_records(day: str) -> list[dict]:
    """거래소 [12001] 전종목 시세(ALL) — 원래 칸 이름 그대로의 행 목록. pykrx 의 로그인 출력(ID)은 가린다."""
    with contextlib.redirect_stdout(io.StringIO()):     # import 때 로그인하며 ID 를 찍는다 — import 도 안에서
        from pykrx.website.krx.market.core import 전종목시세
        df = 전종목시세().fetch(day.replace("-", ""), "ALL")
    return [] if df is None else df.to_dict("records")


def weekdays(start: str, upto: str) -> list[str]:
    d, end, out = date.fromisoformat(start), date.fromisoformat(upto), []
    while d <= end:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def load_closed(path: Path = CLOSED) -> set[str]:
    import csv
    if not path.exists():
        return set()
    with path.open(encoding="utf-8", newline="") as f:
        return {r["date"] for r in csv.DictReader(f)}


def have_days(root: Path = OUT) -> set[str]:
    return {p.stem for p in root.glob("[0-9][0-9][0-9][0-9]/*.csv")}


def backfill(days: list[str], fetch: Callable[[str], list[dict]], root: Path = OUT,
             sleep: Callable[[float], None] = time.sleep, pause: float = SLEEP) -> dict:
    """빠진 날을 차례로 받는다 → {"trade", "closed", "failed"(마지막 연속 실패), "stopped"}.
    거래일은 그날 파일, 휴장은 `_closed.csv` 에. MAX_FAIL 번 연속 실패면 멈춘다(받은 것은 남는다)."""
    closed_path = root / "_closed.csv"
    closed = load_closed(closed_path)
    n_trade = n_closed = 0
    fails: list[str] = []
    stopped = False
    for i, d in enumerate(days):
        try:
            kind, rows = classify(fetch(d))
            why = "빈 응답"
        except Exception as e:  # noqa: BLE001 — 거래소 응답 오류는 실패 1회로 센다
            kind, rows, why = "empty", [], f"{type(e).__name__}: {str(e)[:80]}"
        if kind == "trade":
            AIO.write_csv(path_of(d, root), COLS, rows)
            n_trade += 1
            fails = []
        elif kind == "closed":
            closed.add(d)
            AIO.write_csv(closed_path, ["date"], ({"date": x} for x in sorted(closed)))
            n_closed += 1
            fails = []
        else:
            fails.append(f"{d}({why})")
            if len(fails) >= MAX_FAIL:
                stopped = True
                break
        if i + 1 < len(days):
            sleep(pause)
    return {"trade": n_trade, "closed": n_closed, "failed": fails, "stopped": stopped}


def calendar_check(root: Path = OUT, upto: str | None = None) -> dict:
    """FDR ^KS11 달력과 대조(보고만) — 달력에 있는데 휴장 · 달력에 없는데 거래일."""
    import strategy_lab as L
    have, closed = have_days(root), load_closed(root / "_closed.csv")
    lo = min(have) if have else START
    hi = upto or (max(have) if have else START)
    cal = {d for d in L.load_bars("^KS11", "2000-01-01", hi) if lo <= d <= hi}
    return {"cal_but_closed": sorted(cal & closed), "trade_not_cal": sorted(d for d in have if d not in cal and lo <= d <= hi),
            "cal_missing": sorted(d for d in cal if d not in have and d not in closed)}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    now = datetime.now()
    upto = (now.date() if now.hour >= 18 else now.date() - timedelta(days=1)).isoformat()
    done = have_days() | load_closed()
    days = [d for d in weekdays(START, upto) if d not in done]
    print(f"[거래소 시세] {now:%Y-%m-%d %H:%M} 받을 평일 {len(days)}개 ({days[0] if days else '-'} ~ {days[-1] if days else '-'})",
          flush=True)
    res = {"trade": 0, "closed": 0, "failed": [], "stopped": False}
    if days:
        res = backfill(days, krx_records)
    chk = calendar_check(upto=upto)
    print(f"[거래소 시세] 거래일 +{res['trade']} · 휴장 +{res['closed']} · 전체 거래일 {len(have_days())} · 실패 {res['failed']}")
    print(f"  ^KS11 대조 — 달력에 있는데 휴장 {chk['cal_but_closed'][:10]} · 달력에 없는데 거래일 {chk['trade_not_cal'][:10]} · "
          f"달력에 있는데 아직 없음 {len(chk['cal_missing'])}개 {chk['cal_missing'][:5]}")
    if res["stopped"]:
        import asyncio
        from ops_base import notify
        asyncio.run(notify(f"⚠️ [거래소 시세] 연구용 전 종목 시세 받기 멈춤 — 연속 {MAX_FAIL}번 실패: {', '.join(res['failed'])} "
                           f"(이번에 받은 거래일 {res['trade']}). 거래소 로그인(.env KRX_ID·KRX_PW) 확인 — 다시 돌리면 이어 받는다"))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
