"""실험 몫 아침 매매 — 손절선(안전장치)·목표 익절 (2026-12-14, 사전 선언 · `lab_morning_exit` 다음).

운용자 12-14(추적 매도 검증 '통과 없음 → 10시 유지'를 듣고): "근대 안전장치로 손절라인은 있어야하고, 10시이전라도 목표 퍼센트 되면
파는게 있는게 좋을거 같은데".
  · 손절선 = **운용자 결정으로 둔다**(안전장치 — 있느냐 없느냐는 재지 않는다). 검증은 **높이만** 고른다.
  · 목표 익절 = 수익을 위한 장치 — `lab_morning_exit` 와 같은 조건을 통과할 때만 넣는다.

선언 (측정 전 — 결과를 보고 고치면 무효)
---------------------------------------
자료·들어감·판단·체결은 `lab_morning_exit` 그대로(같은 36일 · 두 쪽 다 · 매 분 봉 종가로 보고 다음 봉 시가 · 개장+5분 봉 종가부터 ·
마감 10:00 — 운용자 "10시 이전이라도"). 선은 **들어간 값(시가) 기준 고정**:
  S10·S15·S20  손절 −1.0·−1.5·−2.0% — 봉 종가 ≤ 시가 × (1 − s) 면 판다
  P05·P10·P15  목표 +0.5·+1.0·+1.5% — 봉 종가 ≥ 시가 × (1 + p) 면 판다
잣대   d = r(후보) − r(BASE 10:00) 거래마다 · 날마다 두 종목 평균 → D̄ (`lab_morning_exit.measure` 와 같은 셈).
채택   손절: D̄ ≥ −STOP_TOL(거래당 −1bp = −0.01%) 인 것 중 **가장 좁은 선**(보호가 큰 쪽) — 없으면 **가장 넓은 S20**
             (운용자가 선을 두기로 했다 — 그때는 '평균을 깎는 보험'이라고 보고한다). 앞·뒤 절반과 가장 나쁜 거래는 보고.
       목표: (1) D̄ > 0 · (2) 앞·뒤 절반 둘 다 > 0 · (3) 세 높이 D̄ 중앙값 > 0 → 통과한 것 중 D̄ 가장 큰 것, 없으면 **목표 익절 없음**.
       고른 손절 + (있으면) 목표를 함께 쓴 값을 마지막에 보고만 한다(둘이 같은 거래에서 먼저 걸린 쪽으로 판다).
       t 값·시험 횟수 장부 통과선은 보고만(출구 방식 고르기 — `lab_exec_timing`·`lab_morning_exit` 와 같은 성격).
같은 자료를 두 번째로 잰다 — 시험 횟수 장부에 +6. 앞 측정에서 '10시 전에 일찍 팔면 좋아지지 않았다'를 이미 봤다(목표 익절에는 불리한
  쪽으로 아는 것 — 기준은 그대로 둔다).

결과 (12-14 10:26 측정 · 선언 d04748c) — **손절 S20(−2%) · 목표 P05(+0.5%) → 실전(`exp_live`, 12-15 아침부터)**
-------------------------------------------------------------------------------------------------------
표본 71거래 · 36일 · BASE 평균 r +0.031% · 가장 나쁜 거래 −3.24%.
  후보   D̄(bp)    t    앞절반  뒤절반  걸림  가장나쁜  평균r
  S10   −11.4  −1.19  −20.6   −2.3    30   −2.39%  −0.055%   ← 1% 선은 30번 걸리고 평균을 깎는다(되돌아오는 날을 판다)
  S15    −7.2  −0.84  −17.2   +2.7    14   −2.39%  −0.007%
  S20    −0.6  −0.17   −1.9   +0.8     8   −2.39%  +0.025%   ← 허용(−1bp) 안 유일 → 채택. 가장 나쁜 거래 −3.24 → −2.39%
  P05    +4.9  +0.51   +5.1   +4.6    47   −3.24%  +0.084%   ← 세 조건 통과, 가장 큼 → 채택
  P10    +4.6  +0.63  +10.9   −1.7    31   −3.24%  +0.075%   (뒤 절반 −)
  P15    +3.0  +0.55   +5.9   +0.1    15   −3.24%  +0.061%
  목표 세 높이 중앙값 +4.6bp. 함께(S20 + P05, 보고만): D̄ +4.3bp · t 0.51 · 앞 +3.2 · 뒤 +5.4 · 걸림 55 · 가장 나쁜 거래 −2.39%.
읽기: 손절은 넓어야 평균을 덜 깎는다(좁은 선은 추적 매도처럼 소음에 걸린다) — −2% 는 '큰 낙폭만 자르는 보험'. 목표 +0.5% 는 세 조건을
  넘었지만 t 0.51 — 36일로는 우연과 구별 안 된다(참고 통과선 3.57). 걸리는 날이 66%라 사실상 '오르면 일찍 확정'하는 규칙이 된다.
  석 달 점검(2027-03-08)에 12-14 뒤 자료로 다시 잰다(실제 체결 기록과 함께).
운용자 결정(12-14 낮, 실전 전): 손절 −5%(docs §17) → 같은 날 **손절 −2.5% · 목표 +1.5% · 10시에 다 팔기**
  (`exp_live.OPERATOR_STOP`·`OPERATOR_TARGET`, docs §18). 같은 36일로 10시 대비 +0.0bp(손절 4 · 목표 15번) — 보고만.
  이 모듈의 후보·선택(S20·P05)은 그대로 둔다(석 달 점검에 같은 코드로 다시 잰다).
운용자 결정(12-16 낮, 첫 3일 "한끗 차이로 이익이 안 나온다"): **목표 +0.5%(= P05)** · 손절 −2.5% 그대로 → 12-17 아침부터(docs §20).
  같은 36일로 −2.5%·+0.5% 는 10시 대비 +1.8bp(손절 4 · 목표 47번) — 보고만.
"""
from __future__ import annotations

