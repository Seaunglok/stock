"""5·25·75일선 눌림목 매매 — 유튜브 「테스타의 이평선 3개」 규칙을 전 종목(상장폐지 포함)으로 (2026-12-17 사전 선언 → 같은 날 1회 측정 — 세 변형 모두 탈락).

운용자(12-17): Claude 앱에서 이 영상을 검토하다(앱은 PC 폴더를 못 봐 네이버 일봉 = 지금 상장 종목만 쓰는 코드를 만들어 줌) →
여기서 "https://youtu.be/SFOLFjJtCnE 이거를 보고 참고할만한 내용 있는지 알려줘" → 검토(규칙이 전부 기계적 · 손절폭이 넓어 비용에
덜 흔들림 · 그러나 생존자 이야기·고른 예시 · 한국 모멘텀 탈락 · 여러 날 보유) → "진행해줘". 아이디어 장부 25번. 공격형 트랙,
발굴 판정대(시험 횟수 장부 통과선).

근거 (장부 25번 네 칸 — 측정 전에 적은 것)
-----------------------------------------
  출처   영상 「주식의 신, 테스타의 이평선 3개로 1000억을 번 주식 매매법 ( 트리플 이평선 매매전략)」(채널 월가의 매매노트 —
         테스타 본인이 아니라 방송·인터뷰를 모은 2차 영상, 고정댓글 조건검색식 가이드 홍보). 한국어 자막 원문 11분 36초 전부 읽음.
  왜     추세 속 짧은 눌림 — 가격이 5일선 아래로 마감하면 선 바로 아래 손절이 쏟아진다(영상 첫머리 '다들 손절하고 나간 자리').
         큰 흐름(25·75일선 상승)이 살아 있으면 그 물량을 받은 쪽이 추세 재개를 가져간다. 손해 = 선 아래 기계적 손절을 건 쪽.
         문헌: 단기 반전(Jegadeesh 1990 · Lehmann 1990) 위에 중기 모멘텀(Jegadeesh·Titman 1993).
         반대 근거: 한국 모멘텀 팩터는 우리 2묶음(`lab_jkp`)에서 탈락 · 대형주 추세추종은 시점별 MAR 0.34 로 끝냈다.
  실행   개별 보통주(코스피·코스닥) — 신호 날 **종가**에 산다(마감 동시호가). 여러 날 보유라 실험 몫 '하루를 넘으면 안 돼'(12-08)와
         안 맞는다 — 실계좌 대상 아님. 비용 편도 수수료 0.03%(실제 거래내역) + 미끄러짐 0.10% + 매도 거래세(해마다, 아래).
  자료   거래소 날짜별 전 종목 시세 2014-08-01~2026-12-16(`krx_daily` — **그 뒤 상장폐지된 종목 포함**, 원 가격 + 전일 대비).

선언 (측정 전 — 결과를 보고 고치면 무효, 같은 숫자로 다시 재지 않는다)
-------------------------------------------------------------------
  규칙 숫자는 **앱이 만든 `triple_ma_backtest.py`(12-17 운용자가 붙여 줌 — 아무도 실행 결과를 보지 않았다)를 그대로** 쓴다.
  영상에 숫자가 없는 곳(거래량 배수·거래대금·앞 고점 기간·추적 폭·미끄러짐·종목 수)은 앱이 정한 값.
  종목     코스피·코스닥(코스닥 글로벌 포함) 보통주 — 코드 끝 '0'(우선주 제외) · 이름에 '스팩'이 한 번이라도 있으면 제외 · 코넥스 제외.
  수정주가 기준가(= 종가 − 전일 대비)가 전날 종가와 1원 이상 다르면 그날 액면분할·권리락 등 → 그 앞 가격에 기준가 ÷ 전날 종가를
           곱하고 거래량은 나눈다(앱의 krx 길과 같은 방법). 시가가 0 인 날(거래정지)은 시가·고가·저가 = 종가.
  거를 조건(ok) 최근 20일 평균 거래대금(거래소 값) ≥ 10억 · 최근 20일 안에 거래량이 직전 20일 평균의 3배 이상인 날이 있었다 ·
           75일선이 있다 · 그날 거래량 > 0 · 그날 상한가 마감이 아니다(등락률 ≥ 제한폭 − 0.5%p, 제한폭 2015-06-15 전 15% · 뒤 30%).
  신호     매수일 i: 전날 종가 < 5일선 · 오늘 종가 > 5일선 · 양봉(종가 > 시가) · 5 > 25 > 75 · 25·75일선 상승 · ok.
           눌림 시작 s 를 거슬러 찾는다(5일선 아래 마감이 이어진 구간 — 음봉으로 하루 넘었다가 다시 밀린 날은 같은 눌림).
           눌림 직전일(s−1)에 정배열 + 세 선 모두 상승 · 눌림 중(s~i−1) 75일선 아래 마감이 한 번이라도 있으면 제외.
           손절 = 눌림 시작~매수일 최저가 · 손절 < 매수가(그날 종가). 같은 종목은 보유 중 다시 사지 않는다.
  청산(변형 셋 — 시험 장부 +3)
           MA3-F 손익비 3:1 고정 — 목표 = 매수가 + 3 × (매수가 − 손절).
           MA3-H 앞 고점 절반 — 앞 60일 최고가가 매수가 + 0.5R 이상 · 목표 아래면 그 값에서 절반, 나머지는 3:1.
           MA3-T 추적 손절 — 목표 없음, 최고가가 매수가 + 1R 에 닿으면 손절 = 최고가 − R(다음 날부터), 새 고점마다 올림.
           공통(보수적): 시가가 손절 아래면 시가에 · 시가가 목표 위면 시가에 · 같은 날 손절·목표 둘 다 닿으면 손절 ·
           거래정지(거래량 0)·하한가에 묶인 날(고가 = 저가 · 하한가)은 팔지 못한다. 자료가 먼저 끝난 종목은 마지막 종가(상장폐지 —
           정리매매 마지막 값). 2026-12-16 에 아직 들고 있으면 그날 종가로 평가(보유 중).
  한 거래  R = (매수가 − 손절) ÷ 매수가. 비용 뒤 수익 = 매도값 × (1 − 0.03% − 0.10% − 거래세(매도일)) ÷ (매수가 × (1 + 0.13%)) − 1.
           net R = 비용 뒤 수익 ÷ R(계좌의 2% 위험으로 사면 거래당 손익이 이것에 비례 — 영상의 셈).
  거래세   매도일 기준(코스피 = 거래세 + 농특세 0.15%, 코스닥 같은 합): ~2019-05-29 0.30% · 2019-05-30~ 0.25% · 2021 0.23% ·
           2023 0.20% · 2024 0.18% · 2025 0.15% · 2026 0.20%(앱 표는 2019 를 0.28% 하나로 — 날짜로 나눴다).
  구간     본표본 = 매수일 2015-01-01~2025-12-31 · 두 절반 2015~2020 · 2021~2025 · **미공개 2026-01-01~12-16**(아무도 안 봤다).
  비교     같은 날 무작위: 실제 거래마다, 그날 ok 인 다른 종목 20개를 무작위로(시드 7) 같은 R 폭·같은 청산으로 산 net R 평균 —
           시장·'거래량 터진 종목'의 덕을 빼고 이평선 눌림 신호 자체의 몫만 본다(앱의 비교 그대로, 1:1 → 1:20).
  통계     거래들은 같은 시기에 겹쳐 함께 움직인다 → **매수월 묶음 t**(월별 군집 로버스트 표준오차, CR1).
  통과(변형마다, 전부)
           E1 본표본 net R 평균의 묶음 t ≥ hurdle_t(lab_trials 누적 — 이 행까지 142 → 3.574)
           E2 본표본 (실제 − 같은 날 무작위) net R 차이의 묶음 t ≥ 2.0 — 이평선 신호가 보탬이 되는가
           E3 두 절반 각각 net R 평균 > 0 · 각 거래 ≥ 30
           E4 미공개(2026) net R 평균 > 0 · 거래 ≥ 30
  통과하면  공격형 리그 **앞으로만** 등록을 운용자와 정한다(실계좌 없음 — 여러 날 보유라 실험 몫 규칙과 안 맞음). 그때 '종가에 산다'를
           15:19 판단 → 마감 동시호가 체결로 기록해 이 검증의 낙관(확정 종가를 알고 산다)을 잰다.
  떨어지면  기록만 — 숫자(3배·10억·60일·추적 폭·5·25·75)를 바꾼 변형은 이 결과를 본 뒤라 과거로 판정하지 않는다.
  알고 있는 낙관: 확정 종가를 보고 그 종가에 산다(실제는 15:19 값으로 판단) · 미끄러짐 0.10% 는 거래량 터진 소형주엔 작을 수 있다 ·
           상장폐지 직전 거래정지가 2026-12-16 까지 이어진 종목은 정지 직전 값으로 평가된다(보유 중으로 따로 센다).
같이 보고만 하는 것: 비용 0 net R · 승률 · 평균 이익·손실 R · 보유일·R 폭 중앙값 · 끝난 이유(손절·목표·추적·상장폐지·보유 중) ·
  해마다 거래 수·승률·net R·무작위 net R · 코스피·코스닥 나눠 보기 · 계좌 1개(1,000만원 · 회당 2% 위험 · 최대 5종목 · 한 종목
  자산의 20% 까지 · 신호가 많으면 무작위 선택 300번) 최종 수익 중앙값·하위/상위 10%·최대 낙폭 중앙값(본표본 · 미공개 따로).

결과 (943e103 선언 + 8f1e9ba 측정 전 보강대로 1회, 기준 수정 없음 — 12-17 12:15) — **세 변형 모두 E1~E4 전부 미달로 탈락**
  자료 거래일 3,036(2014-08-01~2026-12-16) · 보통주 2,801(상장폐지 포함) · 신호 48,580(하루 평균 16개 — 흔한 모양이다).
                 본표본 2015~2025          무작위 대비          두 절반 net R        미공개 2026
                 거래    net R   묶음 t    차이    묶음 t       15~20   · 21~25      거래   net R
  MA3-F 3:1    31,734   −0.09   −2.54    −0.03   −1.82       −0.09  · −0.09      2,232  −0.11
  MA3-H 절반   31,734   −0.09   −3.00    −0.02   −1.55       −0.10  · −0.09      2,232  −0.10
  MA3-T 추적   36,920   −0.10   −4.23    −0.01   −0.73       −0.10  · −0.11      2,561  −0.04
  (통과선 E1 +3.574 · E2 +2.0)
  보고만  F: 승률 25.1%(3:1 손익분기 25% 그대로) · 이익 +2.95R / 손실 1.11R · **비용 0 +0.01R**(H +0.00 · T −0.01) · 거래당 −0.54% ·
          보유 중앙 6일 · R 폭 중앙 6.3% · 끝 손절 23,753 · 목표 7,973 · 상장폐지 6 · 보유 중 2.
          해마다 net R(같은 날 무작위): 플러스는 2020 +0.22(+0.31) · 2021 +0.08(+0.00)뿐, 2022 −0.38(−0.42) 가 바닥 — 무작위와 같이 움직인다.
          코스피 −0.06R(t −1.36) · 코스닥 −0.10R(t −3.17).
          계좌 1개(회당 2% 위험 · 최대 5종목) F 본표본 300번 중앙 −90.5%(하위 10% −96% ~ 상위 10% −75%) · 최대 낙폭 중앙 94% ·
          미공개 2026 중앙 −39%. H·T 도 같은 꼴(본표본 −90% · −98%).
          생존편향(측정 뒤 따로 — 판정과 무관): 앱처럼 '지금 상장 종목만'이면 F 29,684건 −0.091R(t −2.53) — 전체 −0.089R 과 같다.
  손 대조(측정 뒤): 삼성전자 2014-12-19(50:1 분할 수정 26,560 · 손절 25,040 = 눌림 최저 · 2015-06-16 손절) · GKL 2017-10-24
          (목표 28,300 = 26,050 + 3 × 750, 10-30 고가 28,350) · CJ CGV 2026-08-24(손절 5,020) — 원자료와 맞다.
읽는 법
  · **비용 전에 0이다.** 3:1 에서 이기는 비율이 25.1% — 손익분기 25% 와 같다. 한 거래 기대값이 0 이니 왕복 비용(약 0.5%) ÷ 손절
    폭(6.3%) ≈ 0.08R 이 그대로 손실이 된다. 손절폭이 넓어 ORB(손절 0.68%)보다 비용에 덜 흔들릴 거라던 기대는 맞았지만 몫 자체가 없다.
  · **같은 날 거래량 터진 아무 종목을 같은 폭으로 산 것과 다르지 않다**(차이 −0.01~−0.03R, 오히려 약간 아래). 이평선 눌림
    신호가 보태는 몫이 없다 — 오른 해(2020·2021)는 무작위도 똑같이 올랐다(소형주 장세). 미공개 2026 은 무작위보다 +0.08~0.09R
    나았지만 비용 뒤 여전히 마이너스.
  · 영상의 예시 세 종목은 이 3만여 건 중 목표에 닿은 25% 에서 고른 것이다 — 모양은 하루 16번 나온다.
  · 생존편향은 이 규칙에선 답을 바꾸지 않았다 — 평균 6일에 손절로 끊겨 상장폐지까지 간 거래가 6건뿐. 앱의 네이버 길로 돌렸어도
    같은 결론이었을 것(그래도 전 종목 자료가 아니면 그 사실을 알 수 없었다).
  · 회당 2% 위험 규율은 계좌가 한 번에 무너지는 것을 막을 뿐 기대값을 만들지 않는다 — 기대값이 거래당 −0.1% 남짓이어도 연 200번이면
    11년에 −90%. 실제는 확정 종가를 보고 사는 이 검증보다 더 나쁘다(알고 있는 낙관).
  · 다시 재지 않는다 — 숫자(3배·10억·60일·추적 폭·5·25·75)·종목 거르기·청산을 바꾼 변형은 이 결과를 본 뒤라 과거로 판정하지 않는다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import krx_daily as KD  # noqa: E402
import lab_trials as TR  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME = "MA3"
DECLARED_ON = "2026-12-17"
SOURCE = "scripts/lab_triple_ma.py"
MA_FAST, MA_MID, MA_SLOW = 5, 25, 75
MIN_VALUE = 10e8                 # 최근 20일 평균 거래대금(원)
VALUE_WINDOW = 20
VOL_MULT = 3.0                   # 직전 20일 평균 대비 배수
VOL_WINDOW = 20                  # 최근 며칠 안에 급증이 있었나
REWARD = 3.0
RES_LOOKBACK = 60
RES_MIN_R = 0.5
COMMISSION = 0.0003
SLIPPAGE = 0.001
MODES = {"fixed": "MA3-F", "half": "MA3-H", "trail": "MA3-T"}
MARKETS = ("KOSPI", "KOSDAQ", "KOSDAQ GLOBAL")
DATA_START, DATA_END = "2014-08-01", "2026-12-16"
MAIN = ("2015-01-01", "2025-12-31")
HALVES = (("2015-01-01", "2020-12-31"), ("2021-01-01", "2025-12-31"))
HOLDOUT = ("2026-01-01", "2026-12-31")
MIN_TRADES = 30
E2_T = 2.0
RANDOM_DRAWS = 20
SEED = 7
LIMIT_CHANGE = "2015-06-15"      # 가격제한폭 15% → 30%
TAX_STEPS = [("2000-01-01", 0.0030), ("2019-05-30", 0.0025), ("2021-01-01", 0.0023), ("2023-01-01", 0.0020),
             ("2024-01-01", 0.0018), ("2025-01-01", 0.0015), ("2026-01-01", 0.0020)]
# 보고만 — 계좌 1개
CAPITAL, RISK, MAX_POS, N_PATHS = 10_000_000, 0.02, 5, 300
OUT = _ROOT / "docs_cache" / "lab" / "triple_ma"
NUMS = ["open", "high", "low", "close", "chg", "rate", "volume", "value"]


def sell_tax(day: str) -> float:
    rate = TAX_STEPS[0][1]
    for since, r in TAX_STEPS:
        if day >= since:
            rate = r
    return rate


# ── 자료 ─────────────────────────────────────────────────────────────────────
def adjust_factor(close: np.ndarray, chg: np.ndarray) -> np.ndarray:
    """날마다 곱할 수정 계수 — 기준가(종가 − 대비)가 전날 종가와 1원 이상 다르면 그 앞 가격 × 기준가 ÷ 전날 종가."""
    base = close - chg
    prev = np.r_[np.nan, close[:-1]]
    with np.errstate(invalid="ignore", divide="ignore"):
        ev = np.isfinite(base) & np.isfinite(prev) & (prev > 0) & (base > 0) & (np.abs(base - prev) >= 1)
        f = np.where(ev, base / prev, 1.0)
    g = np.cumprod(f[::-1])[::-1]               # g[s] = f[s] × f[s+1] × …
    return np.r_[g[1:], 1.0]                    # s 날 가격에 곱할 값 = s 뒤 사건들의 곱


def build_stock(code: str, name: str, market: str, di: np.ndarray, raw: dict, days: list[str]) -> dict:
    """한 종목 원자료(그 종목이 있는 날만) → 수정 가격 + 지표 + 거를 조건."""
    c_raw = raw["close"]
    a = adjust_factor(c_raw, raw["chg"])        # 대비가 빈 날은 기준가를 모른다 → 사건 없음(0 으로 채우면 가격 변화가 분할로 읽힌다)
    o, h, l = raw["open"].copy(), raw["high"].copy(), raw["low"].copy()
    halt = ~(o > 0)
    o[halt], h[halt], l[halt] = c_raw[halt], c_raw[halt], c_raw[halt]
    o, h, l, c = o * a, h * a, l * a, c_raw * a
    v = np.nan_to_num(raw["volume"], nan=0.0) / a
    date = np.array(days, dtype=object)[di]
    s = dict(code=code, name=name, market=market, di=di, date=date, o=o, h=h, l=l, c=c, v=v,
             val=np.nan_to_num(raw["value"], nan=0.0), rate=raw["rate"])
    s.update(prepare(s))
    return s


def load_panel(root: Path = KD.OUT, start: str = DATA_START, end: str = DATA_END) -> tuple[list[str], dict[str, dict]]:
    """`krx_daily` 파일 → (거래일 목록, {코드: 종목}) — 보통주만."""
    files = sorted(p for p in root.glob("[0-9][0-9][0-9][0-9]/*.csv") if start <= p.stem <= end)
    days = [p.stem for p in files]
    cid: dict[str, int] = {}
    names: dict[str, str] = {}
    markets: dict[str, str] = {}
    spac: set[str] = set()
    parts = []
    for k, p in enumerate(files):          # 750만 행 — 문자열은 코드 번호로 바꿔 들고 숫자만 쌓는다(메모리)
        df = pd.read_csv(p, usecols=["code", "name", "market"] + NUMS,
                         dtype={"code": str, "name": str, "market": str}, encoding="utf-8")
        df = df[df["market"].isin(MARKETS)]
        codes = df["code"].tolist()
        for c, nm, mk in zip(codes, df["name"].tolist(), df["market"].tolist()):
            if "스팩" in str(nm):
                spac.add(c)
            names[c], markets[c] = str(nm), str(mk)
        ids = np.fromiter((cid.setdefault(c, len(cid)) for c in codes), dtype=np.int64, count=len(codes))
        parts.append((np.full(len(codes), k, np.int64), ids, df[NUMS].to_numpy(dtype=float)))
    if not parts:
        return days, {}
    di = np.concatenate([a for a, _, _ in parts])
    ci = np.concatenate([b for _, b, _ in parts])
    x = np.vstack([c for _, _, c in parts])
    del parts
    order = np.lexsort((di, ci))
    di, ci, x = di[order], ci[order], x[order]
    code_of = {v: k for k, v in cid.items()}
    stocks = {}
    for seg in np.split(np.arange(len(ci)), np.flatnonzero(np.diff(ci)) + 1):
        code = code_of[int(ci[seg[0]])]
        if not code.endswith("0") or code in spac:
            continue
        rows = seg[x[seg, NUMS.index("close")] > 0]
        if len(rows) <= MA_SLOW + 5:
            continue
        raw = {col: x[rows, n].copy() for n, col in enumerate(NUMS)}
        stocks[code] = build_stock(code, names[code], markets[code], di[rows], raw, days)
    return days, stocks


# ── 신호 ─────────────────────────────────────────────────────────────────────
def prepare(s: dict) -> dict:
    """지표 — 모든 값은 그날 종가까지의 정보만."""
    c, v = pd.Series(s["c"]), pd.Series(s["v"])
    m5, m25, m75 = (c.rolling(n).mean() for n in (MA_FAST, MA_MID, MA_SLOW))
    value20 = pd.Series(s["val"]).rolling(VALUE_WINDOW).mean()
    surge = (v / v.shift(1).rolling(VOL_WINDOW).mean().replace(0, np.nan)).rolling(VOL_WINDOW, min_periods=1).max()
    lim = np.where(s["date"] < LIMIT_CHANGE, 0.15, 0.30)
    rate = np.asarray(s["rate"], dtype=float) / 100
    with np.errstate(invalid="ignore"):
        up_close = rate >= lim - 0.005
        down_lock = (s["h"] == s["l"]) & (rate <= -(lim - 0.005))
    ok = ((value20 >= MIN_VALUE) & (surge >= VOL_MULT) & m75.notna()).to_numpy() & ~up_close & (s["v"] > 0)
    return dict(m5=m5.to_numpy(), m25=m25.to_numpy(), m75=m75.to_numpy(),
                up5=(m5.diff() > 0).to_numpy(), up25=(m25.diff() > 0).to_numpy(), up75=(m75.diff() > 0).to_numpy(),
                ok=ok, down_lock=down_lock)


def find_signals(s: dict) -> list[tuple[int, float]]:
    """[(매수일 위치, 손절가)] — 앱 `find_signals` 와 같은 길."""
    o, l, c, m5, m25, m75 = s["o"], s["l"], s["c"], s["m5"], s["m25"], s["m75"]
    with np.errstate(invalid="ignore"):
        order = (m5 > m25) & (m25 > m75)
        below = c < m5
        above = c > m5
    aligned = order & s["up5"] & s["up25"] & s["up75"]
    cross = np.zeros(len(c), bool)
    cross[1:] = below[:-1] & above[1:]
    cand = cross & (c > o) & order & s["up25"] & s["up75"] & s["ok"]
    out = []
    for i in np.flatnonzero(cand):
        st = i - 1
        while st > 1 and (below[st - 1] or (c[st - 1] <= o[st - 1] and below[st - 2])):
            st -= 1
        if st < 1 or not aligned[st - 1]:
            continue
        with np.errstate(invalid="ignore"):
            if (c[st:i] < m75[st:i]).any():
                continue
        stop = float(l[st:i + 1].min())
        if stop < c[i]:
            out.append((int(i), stop))
    return out


# ── 청산 ─────────────────────────────────────────────────────────────────────
def simulate(s: dict, i: int, stop: float, mode: str) -> tuple[int, list[tuple[float, float]], str]:
    """(마지막 위치, [(비중, 가격)], 이유) — 매수가는 i 날 종가. 앱 `simulate` 와 같은 길."""
    o, h, l, c, v, lock = s["o"], s["h"], s["l"], s["c"], s["v"], s["down_lock"]
    entry = c[i]
    r = entry - stop
    target = entry + REWARD * r
    fills: list[tuple[float, float]] = []
    left, level = 1.0, None
    if mode == "half":
        res = h[max(0, i - RES_LOOKBACK):i].max() if i > 0 else np.nan
        if entry + RES_MIN_R * r <= res < target:
            level = float(res)
    peak = entry
    for t in range(i + 1, len(c)):
        if v[t] <= 0 or lock[t]:
            continue                                        # 거래정지 · 하한가에 묶임 — 팔 수 없다
        if o[t] <= stop:
            return t, fills + [(left, o[t])], "stop"
        if mode != "trail" and o[t] >= target:
            return t, fills + [(left, o[t])], "target"
        if l[t] <= stop:
            return t, fills + [(left, stop)], "stop"
        if level is not None and h[t] >= level:
            fills.append((0.5, max(level, o[t])))
            left, level = 0.5, None
        if mode != "trail" and h[t] >= target:
            return t, fills + [(left, target)], "target"
        if mode == "trail":
            peak = max(peak, h[t])
            if peak >= entry + r:
                stop = max(stop, peak - r)                  # 다음 날부터
    return len(c) - 1, fills + [(left, c[-1])], "open"


def make_trade(s: dict, i: int, stop: float, mode: str, last_di: int) -> dict:
    j, fills, why = simulate(s, i, stop, mode)
    if why == "open" and s["di"][-1] < last_di:
        why = "delisted"
    entry = s["c"][i]
    gross = sum(w * x for w, x in fills)
    tax = sell_tax(str(s["date"][j]))
    net = gross * (1 - COMMISSION - SLIPPAGE - tax) / (entry * (1 + COMMISSION + SLIPPAGE)) - 1
    risk = (entry - stop) / entry
    return dict(mode=mode, code=s["code"], name=s["name"], market=s["market"], entry_date=str(s["date"][i]),
                exit_date=str(s["date"][j]), entry=entry, stop=stop, exit=gross, bars=j - i, reason=why,
                risk=risk, gross_pct=gross / entry - 1, net_pct=net, net_r=net / risk,
                gross_r=(gross / entry - 1) / risk, i=i, j=j, di_in=int(s["di"][i]), di_out=int(s["di"][j]))


def run_signals(stocks: dict, mode: str, last_di: int) -> list[dict]:
    rows = []
    for s in stocks.values():
        free = -1
        for i, stop in s["sig"]:
            if i <= free or i >= len(s["c"]) - 1:
                continue                                    # 같은 종목은 들고 있는 동안 다시 사지 않는다
            t = make_trade(s, i, stop, mode, last_di)
            free = t["j"]
            rows.append(t)
    return rows


def eligible_by_day(stocks: dict) -> dict[int, list[tuple[str, int]]]:
    """{거래일 번호: [(코드, 그 종목 위치)]} — 그날 ok 이고 다음 날이 있는 종목."""
    out: dict[int, list[tuple[str, int]]] = {}
    for code, s in stocks.items():
        for i in np.flatnonzero(s["ok"][:-1]):
            out.setdefault(int(s["di"][i]), []).append((code, int(i)))
    return out


def random_twins(trades: list[dict], stocks: dict, elig: dict, mode: str, last_di: int,
                 draws: int = RANDOM_DRAWS, seed: int = SEED) -> list[float | None]:
    """거래마다 같은 날 ok 인 다른 종목 draws 개를 같은 R 폭·같은 청산으로 — net R 평균(없으면 None)."""
    rng = np.random.default_rng(seed)
    out: list[float | None] = []
    for t in trades:
        pool = [x for x in elig.get(t["di_in"], []) if x[0] != t["code"]]
        if not pool:
            out.append(None)
            continue
        rs = []
        for k in rng.integers(0, len(pool), draws):
            code, i = pool[int(k)]
            s = stocks[code]
            rs.append(make_trade(s, i, s["c"][i] * (1 - t["risk"]), mode, last_di)["net_r"])
        out.append(float(np.mean(rs)))
    return out


# ── 통계 ─────────────────────────────────────────────────────────────────────
def cluster_t(x, groups) -> float | None:
    """평균의 t — 묶음(groups) 로버스트 표준오차(CR1). 묶음이 2개 미만이면 None."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return None
    r = x - x.mean()
    sums = pd.Series(r).groupby(np.asarray(groups)).sum().to_numpy()
    g = len(sums)
    if g < 2:
        return None
    var = g / (g - 1) * float((sums ** 2).sum()) / n ** 2
    return float(x.mean() / var ** 0.5) if var > 0 else None


