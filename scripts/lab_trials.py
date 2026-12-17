"""시험 횟수 장부 — 많이 잴수록 통과선을 올린다 (2026-11-18, 운용자 "오픈되지 않은 좋은 조건식… 더 발굴하는거는 어때?" → "진행해줘").

왜
--
  후보를 많이 재면 우연히 통과하는 것도 늘어난다 — 유의수준 5% 면 20개 중 1개는 운으로 통과한다. 사전 선언·두 구간·앞으로의
  기록이 이것을 막아 왔지만 **몇 개를 쟀는지 세는 장치가 없었다**. 금융 학계 권고: Harvey·Liu·Zhu(2016, RFS) 새 요인은 t ≥ 3.0,
  Bailey·López de Prado(2014) 보정 샤프 비율(시험 횟수를 반영).

무엇
----
  · TRIALS = 사전 선언으로 잰 후보 묶음(선언 무렵 날짜 · 연구 · 변형 수 · 근거 문서).
  · hurdle_t(n) = max(T_FLOOR 3.0, 본페로니 양측 α/n 의 z) — n 이 늘수록 천천히(로그) 오른다. n=20 → 3.02 · 100 → 3.48 · 500 → 3.89.
  · 새 판정대는 **측정 전에** 여기에 행을 더해 선언과 함께 커밋하고, 그 행까지 합친 n 으로 통과선을 쓴다.

세는 법(실제보다 적게 센다 — 하한)
  · 이름 붙은 후보(변형) 하나 = 1. 격자 점은 강건성 확인(격자 중앙값 조건)이라 따로 세지 않는다.
  · 10-21 전 대형주 추세추종 시기(개별 종목 · 08-27 결함으로 무효가 된 측정 포함)는 대상이 달라 넣지 않았다.
  · '앞으로만 기록'(리그 멤버·지표 일지 가설)도 결국 판정하므로 센다. 사전 선언 아닌 탐색도 1 로 센다(숫자를 봤다).
"""
from __future__ import annotations

from statistics import NormalDist

ALPHA = 0.05
T_FLOOR = 3.0

