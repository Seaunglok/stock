# docs/ 안내

## 추세추종 트랙 — 읽는 순서

**현재 운용 구성과 그 근거를 알고 싶다면** 아래 5개를 시간순으로 읽으면 된다.
2026-08-27~28 이틀 동안 검증 방법과 전략이 함께 바뀌었고, 각 문서가 그 한 단계다.

| # | 문서 | 무엇을 밝혔나 |
|---|---|---|
| 1 | [2026-08-27-backtest-window-defect.md](2026-08-27-backtest-window-defect.md) | 백테스트가 `--start` 를 무시해 모든 A/B 가 멜트업 9개월만 측정했다. `blend` 랭킹 철회 |
| 2 | [2026-08-27-full-revalidation.md](2026-08-27-full-revalidation.md) | 채택값 12축 전수 재검증 + 구간분할 도입 |
| 3 | [2026-08-28-survivorship-and-12y-sample.md](2026-08-28-survivorship-and-12y-sample.md) | 생존편향 제거(시점별 유니버스) + 12년 표본 — 엣지 없음 확인 |
| 4 | [2026-08-28-stage-diagnosis.md](2026-08-28-stage-diagnosis.md) | 진입/청산 기여도 분해 — **ATR 트레일이 원인**, 진입은 작동 |
| 5 | [2026-08-28-walkforward.md](2026-08-28-walkforward.md) | 워크포워드 하니스 + 사전선언 기준 + 노출 프론티어 |
| 6 | [2026-08-28-adoption.md](2026-08-28-adoption.md) | 채택 구성 적용 · 라이브 재개 · 실계좌 예탁금 재검증 |