def _in(t: dict, span: tuple[str, str]) -> bool:
    return span[0] <= t["entry_date"] <= span[1]


def summarize(ts: list[dict]) -> dict:
    if not ts:
        return {"n": 0}
    r = np.array([t["net_r"] for t in ts])
    done = [t for t in ts if t["reason"] != "open"]
    win = np.array([t["net_r"] > 0 for t in done]) if done else np.array([])
    wins = [t["net_r"] for t in done if t["net_r"] > 0]
    loss = [-t["net_r"] for t in done if t["net_r"] <= 0]
    reasons: dict[str, int] = {}
    for t in ts:
        reasons[t["reason"]] = reasons.get(t["reason"], 0) + 1
    return {"n": len(ts), "mean_r": float(r.mean()), "t": cluster_t(r, [t["entry_date"][:7] for t in ts]),
            "gross_r": float(np.mean([t["gross_r"] for t in ts])), "mean_pct": float(np.mean([t["net_pct"] for t in ts])),
            "win": float(win.mean()) if len(win) else None, "avg_win": float(np.mean(wins)) if wins else None,
            "avg_loss": float(np.mean(loss)) if loss else None, "bars": float(np.median([t["bars"] for t in done])) if done else None,
            "risk": float(np.median([t["risk"] for t in ts])), "reasons": reasons}


