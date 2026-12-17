"""주도 테마 대장주 10시 매매 — 대왕개미 홍인기 영상의 단타 규칙을 기계 규칙으로, 공격형 리그에 **앞으로만**
(아이디어 장부 20번 · 2026-12-01 선언, 기록 전).

운용자(12-01 밤) "https://youtu.be/hd72SfCtwQg 이거 보고 단타공식 만들어줘".

출처   영상 「올해만 63억원 벌었습니다, 오전 9시 50분을 노리세요 (대왕개미 홍인기)」(2026-11 말 촬영 — 11-18·11-26 을 '이번
       주'로 말함). 자동 자막(한국어) 26분 전체를 읽고 옮겼다(scratchpad, 커밋 안 함). 말한 규칙(시각은 영상 그대로):
       ① 거래대금 상위(영웅문 0186)에서 **4% 이상 오른 종목**을 본다(01:00).
       ② 그 종목들의 **테마가 한쪽으로 몰린 날**만 한다 — "다 같이 오른 날", 상위가 "알록달록"한 날은 어렵다(01:10~03:15).
       ③ 그 테마의 **대장주** 하나만 — 전에 대장을 많이 했고 일봉 좋고 수급(기관·프로그램)이 받쳐 주는 종목(05:30~07:05).
       ④ 갭 상승 출발은 바로 사지 않는다 — 기관·외국인이 갭에서 판다. **기관 잠정 집계가 처음 나오는 9시 50분~10시**까지 보고,
         기관·프로그램 수급이 좋거나 둘 중 한쪽이 '엄청나게' 사 주면서 **갭 수준을 어느 정도 지키면** 그때 산다(11:05~12:12).
       ⑤ 테마의 **대형주(시가총액 조 단위)가 고점 대비 크게 안 밀려야** 한다 — 대형주가 다 밀리면 대장도 깨진다고 보고 안 샀다
         (22:00~25:30, 미래에셋벤처투자·대주전자재료·OCI홀딩스 예).
       ⑥ 데이트레이딩이 기본, 정말 세게 마감하면 다음 날로 가져가기도 함(12:34) — 기계로 옮기지 않았다(아래).
왜 돈이 되나(누가 손해) — 큰 주문은 하루에 나눠 들어와 순매수가 이어진다(주문 불균형의 자기상관 — Chordia·Subrahmanyam 2004
       JFE 72(3) '지난 불균형 → 다음 수익 +', 나눠 사기는 그 원인으로 거론되는 설명). 10시에 기관·프로그램이 이미 사고 있는
       종목을 따라 사면 남은 큰 주문이 내는 가격 충격을 같이 가져간다. 손해 보는 쪽은 갭 시초가에 따라 산 쪽(④ — 영상이
       말하는 기관·외국인 물량 정리)과 테마가 꺾인 뒤 늦게 산 쪽. 반대 근거(재 보면 갈릴 곳): 주목받는 종목을 따라 사는
       개인은 평균적으로 진다(Barber·Odean 2008 'All that glitters'), 꾸준히 단타한 개인 97% 가 잃었다(Chague·De-Losso·
       Giovannetti 2019, 브라질 300일 이상) — 영상의 63억은 살아남은 한 사람의 결과라 기대값의 근거가 아니다.

기계 규칙 (영상 숫자는 그대로, 영상에 숫자가 없는 곳은 '정함' — 결과를 보기 전에 정했다)
  시각   그날 개장 + DECIDE_MIN(60)분(평소 10:00, ④ "9시 50분에서 10시 정도 기관 수급 나올 때까지") — `theme_snapshot.py` 가
         그 시각 키움을 직접 조회해 `data/theme/{날짜}.json` 에 그대로 남긴다(장중에만 받을 수 있는 값: 그 시각 거래대금 순위·
         기관 잠정·프로그램 누적). 판단은 15:50 배치가 그 파일 + 그날 분봉으로 한다(이 파일 `decide`) — 10시 뒤 정보는 진입 뒤
         손익에만 쓴다.
  후보   거래대금 상위 TOP_N(100, 키움 ka10032 = 영웅문 0186 화면) 중 보통주(ETF·ETN·리츠·스팩·우선주 뺌 — `is_common`) 이고
         그 시각 등락률 ≥ MIN_CHG(4%, ①). = '강한 종목'.
  테마   **키움 테마 분류는 쓰지 않는다** — 12-01 조회에서 레인보우로보틱스·효성중공업·에이엘로봇·엑스게이트·아이씨티케이는 테마가
         하나도 없고 LS ELECTRIC 은 '스마트그리드·전기차'뿐이었다. 대신 **시장과 상관없이 같이 움직여 온 정도**: 그날 거래대금
         상위 보통주의 일간 수익률(키움 일봉 수정 종가, 직전 CORR_DAYS(60) 거래일)에서 날마다 **중앙값**을 '시장'으로 놓고(그날
         MKT_MIN_N(10) 종목 이상인 날만), 종목마다 시장에 회귀한 나머지(잔차)끼리의 상관 ≥ CORR_MIN(0.3)이면 같은 테마. 겹친 날이
         CORR_MIN_OBS(40) 미만이면 모름(= 묶이지 않음). 강한 종목 X 마다 묶음 = X + X 와 같은 테마인 강한 종목, 가장 큰 묶음(같으면
         묶음 거래대금 합)이 주도 테마.
         **측정 도구 점검(12-01 밤, 손익은 보지 않음 — 자세한 표는 `docs/2026-12-01-theme-leader.md`)**: 12-01 장 마감 값으로 배관을
         돌리고, 이름으로 아는 7 테마(전력설비·보안·반도체·로봇·금융·조선·방산)의 같은/다른 쌍이 기준을 넘는 비율로 도구를 골랐다.
         ㉠ 초안 '원 상관 ≥ 0.5' — 강한 종목 26 중 22 가 한 묶음(최근 60일은 시장 전체가 같이 움직였다. 다른 테마 쌍도 중앙 0.48).
         ㉡ 코스피·코스닥 지수를 빼면 — 0.3 에서 같은 88% · 다른 21%(코스피가 반도체에 쏠려 있어 반도체 밖 대형주끼리 묶인다).
         ㉢ 상위 보통주 평균을 빼면 — 같은 71% · 다른 5%, 그러나 가짜 자료 시험에서 한 테마가 상위를 많이 차지한 날 그 테마가
            평균에 섞여 테마 밖 종목끼리 가짜로 묶이는 결함(0.3~0.5).
         ㉣ **상위 보통주 중앙값을 빼면 — 같은 79% · 다른 4%** → 이것으로 정함(한 테마가 절반 미만이면 중앙값은 덜 흔들린다).
         쏠림·대장·유지·수급 숫자는 이 점검에서 건드리지 않았다.
  쏠림   주도 테마 묶음 ≥ MIN_GROUP(3, 정함) 종목이고 강한 종목 전체의 MIN_SHARE(1/3, 정함) 이상(②의 '알록달록' 거르기).
         아니면 그날 쉼.
  대장   묶음 안에서 그 시각 거래대금 1위(③ — 이전 대장 이력·일봉은 기계로 못 옮겨 '돈이 가장 많이 몰린 종목'으로 대신).
         상한가 근처(등락률 ≥ LIMIT_CHG 29.5%)면 살 수 없으니 다음 순위.
  유지   대장의 10시 가격(개장 ~ 10시 직전 분봉의 마지막 종가) ≥ 전일 종가 + HOLD_FRAC(½, 정함) × (10시까지 고가 − 전일 종가)
         — 오른 폭의 절반 이상을 지킴(④ "갭상승한 수준도 어느 정도 유지", ⑤ "고점 대비 하락폭이 너무 과하면" 안 함).
  대형주 대장과 같은 테마(상관 ≥ CORR_MIN)인 거래대금 상위 보통주 중 시가총액 ≥ LARGE_CAP_EOK(1조, ⑤ "조 단위") 가장 큰 것
         (대장 빼고)이 있으면, 그 종목도 10시에 오른 상태(등락률 > 0)이고 같은 '유지' 기준을 지켜야 한다. 없으면 따지지 않는다
         (⑤ 는 '있으면 강해야'로 말했다 — 중소형만인 테마를 빼라고 하지 않았다).
  수급   **THEME-S(영상 그대로)**: 대장의 기관계 잠정 순매수(ka10063, 9:50 집계) > 0 이고 프로그램 누적 순매수(ka90008) > 0,
           또는 둘 중 하나가 그 시각 대장 거래대금의 FLOW_BIG(3%, 정함 — ④ "한 쪽이 엄청나게 사 주는") 이상.
         **THEME-N(대조)**: 수급을 보지 않는다 — 나머지는 S 와 같다. 영상 제목 '9시 50분'(수급 확인)이 실제로 보탬이 되는지를
           두 기록의 차이로 본다(판정은 각자 — 둘을 비교해 고르지 않는다).
  진입   스냅샷을 다 받은 시각(t_done) 다음 분봉의 시가(평소 10:01~10:02 — 조회에 1분 남짓 걸린다. 실제로도 그만큼 늦다).
         그 분이 마감 동시호가 전 마지막 연속매매 분(평소 15:19)보다 늦으면 쉼.
  손절   '유지' 기준선 = 전일 종가 + ½ × (10시까지 고가 − 전일 종가). 진입가 ≤ 손절선이면 쉼(이미 깨짐). 진입 봉부터 저가 ≤ 손절선인
         첫 봉에서 min(손절선, 그 봉 시가)(진입 봉은 손절선 — 보수적). 익절 없음.
  청산   손절이 없으면 마감 동시호가(마감 봉 종가, 없으면 마지막 봉 종가). ⑥ 다음 날 가져가기는 '정말 세게'를 기계로 못 정해 뺐다.
  크기   min(MAX_SIZE 1, RISK_PCT 1% ÷ 손절폭)(공격형 단타 공통 — ORB·SCAN 과 같다, 소수 주식 가정).
  비용   크기 × (2 × 그날 비용표 '기타'(`cost_table.other_rate` — 지금 편도 11.5bp) + SELL_TAX 0.20%). **개별 주식이라 거래세가 붙는다**:
         2026-01-01 양도분부터 코스피 증권거래세 0.05% + 농어촌특별세 0.15%, 코스닥 0.20% — 둘 다 매도 때 0.20%(12-01 확인:
         세무 매체·언론 여럿이 같은 값, 법령 원문은 법제처 화면을 못 읽어 미확인). 왕복 ≈ 43bp — ETF 단타(23bp)의 두 배.
  기록   거래일 = KODEX200 일봉 날짜, START(2026-12-02) 부터 · 출발 자금 기준일 ANCHOR 2026-12-01. **스냅샷이 없거나 깨진 날,
         대장·대형주 분봉이 없는 날은 '모름'(missing)** — 쉼(0)과 다르다. THEME-S 는 기관·프로그램 조회가 실패한 날도 '모름'.
  판정   기록 ≥ JUDGE_DAYS(60) · 완료 거래 ≥ JUDGE_MIN_TRADES(20) 뒤에만: 누적 > 0 · MDD ≤ 30% · 거래당 평균(비용 뺌) > 0
         (CLOSE·SCAN 과 같다). 실계좌 재검토 자격은 ㉔ S2(`aggr_shadow.with_stat`).
  보고만(12-17 더함 — 판정 계산 전) **같은 날 비교** `vs_strong`: 매매한 날마다 10시 가격 → 그날 종가(1배 · 손절 없이 · 왕복 비용 +
         거래세)로 고른 대장 vs 같은 날 다른 강한 종목(보통주 · +4% 이상 · 상한가 근처 뺌) 평균. 다른 종목은 분봉이 없어 손절 없이
         맞춘다(대장도 같은 셈으로). 종가는 거래소 날짜별 전 종목 시세(`krx_daily` → `docs_cache/lab/krx_daily/`) — 그날 파일이
         없으면 '종가 없음'으로 세고 판정 전에 `krx_daily` 를 이어 받으면 채워진다. 판정 조건은 그대로 — 리그 기록 `vs_random` 에 숫자만.
  알고 넣는 치우침  ① 상관 묶음은 '테마'의 대용 — 시장 전체가 오른 날은 대형주끼리 묶이기 쉽다(② 의 '다 같이 오른 날'을 일부만
         거른다). ② 거래대금 상위 100 밖의 테마 종목은 못 본다. ③ 분봉은 수정주가가 아니다(같은 날 안에선 무관). ④ 우리 매매는
         한 번에 사고 한 번에 판다 — 영상의 '분할로 모아 가며'는 옮기지 않았다.
  장부   `lab_trials` +2(S·N — 앞으로만도 센다).
"""
from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cost_table as CT  # noqa: E402  — 날짜별 비용표 '기타'
import lab_fear as F  # noqa: E402  — 공격형 공통(자금·MDD 한도·기준 종목)
import lab_orb as B  # noqa: E402  — 공격형 단타 공통(비용·분봉 폴더·1% 위험)
import market_session as MS  # noqa: E402
import strategy_lab as L  # noqa: E402