| 7 | [2026-09-09-kelly-declaration.md](2026-09-09-kelly-declaration.md) | 켈리 기준 사전 선언 — 사이징 아님, 감시용 |
| 8 | [2026-10-12-strategy-review.md](2026-10-12-strategy-review.md) | 전략 타당성 점검 — 월별·금리 국면·FOMC·켈리·구루 원칙 비교(설명용, 채택 아님) |
| 9 | [2026-10-12-breakout-entry-declaration.md](2026-10-12-breakout-entry-declaration.md) | 진입 타점 A/B — 눌림 vs 돌파20/55. **미통과 → 눌림 유지**(돌파는 수익↑·MDD 18→29%·PF↓) |
| 31 | [2026-12-08-experiment-sleeve.md](2026-12-08-experiment-sleeve.md) | **실험 몫 — 계좌의 10% 로 Claude 판단을 종가매매로 실제로(12-09 첫 매수)** — 운용자 12-07 "계획만 3달 6달 걸리는 거는 아니라고 생각해" → "금액 10%, 손실 한도 −15%". 11-10 '공격형 실계좌 투입 안 함'을 뒤집음. **12-08 저녁 "하루를 넘으면 안돼" → 14:50 Claude N3(오늘 종가→내일 시가) → 15:21 종가 동시호가 매수 → 다음 날 08:50 시가 매도**(LLM-N2 5일 보유는 그림자로만). TIGER 200·KODEX 인버스, 자금은 I3 머니마켓 4주 매도 + I3 장부 출금, **I3 자산에서 실험 몫 현금(장부)을 뺀다 · 정산 전이면 I3 판단 중단**, 넣은 돈의 85% 이하면 멈춤. 틀 위험(동전 연 −12%) · I3 장부 3분 덮어쓴 사고(되돌림) |
| 30 | [2026-12-01-theme-leader.md](2026-12-01-theme-leader.md) | **주도 테마 대장주 10시 매매(THEME-S·N, 12-02 부터 앞으로만)** — 운용자 "이거 보고 단타공식 만들어줘"(대왕개미 홍인기 영상, 자막 원문으로 옮김). 거래대금 상위 +4% 종목이 한 테마로 몰린 날(3종목·1/3 이상) 그 테마 거래대금 1위를 10시에 사고 장 마감 청산, S 는 9시 50분 기관 잠정·프로그램 수급 확인 · N 은 수급 안 봄(대조). **첫 개별주 멤버**(거래세 0.20%). 10시 예약작업 `ThemeSnapshot` 이 장중에만 받을 수 있는 값을 남긴다. 키움 테마 분류는 주도주가 빠져 있어 상관 묶음으로 — 측정 도구 점검(원 상관·지수·평균은 탈락, 상위 보통주 중앙값을 뺀 상관 ≥ 0.3) |
| 29 | [2026-12-01-etf-universe.md](2026-12-01-etf-universe.md) | **단타 대상 ETF 거르기** — 운용자 "KODEX 말고 다 검색해서 조건식이 맞으면". 상장 1,191 → 20일 평균 거래대금 100억 이상 91 → 상관 0.95 묶음 **25**. 코스피200 묶음에 반도체·단일종목 레버리지까지 37개(같은 베팅) · 인버스 있는 묶음은 코스피200·코스닥150 둘뿐. 수익은 보지 않음. **12-01 저녁 운용자 "추천대로"**: 25묶음 대표 분봉 수집(31종목, 못 받으면 ⚠️) · 조건식은 국내 14묶음부터 · **세금 정정** — 과세 ETF 도 같은 날 사고팔면 0(과표기준가 하루 하나), 하루 넘게 드는 FLOW·LLM·FEAR 레버리지·HH1 만 실계좌 때 반영(12-01 밤 법령 조문으로 확인) · **스캐너 SCAN-S1·S2 선언**(`lab_scan_fwd`, Zarattini 외 2024 원문 — 상대 거래량 1위 5분 돌파) |
| 28 | [2026-11-30-cost-calibration.md](2026-11-30-cost-calibration.md) | **체결 비용 보정 사전 선언** — 체결 1건뿐이라 비용을 수수료·마찰·매수 시각 차이로 나눠 자료가 되는 만큼만 고친다. 실제 수수료 0.030%(가정의 두 배, 실전 장부 고침) · KODEX200 매수 시각 차이는 판정 전 10bp(운용자) · 2027-01 점검부터, 적용일 뒤 매매에만 |
| 27 | [2026-11-25-llm-news-lab.md](2026-11-25-llm-news-lab.md) | **Claude 뉴스 판단 일지(앞으로만, 120거래일 판정)** — 운용자 "시작하자"(11-25). 매일 그날 뉴스·공시 제목만 Claude(모델 고정·도구 없음·프로젝트 밖)에게 주고 다음 5거래일 코스피 방향을 묻는다. 매매엔 안 쓴다. N2(단어 세기)와 같은 잣대 + 구간 섞기 p ≤ 0.01 |
| 26 | [2026-11-19-system-review.md](2026-11-19-system-review.md) | **자동매매 구성 평가 · 최신 방법 비교** — 검증 절차는 최상위, 약점은 바깥 셋(KODEX200 두 종목 62%·변동성 연 57% · 리그 판정 기준이 잡음보다 작음 · 집 PC 단일 장애점). LLM 매매·점프 모형·변동성 목표화·다자산 추세·DSR 와 비교. 놓친 매매 무알림 결함 고침, 나머지는 백로그 ㉑~㉘ |
| 25 | [2026-11-18-jkp-factor-lab.md](2026-11-18-jkp-factor-lab.md) | **한국 팩터 기울기 판정대(2묶음)** — 공개 나라별 팩터 자료(JKP)로 저변동·모멘텀·가치·퀄리티·배당의 '사는 쪽만'이 한국 시장보다 나은가(1996~2025, 세 구간, 통과선 t ≥ 3.48) |
| 24 | [strategy-ideas.md](strategy-ideas.md) | **아이디어 장부(살아 있는 문서)** — 발굴 후보마다 출처·왜 돈이 되나·실행·자료를 먼저 적는다. 시험 횟수 장부(`lab_trials`)와 짝 |
| 23 | [2026-11-18-calendar-lab.md](2026-11-18-calendar-lab.md) | **발굴 구조 · 구조적 수급 날짜 판정대** — 시험 횟수 장부(누적 시험 수로 통과선 t 를 올린다) · 첫 묶음 월말·월초 · 연휴 전날 · 옵션 만기일 · 만기 다음 날 · 연준 회의 전 |
| 22 | [2026-11-18-cleanup.md](2026-11-18-cleanup.md) | **수능일 배치 · 외인 수집 중단 · 결함 2건 · 원자적 쓰기 한 곳** — 11-19 판단 배치를 그날만 16:45 로(정규장 10:00~16:30) · ka10008 종목별 외인 수집 중단(순매수는 ka10059 로 2015~ 다시 받을 수 있음) · I3 상태 파일이 사라질 수 있던 결함 · `kiwoom_read` 예외 · `atomic_io` 12곳(바이트 같음) · 하지 않은 정리 2개와 근거 |
| 21 | [2026-11-16-flows-news-lab.md](2026-11-16-flows-news-lab.md) | **수급 판정대(통과 없음) · 뉴스·경제 지표 일지(앞으로만, 2027-04-30 판정)** — 외국인·기관·프로그램 수급의 5일 방향 예측은 2010~2020·2021~ 두 시대를 다 버티지 못했다('쌍끌이'는 2020 까지만) |
| 20 | [2026-11-12-claude-md-snapshot.md](2026-11-12-claude-md-snapshot.md) | **CLAUDE.md 정리 전 원문** — 11-12 리팩터링 2번에서 CLAUDE.md(gitignore)를 현재 운용 중심으로 줄였다. 종가매매·대형주 추세추종의 운영·검증 설명(5-phase 스케줄·튜닝 환경변수·추세추종 운용 구성·검증 정본·파일·안전장치)은 여기가 정본 |
| 19 | [2026-11-06-market-journal.md](2026-11-06-market-journal.md) | **시장 일지** — 매일 수급(키움 투자자별·프로그램 매매)·뉴스(네이버)·공시(DART)·밤사이 미국·일정을 모은다. 텔레그램 아침 요약 + Notion 하루 1행. 예측이 아니라 다시 못 구하는 기록 |
| 18 | [2026-10-28-aggressive-track.md](2026-10-28-aggressive-track.md) | **공격형 트랙** — 1~3세대(양방향·레버리지×예산·한미 반반) 탈락, 하락 예측 판정대 탈락, 공격형 리그(ORB·공포 매수·HH1 예외) 그림자 기록 |
| 17 | [notion-guide.md](notion-guide.md) | **Notion 정리 가이드** — Notion 에 쓰기 전에 읽는다. 매일 쌓이는 것은 DB 행으로만(대시보드는 보기만), 매일 자동 기록(`i3_notion.cmd`)·운영 이력·ID 지도·마크다운 함정 |
| 16 | [i3-improvement-backlog.md](i3-improvement-backlog.md) | **개선 백로그(살아 있는 문서)** — 세션마다 먼저 본다. 입출금 왜곡 위험 · 체결 비용 보정 · 분봉 수집 · 4세대 I3×TSMOM · ISA |
| 15 | [2026-10-22-i3-league.md](2026-10-22-i3-league.md) | **도전자 리그 — 매일 발전하는 구조**. 챔피언(실전 I3) vs 도전자를 매일 주문 없이 기록, 승격 규칙 사전선언. 계보 1~3세대(R1~R7)와 교훈 |
| 14 | [2026-10-22-etf-choice.md](2026-10-22-etf-choice.md) | I3 을 어느 ETF 에 쓸까 — 한미 비교 + **한국 ETF 전수 스크린**. KODEX200 유지(KOSPI200 계열 최상위, 그 안 차이는 소음) · 현금 자리는 머니마켓액티브가 연 +0.6~0.8%p → **10-22 전환** |
| 13 | [2026-10-22-i3-live.md](2026-10-22-i3-live.md) | **현재 운용 — I3 실전**(KODEX200 ↔ 머니마켓액티브 — 10-22 현금 자리 변경, 재진입 확인 + 낙폭 예산). 실행 구조·안전장치·모의→실전 전환 절차 |
| 12 | [2026-10-22-lab-criteria-declaration.md](2026-10-22-lab-criteria-declaration.md) | **전략 연구소 잣대**(운용자 결정): MDD≤20% · 최악연도≥−10% · CAGR≥KODEX200+5%p · 구간별≥벤치 · 격자 중앙값. 이후 모든 채택의 기준 |
| 11 | [2026-10-21-candidate-data-comparison.md](2026-10-21-candidate-data-comparison.md) | **우리 전략은 KODEX200 단순보유에도 진다**(두 구간 모두). 구 벤치마크(상위100 동일가중)가 너무 쉬웠다. 추세 필터는 구간을 탄다 |
| 10 | [2026-10-21-universe-refresh-revalidation.md](2026-10-21-universe-refresh-revalidation.md) | 유니버스 갱신만으로 MAR 0.96→0.66 → 워크포워드 **시점별 전환**(스냅샷 무관 확인). 신 정본 CAGR 7.6%·MDD 22.4%·MAR 0.34, ① 0.2%p 미달 → **신규진입 정지** |