def excess(ts: list[dict]) -> dict:
    xs = [(t["net_r"] - t["twin"], t["entry_date"][:7]) for t in ts if t.get("twin") is not None]
    if not xs:
        return {"n": 0}
    d = np.array([x for x, _ in xs])
    return {"n": len(xs), "mean": float(d.mean()), "t": cluster_t(d, [g for _, g in xs]),
            "twin_r": float(np.mean([t["twin"] for t in ts if t.get("twin") is not None]))}


def verdict(ts: list[dict], hurdle: float) -> list[tuple[str, bool, str]]:
    main = [t for t in ts if _in(t, MAIN)]
    sm, ex = summarize(main), excess(main)
    halves = [summarize([t for t in ts if _in(t, h)]) for h in HALVES]
    hold = summarize([t for t in ts if _in(t, HOLDOUT)])
    e1 = sm.get("t") is not None and sm["t"] >= hurdle
    e2 = ex.get("t") is not None and ex["t"] >= E2_T
    e3 = all(h["n"] >= MIN_TRADES and h["mean_r"] > 0 for h in halves)
    e4 = hold["n"] >= MIN_TRADES and hold["mean_r"] > 0
    f = lambda v: "-" if v is None else f"{v:+.2f}"  # noqa: E731
    return [("E1", e1, f"본표본 net R {f(sm.get('mean_r'))} · t {f(sm.get('t'))} (통과선 {hurdle:.3f})"),
            ("E2", e2, f"무작위 대비 {f(ex.get('mean'))}R · t {f(ex.get('t'))} (≥ {E2_T})"),
            ("E3", e3, " / ".join(f"{h[0][:4]}~{h[1][:4]} {x['n']}건 {f(x.get('mean_r'))}R" for h, x in zip(HALVES, halves))),
            ("E4", e4, f"미공개 2026 {hold['n']}건 {f(hold.get('mean_r'))}R")]


