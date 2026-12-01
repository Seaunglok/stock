"""I3·리그 분봉 수집 — 키움 1분봉을 매일 날짜별 파일로 쌓는다 (2026-10-22, 개선 백로그 P1-③).

왜: 진짜 분 단위 단타(시가 범위 돌파 등)는 분봉 이력이 있어야 잰다. 키움 ka10080 은 최근 ~900봉(1분봉 약 2.3일)만
준다 — **매일 모으지 않으면 영구 유실**(외인 수급 수집과 같은 이유, 08-25~09-29 수집 중단 사고 참고).

- i3_decide.cmd 가 판단·리그 뒤 실행(평일 15:5x — 그날 장이 끝난 뒤). 실패해도 판단 결과코드에 영향 없음.
- 저장: data/minute/{종목}/{YYYY-MM-DD}.json = [{t:"HHMM", o,h,l,c,v}] (시각 오름차순). 같은 날 다시 받으면
  더 많은 봉을 가진 쪽으로 합친다(봉이 줄어드는 덮어쓰기 금지).
- 장 마감 전(15:31 이전) 오늘 봉은 미완성이라 저장하지 않는다. 완성일 봉 수가 이상하게 적으면 경고만 남긴다.
- **12-01 단타 대상 ETF 23종목 추가**(`SCAN_CODES` — 운용자 "추천대로 진행하자"): `lab_etf_universe` 25묶음 대표(1배 롱) 중
  위 8개에 없는 것. 아직 아무 멤버도 읽지 않는다 — 스캐너 조건식은 따로 선언. 받은 봉이 없는 분은 키움이 빼고 준다
  (거래 적은 ETF 는 하루 350~380봉).
- **못 받은 종목이 있으면 텔레그램 한 줄**(12-01) — 읽는 곳 없는 종목은 조용히 빠지면 아무도 모른다(외인 수집 중단 사고와
  같은 꼴). 하루 실패는 다음 날 수집이 메운다(~900봉 안에 전날이 통째로 있다).
- **12-01 밤 그날의 테마 대장·대형주**(`theme_codes` — 10시 `theme_snapshot` 이 고른 것, 많아야 2종목)를 그날만 더 받는다
  (주도 테마 대장주 THEME-S·N 판단에 쓴다). 고정 목록 `CODES` 는 그대로.
"""
from __future__ import annotations

import asyncio
import json
import sys
from collections import defaultdict
from datetime import datetime, time as dtime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402

CORE_CODES = ("069500", "488770", "229200",     # KODEX200 · KODEX 머니마켓액티브 · KODEX 코스닥150
              # 공격형 트랙(10-28 운용자 결정 — 양방향·단타): 레버리지 · 200선물인버스2X · 인버스 · 코스닥150 레버리지·선물인버스
              "122630", "252670", "114800", "233740", "251340")
# 단타 대상 ETF 거르기(12-01, docs/2026-12-01-etf-universe.md) 25묶음 대표 중 위에 없는 23 — 묶음 번호 순.
# 비과세 국내 주식형(조건식 첫 대상) 과 보유기간과세(해외·금·커버드콜 — 기록만) 를 다 모은다: 놓친 분봉은 다시 못 받는다.
SCAN_CODES = (
    "360750",  # 3 TIGER 미국S&P500 (과세)
    "133690",  # 4 TIGER 미국나스닥100 (과세)
    "305720",  # 5 KODEX 2차전지산업
    "455850",  # 6 SOL AI반도체소부장
    "381180",  # 7 TIGER 미국필라델피아반도체나스닥 (과세)
    "487240",  # 8 KODEX AI전력핵심설비
    "091230",  # 9 TIGER 반도체
    "0148J0",  # 10 TIGER 코리아휴머노이드로봇산업
    "0080G0",  # 11 KODEX 방산TOP10
    "426030",  # 12 TIME 미국나스닥100액티브 (과세)
    "381170",  # 13 TIGER 미국테크TOP10 INDXX (과세)
    "411060",  # 14 ACE KRX금현물 (과세)
    "458730",  # 15 TIGER 미국배당다우존스 (과세)
    "228790",  # 16 TIGER 화장품
    "466920",  # 17 SOL 조선TOP3플러스
    "0173Y0",  # 18 KODEX 미국AI광통신네트워크 (과세)
    "487230",  # 19 KODEX 미국AI전력핵심인프라 (과세)
    "457990",  # 20 PLUS 태양광&ESS
    "475050",  # 21 ACE KPOP포커스
    "161510",  # 22 PLUS 고배당주
    "329200",  # 23 TIGER 리츠부동산인프라
    "498410",  # 24 KODEX 금융고배당TOP10타겟위클리커버드콜 (과세)
    "449180",  # 25 KODEX 미국S&P500(H) (과세)
)
CODES = CORE_CODES + SCAN_CODES
OUT_DIR = _ROOT / "data" / "minute"
# 12-01 주도 테마 대장주(THEME-S·N, lab_theme_fwd): 그날 10시 스냅샷이 고른 대장·테마 대형주는 날마다 바뀐다 → 그날만 더 받는다.
# 무거운 import 를 피하려고 파일만 읽는다(경로는 lab_theme_fwd.THEME_DIR 과 같아야 한다 — 시험이 맞춰 본다).
THEME_DIR = _ROOT / "data" / "theme"