# ── 선언 ─────────────────────────────────────────────────────────────────────
NAME_S, NAME_N = "THEME-S", "THEME-N"
VARIANTS = ((NAME_S, True), (NAME_N, False))      # 리그 멤버 — 수급 확인(영상 제목 '9시 50분')만 다르다
DECIDE_MIN = 60                     # 영상 ④ — 개장 + 60분(평소 10:00)
TOP_N = 100                         # 영상 ① — 거래대금 상위(키움 ka10032 한 번에 100)
MIN_CHG = 4.0                       # 영상 ① — 4% 이상 오른 종목
CORR_DAYS = 60                      # 정함 — 같은 테마 = 직전 60거래일 일간 수익률(시장 성분 뺀) 상관
CORR_MIN = 0.3                      # 정함 — 12-01 측정 도구 점검(이름으로 아는 테마로, 손익 안 봄). 초안 '원 상관 0.5'는 못 가름
CORR_MIN_OBS = 40                   # 정함 — 겹친 수익률이 이보다 적으면 상관 모름
MKT_MIN_N = 10                      # 정함 — 시장(상위 보통주 중앙값)은 그날 수익률이 있는 종목이 이만큼 이상인 날만
MIN_GROUP = 3                       # 정함 — 주도 테마 강한 종목 수
MIN_SHARE = 1 / 3                   # 정함 — 강한 종목 중 주도 테마 몫(② 알록달록 거르기)
LIMIT_CHG = 29.5                    # 상한가(30%) 근처 — 살 수 없다
HOLD_FRAC = 0.5                     # 정함 — 오른 폭의 절반 이상 지킴(④·⑤)
LARGE_CAP_EOK = 10_000.0            # 영상 ⑤ — 시가총액 조 단위
FLOW_BIG = 0.03                     # 정함 — 한쪽 순매수가 거래대금의 3% 이상이면 '엄청나게'
SELL_TAX = 0.0020                   # 2026-01-01 양도분 — 코스피 0.05%+농특세 0.15% · 코스닥 0.20%
AUCTION_MIN = 10                    # 마감 동시호가 10분 — 그 앞 마지막 분까지 진입·손절(평소 15:19 봉)
RISK_PCT = B.RISK_PCT
MAX_SIZE = B.MAX_SIZE
ANCHOR = "2026-12-01"
START = "2026-12-02"
DECLARED_ON = "2026-12-01"
JUDGE_DAYS = 60
JUDGE_MIN_TRADES = 20
MAX_MDD_PCT = F.F_MAX_MDD_PCT
EQUITY = F.F_EQUITY
BASE = F.BASE                       # 거래일 달력 = KODEX200
THEME_DIR = _ROOT / "data" / "theme"
KRX_DIR = _ROOT / "docs_cache" / "lab" / "krx_daily"   # 보고만(12-17) — 같은 날 비교의 종가(`krx_daily`, 연구 캐시)
COMMON_KINDS = ("거래소", "코스닥")   # ka10099 marketName — ETF·ETN·리츠·뮤추얼펀드·인프라투자금융은 뺀다