# ── 보고만: 계좌 1개 ─────────────────────────────────────────────────────────
def portfolio(ts: list[dict], stocks: dict, n_days: int, paths: int = N_PATHS, seed: int = SEED) -> dict | None:
    """회당 2% 위험 · 최대 5종목 · 한 종목 자산의 20% 까지 — 신호가 많으면 무작위로 고른다(paths 번)."""
    if not ts:
        return None
    first = min(t["di_in"] for t in ts)
    last = max(t["di_out"] for t in ts)
    by_day: dict[int, list] = {}
    for t in ts:
        s = stocks[t["code"]]
        span = np.arange(t["di_in"], t["di_out"] + 1)
        k = np.searchsorted(s["di"], span, "right") - 1
        path = s["c"][k] / t["entry"]
        by_day.setdefault(t["di_in"], []).append((t["code"], t["risk"], 1 + t["net_pct"], t["di_out"], path))
    rng = np.random.default_rng(seed)
    finals, mdds = [], []
    for _ in range(paths):
        cash, hold, peak, mdd = float(CAPITAL), [], float(CAPITAL), 0.0
        eq = cash
        for d in range(first, last + 1):
            keep = []
            for rec, amt, d0 in hold:
                if rec[3] == d and d > d0:
                    cash += amt * rec[2]
                else:
                    keep.append((rec, amt, d0))
            hold = keep
            eq = cash + sum(amt * rec[4][min(d - d0, len(rec[4]) - 1)] for rec, amt, d0 in hold)
            peak = max(peak, eq)
            mdd = max(mdd, 1 - eq / peak)
            cands = by_day.get(d)
            if cands and len(hold) < MAX_POS:
                have = {rec[0] for rec, _, _ in hold}
                for q in rng.permutation(len(cands)):
                    rec = cands[q]
                    if len(hold) >= MAX_POS:
                        break
                    if rec[0] in have:
                        continue
                    amt = min(eq * RISK / rec[1], eq / MAX_POS, cash)
                    if amt < eq * 0.01:
                        continue
                    cash -= amt
                    hold.append((rec, amt, d))
                    have.add(rec[0])
        finals.append(eq / CAPITAL - 1)
        mdds.append(mdd)
    yrs = (last - first + 1) / 245
    fin = np.array(finals)
    return {"median": float(np.median(fin)), "p10": float(np.percentile(fin, 10)), "p90": float(np.percentile(fin, 90)),
            "loss_prob": float((fin < 0).mean()), "mdd": float(np.median(mdds)),
            "cagr": float((1 + np.median(fin)) ** (1 / yrs) - 1) if yrs > 0 and np.median(fin) > -1 else None}


