"""유니버스 스냅샷 — 키움 종목 목록(ka10099)으로 `docs_cache/universe_kiwoom_<YYYYMMDD>.json` 을 쓴다 (2026-12-07).

왜
--
  운용자(12-07) "갱신해야지" — I3 리그 「추세추종」·「저베타」·「퀄리티」가 10-21 스냅샷의 KOSPI 시총 상위 100 을 47일째
  쓰고 있었다(`market_data._warn_if_stale` 45일 경고가 리그 로그에만 찍혔다). 옛 수집기 `_universe_kiwoom.py` 는 11-30
  archive/ 로 보관했다 — 키움 조회는 `kiwoom_read` 한 곳에서(같은 API ka10099·같은 인자), 파일은 `atomic_io` 로.

무엇
----
  · 형식은 옛 수집기와 같다(칸 이름·값 계산 — 시험이 잠근다): code·name·market·size·sector·kind·last_price·list_count·
    market_cap(= last_price × list_count)·state·warn. 코스피('0') 다음 코스닥('10') 순서.
  · 리그는 스냅샷을 **받은 다음 날부터** 쓴다(`backtest_dynamic.get_dated_universe`·`dated_on`) — 지난 기록은 그대로.
  · 쓰지 않는다(그날 파일 없음 → 리그는 지난 목록 그대로): 코스피·코스닥 조회 중 하나라도 실패하거나 빈 목록 ·
    시총이 있는 코스피(거래소) 종목이 MIN_KOSPI 미만 · 같은 날 파일이 이미 있음(스냅샷은 기록 — 고쳐 쓰지 않는다).
    조회 실패를 '종목 없음'으로 믿지 않는다(작업 규칙 5).
  · 언제: I3 리그가 그 달 스냅샷이 없으면 그날 기록을 다 쓴 뒤 받는다(`i3_shadow.refresh_universe` — 보통 그 달 첫 실행,
    실패하면 다음 실행이 다시). 손으로: `python scripts/universe_snapshot.py`.
"""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402

SNAP_DIR = _ROOT / "docs_cache"
MARKETS = ("0", "10")            # 코스피 · 코스닥 (옛 수집기와 같은 순서)
MIN_KOSPI = 800                  # 시총이 있는 거래소 종목 — 10-21 914 · 08-28 913. 이보다 적으면 깨진 응답으로 본다
TOP_N = 100                      # 리그가 쓰는 상위 수(바뀐 종목 보고용)


def to_row(s: dict) -> dict:
    """키움 ka10099 한 줄 → 스냅샷 한 줄(옛 `_universe_kiwoom._fetch_from_kiwoom` 과 같은 칸·같은 계산 —
    둘 중 하나라도 정수가 아니면 둘 다 0)."""
    try:
        last_price = int(s.get("lastPrice", "0") or 0)
        list_count = int(s.get("listCount", "0") or 0)
    except ValueError:
        last_price, list_count = 0, 0
    return {"code": s.get("code", ""), "name": s.get("name", ""), "market": s.get("marketName", ""),
            "size": s.get("upSizeName", ""), "sector": s.get("upName", ""), "kind": s.get("kind", ""),
            "last_price": last_price, "list_count": list_count, "market_cap": last_price * list_count,
            "state": s.get("state", ""), "warn": s.get("orderWarning", "0")}


def check(rows: list[dict]) -> str | None:
    """쓰면 안 되는 스냅샷이면 까닭, 괜찮으면 None."""
    n = sum(1 for r in rows if r.get("market") in ("거래소", "KOSPI") and r.get("market_cap", 0) > 0)
    if n < MIN_KOSPI:
        return f"시총이 있는 코스피 종목 {n}개 < {MIN_KOSPI} — 깨진 응답으로 보고 쓰지 않는다"
    return None


def path_for(day: str, cache_dir: Path | None = None) -> Path:
    return Path(cache_dir or SNAP_DIR) / f"universe_kiwoom_{day.replace('-', '')}.json"