import statistics
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_morning_exit as E  # noqa: E402
import lab_trials as LT  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
CHECK_FROM = 5               # 개장+5분 봉 종가부터 본다(첫 매도 09:06 — LP 호가 의무 전엔 팔지 않는다)
DEADLINE = E.BASE_AT         # 10:00
STOPS = {"S10": 0.010, "S15": 0.015, "S20": 0.020}
TARGETS = {"P05": 0.005, "P10": 0.010, "P15": 0.015}
STOP_TOL = 0.0001            # 거래당 −1bp 까지는 '평균을 깎지 않는다'로 본다(보험료 한도)
FALLBACK_STOP = "S20"
TRIAL_SOURCE = "scripts/lab_morning_stop.py"


def exit_lines(bars: dict[int, dict], stop: float | None, target: float | None,
               check_from: int = CHECK_FROM, deadline: int = DEADLINE) -> tuple[float, int, str] | None:
    """(판 값, 판 봉의 개장 뒤 분, 'stop'|'target'|'time'). 봉 k(≥ check_from) 종가가 선을 넘으면 다음 봉 시가 — 실전과 같은 꼴."""
    entry = float(bars[0]["o"])
    lo = entry * (1 - stop) if stop else None
    hi = entry * (1 + target) if target else None
    for k in range(check_from, deadline):
        b = bars.get(k)
        if b is None:
            continue
        c = float(b["c"])
        why = "stop" if lo is not None and c <= lo else "target" if hi is not None and c >= hi else None
        if why:
            nxt = E._open_at_or_after(bars, k + 1)
            if nxt is None or nxt[1] > deadline:
                nxt = E._open_at_or_after(bars, deadline)
            return (nxt[0], nxt[1], why) if nxt else None
    b = E._open_at_or_after(bars, deadline)
    return (b[0], b[1], "time") if b else None


def _stats(trades: list, key: str, days: list[str]) -> dict:
    half = len(days) // 2
    per_day: dict[str, list[float]] = {}
    for t in trades:
        per_day.setdefault(t["day"], []).append(t[key][0] - t["base"])
    dd = [statistics.fmean(per_day[d]) for d in days]
    n, mean = len(dd), statistics.fmean(dd)
    sd = statistics.stdev(dd) if n > 1 else 0.0
    return {"D": mean, "t": mean / (sd / n ** 0.5) if sd > 0 else float("nan"),
            "D_first": statistics.fmean(dd[:half]), "D_second": statistics.fmean(dd[half:]),
            "hits": sum(1 for t in trades if t[key][1] != "time"),
            "worst": min(t[key][0] for t in trades), "mean_r": statistics.fmean(t[key][0] for t in trades)}