def theme_codes(today: str, theme_dir: Path | None = None) -> list[str]:
    """그날 스냅샷 pick 의 대장·대형주 — 파일이 없거나 깨졌으면 빈 목록(그날 THEME 기록이 '모름'으로 드러난다)."""
    p = (theme_dir or THEME_DIR) / f"{today}.json"
    try:
        pick = (json.loads(p.read_text(encoding="utf-8")).get("pick") or {}) if p.exists() else {}
    except (OSError, ValueError) as e:
        print(f"테마 스냅샷 읽기 실패 {p.name}: {type(e).__name__}: {e}")
        return []
    return [c for c in (pick.get("leader"), pick.get("peer")) if c and c not in CODES]
SESSION_END = dtime(15, 31)
MIN_FULL_BARS = 300                         # 정규장 1분봉은 약 381개 — 이보다 크게 적으면 경고(휴장·반일장 제외)


def _num(v) -> float:
    try:
        return abs(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return 0.0


def parse_rows(rows: list[dict]) -> dict[str, list[dict]]:
    """ka10080 응답 행 → {날짜: [봉…]} (시각 오름차순). cntr_tm = YYYYMMDDHHMMSS."""
    by: dict[str, dict[str, dict]] = defaultdict(dict)
    for x in rows:
        t = str(x.get("cntr_tm", ""))
        if len(t) < 12:
            continue
        day = f"{t[:4]}-{t[4:6]}-{t[6:8]}"
        c = _num(x.get("cur_prc"))
        if c <= 0:
            continue
        by[day][t[8:12]] = {"t": t[8:12], "o": _num(x.get("open_pric")) or c, "h": _num(x.get("high_pric")) or c,
                            "l": _num(x.get("low_pric")) or c, "c": c, "v": _num(x.get("trde_qty"))}
    return {d: [bars[k] for k in sorted(bars)] for d, bars in by.items()}


def merge_save(code: str, day: str, bars: list[dict], out_dir: Path | None = None) -> tuple[int, int]:
    """기존 파일과 시각 기준으로 합쳐 저장 → (기존 봉 수, 저장 후 봉 수). 줄어드는 덮어쓰기는 없다.
    out_dir 기본은 부를 때의 OUT_DIR(12-01 — 전엔 기본값이 import 때 묶여 OUT_DIR 을 바꿔 끼워도 실제 폴더에 썼다)."""
    path = (out_dir or OUT_DIR) / code / f"{day}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    merged = {b["t"]: b for b in old}
    for b in bars:
        merged.setdefault(b["t"], b)
    rows = [merged[k] for k in sorted(merged)]
    if len(rows) > len(old):
        AIO.write_text(path, json.dumps(rows, ensure_ascii=False))
    return len(old), max(len(rows), len(old))


async def collect(now: datetime) -> dict:
    import kiwoom_read as KR          # 키움 직접(11-12 리팩터링 — 전엔 market 서버 객체를 프로세스 안에서 만들어 썼다)
    today = now.strftime("%Y-%m-%d")
    report = {}
    for code in CODES + tuple(dict.fromkeys(theme_codes(today))):
        rows, r = await KR.minute_rows(code)
        if not r.ok:
            report[code] = {"days": {}, "short_days": [], "error": r.why()}
            continue
        days = parse_rows(rows)
        saved = {}
        for day, bars in days.items():
            if day == today and now.time() < SESSION_END:
                continue                               # 장중 — 미완성
            before, after = merge_save(code, day, bars)
            saved[day] = after
        short = [d for d, n in saved.items() if n < MIN_FULL_BARS and d != min(saved, default="")]
        report[code] = {"days": saved, "short_days": short}
    return report


def _names(codes: list[str]) -> str:
    return ", ".join(codes[:10]) + (" …" if len(codes) > 10 else "")


def failure_text(report: dict, today: str) -> str | None:
    """못 받은 종목이 있으면 알림 한 줄, 없으면 None. 셋을 본다 —
    ① 키움 오류 ② 오류 없이 봉 0개(12-01 깨뜨리기: 없는 종목코드에 키움은 정상·빈 목록을 준다) ③ 기준 종목(KODEX200)엔
    오늘 봉이 있는데 그 종목엔 없음(거래정지·상장폐지·응답 지연). 장 마감 전엔 오늘 봉을 저장하지 않으니 ③ 은 저절로 빠진다."""
    err = {c: r["error"] for c, r in report.items() if r.get("error")}
    empty = [c for c, r in report.items() if not r.get("error") and not r.get("days")]
    ref = report.get(CORE_CODES[0], {}).get("days") or {}
    late = [c for c, r in report.items() if today in ref and r.get("days") and today not in r["days"]]
    if not (err or empty or late):
        return None
    parts = []
    if err:
        parts.append(f"못 받음 {len(err)} — {_names(list(err))} · 키움: {next(iter(err.values()))[:150]}")
    if empty:
        parts.append(f"오류 없이 봉 0개 {len(empty)} — {_names(empty)}(코드가 바뀌었거나 상장폐지?)")
    if late:
        parts.append(f"오늘 봉 없음 {len(late)} — {_names(late)}(KODEX200 엔 있음 · 거래정지?)")
    return (f"⚠️ [분봉] {len(report)}종목 중 " + " / ".join(parts)
            + ". 하루 빠진 건 내일 수집이 메운다(이틀 연속이면 앞날 분봉 유실)")


async def run(now: datetime, notify=None) -> dict:
    """수집 → 못 받은 종목이 있으면 알림. 알림이 실패해도 수집 결과는 그대로 돌려준다."""
    rep = await collect(now)
    msg = failure_text(rep, now.strftime("%Y-%m-%d"))
    if msg:
        if notify is None:
            from ops_base import notify
        try:
            await notify(msg)
        except Exception as e:  # noqa: BLE001
            print(f"알림 실패: {type(e).__name__}: {e}")
    return rep


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    rep = asyncio.run(run(datetime.now()))
    print(json.dumps(rep, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