def newest_day(cache_dir: Path | None = None) -> str:
    """가장 최근 스냅샷 받은 날 'YYYY-MM-DD'(없으면 '')."""
    files = sorted(Path(cache_dir or SNAP_DIR).glob("universe_kiwoom_*.json"))
    if not files:
        return ""
    s = files[-1].stem[-8:]
    return f"{s[:4]}-{s[4:6]}-{s[6:]}"


def write(rows: list[dict], day: str, cache_dir: Path | None = None) -> Path:
    """검사 → 원자적 쓰기. 같은 날 파일이 있으면 FileExistsError, 검사 실패면 ValueError(파일 안 만듦)."""
    path = path_for(day, cache_dir)
    if path.exists():
        raise FileExistsError(f"{path.name} 이미 있음 — 스냅샷은 고쳐 쓰지 않는다")
    why = check(rows)
    if why:
        raise ValueError(why)
    AIO.write_text(path, json.dumps(rows, ensure_ascii=False, indent=2))
    return path


async def fetch() -> tuple[list[dict] | None, str]:
    """(스냅샷 줄들, '') 또는 (None, 실패 까닭)."""
    import kiwoom_read as K  # noqa: N811
    out: list[dict] = []
    for market in MARKETS:
        rows, r = await K.stock_list(market)
        if not r.ok or not rows:
            return None, f"종목 목록 {market}: {r.why() if not r.ok else '빈 목록'}"
        out.extend(to_row(s) for s in rows)
    return out, ""


def changes(old_rows: list[dict] | None, new_rows: list[dict], top_n: int = TOP_N) -> dict:
    """상위 top_n 에 새로 든 종목·빠진 종목 — [(코드, 이름, 옛 순위, 새 순위)] (순위는 1부터, 150 밖이면 None)."""
    from src.mcp_servers.trend_mcp.market_data import top_codes
    old = top_codes(old_rows or [])
    new = top_codes(new_rows)
    names = {str(r.get("code", "")).zfill(6): r.get("name", "") for r in (old_rows or []) + new_rows}

    def rank(lst, c):
        return lst.index(c) + 1 if c in lst else None
    came = [c for c in new[:top_n] if c not in old[:top_n]]
    left = [c for c in old[:top_n] if c not in new[:top_n]]
    return {"in": [(c, names.get(c, ""), rank(old, c), rank(new, c)) for c in came],
            "out": [(c, names.get(c, ""), rank(old, c), rank(new, c)) for c in left]}


async def refresh(day: str, cache_dir: Path | None = None) -> dict:
    """받아서 쓴다 → {'ok', 'path', 'prev', 'in', 'out', 'why'}. 예외를 밖으로 던지지 않는다(리그 기록 뒤에 부른다)."""
    prev = newest_day(cache_dir)
    res = {"ok": False, "day": day, "prev": prev, "path": "", "in": [], "out": [], "why": ""}
    try:
        rows, why = await fetch()
        if rows is None:
            res["why"] = why
            return res
        old = json.loads(path_for(prev, cache_dir).read_text(encoding="utf-8")) if prev else None
        res["path"] = str(write(rows, day, cache_dir))
        res.update(changes(old, rows))
        res["ok"] = True
    except Exception as e:  # noqa: BLE001
        res["why"] = f"{type(e).__name__}: {str(e)[:200]}"
    return res


def summary(res: dict) -> str:
    """텔레그램·화면 한 줄."""
    if not res["ok"]:
        return f"⚠️ [I3 리그] 유니버스 스냅샷 못 받음 — 지난 목록({res['prev'] or '없음'}) 그대로 · {res['why']}"
    def fmt(xs):
        return ", ".join(f"{n or c}({o or '150밖'}→{w or '150밖'})" for c, n, o, w in xs) or "없음"
    return (f"🗂️ [I3 리그] 유니버스 스냅샷 {res['day']} — 시총 상위 {TOP_N} 중 {len(res['in'])}종목 교체, "
            f"다음 날부터(지난 기록 그대로). 들어옴 {fmt(res['in'])} · 나감 {fmt(res['out'])}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    res = asyncio.run(refresh(datetime.now().strftime("%Y-%m-%d")))
    print(summary(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