# ── 응답 해석(스냅샷이 쓰고 판단이 읽는다) ─────────────────────────────────────
def signed(v) -> float:
    """키움 숫자 문자열 → float. '+1,234' · '-12' · '--206351'(음수가 '--' 로 오는 필드) · 빈 값 0."""
    s = str(v if v is not None else "").replace(",", "").strip()
    if s.startswith("--"):
        s = "-" + s[2:]
    try:
        return float(s) if s not in ("", "+", "-") else 0.0
    except ValueError:
        return 0.0


def parse_top(rows: list[dict]) -> list[dict]:
    """ka10032 행 → [{code, name, rank, price, chg, base, value_mil}] (순위 순). base = 현재가 − 전일 대비 = 전일 종가."""
    out = []
    for r in rows:
        code = str(r.get("stk_cd", "")).split("_")[0].strip()
        price = abs(signed(r.get("cur_prc")))
        if not code or price <= 0:
            continue
        out.append({"code": code, "name": str(r.get("stk_nm", "")), "rank": int(signed(r.get("now_rank")) or len(out) + 1),
                    "price": price, "chg": signed(r.get("flu_rt")), "base": price - signed(r.get("pred_pre")),
                    "value_mil": signed(r.get("trde_prica"))})
    out.sort(key=lambda x: x["rank"])
    return out[:TOP_N]


