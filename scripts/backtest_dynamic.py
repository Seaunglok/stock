"""실제 운영과 동일한 동적 유니버스 백테스트.

매 거래일마다:
  1. pykrx로 그날 거래대금 상위 50종목 조회 (실제 production 로직과 동일)
  2. MA20 필터 + 갭 필터(4%/8% 하이브리드) 적용
  3. closing_bet 기술점수 계산
  4. 점수 >= threshold인 상위 top_n 픽
  5. 다음 거래일 시초가 매도 → 익일 수익률 집계

캐시: docs_cache/dynamic_universe/{date}.json — 일자별 top50 결과
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime, timedelta
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import contextlib, io
import FinanceDataReader as fdr

from src.mcp_servers.closing_bet_mcp.scorer import compute_technical_scores

CACHE_DIR = Path(__file__).parent.parent / "docs_cache" / "dynamic_universe"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
OHLCV_CACHE = Path(__file__).parent.parent / "docs_cache" / "ohlcv"
OHLCV_CACHE.mkdir(parents=True, exist_ok=True)

MIN_VALUE_KRW = 1_000 * 10**8  # 1000억

# 시장 시계열 소스 — KRX 지수 API 인증화(2026-07) 이후 ^KS11/pykrx 지수가 모두 막혔다.
# ETF 는 개별종목 경로라 여전히 조회된다. KODEX 200 은 KOSPI200 추종이라 대형주 유니버스의
# 벤치마크로는 오히려 더 맞는다(RS 게이트가 시총 상위 100 을 상대로 재는 것이므로).
_MARKET_FALLBACKS = (("069500", "KODEX 200"), ("102110", "TIGER 200"))
_MARKET_MEMO: dict = {}


def get_market_series(start: str, end: str) -> tuple[list[str], list[float]]:
    """(영업일 리스트 'YYYY-MM-DD', 종가 리스트) — ^KS11 우선, 실패 시 KOSPI200 ETF 폴백.

    **폴백이 걸리면 벤치마크가 바뀌므로 절대 수치를 과거 실행과 비교하면 안 된다.**
    한 번의 실행 안에서는 모든 변형이 같은 시계열을 쓰므로 변형 간 비교는 유효하다.
    """
    key = (start, end)
    if key in _MARKET_MEMO:
        return _MARKET_MEMO[key]
    # ⚠️ 심볼의 캐럿을 떼면 안 된다. FDR 에서 "^KS11" 은 Yahoo 계열 경로로 조회되지만
    #    "KS11" 은 KRX 지수 엔드포인트로 가 인증 요구(LOGOUT)에 걸린다 — 2026-07 인증화 이후.
    for sym, label in (("^KS11", "KOSPI"),) + _MARKET_FALLBACKS:
        try:
            df = fdr.DataReader(sym, start, end)
            if df is None or df.empty or "Close" not in df:
                continue
            dates = [d.strftime("%Y-%m-%d") for d in df.index]
            closes = [float(c) for c in df["Close"].values]
            pairs = [(d, c) for d, c in zip(dates, closes) if c == c and c > 0]
            if len(pairs) < 60:
                continue
            if sym != "^KS11":
                print(f"  ⚠️ KOSPI 지수 조회 실패 → {label}({sym}) 로 대체. "
                      f"벤치마크가 다르므로 과거 실행 수치와 직접 비교 금지.")
            res = ([d for d, _ in pairs], [c for _, c in pairs])
            _MARKET_MEMO[key] = res
            return res
        except Exception:
            continue
    raise RuntimeError("시장 시계열을 구할 수 없습니다(^KS11·KOSPI200 ETF 전부 실패)")


def _suppress():
    return contextlib.redirect_stdout(io.StringIO())


def get_broad_universe() -> list[str]:
    """KOSPI 시가총액 상위 ~150종목 (kiwoom universe cache 기반).

    2026-08-17: 구현이 trend_mcp.market_data 로 이동했다. 과거엔 반대 방향이었다 —
    순수 도메인(market_data)이 sys.path 에 scripts/ 를 끼워넣고 이 함수를 import 해서,
    데몬의 유니버스 조회가 이 모듈(pykrx·FDR·closing_bet scorer)을 전이 import 했다.
    라이브와 백테스트가 **동일 유니버스**를 쓴다는 성질은 그대로 유지된다.
    """
    from src.mcp_servers.trend_mcp.market_data import _broad_codes
    return _broad_codes()


_PIT_POOL_CACHE: dict = {}


def get_pit_pool(pool_n: int = 350, snapshot: str = "") -> list[tuple[str, int]]:
    """시점별(point-in-time) 유니버스용 후보 풀 — [(code, 상장주식수)].

    `get_broad_universe()` 는 **오늘 시총 상위 150** 이라, 과거 구간에 소급 적용하면
    "그 사이에 상위로 올라온 종목"을 과거에 미리 아는 셈이 된다(look-ahead). 스냅샷에는
    KOSPI 920 종목의 상장주식수가 다 들어 있으므로, 넓은 풀을 잡아두고 각 날짜에서
    `종가 × 상장주식수` 로 순위를 다시 매기면 그 편향을 상당 부분 걷어낼 수 있다.

    ⚠️ 완전한 제거는 아니다. 풀 자체가 **현재** 시총 상위 pool_n 이라, 과거엔 상위였다가
    지금은 pool_n 밖으로 떨어진 종목은 복원되지 않는다. 상장주식수도 현재값 고정이라
    증자/감자/액면분할은 반영하지 않는다. 남는 편향의 방향은 여전히 **수치를 부풀리는** 쪽이다.

    snapshot: 'YYYYMMDD' 로 특정 스냅샷을 고정한다(빈 값=최신). 스냅샷 간 결과 비교(강건성
    점검)용 — 없는 날짜면 조용히 최신으로 대체하지 않고 실패한다(대체하면 비교가 무의미해진다).
    """
    key = (pool_n, snapshot)
    if key in _PIT_POOL_CACHE:
        return _PIT_POOL_CACHE[key]
    cache_dir = Path(__file__).parent.parent.joinpath("docs_cache")
    if snapshot:
        snap = cache_dir / f"universe_kiwoom_{snapshot}.json"
        if not snap.exists():
            raise FileNotFoundError(f"스냅샷 없음: {snap.name}")
        snaps = [snap]
    else:
        snaps = sorted(cache_dir.glob("universe_kiwoom_*.json"), reverse=True)
    if not snaps:
        raise RuntimeError("docs_cache/universe_kiwoom_*.json 없음")
    raw = json.loads(snaps[0].read_text(encoding="utf-8"))
    kospi = [s for s in raw
             if s.get("market") in ("거래소", "KOSPI")
             and s.get("market_cap", 0) > 0 and s.get("list_count", 0) > 0]
    kospi.sort(key=lambda s: -s["market_cap"])
    out = [(str(s["code"]).zfill(6), int(s["list_count"])) for s in kospi[:pool_n]]
    _PIT_POOL_CACHE[key] = out
    return out


SNAP_DIR = Path(__file__).parent.parent / "docs_cache"
_DATED_CACHE: dict = {}


def get_dated_universe(top_n: int, since: str, cache_dir: Path | None = None) -> list[tuple[str, list[str]]]:
    """날짜별 유니버스(2026-12-07) — [(스냅샷 받은 날 'YYYY-MM-DD', 그 스냅샷의 KOSPI 시총 상위 top_n)] 날짜 오름차순.

    since(YYYY-MM-DD) 에 쓰던 스냅샷(since **전에** 받은 것 중 가장 최근)부터 그 뒤 스냅샷 전부. 스냅샷은 받은 날
    **다음 날부터** 쓴다(`dated_on`). 그래서 새 스냅샷을 받아도 지난 날짜는 그때 쓰던 목록 그대로 — I3 리그는 매일
    실전 시작일부터 다시 재생하므로, 최신 목록을 과거에 소급하는 `get_broad_universe` 를 쓰면 스냅샷을 바꿀 때마다
    리그의 지난 기록이 바뀐다(10-21 소급 하니스 MAR 0.96 → 0.66 과 같은 종류). 고르는 규칙은 `_broad_codes` 와 같다
    (`market_data.top_codes`). since 전에 받은 스냅샷이 없으면 그날 쓰던 목록을 모르므로 실패한다.
    """
    from src.mcp_servers.trend_mcp.market_data import _warn_if_stale, top_codes
    cache_dir = Path(cache_dir) if cache_dir else SNAP_DIR
    files = sorted(cache_dir.glob("universe_kiwoom_*.json"))
    days = [(f"{f.stem[-8:-4]}-{f.stem[-4:-2]}-{f.stem[-2:]}", f) for f in files]
    key = (top_n, since, str(cache_dir), tuple(d for d, _ in days))
    if key in _DATED_CACHE:
        return _DATED_CACHE[key]
    before = [i for i, (d, _f) in enumerate(days) if d < since]
    if not before:
        raise RuntimeError(f"{since} 전에 받은 유니버스 스냅샷이 없다 — 그날 쓰던 목록을 모른다")
    out = [(d, top_codes(json.loads(f.read_text(encoding="utf-8")), top_n)) for d, f in days[before[-1]:]]
    for d, codes in out:
        if len(codes) < top_n:
            raise RuntimeError(f"스냅샷 {d} 의 KOSPI 종목이 {len(codes)}개 — {top_n} 에 모자란다(깨진 스냅샷)")
    _warn_if_stale(out[-1][0].replace("-", ""))
    _DATED_CACHE[key] = out
    return out


def dated_on(sched: list[tuple[str, object]], date_str: str):
    """그날 쓰는 목록 — 그날 **전에** 받은 스냅샷 중 가장 최근(받은 날 다음 날부터 효력). sched 첫 항목보다 이른 날
    (재생 워밍업)은 첫 항목."""
    cur = sched[0][1]
    for day, codes in sched:
        if day >= date_str:
            break
        cur = codes
    return cur


def get_top50_by_date(yyyymmdd: str, broad: dict[str, list[dict]]) -> list[tuple[str, float]]:
    """broad universe 안에서 그날 거래대금 상위 50.

    broad: code → ohlcv list (미리 로드된 데이터)
    """
    date_fmt = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:]}"
    daily = []
    for code, ohlcv in broad.items():
        for c in ohlcv:
            if c["date"] == date_fmt:
                daily.append((code, c["value"]))
                break
    daily = [(c, v) for c, v in daily if v >= MIN_VALUE_KRW]
    daily.sort(key=lambda x: -x[1])
    return daily[:50]


def get_ohlcv(code: str, end_date: str, days: int = 100) -> list[dict]:
    """역사적 OHLCV (FDR 우선, 캐시 활용)."""
    cache_path = OHLCV_CACHE / f"{code}_{end_date}_{days}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))

    end_dt = datetime.strptime(end_date, "%Y%m%d")
    start_dt = end_dt - timedelta(days=days * 2)  # 영업일 보정
    try:
        df = fdr.DataReader(code, start_dt.strftime("%Y-%m-%d"), end_dt.strftime("%Y-%m-%d"))
        if df.empty:
            return []
        out = []
        for date, row in df.tail(days).iterrows():
            close = float(row["Close"])
            volume = float(row["Volume"])
            out.append({
                "date": date.strftime("%Y-%m-%d"),
                "open":   float(row["Open"]),
                "high":   float(row["High"]),
                "low":    float(row["Low"]),
                "close":  close,
                "volume": volume,
                "value":  volume * close,
            })
        cache_path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        return out
    except Exception:
        return []


def _above_ma20(ohlcv: list[dict]) -> bool:
    if len(ohlcv) < 20:
        return True
    ma20 = sum(c["close"] for c in ohlcv[-20:]) / 20
    return ohlcv[-1]["close"] >= ma20


def _gap_pct(ohlcv: list[dict]) -> float:
    if len(ohlcv) < 2:
        return 0.0
    prev = ohlcv[-2]["close"]
    if prev <= 0:
        return 0.0
    return (ohlcv[-1]["close"] - prev) / prev * 100


def simulate_dynamic(
    start: str,
    end: str,
    threshold: float = 50.0,
    top_n: int = 5,
    gap_mode: str = "current",  # current/strict/none
) -> list[dict]:
    """gap_mode:
      strict:  >= 4% 모두 제외
      current: >= 8% 하드컷 (catalyst 데이터 없어 4-8% 모두 통과)
      none:    갭 필터 없음
    """
    # 영업일 추출 (KOSPI 인덱스 기준)
    kospi = fdr.DataReader("^KS11", start, end)
    dates = [d.strftime("%Y%m%d") for d in kospi.index]
    print(f"백테스트 기간: {start} ~ {end} ({len(dates)} 영업일)")
    print(f"파라미터: threshold={threshold}, top_n={top_n}, gap_mode={gap_mode}")
    print("=" * 70)

    # broad universe 사전 로드 (KOSPI 시총 상위 150)
    universe = get_broad_universe()
    print(f"Broad universe: {len(universe)}종목 로드 중...")
    broad: dict[str, list[dict]] = {}
    # 백테스트 시작일 95영업일 전부터 끝일까지 한 번에 fetch.
    # 11-30 고침: 예전엔 fetch_start 를 계산만 하고 끝날짜 기준 200영업일 고정으로 받아, 구간이 105영업일을 넘으면
    # 앞쪽 날짜에 준비 기간이 없었다(08-27 '--start 무시' 결함과 같은 종류 — 종료한 종가매매 트랙, 옛 결과는 이미 무효).
    warmup = 95
    for idx, code in enumerate(universe, 1):
        h = get_ohlcv(code, dates[-1] if dates else end.replace("-", ""), days=len(dates) + warmup)
        if h:
            broad[code] = h
        if idx % 30 == 0:
            print(f"  [{idx}/{len(universe)}] 로드됨")
    print(f"  → {len(broad)}종목 로드 완료")
    print()

    results = []
    ma20_filtered_total = 0
    gap_filtered_total = 0
    scored_total = 0
    candidate_total = 0

    for i, date_str in enumerate(dates[:-1]):  # 마지막 날은 익일 시초가 없음
        if i < 1:
            continue  # 첫날은 익일 매도 불가
        date_next = dates[i + 1]

        top50 = get_top50_by_date(date_str, broad)
        if not top50:
            continue

        candidates_today = []
        date_fmt = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"

        for code, value in top50:
            full_ohlcv = broad.get(code, [])
            # date_str까지의 데이터만 사용 (lookahead 방지)
            ohlcv = [c for c in full_ohlcv if c["date"] <= date_fmt][-95:]
            if len(ohlcv) < 21:
                continue
            if ohlcv[-1]["date"] != date_fmt:
                continue

            if not _above_ma20(ohlcv):
                ma20_filtered_total += 1
                continue

            gap = _gap_pct(ohlcv)
            if gap_mode == "strict" and gap >= 4.0:
                gap_filtered_total += 1
                continue
            if gap_mode == "current" and gap >= 8.0:
                gap_filtered_total += 1
                continue

            ts = compute_technical_scores(ohlcv)
            scored_total += 1
            score = ts.composite()
            if score >= threshold:
                candidates_today.append({
                    "code": code,
                    "score": score,
                    "gap": gap,
                    "entry": ohlcv[-1]["close"],
                    "ts": ts,
                })

        candidates_today.sort(key=lambda x: -x["score"])
        picks = candidates_today[:top_n]
        candidate_total += len(picks)

        for p in picks:
            next_date_fmt = f"{date_next[:4]}-{date_next[4:6]}-{date_next[6:]}"
            full_ohlcv = broad.get(p["code"], [])
            future = next((c for c in full_ohlcv if c["date"] == next_date_fmt), None)
            if future is None or p["entry"] <= 0:
                continue
            ret_pct = (future["open"] - p["entry"]) / p["entry"] * 100
            # +3% 익절 / -2% 손절 / 그 외는 시초가 청산 (단순 룰)
            results.append({
                "date": date_fmt,
                "code": p["code"],
                "score": p["score"],
                "gap": p["gap"],
                "ret_open": ret_pct,
                "entry": p["entry"],
                "next_open": future["open"],
                "next_high": future["high"],
                "next_low":  future["low"],
                "ts": {
                    "volume_surge": p["ts"].volume_surge,
                    "resistance": p["ts"].resistance_proximity,
                    "candle": p["ts"].candle_shape,
                    "consolidation": p["ts"].consolidation,
                },
            })

        if (i + 1) % 20 == 0:
            print(f"  [{i+1}/{len(dates)}] {date_fmt}: 누적 픽 {len(results)}건")

    print()
    print(f"통계: 채점 {scored_total}회, MA20제외 {ma20_filtered_total}, 갭제외 {gap_filtered_total}")
    print(f"      픽 {candidate_total}회 → 매도성공 {len(results)}건")
    return results


def report(results: list[dict], label: str = "") -> None:
    if not results:
        print(f"{label} 결과 없음")
        return
    n = len(results)
    wins = sum(1 for r in results if r["ret_open"] > 0)
    avg = sum(r["ret_open"] for r in results) / n
    gains = [r["ret_open"] for r in results if r["ret_open"] > 0]
    losses = [r["ret_open"] for r in results if r["ret_open"] <= 0]
    print()
    print(f"=== {label} ===")
    print(f"전체: {n}건  승률 {wins/n*100:.1f}%  평균 {avg:+.2f}%  "
          f"최대익 {max(gains) if gains else 0:+.2f}%  최대손 {min(losses) if losses else 0:+.2f}%")
    print()
    print(f"{'점수':>10}  {'건':>4}  {'승률':>6}  {'평균':>7}")
    for lo, hi in [(40, 50), (50, 55), (55, 60), (60, 70), (70, 100)]:
        bucket = [r for r in results if lo <= r["score"] < hi]
        if not bucket:
            continue
        w = sum(1 for r in bucket if r["ret_open"] > 0)
        a = sum(r["ret_open"] for r in bucket) / len(bucket)
        print(f'  {lo:>3}-{hi:<5}  {len(bucket):>4}  {w/len(bucket)*100:>5.1f}%  {a:>+6.2f}%')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2026-02-01")
    parser.add_argument("--end",   default="2026-05-09")
    parser.add_argument("--threshold", type=float, default=50.0)
    parser.add_argument("--top-n", type=int, default=5)
    parser.add_argument("--gap-mode", choices=["current", "strict", "none"], default="current")
    args = parser.parse_args()

    results = simulate_dynamic(args.start, args.end, args.threshold, args.top_n, args.gap_mode)
    report(results, f"threshold={args.threshold} top_n={args.top_n} gap={args.gap_mode}")


if __name__ == "__main__":
    main()