# (선언 무렵, 연구, 변형 수, 근거)
TRIALS: list[tuple[str, str, int, str]] = [
    ("2026-10-21", "연구소 1차 A 지수+추세필터 · B 레버리지+추세필터 · C 듀얼모멘텀", 3, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-21", "연구소 2차 D 위험관리 · E 버핏식 · F 버핏식+위험관리", 3, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-21", "연구소 3차 G1·G2 혼합", 2, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-22", "연구소 4차 H1·H2 이탈·재진입", 2, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-22", "연구소 5차 I1a·I1b·I2a·I2b·I3", 5, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-22", "I4a·I4b·I4c 레버리지 보강·한미 교체", 3, "docs/2026-10-22-lab-criteria-declaration.md"),
    ("2026-10-22", "I3 계보 1~3세대 R1~R7 · 장중 손절 S1", 8, "docs/2026-10-22-i3-league.md"),
    ("2026-10-22", "기초지수 KRX300", 1, "docs/2026-10-22-i3-league.md"),
    ("2026-10-22", "4세대 G4a·G4b", 2, "docs/2026-10-22-i3-league.md"),
    ("2026-10-22", "5세대 D5a·D5b", 2, "docs/2026-10-22-i3-league.md"),
    ("2026-10-22", "고전 9종(lab_classics)", 9, "scripts/lab_classics.py"),
    ("2026-10-22", "AQR 저베타·퀄리티(lab_factors)", 2, "scripts/lab_factors.py"),
    ("2026-10-22", "체결 시각 10시·종가(lab_exec_timing)", 2, "scripts/lab_exec_timing.py"),
    ("2026-10-23", "6세대 T6a·T6b·T6c", 3, "docs/2026-10-22-i3-league.md"),
    ("2026-10-23", "7세대 V7a·V7b", 2, "docs/2026-10-22-i3-league.md"),
    ("2026-10-26", "8세대 V8a·V8b", 2, "docs/2026-10-22-i3-league.md"),
    ("2026-10-27", "탐색: 밤사이 미국 → 다음 날(사전 선언 아님)", 1, "docs/i3-improvement-backlog.md"),
    ("2026-10-28", "공격형 1세대 A 양방향", 6, "docs/2026-10-28-aggressive-track.md"),
    ("2026-10-28", "하락 예측 판정대 C(V1·V2·U1·F1·K1·K2·M1)", 7, "docs/2026-10-28-aggressive-track.md"),
    ("2026-10-28", "공격형 리그 ORB-B1·B2 · FEAR-V1·V2·K1·K2(앞으로만)", 6, "docs/2026-10-28-aggressive-track.md"),
    ("2026-10-29", "공격형 2세대 G1·G2", 2, "docs/2026-10-28-aggressive-track.md"),
    ("2026-10-29", "공격형 3세대 HH1·HH2", 2, "docs/2026-10-28-aggressive-track.md"),
    ("2026-11-10", "공격형 리그 ORB-B3 · FEAR-P1·P2(앞으로만)", 3, "docs/2026-10-28-aggressive-track.md"),
    ("2026-11-10", "9세대 F9a·F9b", 2, "docs/2026-10-22-i3-league.md"),
    ("2026-11-16", "수급 판정대 S1~S5(lab_flows)", 5, "scripts/lab_flows.py"),
    ("2026-11-16", "뉴스·경제 지표 N1~N3(앞으로만, 판정 2027-04-30)", 3, "scripts/market_features.py"),
    ("2026-11-18", "구조적 수급 날짜 C1~C5(lab_calendar)", 5, "scripts/lab_calendar.py"),
    ("2026-11-18", "한국 팩터 기울기 F1~F5(lab_jkp, 사는 쪽만)", 5, "scripts/lab_jkp.py"),
    ("2026-11-18", "가치 ETF × I3 엔진(리그 앞으로만, 11-20 등록)", 1, "scripts/lab_value_etf.py"),
    ("2026-11-20", "점프 모형 국면 J1(0/1)·J2(× 낙폭 예산)(백로그 ㉗)", 2, "scripts/lab_jump.py"),
    ("2026-11-20", "10세대 X10a 변동성 비례 이탈폭(리그 앞으로만, 11-23 등록)(백로그 ㉕)", 1, "scripts/lab_gen10.py"),
    ("2026-11-23", "연말 대주주 양도세 매도 Y1(마감일 앞 약세)·Y2(뒤 되돌림)(lab_taxsell, 아이디어 장부 6번)", 2, "scripts/lab_taxsell.py"),
    ("2026-11-23", "외국인 극단 순매도 뒤 인버스 20일 FLOW-S1(공격형 리그 앞으로만, 아이디어 장부 10번)", 1, "scripts/lab_flow_fwd.py"),
    ("2026-11-23", "MSCI 한국 정기변경 M1(편입 앞 매수)·M2(편출 뒤 되돌림)(lab_msci, 아이디어 장부 7번)", 2, "scripts/lab_msci.py"),
    ("2026-11-23", "11세대 M11a 세 시장 I3(KODEX200·S&P500·금, 각자 엔진, 매년 재조정)", 1, "scripts/lab_gen11.py"),
    ("2026-11-25", "Claude 뉴스 판단 L1(부정 → 뒤 5일 약함)·L2(긍정 → 뒤 5일 강함)(앞으로만, 판정 120거래일)", 2, "scripts/llm_news.py"),
    ("2026-11-25", "Claude 뉴스 판단 5일 양방향 LLM-N1(공격형 리그 앞으로만, 운용자 '바로 후보로')", 1, "scripts/lab_llm_fwd.py"),
    # CLOSE-H1 은 같은 날 저녁 기록 0일에 리그에서 뺐다(운용자 "H1은 빼줘") — 선언했던 셈은 남긴다(통과선은 보수적으로).
    ("2026-11-30", "마감 헤지 수요 따라가기 CLOSE-H1(공격형 리그 앞으로만, 아이디어 장부 18번)", 1, "scripts/lab_close_fwd.py"),
    ("2026-11-30", "CLOSE-H2 = H1 + 20일선 방향 조건(운용자 제안, 기록 시작 전 — 앞으로만)", 1, "scripts/lab_close_fwd.py#H2"),
    ("2026-11-30", "CLOSE-H3·H4·H5 = H2 + 문헌 조건 하나씩(거래량 많은 날 · 직전 30분 같은 방향 · 추세일)(앞으로만)", 3,
     "scripts/lab_close_fwd.py#H3"),
    ("2026-12-01", "단타 대상 ETF 스캐너 SCAN-S1(상대 거래량 1위 5분 고가 돌파 · ATR 10% 손절, 논문 그대로)·S2(범위 저가 손절)"
                   "(공격형 리그 앞으로만, 아이디어 장부 19번)", 2, "scripts/lab_scan_fwd.py"),
    ("2026-12-01", "주도 테마 대장주 10시 매매 THEME-S(대왕개미 홍인기 영상 — 9시 50분 기관·프로그램 수급 확인)·N(수급 확인 없음)"
                   "(공격형 리그 앞으로만, 아이디어 장부 20번)", 2, "scripts/lab_theme_fwd.py"),
    ("2026-12-03", "Claude 뉴스 판단 N2 L3(보합 없이 오름·내림 — 적중, 앞으로만 · 판정 120거래일)(운용자 '계속계속 발전')", 1,
     "scripts/llm_news_n2.py"),
    ("2026-12-03", "Claude 뉴스 판단 N2 5일 양방향 LLM-N2(공격형 리그 앞으로만 — LLM-N1 규칙 그대로, 신호만 N2)", 1,
     "scripts/lab_llm_fwd.py#N2"),
    ("2026-12-04", "12세대 B12a 폭 추력 재진입(Zweig 1986 원문 숫자 — 120일선 또는 폭 추력, 아이디어 장부 21번)", 1,
     "scripts/lab_gen12.py"),
    ("2026-12-04", "좁은 날 돌파 NR7-B1(Crabel 1990 NR7 다음 날만 변동성 돌파 k 0.5 · 하룻밤, 공격형, 아이디어 장부 23번)", 1,
     "scripts/lab_nr7.py"),
    ("2026-12-04", "계열 혼합 MIX-F(리그 멤버를 설계 계열마다 같은 비중 · 매달 재조정, 리그 앞으로만 — 운용자 '장점을 섞어서')", 1,
     "scripts/lab_mix.py"),
    ("2026-12-08", "Claude 장중 뉴스 판단 N3 L4(오늘 종가 → 내일 시가 방향 적중, 앞으로만 · 판정 120거래일) — 실험 몫 종가매매가 "
     "판정 전부터 실계좌로 씀(운용자 12-08)", 1, "scripts/llm_news_n3.py"),
    ("2026-12-11", "Claude 아침 판단 N4 L5(오늘 9시 시가 → 10시 방향 적중 · 밤사이 미국·뉴스 + 숫자 두 줄, 앞으로만 · 판정 "
     "120거래일) — 실험 몫 아침 9~10시 매매가 판정 전부터 실계좌로 씀(운용자 12-11 '바꾸자')", 1, "scripts/llm_news_n4.py"),
    ("2026-12-14", "실험 몫 아침 매매 출구 — 10시 고정 vs 추적 매도 T03·T05·T10(10시 안에서)·L03·L05·L10(11시까지 들고 감)"
     "(운용자 '흐름을 봐서 제일 높을때' → '지난데이터들로 검증', 1분봉 36일)", 6, "scripts/lab_morning_exit.py"),
    ("2026-12-14", "실험 몫 아침 매매 손절선 S10·S15·S20(운용자 '안전장치로 있어야' — 높이만 고름) · 목표 익절 P05·P10·P15"
     "(같은 36일 두 번째 측정)", 6, "scripts/lab_morning_stop.py"),
    ("2026-12-17", "5·25·75일선 눌림목 MA3-F(손익비 3:1)·MA3-H(앞 고점 절반 + 3:1)·MA3-T(추적 손절)(유튜브 '테스타의 이평선 "
     "3개' · 앱 코드 숫자 그대로 · 전 종목 상장폐지 포함, 아이디어 장부 25번)", 3, "scripts/lab_triple_ma.py"),
]


def total(upto: str | None = None) -> int:
    """upto(포함)까지 선언된 변형 수 합 — None 이면 전부."""
    return sum(n for d, _, n, _ in TRIALS if upto is None or d <= upto)


def total_through(source: str) -> int:
    """그 근거(source) 행까지(포함)의 누적 — 판정대의 통과선은 이것으로 쓴다(첫 번째로 일치하는 행).

    같은 날 묶음을 둘 이상 선언해도 앞 묶음의 통과선이 바뀌지 않는다(11-18: lab_calendar 93 → 그대로, lab_jkp 98)."""
    s = 0
    for _, _, n, src in TRIALS:
        s += n
        if src == source:
            return s
    raise KeyError(source)


def hurdle_t(n: int, alpha: float = ALPHA, floor: float = T_FLOOR) -> float:
    """시험 n 개를 했을 때 하나가 우연히 넘지 않을 t — 본페로니 양측(α/n), 하한 floor."""
    if n < 1:
        raise ValueError("n ≥ 1")
    return max(floor, NormalDist().inv_cdf(1 - alpha / (2 * n)))
