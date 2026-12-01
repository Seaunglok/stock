"""주도 테마 대장주 10시 스냅샷 — 장중에만 받을 수 있는 값을 그 시각에 그대로 남긴다 (2026-12-01, `lab_theme_fwd` 선언).

왜 장중인가: 키움 거래대금 상위(ka10032)·기관 잠정(ka10063)은 **지금** 값만 주고, 종목 시간별 프로그램(ka90008)은 최근
200행만 준다(이어받기 없음 — 15:50 에 부르면 오후 기록뿐). 영상 규칙은 '10시에 무엇이 보였나'라서 그 시각에 받아야 한다.
분봉(대장·대형주)은 15:50 `collect_i3_minutes` 가 이 파일의 pick 을 읽어 더 받는다 — 판단은 15:50 공격형 리그가 한다.

- 예약작업 `ThemeSnapshot`(평일 09:55, `scripts/register_theme_snapshot.ps1`) → `theme_snapshot.cmd` → 이 파일.
  그날 개장 + 60분(`market_session` — 평소 10:00, 10시 개장 날 11:00)까지 기다렸다가 조회. 목표 시각보다 LATE_MIN(10)분
  넘게 늦게 시작하면(PC 가 늦게 켜짐 등) 조회하지 않고 'late' — 다른 시각의 값은 선언한 규칙이 아니다.
- 순서: 휴장 확인(KODEX200 1분봉 마지막 날짜) → 거래대금 상위 → 기관 잠정(시각이 중요한 것 먼저) → 종목 목록(코스피·코스닥 —
  보통주 가르기·시가총액) → 상위 보통주 일봉(시장 뺀 상관 60일) → 대장 고르기(`lab_theme_fwd.choose`) → 대장 프로그램 누적.
- 저장 `data/theme/{날짜}.json`(status ok | holiday | late | fail | partial). ok 가 아니면 그날 THEME 기록은 '모름' —
  holiday 말고는 텔레그램 「⚠️ [테마]」(조용히 빠지지 않게).
- 주문과 무관하다(조회만). 주문 시간 훅 창(08:30~09:20) 밖이다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import lab_theme_fwd as LT  # noqa: E402
import market_session as MS  # noqa: E402

LATE_MIN = 10
MAX_WAIT = timedelta(hours=3)
REF = "069500"                       # 휴장 확인 — 그 시각 KODEX200 1분봉에 오늘이 있나


def target_time(day: str, calendar: Path = MS.CALENDAR_FILE):
    s = MS.session_for(day, calendar)
    return (datetime.combine(datetime.fromisoformat(day).date(), s.open) + timedelta(minutes=LT.DECIDE_MIN)).time()


def closes_before(daily: dict[str, dict], day: str) -> list[list]:
    """parse_daily 결과 → 오늘 앞 [[날짜, 종가], …] 최근 CORR_DAYS + 1 개(수익률 CORR_DAYS 개)."""
    ds = sorted(d for d in daily if d < day)[-(LT.CORR_DAYS + 1):]
    return [[d, daily[d]["close"]] for d in ds]


def program_net(rows: list[dict]) -> tuple[float, str] | None:
    """ka90008 행(최근 것부터) → (그 시각 누적 순매수 백만원, tm). 행이 없으면 None."""
    best = max(rows, key=lambda r: str(r.get("tm", "")), default=None)
    return None if best is None else (LT.signed(best.get("prm_netprps_amt")), str(best.get("tm", "")))


async def take(day: str, K=None, clock=datetime.now) -> dict:
    """조회 → 스냅샷 dict(저장 전). K = kiwoom_read(시험은 가짜를 넣는다). 예외를 던지지 않는다 — 실패는 status·errors 로."""
    if K is None:
        import kiwoom_read as K  # noqa: N811
    snap = {"day": day, "status": "fail", "t_start": clock().strftime("%H:%M:%S"), "errors": []}
    rows, r = await K.minute_rows(REF)
    if not r.ok:
        snap["errors"].append(f"휴장 확인(KODEX200 분봉): {r.why()}")
        return snap
    last = max((str(x.get("cntr_tm", ""))[:8] for x in rows), default="")
    if last != day.replace("-", ""):
        return {**snap, "status": "holiday", "why": f"KODEX200 1분봉 마지막 날 {last or '없음'}"}
    snap["t_start"] = clock().strftime("%H:%M:%S")
    rows, r = await K.top_value_rows()
    if not r.ok or not rows:
        snap["errors"].append(f"거래대금 상위: {r.why() if not r.ok else '빈 목록'}")
        return snap
    snap["top"] = LT.parse_top(rows)
    codes = {x["code"] for x in snap["top"]}
    rows, r = await K.inst_intraday_rows()
    snap["inst"] = ({"ok": True, "by": {str(x.get("stk_cd", "")).split("_")[0]: LT.signed(x.get("netprps_amt"))
                                       for x in rows if str(x.get("stk_cd", "")).split("_")[0] in codes}}
                    if r.ok and rows else {"ok": False, "why": r.why() if not r.ok else "빈 목록"})
    kind, mcap = {}, {}
    for market in ("0", "10"):
        rows, r = await K.stock_list(market)
        if not r.ok or not rows:
            snap["errors"].append(f"종목 목록 {market}: {r.why() if not r.ok else '빈 목록'}")
            return snap
        for x in rows:
            c = str(x.get("code", ""))
            if c in codes:
                kind[c] = str(x.get("marketName", ""))
                mcap[c] = round(LT.signed(x.get("listCount")) * LT.signed(x.get("lastPrice")) / 1e8, 1)
    snap["kind"], snap["mcap_eok"] = kind, mcap
    closes, bad = {}, []
    for x in snap["top"]:
        if not LT.is_common(x["code"], x["name"], kind.get(x["code"])):
            continue
        daily, r = await K.daily_bars(x["code"], day.replace("-", ""))
        if not r.ok:
            bad.append(f"{x['code']} {r.why()[:60]}")
            continue
        closes[x["code"]] = closes_before(daily, day)
    snap["closes"] = closes
    if bad:
        snap["errors"].append(f"일봉 못 받음 {len(bad)} — {'; '.join(bad[:3])}")
        snap["status"] = "partial"
        return snap
    pick = LT.choose(snap)
    snap["pick"] = {k: pick.get(k) for k in ("ok", "why", "leader", "peer", "group", "share")}
    snap["prog"] = {}
    if pick["ok"]:
        rows, r = await K.program_rows(pick["leader"], day)
        net = program_net(rows) if r.ok else None
        snap["prog"][pick["leader"]] = ({"ok": True, "net_mil": net[0], "tm": net[1]} if net is not None
                                        else {"ok": False, "why": r.why() if not r.ok else "빈 목록"})
    snap["t_done"] = clock().strftime("%H:%M:%S")
    snap["status"] = "ok"
    return snap


def alert_text(snap: dict) -> str | None:
    if snap.get("status") in ("ok", "holiday"):
        bad = [k for k in ("inst",) if not (snap.get("inst") or {}).get("ok")]
        bad += [f"프로그램 {c}" for c, v in (snap.get("prog") or {}).items() if not v.get("ok")]
        if snap.get("status") == "ok" and bad:
            return (f"⚠️ [테마] {snap['day']} 10시 스냅샷 — 수급 조회 실패({', '.join(bad)}) · THEME-S 오늘 기록은 '모름'"
                    f"(THEME-N 은 그대로)")
        return None
    why = snap.get("why") or " · ".join(snap.get("errors") or []) or snap.get("status")
    return (f"⚠️ [테마] {snap['day']} 10시 스냅샷 {snap.get('status')} — {why[:300]} · THEME-S·N 오늘 기록은 '모름'"
            f"(장중 값이라 다시 받을 수 없다)")


async def run(now: datetime, wait: bool = True, out_dir: Path | None = None, notify=None, K=None,
              calendar: Path = MS.CALENDAR_FILE, clock=datetime.now) -> dict:
    day = now.strftime("%Y-%m-%d")
    if wait:
        tgt = target_time(day, calendar)
        secs = MS.wait_seconds(now, tgt, MAX_WAIT)
        late = (now - datetime.combine(now.date(), tgt)).total_seconds() / 60
        if secs == 0 and late > LATE_MIN:
            snap = {"day": day, "status": "late", "why": f"시작 {now:%H:%M} — 목표 {tgt:%H:%M} 보다 {late:.0f}분 늦음",
                    "errors": []}
        elif secs is None:
            snap = {"day": day, "status": "fail", "why": f"목표 {tgt:%H:%M} 까지 너무 김(일정 파일 확인)", "errors": []}
        else:
            await asyncio.sleep(secs)
            snap = await take(day, K, clock)
    else:
        snap = await take(day, K, clock)
    AIO.write_text((out_dir or LT.THEME_DIR) / f"{day}.json", json.dumps(snap, ensure_ascii=False))
    msg = alert_text(snap)
    if msg:
        if notify is None:
            from ops_base import notify
        try:
            await notify(msg)
        except Exception as e:  # noqa: BLE001
            print(f"알림 실패: {type(e).__name__}: {e}")
    return snap


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-wait", action="store_true", help="기다리지 않고 지금 조회(손 시험용)")
    ap.add_argument("--out", type=Path, default=None, help="저장 폴더(기본 data/theme)")
    a = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    snap = asyncio.run(run(datetime.now(), wait=not a.no_wait, out_dir=a.out))
    p = snap.get("pick") or {}
    print(json.dumps({"day": snap["day"], "status": snap["status"], "t_start": snap.get("t_start"),
                      "t_done": snap.get("t_done"), "errors": snap.get("errors"), "pick": p}, ensure_ascii=False))
    return 0 if snap["status"] in ("ok", "holiday") else 1


if __name__ == "__main__":
    raise SystemExit(main())
