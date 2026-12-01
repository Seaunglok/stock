"""단타 대상 ETF 거르기 — 스캐너형 단타(2단계)의 대상 목록 (2026-12-01, 운용자 "2단계 대상거르기 부터 진행해").

왜
--
  운용자(12-01): "ETF 도 KODEX 말고 많이 있을텐데 다 검색해서 조건식이 맞으면 사야되는거 아닌가?" — 공격형 단타가 KODEX200·
  레버리지·인버스만 본다. 폭(서로 다른 기초자산 수)을 넓히면 기회와 거래 수가 는다(그린널드·칸 '적극적 운용의 기본 법칙':
  성과 ≈ 예측력 × √독립 베팅 수). 다만 상장 1,191개 대부분은 ① 같은 지수의 복제(코스피200 만 10여 개) ② 거래가 얇아 호가 차가
  비용 ③ 채권·현금성처럼 하루 움직임이 비용보다 작은 것 — 그대로 다 보면 '같은 것을 여러 번' 사고 비용에 진다.
  → 거래 가능하고 서로 다른 것만 남긴다. 그 위의 매매 규칙(조건식)은 이 목록을 본 뒤 따로 선언하고 앞으로만 기록한다.

선언 (거르기 전 — **수익은 보지 않는다**. 거래 가능성·구조만 본다 → 시험 장부 `lab_trials` 에 넣지 않는다)
  분류     FDR 상장 목록 Category 1 국내 시장지수 · 2 국내 업종·테마 · 3 국내 파생(레버리지·인버스) · 4 해외 주식 · 5 원자재만.
           6 채권 · 7 기타(머니마켓·금리·혼합)는 뺀다 — 하루 움직임이 왕복 비용(약 0.23%)보다 작아 단타 대상이 아니다.
  미리     오늘 거래대금 ≥ PRE_AMOUNT_EOK(10억) 또는 시가총액 ≥ PRE_MARCAP_EOK(500억)인 것만 일봉을 받는다(호출 줄이기 — 둘 다 아래면
           20일 평균 100억은 불가능에 가깝다).
  유동성   최근 LIQ_DAYS(20)거래일 평균 거래대금(거래량 × 종가) ≥ MIN_VALUE_EOK(100억). 30·50억에서 몇 개인지는 보고만.
           근거: 단타 한 번에 수백만~수천만 원을 넣고 빼도 호가 몇 칸 안에서 끝나야 한다 — 하루 100억이면 분당 평균 2,600만 원.
  중복     최근 CORR_DAYS(120)거래일 종가 수익의 |상관| ≥ DUP_CORR(0.95)면 같은 묶음(같은 기초자산 — 레버리지·인버스도 같은 묶음).
           거래대금 큰 순서로 묶음의 첫 종목(기준)과 비교해 넣는다(사슬처럼 번지지 않게). 겹치는 날이 MIN_CORR_DAYS(60) 미만이면
           비교하지 않는다(새로 상장 — 따로 둔다). 0.90·0.98 에서 묶음 수는 보고만.
  대표     묶음마다 1배 롱(이름에 레버리지·2X·인버스가 없는 것) 중 거래대금 1등 = 살 종목, 인버스 중 1등 = 내린 날 살 종목(없으면 롱만).
           레버리지·인버스가 붙은 묶음 = 마감 재조정 수요가 있는 기초자산(CLOSE-H 원리가 성립할 수 있는 곳) — 표시만.
  표시     기초지수 이름·과세 유형은 키움 ka40002(ETF 종목정보) — 해외 주식형은 매매차익이 배당소득(15.4%)으로 과세돼 단타 수익에
           세금이 붙는다. 코스피200 과의 상관(같은 120일)을 붙인다 — 높으면 KODEX200 과 사실상 같은 베팅.
  결과     `data/etf_universe/<날짜>.json`(대상 목록 — 다음 단계 분봉 수집이 읽는다) · 표는 docs/2026-12-01-etf-universe.md.

쓰는 법: `python scripts/lab_etf_universe.py [--date 2026-12-01]` — 일봉은 `docs_cache/lab/etf_universe/<날짜>/` 에 남겨 다시 받지 않는다.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
DECLARED_ON = "2026-12-01"
CATS_IN = {1: "국내 시장지수", 2: "국내 업종·테마", 3: "국내 파생", 4: "해외 주식", 5: "원자재"}
CATS_OUT = {6: "채권", 7: "기타(머니마켓·금리·혼합)"}
PRE_AMOUNT_EOK = 10.0
PRE_MARCAP_EOK = 500.0
LIQ_DAYS = 20
MIN_VALUE_EOK = 100.0
REPORT_VALUE_EOK = (30.0, 50.0)
CORR_DAYS = 120
MIN_CORR_DAYS = 60
DUP_CORR = 0.95
REPORT_CORR = (0.90, 0.98)
LEV_WORDS = ("레버리지", "2X", "2x")
INV_WORDS = ("인버스",)
BENCH = "069500"

OUT_DIR = _ROOT / "data" / "etf_universe"
CACHE_DIR = _ROOT / "docs_cache" / "lab" / "etf_universe"


# ── 순수 함수 ────────────────────────────────────────────────────────────────
def kind(name: str) -> str:
    """'long' · 'lev'(레버리지 롱) · 'inv'(인버스, 2배 포함)."""
    if any(w in name for w in INV_WORDS):
        return "inv"
    if any(w in name for w in LEV_WORDS):
        return "lev"
    return "long"


def group(order: list[str], corr, thr: float = DUP_CORR) -> list[list[str]]:
    """order = 거래대금 큰 순. corr(a, b) → 상관 또는 None(겹치는 날 부족). 묶음의 첫 종목(기준)과 |상관| ≥ thr 인 묶음 중
    가장 가까운 곳에 넣고, 없으면 새 묶음. 기준과만 비교하므로 A~B~C 사슬로 번지지 않는다."""
    groups: list[list[str]] = []
    for c in order:
        best, best_r = None, thr
        for g in groups:
            r = corr(g[0], c)
            if r is not None and abs(r) >= best_r:
                best, best_r = g, abs(r)
        if best is None:
            groups.append([c])
        else:
            best.append(c)
    return groups


def pick(members: list[dict]) -> dict:
    """묶음 대표 — 1배 롱 거래대금 1등, 인버스 1등(1배 우선), 레버리지 1등."""
    by = lambda k: sorted((m for m in members if m["kind"] == k), key=lambda m: -m["value_eok"])  # noqa: E731
    inv = by("inv")
    inv1 = [m for m in inv if not any(w in m["name"] for w in LEV_WORDS)]
    return {"long": (by("long") or [None])[0], "inv": (inv1 or inv or [None])[0], "lev": (by("lev") or [None])[0]}


# ── 자료 ─────────────────────────────────────────────────────────────────────
def listing():
    import FinanceDataReader as fdr
    return fdr.StockListing("ETF/KR")


def _kiwoom_bars(code: str, asof: str):
    """키움 일봉(ka10081, 수정주가) — FDR 이 새 형식 코드(0167A0 등 숫자+영문)를 못 줄 때. 못 받으면 예외(빈 것으로 믿지 않는다)."""
    import pandas as pd
    import kiwoom_read as K
    r = asyncio.run(K.call(K.API["daily"], {"stk_cd": code, "base_dt": asof.replace("-", ""), "upd_stkpc_tp": "1"}))
    rows = (r.data.get("stk_dt_pole_chart_qry") or []) if r.ok else []
    if not rows:
        raise RuntimeError(f"키움 일봉 없음({r.status} {r.detail[:60]})")
    idx = pd.to_datetime([x["dt"] for x in rows], format="%Y%m%d")
    df = pd.DataFrame({"Close": [K.num(x, "cur_prc", abs_val=True) for x in rows],
                       "Volume": [K.num(x, "trde_qty") for x in rows]}, index=idx).sort_index()
    return df[df.index >= pd.Timestamp(asof) - pd.Timedelta(days=260)]


def bars(code: str, asof: str):
    """(일봉(종가·거래량), 출처) — 캐시 우선. asof 까지만. FDR 이 못 주면 키움(12-01 구현 수정: 새 형식 코드 122개를 FDR 이
    HTTPError 로 못 줬다 — SOL AI반도체TOP2플러스·단일종목 레버리지 등 큰 것이 섞여 있어 빼면 결과가 틀린다)."""
    import pandas as pd
    p, pk = CACHE_DIR / asof / f"{code}.csv", CACHE_DIR / asof / f"{code}.kiwoom.csv"
    if p.exists() or pk.exists():
        df = pd.read_csv(p if p.exists() else pk, index_col=0, parse_dates=True)
        return df[df.index <= asof], ("FDR" if p.exists() else "키움")
    try:
        import FinanceDataReader as fdr
        start = (date.fromisoformat(asof) - timedelta(days=260)).isoformat()
        df, src, out = fdr.DataReader(code, start, asof)[["Close", "Volume"]], "FDR", p
    except Exception:  # noqa: BLE001
        df, src, out = _kiwoom_bars(code, asof), "키움", pk
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out)
    return df[df.index <= asof], src


async def etf_info(codes: list[str]) -> dict[str, dict]:
    import kiwoom_read as K
    out = {}
    for c in codes:
        r = await K.call("ka40002", {"stk_cd": c})
        out[c] = ({"index": r.data.get("etfobjt_idex_nm") or "", "tax": r.data.get("etftxon_type") or ""} if r.ok
                  else {"index": "", "tax": "", "error": f"{r.status} {r.detail[:60]}"})
    return out


# ── 실행 ─────────────────────────────────────────────────────────────────────
def run(asof: str) -> dict:
    import pandas as pd
    df = listing()
    total = len(df)
    df["Category"] = df["Category"].astype(int)
    by_cat = df["Category"].value_counts().to_dict()
    cand = df[df["Category"].isin(CATS_IN)]
    pre = cand[(cand["Amount"] / 100 >= PRE_AMOUNT_EOK) | (cand["MarCap"] >= PRE_MARCAP_EOK)]
    rows, rets, fail = {}, {}, []
    for _, x in pre.iterrows():
        c = str(x["Symbol"])
        try:
            b, src = bars(c, asof)
        except Exception as e:  # noqa: BLE001 — 한 종목 실패가 전체를 멈추지 않게(목록에 남긴다)
            fail.append(f"{c} {type(e).__name__}")
            continue
        if len(b) < LIQ_DAYS:
            fail.append(f"{c} 일봉 {len(b)}일")
            continue
        tail = b.tail(LIQ_DAYS)
        value = float((tail["Close"] * tail["Volume"]).mean() / 1e8)
        rows[c] = {"code": c, "name": str(x["Name"]), "cat": int(x["Category"]), "kind": kind(str(x["Name"])),
                   "value_eok": round(value, 1), "marcap_eok": float(x["MarCap"]), "days": len(b),
                   "src": src}
        rets[c] = b["Close"].pct_change().tail(CORR_DAYS)
    counts = {f"{t:g}억": sum(1 for r in rows.values() if r["value_eok"] >= t) for t in (*REPORT_VALUE_EOK, MIN_VALUE_EOK)}
    keep = sorted((c for c, r in rows.items() if r["value_eok"] >= MIN_VALUE_EOK), key=lambda c: -rows[c]["value_eok"])
    R = pd.DataFrame({c: rets[c] for c in keep})
    if BENCH in rets and BENCH not in R:
        R[BENCH] = rets[BENCH]
    C = R.corr(min_periods=MIN_CORR_DAYS)

    def corr(a, b):
        v = C.at[a, b] if a in C.index and b in C.columns else float("nan")
        return None if pd.isna(v) else float(v)
    groups = group(keep, corr)
    report_groups = {f"{t:g}": len(group(keep, corr, t)) for t in REPORT_CORR}
    out_groups = []
    for g in groups:
        mem = [rows[c] for c in g]
        p = pick(mem)
        base = p["long"] or p["lev"] or mem[0]
        rb = corr(base["code"], BENCH) if base["code"] != BENCH else 1.0
        out_groups.append({"anchor": g[0], "members": mem, "long": p["long"], "inv": p["inv"], "lev": p["lev"],
                           "value_eok": round(sum(m["value_eok"] for m in mem), 1),
                           "corr_kospi200": None if rb is None else round(rb, 3),
                           "flow": bool(p["inv"] or p["lev"]), "cat": base["cat"]})
    out_groups.sort(key=lambda g: -g["value_eok"])
    reps = sorted({m["code"] for g in out_groups for m in (g["long"], g["inv"]) if m})
    info = asyncio.run(etf_info(reps))
    for g in out_groups:
        for k in ("long", "inv"):
            if g[k]:
                g[k] = {**g[k], **info.get(g[k]["code"], {})}
    return {"asof": asof, "declared_on": DECLARED_ON, "total": total, "by_category": {str(k): v for k, v in by_cat.items()},
            "in_categories": len(cand), "prefiltered": len(pre), "measured": len(rows), "fail": fail,
            "liquid_counts": counts, "kept": len(keep), "groups_n": len(out_groups), "groups_at": report_groups,
            "groups": out_groups}


def table(res: dict) -> str:
    lines = ["| # | 살 종목(1배) | 인버스 | 분류 | 기초지수 | 묶음 거래대금(억/일) | 코스피200 상관 | 과세 |",
             "|---|---|---|---|---|---|---|---|"]
    for i, g in enumerate(res["groups"], 1):
        lo, iv = g["long"], g["inv"]
        name = f"{lo['name']}({lo['code']})" if lo else f"(1배 없음 — {g['lev']['name'] if g['lev'] else g['members'][0]['name']})"
        inv = f"{iv['name']}({iv['code']})" if iv else "—"
        idx = (lo or {}).get("index") or (iv or {}).get("index") or ""
        rc = "" if g["corr_kospi200"] is None else f"{g['corr_kospi200']:.2f}"
        lines.append(f"| {i} | {name} | {inv} | {CATS_IN.get(g['cat'], g['cat'])} | {idx} | {g['value_eok']:,.0f} | {rc} | "
                     f"{(lo or iv or {}).get('tax', '')} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")
    ap = argparse.ArgumentParser(description="단타 대상 ETF 거르기(12-01 선언) — 수익은 보지 않는다")
    ap.add_argument("--date", default=date.today().isoformat())
    a = ap.parse_args(argv)
    res = run(a.date)
    AIO.write_text(OUT_DIR / f"{a.date}.json", json.dumps(res, ensure_ascii=False, indent=2))
    print(f"[etf_universe] 상장 {res['total']} → 분류 {res['in_categories']} → 미리 {res['prefiltered']} → 일봉 {res['measured']}"
          f" → 20일 평균 ≥ {MIN_VALUE_EOK:g}억 {res['kept']} → 묶음 {res['groups_n']} (상관 {DUP_CORR})")
    print(f"  거래대금 기준별 {res['liquid_counts']} · 상관 기준별 묶음 {res['groups_at']} · 실패 {len(res['fail'])}")
    print(table(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