부수: [2026-08-28-rs-definition-ab.md](2026-08-28-rs-definition-ab.md)(RS 정의 A/B — 막다른 길),
[trend_follow_strategy.md](trend_follow_strategy.md)(전략 상세),
[shadow_ledger.md](shadow_ledger.md)(그림자 원장),
[live_trading_switchover.md](live_trading_switchover.md)(실전 전환 절차).

## 일별 매매일지

`journal/YYYY-MM-DD-trend-journal.md` — 데몬이 15:20 청산 phase 뒤 자동 생성한다.
평일 16:10 `TrendJournalNotion` 이 그 파일을 읽어 Notion 에 반영한다.
**경로를 바꾸면 `scripts/trend_journal.py` 와 `scripts/notion_journal_task.md` 를 함께 고쳐야 한다**
(`tests/test_trend_journal.py::test_journal_path_and_notion_task_agree` 가 잠근다).

## 종가매매 트랙

[closing_bet_strategy.md](closing_bet_strategy.md) ·
[backtest_exit_policy_2026-06-01.md](backtest_exit_policy_2026-06-01.md)

## 회고

[2026-06-19-mock-7day-review.md](2026-06-19-mock-7day-review.md) ·
[2026-08-03-live-first-month-review.md](2026-08-03-live-first-month-review.md) ·
[2026-08-17-safety-refactor.md](2026-08-17-safety-refactor.md)