# ── 실행 ─────────────────────────────────────────────────────────────────────
def _fmt(v, spec=".2f", plus=True):
    if v is None:
        return "-"
    return format(v, ("+" if plus else "") + spec)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    hurdle = TR.hurdle_t(TR.total_through(SOURCE))
    days, stocks = load_panel()
    if not days or days[-1] < DATA_END or days[0] > "2014-08-04":
        print(f"자료가 덜 모였다 — {days[0] if days else '-'} ~ {days[-1] if days else '-'} (필요 {DATA_START} ~ {DATA_END}). "
              f"`krx_daily` 를 끝까지 받은 뒤 다시.")
        return 1
    last_di = len(days) - 1
    for s in stocks.values():
        s["sig"] = find_signals(s)
    elig = eligible_by_day(stocks)
    n_sig = sum(len(s["sig"]) for s in stocks.values())
    print("=" * 110)
    print(f"5·25·75일선 눌림목(유튜브 테스타) — 거래일 {len(days)} ({days[0]}~{days[-1]}) · 보통주 {len(stocks):,} "
          f"(상장폐지 포함) · 신호 {n_sig:,} · 통과선 t {hurdle:.3f}")
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"declared_on": DECLARED_ON, "hurdle": hurdle, "days": [days[0], days[-1]], "stocks": len(stocks),
              "signals": n_sig, "modes": {}}
    for mode, label in MODES.items():
        ts = run_signals(stocks, mode, last_di)
        for t, tw in zip(ts, random_twins(ts, stocks, elig, mode, last_di)):
            t["twin"] = tw
        checks = verdict(ts, hurdle)
        ok = all(x for _, x, _ in checks)
        main_ts = [t for t in ts if _in(t, MAIN)]
        sm = summarize(main_ts)
        print("-" * 110)
        print(f"[{label}] " + " · ".join(f"{c}{'O' if x else 'X'}" for c, x, _ in checks) + f" → {'통과' if ok else '탈락'}")
        for c, _, txt in checks:
            print(f"   {c} {txt}")
        print(f"   보고만 본표본: {sm['n']:,}건 · 승률 {_fmt(sm.get('win'), '.1%', False)} · 이익 {_fmt(sm.get('avg_win'))}R / "
              f"손실 {_fmt(sm.get('avg_loss'))}R · 비용 0 {_fmt(sm.get('gross_r'))}R · 거래당 {_fmt(sm.get('mean_pct'), '.2%')} · "
              f"보유 {_fmt(sm.get('bars'), '.0f', False)}일 · R 폭 {_fmt(sm.get('risk'), '.1%', False)} · {sm.get('reasons')}")
        years = sorted({t["entry_date"][:4] for t in ts})
        line = []
        for y in years:
            yt = [t for t in ts if t["entry_date"][:4] == y]
            ys, ye = summarize(yt), excess(yt)
            line.append(f"{y[2:]}:{ys['n']}건 {_fmt(ys['mean_r'])}R(무작위 {_fmt(ye.get('twin_r'))})")
        print("   해마다: " + " · ".join(line))
        for mk in ("KOSPI", "KOSDAQ"):
            ms = summarize([t for t in main_ts if t["market"].startswith(mk)])
            print(f"   {mk} 본표본 {ms['n']:,}건 {_fmt(ms.get('mean_r'))}R t {_fmt(ms.get('t'))}")
        pf_main = portfolio(main_ts, stocks, len(days))
        pf_hold = portfolio([t for t in ts if _in(t, HOLDOUT)], stocks, len(days))
        for nm, pf in (("본표본", pf_main), ("미공개", pf_hold)):
            if pf:
                print(f"   계좌 1개 {nm}: 중앙 {pf['median']:+.1%} (하위10% {pf['p10']:+.0%} ~ 상위10% {pf['p90']:+.0%}) · "
                      f"손실 확률 {pf['loss_prob']:.0%} · 최대 낙폭 중앙 {pf['mdd']:.1%} · 연 {_fmt(pf['cagr'], '.1%')}")
        pd.DataFrame(ts).drop(columns=["i", "j"]).to_csv(OUT / f"trades_{mode}.csv", index=False, encoding="utf-8-sig")
        report["modes"][label] = {"checks": [(c, x, txt) for c, x, txt in checks], "pass": ok, "main": sm,
                                  "excess": excess(main_ts), "portfolio_main": pf_main, "portfolio_holdout": pf_hold}
    AIO.write_text(OUT / "summary.json", json.dumps(report, ensure_ascii=False, indent=1, default=str))
    print("=" * 110)
    print(f"거래 내역·요약: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