def is_common(code: str, name: str, kind: str | None) -> bool:
    """보통주만 — 시장 구분이 거래소·코스닥이고(ETF·ETN·리츠 등 뺌) 코드 끝이 0(우선주는 5·7·9·K·L 등)이고 스팩이 아님."""
    return kind in COMMON_KINDS and code.endswith("0") and "스팩" not in name


def daily_returns(closes: list) -> dict[str, float]:
    """[[날짜, 종가], …](날짜 순) → {날짜: 전 거래일 대비 수익률}. 이웃한 두 행끼리만(빠진 날을 건너뛰어 잇지 않는다)."""
    rows = sorted((d, c) for d, c in closes)
    return {d1: c1 / c0 - 1 for (_, c0), (d1, c1) in zip(rows, rows[1:]) if c0 > 0}


def _pearson(a: list[float], b: list[float]) -> float | None:
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    va, vb = sum((x - ma) ** 2 for x in a), sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def market(rets: dict[str, dict[str, float]]) -> dict[str, float]:
    """종목별 {날짜: 수익률} → 날마다 **중앙값**(그날 MKT_MIN_N 종목 이상인 날만). 평균이 아니라 중앙값인 이유: 한 테마가 상위를
    많이 차지한 날(= 노리는 쏠림 날) 평균엔 그 테마 성분이 섞여 테마 밖 종목끼리 가짜로 묶인다(12-01 가짜 자료 시험에서 발견)."""
    by_day: dict[str, list[float]] = {}
    for r in rets.values():
        for d, x in r.items():
            by_day.setdefault(d, []).append(x)
    return {d: statistics.median(v) for d, v in by_day.items() if len(v) >= MKT_MIN_N}