def measure(smp=None, stop_pick: str | None = None, target_pick: str | None = None) -> dict:
    smp = smp if smp is not None else E.sample()
    cands = {**{n: (s, None) for n, s in STOPS.items()}, **{n: (None, p) for n, p in TARGETS.items()}}
    if stop_pick or target_pick:
        cands["COMBO"] = (STOPS.get(stop_pick or ""), TARGETS.get(target_pick or ""))
    trades = []
    for d, c, bars in smp:
        entry = float(bars[0]["o"])
        b = E.exit_base(bars)
        if b is None:
            continue
        row = {"day": d, "code": c, "base": b[0] / entry - 1}
        for name, (s, p) in cands.items():
            e = exit_lines(bars, s, p)
            if e is None:
                break
            row[name] = (e[0] / entry - 1, e[2])
        else:
            trades.append(row)
    days = sorted({t["day"] for t in trades})
    return {"n_trades": len(trades), "n_days": len(days),
            "base_worst": min(t["base"] for t in trades), "base_mean": statistics.fmean(t["base"] for t in trades),
            "cand": {n: _stats(trades, n, days) for n in cands}}


def judge(res: dict) -> dict:
    c = res["cand"]
    ok_stops = [n for n in STOPS if c[n]["D"] >= -STOP_TOL]
    stop = min(ok_stops, key=lambda n: STOPS[n]) if ok_stops else FALLBACK_STOP
    med = statistics.median(c[n]["D"] for n in TARGETS)
    tgt_ok = {n: (c[n]["D"] > 0, c[n]["D_first"] > 0 and c[n]["D_second"] > 0, med > 0) for n in TARGETS}
    passing = [n for n, cs in tgt_ok.items() if all(cs)]
    target = max(passing, key=lambda n: c[n]["D"]) if passing else None
    n_trials = LT.total_through(TRIAL_SOURCE)
    return {"stop": stop, "stop_within_tol": bool(ok_stops), "target": target, "target_ok": tgt_ok,
            "target_median": med, "trials": n_trials, "hurdle_t": LT.hurdle_t(n_trials)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = measure()
    j = judge(res)
    print(f"[lab_morning_stop] {datetime.now():%Y-%m-%d %H:%M} · 표본 {res['n_trades']}거래 · {res['n_days']}일 · "
          f"BASE 평균 r {res['base_mean']:+.3%} · 가장 나쁜 거래 {res['base_worst']:+.2%}")
    print(f"{'후보':5} {'D̄(bp)':>8} {'t':>6} {'앞절반':>7} {'뒤절반':>7} {'걸림':>5} {'가장나쁜':>8} {'평균r':>8}")
    for n, m in res["cand"].items():
        print(f"{n:5} {m['D'] * 1e4:8.1f} {m['t']:6.2f} {m['D_first'] * 1e4:7.1f} {m['D_second'] * 1e4:7.1f} "
              f"{m['hits']:5d} {m['worst']:+8.2%} {m['mean_r']:+8.3%}")
    print(f"→ 손절 {j['stop']}" + ("" if j["stop_within_tol"] else " (허용 안에 든 선 없음 — 운용자 결정으로 가장 넓은 선)")
          + f" · 목표 {j['target'] or '없음'} (목표 조건 {({k: ''.join('O' if x else 'X' for x in v) for k, v in j['target_ok'].items()})}"
          f" · 중앙값 {j['target_median'] * 1e4:+.1f}bp) · 참고 통과선 t ≥ {j['hurdle_t']:.2f}(누적 {j['trials']})")
    combo = measure(stop_pick=j["stop"], target_pick=j["target"])["cand"]["COMBO"]
    print(f"   함께(보고만): D̄ {combo['D'] * 1e4:+.1f}bp · t {combo['t']:.2f} · 앞 {combo['D_first'] * 1e4:+.1f} · "
          f"뒤 {combo['D_second'] * 1e4:+.1f} · 걸림 {combo['hits']} · 가장 나쁜 거래 {combo['worst']:+.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
