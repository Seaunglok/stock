"""실험 몫 아침 매매의 출구 — 10시 고정 매도 vs 흐름을 따라가는 추적 매도 (2026-12-14, 사전 선언).

운용자 12-14 아침(첫 실매매 TIGER 200 4주 09:00 79,950 → 10:00 80,100, 그사이 09:45 80,340):
  "10시에 바로 파는거 보다 흐름을 봐서 제일 높을때 파는게 좋을거 같어" → "실전도 바꾸자. 검증은 지난데이터들로 검증하자".
'제일 높을 때'는 지나야 안다 — 실시간으로 쓸 수 있는 꼴은 **산 뒤 최고가에서 X% 내려오면 판다(추적 매도)**. 그 꼴을 지난 1분봉으로 잰다.

선언 (측정 전 — 결과를 보고 고치면 무효)
---------------------------------------
자료   `data/minute/069500`(KODEX200 — TIGER 200 과 같은 코스피200, TIGER 200 분봉은 모으지 않았다) · `data/minute/114800`(KODEX 인버스),
       2026-10-23 ~ **2026-12-11**(DATA_END). 12-14 는 이 생각이 나온 날이라 뺀다(작업 규칙 1 — 결과를 보고 떠올린 아이디어).
       (날짜, 종목)마다 개장 봉(첫 봉 = 그날 개장 시각, 수능 11-19 는 10:00)과 개장+120분 봉까지 있어야 쓴다 — 모든 후보가 같은 표본.
들어감 개장 봉 시가(= 시가 동시호가 체결가). 방향 판단(N4)의 과거가 없으므로 **두 쪽 모두** 산 것으로 잰다(KODEX200 롱 · 인버스 롱 —
       판단이 동전이어도 출구의 차이는 이 평균으로 나타난다).
판단·체결 매 분 봉 **종가**로 본다(실전은 매 분 경계 몇 초 뒤 현재가를 읽는다 = 직전 봉 종가) → 걸리면 **다음 봉 시가**에 판다(장중 시장가).
       최고가 = max(들어간 값, 그 뒤 봉 종가들) — 실전이 볼 수 있는 값만(봉 안의 고가는 쓰지 않는다).
후보   BASE  개장+60분 봉 시가(10:00, 현행)
       T03·T05·T10  추적 X = 0.3·0.5·1.0% — 개장+5분 봉 종가부터 본다(첫 매도 09:06 — 09:00~09:05 는 ETF 유동성공급자 호가 의무가 없다),
                    안 걸리면 10:00 (마감 시각은 그대로, 더 일찍만 판다)
       L03·L05·L10  추적 X = 0.3·0.5·1.0% — 개장+59분 봉 종가부터 본다(10:00 에 이미 X 내려와 있으면 BASE 와 같이 10:00, 아니면 들고
                    간다), 안 걸리면 **11:00**(개장+120분) 시가 — '10시에 바로 팔지 말고 흐름을 보자'
잣대   거래마다 r = 판 값 ÷ 들어간 값 − 1(비용은 후보 모두 같다 — 매수 1번·시장가 매도 1번), d = r(후보) − r(BASE).
       날마다 d 를 두 종목 평균 → 날 수 N 의 평균 D̄.
채택   (1) D̄ > 0 · (2) 앞 절반·뒤 절반(날짜순) 둘 다 D̄ > 0 · (3) 같은 계열 세 X 의 D̄ 중앙값 > 0(이웃도 좋아야 — 운 좋은 X 하나 거름)
       → 통과한 것 중 D̄ 가장 큰 것을 실전 출구로. 통과가 없으면 **10시 고정 유지**(운용자에게 결과 보고).
       t 값과 시험 횟수 장부 통과선(`lab_trials.hurdle_t`)은 **보고만** — 36일로는 작은 차이를 가를 힘이 없다. 이것은 새 수익원 주장이
       아니라 출구(체결) 방식 고르기다(`lab_exec_timing` 과 같은 성격). 운용자가 실전 변경을 정했고, 이 판정은 어느 꼴로 바꿀지·바꿔도
       되는지를 가른다. 석 달 점검(2027-03-08)에 실제 기록으로 다시 본다.
알고 있던 것 이 기간을 공격형 리그 ORB 진단(12-03)에서 봤다 — 손절폭 0.68% < 하루 폭 4.2% 라 좁은 손절이 소음에 걸렸다. 그래서
       X 에 넓은 1.0% 를 넣었다(좁은 것만 재지 않게). 12-14 하루(측정에서 뺌)에선 T03 이 09:03, T05 가 09:04 에 걸리는 모양이었다
       (선언 전 대화에서 본 것 — 단 그때는 09:05 전 매도 금지를 넣지 않았다).

결과 (12-14 10:20 측정 · 선언 fafaa75) — **통과 없음 → 10시 고정 유지**
----------------------------------------------------------------------
표본 71거래 · 36일(10-23~12-11, 069500 36 · 114800 35 — 10-23 인버스는 오후 봉만). BASE 평균 r +0.031%.
  후보   D̄(bp)    t    앞절반  뒤절반  이김  같음  평균 판 분   조건
  T03    −7.2  −1.47   −8.2   −6.3   46%   1%    10.2      ✗✗✗  ← 두 절반 다 손해: 0.3% 되돌림은 소음이라 일찍 팔고 반등을 놓친다
  T05    +0.6  +0.07   +4.5   −3.4   45%   7%    17.1      ○✗✗
  T10    −0.1  −0.01  −12.7  +12.5   38%  32%    35.0      ✗✗✗
  L03    +1.2  +0.64   −2.0   +4.4    8%  76%    62.5      ○✗○  (76% 는 10시에 이미 0.3% 내려와 있어 BASE 와 같다)
  L05    +0.6  +0.17   +3.9   −2.8   10%  65%    65.8      ○✗○
  L10    +8.4  +0.92  +17.3   −0.4   21%  41%    79.6      ○✗○  (인버스 쪽 +27.4 · KODEX200 쪽 −7.2 — 한쪽 덕)
  계열 중앙값 T −0.1bp · L +1.2bp. 참고 통과선 t ≥ 3.56(누적 133) — 가장 큰 |t| 1.47.
읽기: 10시 안에서 일찍 파는 쪽(T)은 좋아지지 않고 좁을수록 나쁘다(12-03 ORB 진단과 같은 모양). 11시까지 끌고 가는 쪽(L)은 평균이
  조금 + 지만 두 절반 중 한쪽에서 뒤집힌다 — 36일로는 동전과 구별되지 않는다. 석 달 점검(2027-03-08)에 이 코드를 DATA_START·END 만
  12-14 뒤로 옮겨 다시 재면 미공개 구간 확인이 된다(선언·후보·조건은 그대로).
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime, time as dtime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import lab_trials as LT  # noqa: E402
import market_session as MS  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
MINUTE_DIR = _ROOT / "data" / "minute"
CODES = ("069500", "114800")
DATA_START, DATA_END = "2026-10-23", "2026-12-11"
BASE_AT = 60                 # 개장 + 60분 봉 시가 = 현행 10:00 매도
NEED_UNTIL = 120             # 표본 조건: 개장 + 120분 봉까지 있어야
GAP_MAX = 5                  # 매도할 봉이 비었으면 다음 봉 — 이 분 넘게 비면 그 (날짜, 종목)은 뺀다
XS = {"03": 0.003, "05": 0.005, "10": 0.010}
# 이름 → (추적 X, 처음 보는 봉(개장+분, 그 봉 종가), 마감(개장+분 봉 시가))
CANDIDATES: dict[str, tuple[float, int, int]] = {
    **{f"T{k}": (x, 5, 60) for k, x in XS.items()},
    **{f"L{k}": (x, 59, 120) for k, x in XS.items()},
}
FAMILIES = {"T": [f"T{k}" for k in XS], "L": [f"L{k}" for k in XS]}
TRIAL_SOURCE = "scripts/lab_morning_exit.py"


# ── 자료 ─────────────────────────────────────────────────────────────────────
def _min_of(t: str) -> int:
    return int(t[:2]) * 60 + int(t[2:])


def day_bars(code: str, day: str, open_t: dtime) -> dict[int, dict] | None:
    """{개장 뒤 분: 봉} — 개장 봉이 없거나 개장+NEED_UNTIL 근처 봉이 없으면 None(표본에서 뺀다)."""
    p = MINUTE_DIR / code / f"{day}.json"
    if not p.exists():
        return None
    rows = json.loads(p.read_text(encoding="utf-8"))
    o = open_t.hour * 60 + open_t.minute
    bars = {_min_of(r["t"]) - o: r for r in rows if _min_of(r["t"]) >= o}
    if 0 not in bars or not any(NEED_UNTIL <= k <= NEED_UNTIL + GAP_MAX for k in bars):
        return None
    return bars


def _open_at_or_after(bars: dict[int, dict], k: int) -> tuple[float, int] | None:
    for j in range(k, k + GAP_MAX + 1):
        if j in bars:
            return float(bars[j]["o"]), j
    return None


# ── 출구 ─────────────────────────────────────────────────────────────────────
def exit_base(bars: dict[int, dict], at: int = BASE_AT) -> tuple[float, int] | None:
    return _open_at_or_after(bars, at)


def exit_trail(bars: dict[int, dict], x: float, check_from: int, deadline: int) -> tuple[float, int] | None:
    """추적 매도 — (판 값, 판 봉의 개장 뒤 분). 봉 k 종가 ≤ 최고 × (1−x) 이고 k ≥ check_from 이면 다음 봉 시가."""
    entry = float(bars[0]["o"])
    high = entry
    for k in range(0, deadline):
        b = bars.get(k)
        if b is None:
            continue
        c = float(b["c"])
        high = max(high, c)
        if k >= check_from and c <= high * (1 - x):
            nxt = _open_at_or_after(bars, k + 1)
            if nxt is None or nxt[1] > deadline:          # 다음 봉이 마감 뒤면 마감 봉에서 판다
                return _open_at_or_after(bars, deadline)
            return nxt
    return _open_at_or_after(bars, deadline)


# ── 측정 ─────────────────────────────────────────────────────────────────────
def sample() -> list[tuple[str, str, dict[int, dict]]]:
    days = sorted({p.stem for c in CODES for p in (MINUTE_DIR / c).glob("*.json")})
    out = []
    for d in days:
        if not DATA_START <= d <= DATA_END:
            continue
        ses = MS.session_for(d)
        for c in CODES:
            bars = day_bars(c, d, ses.open)
            if bars is not None:
                out.append((d, c, bars))
    return out


def measure(smp=None) -> dict:
    smp = smp if smp is not None else sample()
    trades = []                                       # (날짜, 종목, r_base, {후보: (r, 판 분)})
    for d, c, bars in smp:
        entry = float(bars[0]["o"])
        b = exit_base(bars)
        if b is None:
            continue
        outs = {}
        for name, (x, cf, dl) in CANDIDATES.items():
            e = exit_trail(bars, x, cf, dl)
            if e is None:
                break
            outs[name] = (e[0] / entry - 1, e[1])
        else:
            trades.append((d, c, b[0] / entry - 1, outs))
    days = sorted({t[0] for t in trades})
    half = len(days) // 2
    res = {"n_trades": len(trades), "n_days": len(days), "days": (days[0], days[-1]) if days else None,
           "by_code": {c: sum(1 for t in trades if t[1] == c) for c in CODES},
           "base_mean_r": statistics.fmean(t[2] for t in trades) if trades else None, "cand": {}}
    for name in CANDIDATES:
        per_day = {}
        for d, c, rb, outs in trades:
            per_day.setdefault(d, []).append(outs[name][0] - rb)
        dd = [statistics.fmean(per_day[d]) for d in days]
        n = len(dd)
        mean = statistics.fmean(dd)
        sd = statistics.stdev(dd) if n > 1 else float("nan")
        res["cand"][name] = {
            "D": mean, "t": mean / (sd / n ** 0.5) if sd and sd == sd and sd > 0 else float("nan"),
            "D_first": statistics.fmean(dd[:half]), "D_second": statistics.fmean(dd[half:]),
            "mean_r": statistics.fmean(t[3][name][0] for t in trades),
            "win": sum(1 for t in trades if t[3][name][0] > t[2]) / len(trades),
            "same": sum(1 for t in trades if t[3][name][0] == t[2]) / len(trades),
            "by_code": {c: statistics.fmean(t[3][name][0] - t[2] for t in trades if t[1] == c)
                        for c in CODES if any(t[1] == c for t in trades)},
            "avg_exit_min": statistics.fmean(t[3][name][1] for t in trades),
        }
    return res


def judge(res: dict) -> dict:
    """선언한 채택 규칙 — {pass: {이름: (조건1, 조건2, 조건3)}, chosen: 이름 | 'BASE'}."""
    fam_med = {f: statistics.median(res["cand"][n]["D"] for n in ns) for f, ns in FAMILIES.items()}
    ok = {}
    for name, m in res["cand"].items():
        ok[name] = (m["D"] > 0, m["D_first"] > 0 and m["D_second"] > 0, fam_med[name[0]] > 0)
    passing = [n for n, cs in ok.items() if all(cs)]
    chosen = max(passing, key=lambda n: res["cand"][n]["D"]) if passing else "BASE"
    n_trials = LT.total_through(TRIAL_SOURCE)
    return {"pass": ok, "family_median": fam_med, "chosen": chosen, "trials": n_trials, "hurdle_t": LT.hurdle_t(n_trials)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = measure()
    j = judge(res)
    print(f"[lab_morning_exit] {datetime.now():%Y-%m-%d %H:%M} · 표본 {res['n_trades']}거래 · {res['n_days']}일 "
          f"{res['days']} · 종목별 {res['by_code']} · BASE 평균 r {res['base_mean_r']:+.3%}")
    print(f"{'후보':5} {'D̄(bp)':>8} {'t':>6} {'앞절반':>7} {'뒤절반':>7} {'평균r':>8} {'이김':>5} {'같음':>5} "
          f"{'평균 판 분':>9}  종목별 D̄(bp)  조건(1·2·3)")
    for name, m in res["cand"].items():
        print(f"{name:5} {m['D'] * 1e4:8.1f} {m['t']:6.2f} {m['D_first'] * 1e4:7.1f} {m['D_second'] * 1e4:7.1f} "
              f"{m['mean_r']:+8.3%} {m['win']:5.0%} {m['same']:5.0%} {m['avg_exit_min']:9.1f}  "
              + " · ".join(f"{c} {v * 1e4:+.1f}" for c, v in m["by_code"].items())
              + f"  {''.join('O' if x else 'X' for x in j['pass'][name])}")
    print(f"계열 중앙값 D̄: " + " · ".join(f"{f} {v * 1e4:+.1f}bp" for f, v in j["family_median"].items()))
    print(f"→ 채택: {j['chosen']} (참고: 시험 누적 {j['trials']} → 통과선 t ≥ {j['hurdle_t']:.2f}, 판정엔 안 씀)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