def residuals(rets: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """종목별 {날짜: 수익률} → 시장(`market`)에 회귀한 {날짜: 잔차}. 날이 모자라면 그 종목은 뺀다(모름)."""
    mkt = market(rets)
    out = {}
    for c, r in rets.items():
        days = sorted(d for d in r if d in mkt)[-CORR_DAYS:]
        if len(days) < CORR_MIN_OBS:
            continue
        x, m = [r[d] for d in days], [mkt[d] for d in days]
        mx, mm = statistics.fmean(x), statistics.fmean(m)
        vm = sum((v - mm) ** 2 for v in m)
        beta = sum((a - mx) * (b - mm) for a, b in zip(x, m)) / vm if vm > 0 else 0.0
        out[c] = {d: r[d] - beta * mkt[d] for d in days}
    return out


def corr(a: dict[str, float] | None, b: dict[str, float] | None) -> float | None:
    """두 종목 잔차 {날짜: 값} → 겹친 날(최근 CORR_DAYS) 상관. 모자라거나 변동 0 이면 None(모름 — 묶지 않는다)."""
    if not a or not b:
        return None
    days = sorted(set(a) & set(b))[-CORR_DAYS:]
    if len(days) < CORR_MIN_OBS:
        return None
    return _pearson([a[d] for d in days], [b[d] for d in days])


def choose(snap: dict) -> dict:
    """스냅샷 → 주도 테마·대장·대형주. {'ok': 쏠림이고 대장이 있나, 'why', 'strong', 'group', 'leader', 'peer', 'share'}.
    분봉·수급은 보지 않는다(스냅샷이 분봉 받을 종목을 정할 때도 이것을 쓴다)."""
    kinds, closes, mcap = snap.get("kind", {}), snap.get("closes", {}), snap.get("mcap_eok", {})
    commons = [x for x in snap.get("top", []) if is_common(x["code"], x["name"], kinds.get(x["code"]))]
    strong = [x for x in commons if x["chg"] >= MIN_CHG]
    strong.sort(key=lambda x: -x["value_mil"])
    base = {"strong": [x["code"] for x in strong], "group": [], "leader": None, "peer": None, "share": 0.0}
    if not strong:
        return {**base, "ok": False, "why": f"거래대금 상위 {len(commons)} 보통주 중 +{MIN_CHG:g}% 이상 없음"}
    res = residuals({x["code"]: daily_returns(closes.get(x["code"]) or []) for x in commons})
    cache: dict[tuple[str, str], float | None] = {}

    def rho(p: str, q: str) -> float | None:
        k = (min(p, q), max(p, q))
        if k not in cache:
            cache[k] = corr(res.get(p), res.get(q))
        return cache[k]
    best = None
    for x in strong:
        g = [x] + [y for y in strong if y is not x and (rho(x["code"], y["code"]) or -1) >= CORR_MIN]
        key = (len(g), sum(y["value_mil"] for y in g))
        if best is None or key > best[0]:
            best = (key, x, g)
    _, hub, group = best
    group = sorted(group, key=lambda y: -y["value_mil"])
    share = len(group) / len(strong)
    out = {**base, "hub": hub["code"], "group": [y["code"] for y in group], "share": round(share, 3)}
    if len(group) < MIN_GROUP or share < MIN_SHARE:
        return {**out, "ok": False,
                "why": f"쏠림 없음(강한 {len(strong)} · 가장 큰 테마 {len(group)}종목 {share:.0%} < {MIN_GROUP}종목·{MIN_SHARE:.0%})"}
    leader = next((y for y in group if y["chg"] < LIMIT_CHG), None)
    if leader is None:
        return {**out, "ok": False, "why": f"주도 테마 {len(group)}종목 모두 상한가 근처"}
    peers = [x for x in commons if x["code"] != leader["code"] and mcap.get(x["code"], 0.0) >= LARGE_CAP_EOK
             and (rho(leader["code"], x["code"]) or -1) >= CORR_MIN]
    peer = max(peers, key=lambda x: mcap.get(x["code"], 0.0))["code"] if peers else None
    return {**out, "ok": True, "why": None, "leader": leader["code"], "peer": peer}


def minute_codes(snap: dict) -> list[str]:
    """그날 15:50 분봉 수집에 더할 종목(대장·대형주) — 스냅샷에 적힌 것. 없으면 빈 목록."""
    p = snap.get("pick") or {}
    return [c for c in (p.get("leader"), p.get("peer")) if c]


# ── 분봉으로 10시 상태와 매매 ─────────────────────────────────────────────────
def _hhmm(t) -> str:
    return f"{t.hour:02d}{t.minute:02d}"


def _shift(t, minutes: int):
    return (datetime.combine(date(2000, 1, 1), t) + timedelta(minutes=minutes)).time()


def at_decide(bars: list[dict], open_t, cut: str) -> tuple[float, float] | None:
    """개장 ~ cut 직전 분봉 → (그 시각 가격 = 마지막 종가, 그때까지 고가). 봉이 없으면 None."""
    b = sorted((x for x in bars if _hhmm(open_t) <= x["t"] < cut), key=lambda x: x["t"])
    return (b[-1]["c"], max(x["h"] for x in b)) if b else None


def hold_line(base: float, high: float) -> float:
    return base + HOLD_FRAC * (high - base)


def flow_check(snap: dict, code: str, value_mil: float) -> tuple[bool | None, str]:
    """THEME-S 수급 — (통과?, 설명). 조회가 실패했으면 None(모름)."""
    inst, prog = snap.get("inst") or {}, (snap.get("prog") or {}).get(code) or {}
    if not inst.get("ok") or not prog.get("ok"):
        return None, "수급 조회 실패(모름)"
    i = float((inst.get("by") or {}).get(code, 0.0))       # 목록에 없으면 그 시각 기관 거래 없음 = 0
    p = float(prog.get("net_mil", 0.0))
    big = FLOW_BIG * value_mil
    ok = (i > 0 and p > 0) or max(i, p) >= big
    return ok, f"기관 {i / 100:+,.0f}억·프로그램 {p / 100:+,.0f}억"


def trade(bars: list[dict], base: float, high10: float, t_done: str, open_t, close_t, cost: float) -> dict:
    """대장 하루 매매 — {'ret': 자본 대비 순수익, ...}. 순수 함수. cost = 편도 비용(거래세 빼고)."""
    t_last, t_close = _hhmm(_shift(close_t, -(AUCTION_MIN + 1))), _hhmm(close_t)
    sb = sorted(bars, key=lambda b: b["t"])
    eb = next((b for b in sb if b["t"] > t_done[:2] + t_done[3:5]), None)
    if eb is None or eb["t"] > t_last:
        return {"ret": 0.0, "why": "진입할 분봉 없음(쉼)"}
    entry, stop = eb["o"], hold_line(base, high10)
    if entry <= stop:
        return {"ret": 0.0, "why": "진입가 ≤ 손절선(이미 깨짐, 쉼)"}
    risk = (entry - stop) / entry
    size = min(MAX_SIZE, (RISK_PCT / 100.0) / risk)
    exit_px, how = None, None
    for b in sb:
        if not (eb["t"] <= b["t"] <= t_last):
            continue
        if b["l"] <= stop:
            exit_px, how = (stop if b is eb else min(stop, b["o"])), f"손절 {b['t']}"
            break
    if exit_px is None:
        cb = next((b for b in sb if b["t"] == t_close), None)
        if cb is not None:
            exit_px, how = cb["c"], "마감 동시호가"
        else:
            tail = [b for b in sb if eb["t"] <= b["t"] <= t_close]
            exit_px, how = tail[-1]["c"], f"마감 봉 없음 → {tail[-1]['t']} 종가"
    ret = size * (exit_px / entry - 1) - size * (2 * cost + SELL_TAX)
    return {"ret": ret, "entry": entry, "stop": stop, "exit": exit_px, "size": size, "risk": risk,
            "t_entry": eb["t"], "how": how}


def decide(snap: dict | None, load_bars, with_flow: bool, open_t, close_t, cost: float) -> dict:
    """그날 판단·매매 → {'known': 아나, 'ret', 'why' | 'entry'…}. load_bars(code) → 분봉 목록 또는 None."""
    if not snap or snap.get("status") != "ok":
        return {"known": False, "ret": 0.0, "why": f"10시 스냅샷 {'없음' if not snap else snap.get('status')}"}
    c = choose(snap)
    if not c["ok"]:
        return {"known": True, "ret": 0.0, "why": c["why"], "share": c["share"], "group": c["group"]}
    leader, peer = c["leader"], c["peer"]
    row = {x["code"]: x for x in snap["top"]}
    cut = snap["t_start"][:2] + snap["t_start"][3:5]
    lb = load_bars(leader)
    if lb is None:
        return {"known": False, "ret": 0.0, "why": f"대장 {leader} 분봉 없음"}
    now = at_decide(lb, open_t, cut)
    if now is None:
        return {"known": False, "ret": 0.0, "why": f"대장 {leader} 10시 전 분봉 없음"}
    info = {"code": leader, "name": row[leader]["name"], "group": len(c["group"]), "share": c["share"]}
    price, high = now
    base = row[leader]["base"]
    if price < hold_line(base, high):
        return {"known": True, "ret": 0.0, **info, "why": f"대장 {row[leader]['name']} 상승분 절반 못 지킴(쉼)"}
    if peer:
        pb = load_bars(peer)
        pn = at_decide(pb or [], open_t, cut)
        if pn is None:
            return {"known": False, "ret": 0.0, "why": f"대형주 {peer} 분봉 없음"}
        pp, ph = pn
        pbase = row[peer]["base"]
        if not (pp > pbase and pp >= hold_line(pbase, ph)):
            return {"known": True, "ret": 0.0, **info, "why": f"테마 대형주 {row[peer]['name']} 밀림(쉼)"}
    flow = ""
    if with_flow:
        ok, flow = flow_check(snap, leader, row[leader]["value_mil"])
        if ok is None:
            return {"known": False, "ret": 0.0, "why": flow}
        if not ok:
            return {"known": True, "ret": 0.0, **info, "why": f"수급 약함({flow}, 쉼)"}
    x = trade(lb, base, high, snap["t_done"], open_t, close_t, cost)
    return {"known": True, **info, "flow": flow, **x}


def krx_closes(day: str, krx_dir: Path | None = None) -> dict[str, float] | None:
    """거래소 날짜별 전 종목 시세(`krx_daily`)의 그날 종가 {코드: 종가}. 파일이 없으면 None('종가 없음' — 0 으로 믿지 않는다)."""
    p = (krx_dir or KRX_DIR) / day[:4] / f"{day}.csv"
    if not p.exists():
        return None
    with p.open(encoding="utf-8", newline="") as f:
        return {r["code"]: float(r["close"]) for r in csv.DictReader(f) if r.get("code") and r.get("close")}


def vs_strong(snap: dict, leader: str, closes: dict[str, float], cost: float) -> dict:
    """같은 날 비교(**보고만**, 12-17) — 10시 가격(스냅샷 price) → 그날 종가, 1배·손절 없이, 왕복 비용 + 거래세를 뺀 수익.
    {'pick': 고른 대장, 'twin': 같은 날 다른 강한 종목(보통주 · +MIN_CHG% 이상 · LIMIT_CHG 미만 — 살 수 있던 것) 평균, 'n'}.
    종가가 없는 종목은 뺀다(대장 종가가 없으면 pick None)."""
    kinds = snap.get("kind", {})
    row = {x["code"]: x for x in snap.get("top", [])}

    def r(code: str) -> float | None:
        c, x = closes.get(code), row.get(code)
        if not c or not x or x["price"] <= 0:
            return None
        return c / x["price"] - 1 - (2 * cost + SELL_TAX)
    others = [x["code"] for x in snap.get("top", []) if x["code"] != leader
              and is_common(x["code"], x["name"], kinds.get(x["code"])) and MIN_CHG <= x["chg"] < LIMIT_CHG]
    rs = [v for v in map(r, others) if v is not None]
    return {"pick": r(leader), "twin": statistics.fmean(rs) if rs else None, "n": len(rs)}


def load_snapshot(day: str, theme_dir: Path | None = None) -> dict | None:
    p = (theme_dir or THEME_DIR) / f"{day}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _load_bars(minute_dir: Path, code: str, day: str) -> list[dict] | None:
    p = minute_dir / code / f"{day}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def run(px: dict, upto: str, with_flow: bool, equity: float = EQUITY, theme_dir: Path | None = None,
        minute_dir: Path = B.MINUTE_DIR, calendar: Path = MS.CALENDAR_FILE, krx_dir: Path | None = None) -> dict:
    """ANCHOR 부터 upto 까지 그림자 기록. 모르는 날은 missing(곡선에 안 넣는다 — 0 과 다르다).
    vs = 매매한 날마다 같은 날 비교(보고만 — `vs_strong`, 거래소 종가 파일이 없으면 no_close)."""
    dates = L.calendar(px.get(BASE, {}), ANCHOR, upto)
    empty = {"curve": [], "trades": [], "missing": [], "last": None, "days": 0, "vs": []}
    if not dates or dates[0] != ANCHOR:
        return empty
    nav, curve, done, missing, last, vs = equity, [(ANCHOR, equity)], [], [], None, []
    for d in dates[1:]:
        if d < START:
            continue
        s = MS.session_for(d, calendar)
        snap = load_snapshot(d, theme_dir)
        x = decide(snap, lambda code, d=d: _load_bars(minute_dir, code, d), with_flow, s.open, s.close, CT.other_rate(d))
        last = (d, x)
        if not x["known"]:
            missing.append(d)
            continue
        nav *= 1 + x["ret"]
        curve.append((d, nav))
        if "entry" in x:
            done.append({"date": d, "code": x["code"], "ret": x["ret"], "how": x["how"]})
            closes = krx_closes(d, krx_dir)
            vs.append({"date": d, "code": x["code"], "no_close": closes is None,
                       **({"pick": None, "twin": None, "n": 0} if closes is None
                          else vs_strong(snap, x["code"], closes, CT.other_rate(d)))})
    return {"curve": curve, "trades": done, "missing": missing, "last": last, "days": len(curve) - 1, "vs": vs}


def verdict(curve: list[tuple[str, float]], done: list[dict]) -> dict:
    """선언한 판정 — 기록일·완료 거래가 모자라면 판정하지 않는다(CLOSE·SCAN 과 같은 세 조건)."""
    n = max(0, len(curve) - 1)
    if n < JUDGE_DAYS or len(done) < JUDGE_MIN_TRADES:
        return {"judged": False, "why": f"기록 {n}/{JUDGE_DAYS}영업일 · 완료 거래 {len(done)}/{JUDGE_MIN_TRADES}"}
    vals = [v for _, v in curve]
    mdd = L.metrics([d for d, _ in curve], vals)["mdd"]
    checks = {"누적>0": vals[-1] > vals[0], f"MDD≤{MAX_MDD_PCT:g}%": mdd <= MAX_MDD_PCT,
              "거래당>0": statistics.fmean(x["ret"] for x in done) > 0}
    return {"judged": True, "pass": all(checks.values()), "checks": checks}
