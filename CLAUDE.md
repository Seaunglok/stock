# CLAUDE.md — 주식 자동 매매 (키움 REST · 방어형 ETF 자동매매 I3)

> ## 🇰🇷 응답 언어 — 반드시 한국어 (운용자 지시, 2026-10-22)
> **사용자에게 보내는 모든 문장은 한국어로 쓴다.** 최종 답변뿐 아니라 도구 호출 사이의 진행 메시지,
> 표, 결정 요청까지 전부. 웹 검색 결과·논문·코드가 영어여도 답변은 한국어로 옮긴다.
> 코드 식별자·파일 경로·커밋 해시·명령어만 원문 그대로 둔다. 문서(docs/)·커밋 메시지도 한국어.
> (10-21~22·11-10~11 에 영어로 답했다가 지적받았다 — 대화 요약 뒤 첫 응답, 긴 분석·표가 있는 답일수록 보내기 전에 확인할 것.)

## 0. 지금 무엇이 돌고 있나 (2026-11-12 정리)

- **실전(실계좌·실주문)**: 방어형 ETF 자동매매(I3) — KODEX200 ↔ KODEX 머니마켓액티브(488770).
  **+ 실험 몫(12-08~, `exp_live.py`)** — 운용자 12-07 "계획만 3달 6달은 아니다" → 계좌의 10%(366,000원) · 넣은 돈의 −15% 면 멈춤 ·
  석 달마다 몫 조정(첫 2027-03-08). **12-11 운용자 "종가매매는 우리나라와 안 맞는거 같어 … 밤사이 정보를 모아서 딱 9시-10시까지"
  → "바꾸자" — 12-14(월)부터 아침 9~10시 매매**: 08:40 예약작업 `ExpMorning`(`exp_live.py --phase morning`) → 아침 일지(밤사이
  미국·뉴스·전 거래일 수급)로 Claude **N4**(`llm_news_n4` — 오늘 9시 시가 → 10시 ±1) → +1 TIGER 200(102110) · −1 KODEX 인버스(114800)를
  **08:55 시가 동시호가 지정가(전일 종가 +5%) 매수 → 09:00:45 대조·미체결 취소 → 09:06~09:59 매 분 손절 −2.5%·목표 +0.5%(12-17~ · 체결가
  기준, 닿으면 그때 시장가) → 아니면 10:00 장중 시장가 매도 → 10:01 장부**. **12-14 첫 실매매**(TIGER 200 4주 79,950 → 10시 80,100,
  +409원). 같은 날 운용자 "흐름 보고 고점에 팔자" → 추적 매도 `lab_morning_exit` **통과 없음** → "안전장치로 손절라인은 있어야하고 …
  목표 퍼센트" → `lab_morning_stop` 손절 S20·목표 P05 → "손절선은 5프로" → 같은 날 "손절라인은 2.5프로. 이득라인은 1.5프로 그리고 10시에 다 팔기" → **12-15 아침부터 실전:
  손절 −2.5% · 목표 +1.5%(둘 다 운용자 `exp_live.OPERATOR_STOP`·`OPERATOR_TARGET`), 안 닿으면 10시 전부**(docs §15~§18).
  **12-16 운용자 "0.5프로로 하자"**(첫 3일 장 초반 +0.4~0.9% 가 10시엔 사라짐 — "한끗 차이") → **12-17 아침부터 목표 +0.5%**
  (= 측정 선택 P05 · 손절 −2.5%·10시 매도 그대로 · 마감 시각 늘리기는 권하지 않음 — docs §20).
  **12-17~ 10:01 정산 알림에 손익비 누적 한 줄**(운용자 "두군데 모두 넣어줘" — 1:5 라 선에서 끝난 것 중 목표 83% 가 본전, 보고만 · docs §21) —
  **높이를 바꾸면 `exp_live.LINE_HISTORY` 에 그날 한 줄**(마지막 줄 ≠ OPERATOR_STOP·TARGET 이면 시험이 깨진다).
  509247(거래신청 없음)은 다시 내지 않음. **14:50 `ExpClose` 는 N3 그림자**(판단만 기록 · 주문 없음 — 12-11 첫 그림자 +1 52%).
  종가매매 코드(`--phase close`)는 남기되 예약 없음. LLM-N2 5일 보유는 그림자로만 —
  [docs/2026-12-08-experiment-sleeve.md](docs/2026-12-08-experiment-sleeve.md) §12·§13(첫날 미검증 4가지). (12-08~12-11 은 종가매매:
  14:50 N3 → 15:21 종가 동시호가 매수 → 다음 날 08:50 시가 매도.) **12-09 첫날은 매수 0주**(주문가능금액에 그날 판 돈이 빠짐 — 고침, 아래 §2) ·
  **12-10 종가 매수(인버스 293주)가 키움에서 거부 — 사유를 버려 원인 모름**(§11) → 거부 사유를 알림·장부에 · 확실한 거부면 20초 뒤 한 번만 다시 ·
  통신 실패는 '불명'(재전송 안 함) · 키움 클라이언트가 주문을 다시 보내던 결함 고침(8030 재시작). 첫 실매수는 12-14 아침(TIGER 200 4주).
  **운용자 12-10: 15:21 유지 · 원인 점검 허락** → 예약작업 `OrderProbe`(12-11 10:30 한 번, `order_probe.py` — 인버스 1주 −10% 지정가 → 바로 취소,
  사유 원문). **12-11 원인 확인: 인버스 → 키움 `509247:파생상품 ETF 거래신청 등록 후 주문이 가능합니다.`** — 계좌 설정(429 아님).
  운용자가 영웅문4 `[0723]`·영웅문S# 거래신청 > ETF거래신청에서 신청해야 −1 날 산다(키움 FAQ 의 "±1배 제한 없음"과 다름 — 실제 답이 우선).
  TIGER 200 은 점검 때 HTTP 502(불명 · 들어가지 않음) — **12-14 아침 매매에서 +1 쪽은 받아졌다**. 점검 판정 문구가 불명을 「도 거부」로 알린 결함 고침.
  **거래신청: 12-15 첫 −1 날 509247 거부(신청 전 · 현금) → 12-16 인버스 262주 받아짐(확인 — 10시 −3,617원)**. 주문 점검 시간대는 아침 매매 뒤 10:15~14:30 으로 옮김.
  **12-16 운용자 "뭐 산다고 알림없이 샀네" → 08:55 주문 받음 · 09:00 체결가·손절·목표 텔레그램 추가**(전엔 실전은 10:01 정산 한 통 — docs §19).
- **그림자 기록(주문 없음)**: I3 도전자 리그 **활성 22**(정원 30 · 11-19 「가치저변동」 등록일 11-20 ·
  **11-23 M11a 세 시장 I3 운용자 예외, 등록일 12-01** · **12-03 운용자 "비슷하거나 성적이 안좋은 애들은 떨어트리고" → 설계 닮은꼴
  R1·R6·V7a·X10a 탈락(`i3_shadow.OPERATOR_RETIRED`)** · **계열 혼합 MIX-F 2027-01-04 등록 대기 — 12-07 코드 연결**) · 공격형 리그 **18**(11-23 FLOW-S1 · 11-25 LLM-N1 · 11-30 CLOSE-H2~H5 — H1 은 기록 0일에 뺌 · **12-01 SCAN-S1·S2 단타 대상 ETF 스캐너** ·
  **12-01 밤 THEME-S·N 주도 테마 대장주 10시 매매 — 첫 개별주 멤버** · **12-03 LLM-N2 보합 없는 Claude 뉴스 판단** ·
  **12-03 ORB-B2·B3·FEAR-K2 뺌(`aggr_shadow.RETIRED`)**).
- **수집**: 시장 일지(수급·뉴스·공시·밤사이 미국·일정) · 연구용 수급 이력 2010~ · 1분봉 **31종목**(12-01 운용자 "추천대로" —
  단타 대상 ETF 25묶음 대표 23 추가 `collect_i3_minutes.SCAN_CODES`, 못 받거나 봉 0개면 텔레그램 「⚠️ [분봉]」)
  (종목별 외인 ka10008 은 11-18 중단 · **12-01 운용자: 다시 켜지 않음**).
- **종료한 트랙**: 종가매매(코드 `archive/`) · 대형주 추세추종(10-22 종료, 데몬 `archive/`, 보유 SK이노베이션 1주는 감시 없이 계좌에 남김 —
  운용자 결정). 설명·검증 기록은 [docs/2026-11-12-claude-md-snapshot.md](docs/2026-11-12-claude-md-snapshot.md)(정리 전 이 파일 원문)·
  [docs/README.md](docs/README.md). **옛 성적 인용 금지** — 08-27 이전 기대값은 전부 무효(로더 `--start` 무시·생존편향·in-sample),
  추세추종 +234.8%·MAR 0.96 은 소급 유니버스 값(정본은 시점별 +72.0%·MAR 0.34).

## 1. 매일 자동 작업 (Windows 예약작업 — 로그온 세션에서만 돈다, PC 는 08:20 부팅·밤 22~23시 종료)

| 언제 | 작업 | 하는 일 |
|---|---|---|
| 네트워크 연결 · 로그온+1분 · 평일 15:30 | `KiwoomNetCheck` → `kiwoom_net_check.py` | 공인 IP + 키움 직접 조회 1번. 8050(IP 미등록)이면 즉시 텔레그램 critical + 현재 공인 IP |
| 평일 08:30 | `MarketJournalMorning` | 전 거래일 **확정** 수급(ka10051 KRX·억원 + ka90010 프로그램)·밤사이 미국·뉴스·일정 → 텔레그램, 수급 이력 1행 |
| 매일 08:40~ 5분마다 | `KiwoomTrendWatchdog` → `trend_watchdog.cmd` | MCP 서버 기동·감시(이름만 trend — `TREND_WATCHDOG_DAEMON=off` 라 데몬은 안 띄운다) |
| 평일 08:40 | `ExpMorning` → `exp_morning.cmd` | **12-11 저녁 등록, 12-14~ 실험 몫 아침 매매(실주문, 약 82분 · StartWhenAvailable · 로그 `logs/exp/exp_morning_task.log`)** — 계좌 조회 대기 → 지난 정산 → 휴장(일정 파일 `"closed": true`)·정지·멈춤·남은 보유·손실 한도 → 아침 일지 기다림(08:52 한도) → Claude N4 → 08:55 시가 동시호가 지정가(max(전일 종가, 장 전 현재가) × 1.05) 매수 → 09:00:45 대조·미체결 취소 → **09:06:03~09:59:03 매 분 현재가가 체결가 −2.5%(손절)·+0.5%(목표 — 12-17~, 전엔 +1.5% — 둘 다 운용자)에 닿으면 그때 시장가(12-15~)** → 아니면 10:00 시장가 매도 → 10:01 장부. 개장이 밀린 날은 따라 밀린다. 다시 만들기 `scripts/register_exp_morning.ps1` |
| 평일 08:50 | `I3Trade` → `i3_trade.cmd` | **`exp_live.py --phase open`(12-08~, 실험 몫 — 장부에 남은 ETF(10시에 못 판 것) 시장가 매도 주문만, 없으면 조용히)** → `i3_live.py --phase trade` 전날 판단대로 매매(대기 판단 없으면 건너뜀) → **`exp_live.py --phase settle`(09:00:45 뒤 아침 매도를 실험 몫 장부에 · 진행 중인 아침 매매는 건드리지 않음)** |
| 매일 09:00 | `ClaudeCliDaily` → `cmd /k scripts\claude_daily.cmd` → `claude.exe --remote-control multi_agent_kiwoom` | 프로젝트 폴더에서 대화형 Claude Code 세션 + 원격 제어(claude.ai/code·모바일 앱). 운용자 요청(11-19). 창을 닫으면 그날은 끝. **12-09~ 런처가 `claude --version` 으로 먼저 확인 — 막히면 30초 간격 10번, 시도마다 `logs/claude_daily/launch.log`, 다 실패면 텔레그램 「⚠️ [Claude 창]」**(§8). 다시 만들기 `scripts/register_claude_daily.ps1` |
| 평일 09:55 | `ThemeSnapshot` → `theme_snapshot.cmd` | **12-01 밤~** 개장 + 60분(평소 10:00)까지 기다렸다가 키움 거래대금 상위·기관 잠정·대장 프로그램을 `data/theme/{날짜}.json` 에(조회만, THEME-S·N 용 — 장중 값이라 다시 못 받는다). 실패·늦음(10분+)은 「⚠️ [테마]」, 파일이 아예 없으면 15:50 공격형 리그가 알림. 다시 만들기 `scripts/register_theme_snapshot.ps1` |
| 평일 14:50 | `ExpClose` → `exp_close.cmd` | **12-11~ N3 그림자(주문 없음, 약 1분)** — `llm_news_n3.py --shadow`: 키움 오늘 KODEX200 일봉(휴장 확인) → Claude N3(14:50 까지 장중 뉴스, 오늘 종가→내일 시가 ±1) → `n3.csv` + 텔레그램 한 줄. 15:20 뒤·실패는 critical. (12-08~12-11 은 실험 몫 종가매매 — `exp_live --phase close`, 코드는 남김.) 다시 만들기 `scripts/register_exp_close.ps1` |
| 평일 15:50 | `I3Decide` → `i3_decide.cmd` | 판단 → I3 리그 → 1분봉 수집 → 공격형 리그 → 시장 일지 close → 지표 일지 → Notion(`i3_notion.cmd`) → Claude 뉴스 판단(`llm_news.py`, 11-25~) → N2 보합 없음(`llm_news_n2.py`, 12-03~) → N4 꼬리표(`llm_news_n4.py --tag`, 12-18~ · 결과 없음). (실험 몫은 12-08 저녁부터 여기서 돌지 않는다 — `ExpClose`) |
| 매일 16:30 | `MarketFlowsBackfill` | 수급 이력 빈 날 메우기(오늘은 받지 않는다 — 확정치는 다음 날 아침) |
| 매일 18:30 | `MarketBreadth` → `market_breadth.cmd` | **12-03~** 코스피 상승·하락 종목 수(거래소 날짜별 전 종목 시세 · pykrx · `.env` `KRX_ID`·`KRX_PW` 운용자 가입) → `data/market_breadth/kospi.csv`. 처음엔 2001~ 채우기(6,387일, 이어 받기), 그 뒤 하루 1행. 연속 3번 실패면 「⚠️ [폭]」. 폭 추력(아이디어 21) 자료 — **선언 전엔 신호를 계산하지 않는다**. 다시 만들기 `scripts/register_market_breadth.ps1` |

비활성: `TrendPaperDaily` · `TrendJournalNotion` · **`TrendForeignFlowDaily`(11-18 — 종목별 외인 ka10008, 종료한 추세추종 검증용.
12-01 운용자 "의미가 있는게 있나? 없으면 닫아줘" → 쓰는 곳 없음 확인, 다시 켜지 않는다 — ka10008 보유 변화는 2027-01 뒤 빈 날이
생기는 것을 받아들임. 종목별 순매수가 필요하면 ka10059 로 2015~ 받는다. 시장 전체 외국인 수급(`market_flows`·FLOW-S1)과는 별개)**.
작업이 사라지면: 연결 점검은 `scripts/register_kiwoom_net_check.ps1`.
**한 번만 도는 작업**: `KrxDailyBackfill`(12-17 — 거래소 날짜별 전 종목 시세 2014-08~ 연구용, 상장폐지 포함, `krx_daily.py` → `docs_cache/lab/krx_daily/`,
**12-17 10:39~12:12 다 받음 — 거래일 3,036 · 실패 0, 2026-12-16 까지**(그 뒤는 자동으로 안 받는다 — 필요할 때 다시 돌리면 이어 받는다 `scripts/register_krx_daily.ps1`). **18:30 `MarketBreadth` 와 같은 KRX ID — 겹치게 돌리지 않는다**(중복 로그인이면 서로 끊는다).
**장 시간이 바뀌는 날**(수능 10:00~16:30 · 새해 첫 거래일 10:00 개장): **11-23 코드화(⑲, `market_session.py`)** — `scripts/market_calendar.json`
항목에 `"open"`·`"close"` 를 적으면 예약 실행(08:50 · 15:50)이 그날 개장 10분 전·마감 5분 뒤까지 기다린다(예약작업은 손대지 않는다).
**2027-01-04 는 관행으로 미리 적음(`confirmed: false`) — 12월 거래소 공지로 확인 뒤 true.** 2027 수능은 발표 뒤 같은 방식으로 더한다.

## 2. 방어형 ETF 자동매매(I3) — 실전 ([docs/2026-10-22-i3-live.md](docs/2026-10-22-i3-live.md))

- **규칙**: 엔진(진입 후 최고 대비 −10% 이탈 · 20일 고점 + KOSPI>MA120 재진입) × 낙폭 예산(최근 252일 자기 자산 최고치의 82% 바닥선,
  비중 min(1, 6×쿠션)). 판단 `scripts/i3_core.py` 는 검증 함수 `lab_dd_control.reentry_confirmed`·`lab_holdout` 상수를 **import** —
  다시 구현 금지(실전==검증 테스트가 잠근다). 실행 `scripts/i3_live.py`(`--phase decide|trade|status|flow`).
- **실주문 중**: 코드 기본값 `I3_DRY_RUN=true` 지만 **10-22 운용자 결정으로 `.env` 는 `false`**(첫 실매수 10-23). `I3_HALT=true` 면 매매 정지.
  투입 = 예탁자산 − I3 외 보유분 − **실험 몫 현금(`exp_ledger` — `data/exp/state.json` 의 cash, 12-08~)**. 장부를 못 읽으면 판단·매매 중단 ·
  **실험 몫 주문이 장부에 옮겨지기 전(unsettled)이면 I3 판단 중단**(같은 날 아침 매도·**아침 매매(12-11)**만 I3 매매가 읽는다 — 09:00 체결 뒤에 읽으면 I3 자산이 작게 잡힘(덜 사는 쪽) · 복구 `exp_live.py --phase settle` 뒤 `i3_decide.cmd`) ·
  장부 쓰기는 `exp_ledger.save` 만(12-08 I3 장부를 3분 덮어쓴 사고 — I3 `save_state` 는 실험 몫 모양을 거부).
- **현금 자리 분배금(12-14, 운용자 "진행해주고")**: 488770 은 연 1회(기준일 12-15 → 지급 12-17 무렵) — `i3_flows.DIST_RULES` 가
  12-15~12-24 · 최근 보유 평가액(`state.json` `held_hist`) 6% 이하 증가를 분배금(성과)으로 본다. 고치기 전엔 입금으로 빠져 분배락일
  하락(약 3.4%)만 성과 지수에 남을 뻔했다. 분배락~지급 사이(12-14~16)는 지수가 잠시 낮다(예산 약 90%) — [docs/2026-10-22-i3-live.md](docs/2026-10-22-i3-live.md).
- **매매 방식**: 매도는 08:50 동시호가 시장가(= 검증의 시가 — 10시 이후·당일 종가 체결은 `lab_exec_timing` 사전선언에서 −1.2/−2.8%p 로
  기각). **매수는 09:05:30 이후 지정가**(ETF LP 호가 의무 시간, 현재가 +1%, 수량 = kt00010 **증거금 100% 주문가능금액 `profa_100ord_alow_amt`** 안 — **`ord_alowa` 는 예수금뿐이라
그날 판 돈이 빠진다**(12-09 실험 몫 첫날 매수 0주 사고 · I3 전환일도 같았다 → `kiwoom_read.parse_orderable`)) — 키움은 시장가 매수 증거금을
  상한가(+30%)로 잡아 자산 99% 시장가 매수는 거부된다. trading-domain 지정가 코드는 키움 `'0'`(`_trde_tp` — '01' 은 407022 거부).
- **현금 자리** 488770(10-22 전환, 153130 보다 연 +0.6~0.8%p — 검증·실전==검증 테스트는 이력 있는 153130 으로 돈다, 엔진은 현금 코드를
  이름표로만 쓴다). ETF 는 KODEX200 유지([2026-10-22-etf-choice.md](docs/2026-10-22-etf-choice.md) — 같은 지수 ETF 간 ±0.5~1%p 는 소음).
- **장부(P1)**: 낙폭 예산은 성과 지수(자산 ÷ 좌수, `i3_flows`) — 입출금 자동 기록(입금·출금·분배금), 수동 `--phase flow --amount ±원`.
  체결가·슬리피지 `data/i3/fills.jsonl`(`i3_fills`). **비용 보정 사전 선언 `lab_cost_calib.py`(11-30)** — 실제 수수료 **0.030%(3.0bp,
  가정 1.5 의 두 배 — 장부 `i3_flows`·`i3_notion_sync` 고침)** · 마찰(체결 5건 전엔 1틱) · KODEX200 매수 시각 차이(분봉, 판정 전 **10bp** — 운용자)
  · **2027-01 점검부터 적용일 뒤 매매에만**(지난 기록·판정 재계산 없음). 매도 `slippage_bp` 는 전날 종가 기준이라 비용으로 쓰지 않는다 —
  [docs/2026-11-30-cost-calibration.md](docs/2026-11-30-cost-calibration.md). **적용 코드 = 날짜별 비용표 `cost_table.py`(12-01 미리)**:
  1월부터 그 달 첫 I3 리그 실행이 `data/i3/cost_table.json` 에 한 줄(텔레그램 「💸 비용표」) → `strategy_lab.side_cost(…, day)` 와 두 리그의
  모든 비용 경로가 체결일로 찾는다(점검일 **뒤** 매매만, 069500·488770 값은 I3 방식만, 그 밖 '기타'). 표가 깨지면 두 리그 그날 기록 안 함 + critical.
  시험은 `tests/conftest.py` 가 실제 표에서 떼어 놓는다.
- **키움 조회는 `scripts/kiwoom_read.py` 한 곳**(11-12): 최근 일봉·KOSPI 업종 일봉·현재가·주문가능금액·1분봉 = 키움 REST 직접,
  `Result(status ok|ip|fail, detail)` — 원인을 버리지 않는다(`KiwoomMarket/KiwoomBroker.errors` → 판단 중단·매수 건너뜀 알림에 「키움: …」).
  **주문·계좌 평가만 MCP**(8030 trading · 8034 portfolio — 검증된 길). 새 조회는 `kiwoom_read` 에 넣고 MCP `_kiwoom_call` 은 새로 쓰지 않는다.
- **판단 안전장치**(일부러 깨뜨려 확인함): 15:35 전엔 판단 안 함 · 키움 응답이 비었거나 FDR 에만 오늘 일봉 → **판단 중단 + critical**
  (휴장 아님, `missing_bar_reason`) · 둘 다 없으면 휴장 일반 알림 · FDR↔키움 종가 0.5% 넘게 다르면 중단(분배락일에 한 출처만
  과거를 다시 계산한 모양이면 알림에 「분배금 반영 시차로 보임」 — 11-25 `basis_step`, 4월 분배가 커서 생길 수 있다, 보통 다음 날 풀림) ·
  **재생 시작일(2015-07-28) 앞 KODEX200 20일·KOSPI 120일 미만이면 중단(11-24 ⑮ `i3_core.history_short`)** · 계좌 조회 불명이면 중단 ·
  현재가·주문가능금액을 못 읽으면 매수 안 함 · **응답 불명 주문은 재전송하지 않고 잔고·체결내역으로 확인** ·
  **`state.json` 없이 `state.bak` 만 있으면 판단·매매 중단**(11-18 — 빈 상태로 시작하지 않는다. 복구: .bak 확인 → state.json 으로 복사 → 재실행) ·
  **매매 단계가 09:20 뒤에 돌았는데 대기 판단이 남아 있으면 「매매 놓침」 critical**(11-19 `_alert_missed_window` — 동작 불변, 다음 매매일 08:50) ·
  **대기 판단 유효 기간 평일 4일 · 버릴 때 `state.w` 를 `prev_w`(계좌가 든 목표)로 되돌림**(11-23 — 전엔 달력 4일이라 12-30 판단이 01-04 에
  버려지고 w 가 새 목표로 남아 다음 판단이 '유지'로 굳었다) · 일정 파일을 못 읽으면 평소 장 시간 + critical ·
  **무소식 감시 `heartbeat.py`**(11-19 ㉑ — 매매·판단 단계 시작 때 Healthchecks.io 에 GET, 예외면 `/fail`; 매매 09:10·판단 16:20 까지
  없으면 서비스가 휴대폰 경보. `.env` `HEARTBEAT_TRADE_URL`·`HEARTBEAT_DECIDE_URL`, 없으면 아무것도 안 함 — **11-23 운용자: 가입 안 함**
  ("어차피 8시30분에 일지를 주잖아" — 평일 08:30 시장 일지가 살아 있음 신호. 다시 권하지 않는다).
  평가·남은 개선안: [docs/2026-11-19-system-review.md](docs/2026-11-19-system-review.md) · 백로그 ㉑~㉘.
- **파일 쓰기는 `scripts/atomic_io.py`**(11-18, `write_text`·`write_csv` — tmp → 교체, PermissionError 5번 재시도, 실패해도 원본 그대로,
  `keep_bak` 은 복사). 새 파일 쓰기도 여기로(`trend_runtime` 만 자체 복구 규칙이라 예외).

## 3. 연구 · I3 도전자 리그

- **잣대**(`scripts/strategy_lab.py`, 운용자): MDD≤20%·최악연도≥−10%·KODEX200+5%p·구간별(박스권·강세장)·격자 중앙값·미공개 구간 HOLDOUT —
  [2026-10-22-lab-criteria-declaration.md](docs/2026-10-22-lab-criteria-declaration.md). 백테스트는 입장 거름망일 뿐, 실전 교체는 리그 실전 데이터로만.
  매매가 잦은 계열은 비용 가정(편도 11.5bp)이 결과를 뒤집는다(변동성돌파 −11% ↔ 비용 0 +14%).
- **I3 에 대해 할 수 있는 말(㉘ 11-20, `lab_i3_overfit.py`)**: 낙폭 축소는 **타이밍 덕**(시점만 무작위인 같은 노출 전략 중 학습 0.04%·
  장기 0.9% 만 그만큼 얕음) · **수익·샤프 우위는 확인 안 됨**(보정 PSR z 2.49 < 3.00, 지수 대비 샤프 p 0.67) · 5차 격자 고르기 PBO 0.6~0.7.
  리그 120영업일로 유의를 말하려면 차이 연 샤프 ≥ 2.41(㉔ 재료) — [docs/2026-11-20-i3-overfit.md](docs/2026-11-20-i3-overfit.md).
- **발굴 구조(11-18, 운용자 "오픈되지 않은 조건식… 더 발굴")**: 새 후보는 **아이디어 장부** [docs/strategy-ideas.md](docs/strategy-ideas.md)에
  출처·왜 돈이 되나(누가 손해)·실행·자료 네 칸부터 — 못 채우면 재지 않는다. 재기 전에 **시험 횟수 장부** `scripts/lab_trials.py`
  `TRIALS` 에 행을 더해 선언과 같이 커밋, 통과선 = `hurdle_t(total_through('scripts/lab_….py'))`(그 행까지 누적 — 같은 날 묶음이
  여럿이어도 앞 묶음 통과선 불변. 본페로니, 하한 3.0 — 11-18 누적 98 → 3.48). 1묶음 달력 `lab_calendar.py` **5개 전부 탈락**(최대 t 1.45).
  **2묶음 해외 팩터 한국판 `lab_jkp.py`(JKP 공개 나라별 팩터 자료, 사는 쪽만, 1996~2025) — 가치만 통과**(연 +5.7%p · 알파 t 5.46,
  힘은 1996~2009 에 몰림), 저변동·모멘텀·퀄리티·배당 탈락. 자료 `docs_cache/lab/jkp/`(SHA256 고정, CC BY-NC — 커밋 안 함).
  **리그 등록 선언 `lab_value_etf.py`(525b308)**: 「가치저변동」 = KODEX 200가치저변동(223190, 가치+저변동 혼합) × I3 엔진을 ETF 자기
  가격으로 — **11-19 `i3_shadow.MEMBERS` 에 넣음(e1824bb, 등록일 11-20)**. 보고만 재생 연 +12.7%·MDD 21.6%
  (I3 +12.0%·19.9%). **3묶음 연말 대주주 매도 `lab_taxsell.py`(11-23, 누적 104 → t ≥ 3.49) 탈락** — 마감일(폐장일 2거래일 전)
  뒤 5일 코스닥 되돌림 t 3.487(0.004 모자람), 개인 수급은 기사대로지만 기준이 낮은 해에 되돌림이 더 작아 세금이 아니라 연초 상승.
  **4묶음 MSCI 한국 정기변경 종목 `lab_msci.py`(11-23, 누적 107 → 3.50) 탈락** — 편입 앞 매수는 2021~ 비용만큼도 안 남고(효과는 발표 전에
  끝남), 편출 되돌림은 시대에 따라 뒤집혔다. 자료: MSCI 공개 목록 PDF(`docs_cache/lab/msci/`) · 이름 → 코드 `lab_msci_map`.
  **발굴 묶음 넷 끝(달력 · 해외 팩터 · 대주주 · MSCI) — 통과는 가치 하나.**
- **리그**([2026-10-22-i3-league.md](docs/2026-10-22-i3-league.md)): `i3_shadow.py` 가 챔피언 I3 와 도전자를 주문 없이 매일 기록
  (`data/i3/shadow.json`·`shadow_history.csv`), 매일 FDR↔키움 원자료 대조(0.5%, 대조 불가도 critical `audit_gaps`).
  - **12-03 운용자 결정 탈락 4(`OPERATOR_RETIRED` — 규칙 밖 건별, `league_status.retired` 같은 길, 기록 보관·재입장 없음)**: 근거는 성적이 아니라
    **설계 닮음** — 2016~2026 을 멤버 규칙대로 다시 돌린 일간 수익 상관 ≥ 0.98(리그 중복 기준, `scripts/league_similarity.py`):
    X10a–I3 0.989(같은 비중 98.9%) · R6–I3 0.990 · V7a–T6c 0.987 · R1–I1a 0.990(같은 날 등록 → 이름순 I1a 남김).
    최근 기록은 I3 계보 13명이 다 현금이라 상관 1.0 — 닮음 판단에 못 쓴다. **S1 의 N 에는 뺀 4명도 계속 센다.** 활성 22, 남은 자리 8.
  - 멤버 26(**정원 30 — 11-20 운용자 "리그정원을 30으로 늘리고 추가해줘"**, 12월 신규 1 씀(M11a) — 운용자 "3자리를 다 채우지 말고 1자리"):
    **M11a(11세대 `lab_gen11`, KODEX200·S&P500(H)·금(H) 1/3씩 각자 I3 엔진·매년 재조정 — G2 미달(연 −4.1%p·MDD 반)을 운용자 예외로, 등록 12-01)** ·
    I3 계보 R1·R6(운용자 예외)·I1a·D5a(운용자 예외)·T6c(6세대, 배수 장기 추세 연동 8/4)·
    V7a(7세대, + 변동성 브레이크 — 미공개 여유 0.1%p)·**X10a(10세대 ㉕, 이탈폭 10% × clip(σ20÷15.6%, 1, 2) — 과거 판정 없이 앞으로만,
    등록 11-23, `lab_gen10`)** · 연구 계열 MA60·듀얼모멘텀·자산배분·한미반반 · 종료한 추세추종 · 고전 9종
    (`lab_classics`, 원 출처 파라미터) · AQR 저베타·퀄리티(`lab_factors`) · 외부 팩터 가치저변동(`lab_value_etf`, 223190 × I3).
  - 시험의 실데이터 캐시는 **고정 기준일(HOLDOUT 끝 10-21 이하)만** — 날짜별 캐시는 리그가 매일 받으며 `prune_live_cache` 가 지운다(11-19).
  - **종목형 세 멤버(추세추종·저베타·퀄리티)는 날짜별 유니버스(12-07, 운용자 "갱신해야지")** — KOSPI 시총 상위 100 스냅샷을 **받은 다음
    날부터** 쓰고 지난 날짜는 그때 목록(`backtest_dynamic.get_dated_universe` — 최신 목록을 소급하면 지난 기록이 바뀐다: 12-07 실측
    저베타·퀄리티 수익·MDD 가 움직였다). 리그가 그 달 스냅샷이 없으면 기록 뒤 받는다(`universe_snapshot.py`, 키움 ka10099 · 「🗂️」 바뀐
    종목 / 「⚠️ … 못 받음」 뒤 다음 실행이 다시). 스냅샷 `docs_cache/universe_kiwoom_*.json` 은 지우지 않는다(지우면 세 멤버가 멈춘다).
  - 규칙(10-22 확정, 상수 `RELEGATE_*`·`PROMO_*`·`CAPACITY`): 승격 = 120영업일·다르게 행동 20일·누적 +2%p·MDD≤20% 를 월간 점검 2회 연속 +
    운용자 승인 · **+ 통계 조건 S1(㉔ 11-23 선언, 2027-01 점검부터 — `league_stats.py`: 차이 수익 z ≥ 본페로니 단측 5%, 미달이면 '보류(통계)'
    · 공격형은 실계좌 재검토 자격에만 S2)** · 탈락 = MDD>25% 즉시 / 60영업일 뒤 월간 점검에서 챔피언 −10%p / 5회 연속 실패 · 중복(상관 0.98)은 알림만 · 월 신규 3 ·
    규칙 변경은 매년 1월 점검 때만(정원 25 는 운용자 예외). 상태 `data/i3/league_status.json`, 월간 점검 = 그 달 첫 실행.
  - 새 세대는 **부모의 강점·약점 진단에서** 설계 → `lab_genN.py` 사전선언 커밋 → 측정 → 입장 조건 통과 시 등록. 6~8세대 배수 축은 멈춤,
    9세대 재진입 × 외국인 수급 F9a·F9b **탈락**(11-10, 실패 재진입은 거르지만 2020 V자 반등에 두 달 늦음).
    **12세대 B12a 폭 추력 재진입 탈락(12-04, `lab_gen12` — 120일선 또는 Zweig 폭 추력: 2020 재진입 6주 앞당겼지만 낙폭 예산이
    비중을 묶고 2021-12 거짓 추력이 2022 를 깎아 MDD −1.4%p·수익 같음 → G2·E12 미달)**.
    **계열 혼합 MIX-F 선언 12-04(`lab_mix` — 운용자 "장점을 섞어서": 멤버를 설계 계열마다 같은 비중, 매달 재조정, 앞으로만 ·
    등록 2027-01-04 · **12-07 리그 코드 연결 `i3_shadow.mix_result`** — 혼자 돌지 않고 다른 멤버를 다 돌린 뒤 그날 기록(`shadow_history.csv`)
    + 오늘 값을 섞는다, 등록일 전엔 `pending`(계산·기록·운영 규칙 없음), 옛 길·새 길 대조 기존 멤버 전부 같음)**. 폐기된 방향: 손절 강화(R4)·장중 손절(S1)·
    **점프 모형 국면 J1·J2(㉗ 11-20, `lab_jump` — 반등장 눌림을 하락으로 읽어 MDD 28.7·22.7%, 이 축은 닫음)**.
- 데이터 주의: `strategy_lab.load_bars` 캐시는 `.meta.json` 으로 시작일을 지킨다(10-29 결함 수정) · 장기 환율 `FRED:DEXKOUS` ·
  **FDR 한국 ETF 는 최근 3,000거래일만**(첫 날이 매일 밀림) → **11-24 일봉 보관소 `bar_archive.py`**(`data/bar_archive/`): 실전·두 리그
  (`load_bars(..., archive=True)` — 공격형은 11-25)가 받은 이력을 쌓고 앞쪽을 붙인다 — 연구는 안 쓴다. **FDR·키움 수정주가는 분배금 때 과거 전체를
  같은 비율로 다시 계산한다**(10월 × 0.99858) → 붙일 땐 겹치는 날 비율을 곱한다 · 받은 날이 다른 캐시끼리 가격 수준을 비교하지 않는다.

## 4. 공격형 트랙 — 그림자 기록 ([docs/2026-10-28-aggressive-track.md](docs/2026-10-28-aggressive-track.md))

- 10-28 운용자 결정, 11-10 운용자 결정: 실계좌 투입 안 함 → **12-07 운용자가 뒤집음: 실험 몫(계좌 10% · 손실 한도 −15%)으로 LLM-N2
  하나를 실제로**(`exp_live.py`) → **12-08 저녁(첫 매매 전) "하루를 넘으면 안돼" → 종가매매 N3 로 바꿈**(§0 — LLM-N2 5일 보유는
  그림자로만). 다른 멤버는 그대로 그림자, 실험 몫에 넣을 다음 멤버·몫·규칙 조정은 석 달 점검 때 운용자.
  틀 위험(실력 없는 신호, 보고만): 종가→시가 동전 ±1 이면 연 −12%(매일 왕복 비용 ≈ 연 14%) · 최근 1년 장세 석 달 안 −15% 확률 56%.
  목표 "3년 동안 계속 번다"(입장 P4 롤링 3년 > 0) · "월 10% × 3년"은 보고만. 그림자 MDD 30% 첫 돌파 critical(정지선).
- **공격형 리그** `aggr_shadow.py`(`data/aggr/`, 판단 배치에서 분봉 수집 뒤, 멤버마다 50만원): ORB-B1·B2(5분 시가 범위 돌파, `lab_orb`) ·
  ORB-B3(손절·익절 판단 = KODEX200 가격, 11-11~) · FEAR-V1·V2(VIX>30)·K1·K2(KOSPI 20일 변동성>25%, `lab_fear`) · FEAR-P1·P2(변동성 국면의
  최근 20거래일 정점 대비 20% 꺾인 뒤, 11-11~) · HH1(한미 반반 × 한국 2배, 운용자 예외 `aggr_shadow.EXCEPTIONS`) ·
  **FLOW-S1(외국인 극단 순매도 뒤 인버스 20일, `lab_flow_fwd`, 11-24 신호부터 — 판정은 완료 거래 10번 뒤)** ·
  **LLM-N1(Claude 뉴스 판단 5일 양방향, `lab_llm_fwd`, 11-26 판단부터 — 운용자 11-25 "바로 후보로", 판정 = 판단 기록 120 + 완료 거래 10)** ·
  **LLM-N2(같은 규칙, 신호만 보합 없는 N2 판단 — N1 이 첫 7일 전부 0 이라 거래가 없어서, 운용자 12-03 "계속계속 발전을 하고 싶어",
  `lab_llm_fwd#N2`, 12-03 판단 → 12-04 시가부터, 늘 KODEX200 이나 인버스를 든다)** ·
  **CLOSE-H2(마감 헤지 수요 따라가기 — 그날 ±1% 면 14:50 같은 방향 → 마감 동시호가 청산 + 20일선 방향 조건(위면 롱만·아래면 인버스만),
  `lab_close_fwd`, 12-01 부터 — 운용자 11-30 "넣어줘" → "조건이 더 붙어야지", 재 보지 않고 넣음, 판정 = 기록 60 + 완료 거래 20)** ·
  **CLOSE-H3·H4·H5(H2 + 문헌 조건 하나씩: 거래량 많은 날(Gao 외 2018) · 직전 30분 같은 방향(Gao 외 r12) · 추세일(라쉬케) — 운용자 11-30
  "논문이나 투자 대가들의 책들에서 나오는 조건")** · 조건 없는 CLOSE-H1 은 11-30 저녁 기록 0일에 뺌(운용자 "H1은 빼줘", 장부 셈은 남김).
  **SCAN-S1·S2(단타 대상 ETF 스캐너 — 비과세 국내 14 ETF 중 그날 첫 5분 상대 거래량(÷ 직전 14일) ≥ 1 · 오른 범위인 1위 하나를 5분 고가
  돌파에 사고 장 마감 청산, 손절 S1 ATR 10%(Zarattini·Barbon·Aziz 2024 원문 그대로) · S2 범위 저가, `lab_scan_fwd`, 12-01 운용자 "만들어줘" —
  14 종목 분봉이 모인 날(12월 셋째 주)부터, 판정 = 기록 60 + 완료 거래 20. 약점: 왕복 비용이 S1 손절폭과 비슷)** ·
  **THEME-S·N(주도 테마 대장주 10시 매매 — 운용자 12-01 밤 "이거 보고 단타공식 만들어줘", 대왕개미 홍인기 영상 자막 원문으로 옮김:
  10시 거래대금 상위 100 중 +4% 보통주가 한 테마로 몰린 날(3종목·1/3 이상) 그 테마 거래대금 1위를 상승분 절반 유지·테마 대형주 동행일 때
  다음 분 시가에 사고 장 마감 청산, 손절 = 절반 선. S 는 9시 50분 기관 잠정·프로그램 확인 · N 은 수급 안 봄(대조). `lab_theme_fwd` +
  10시 예약작업 `theme_snapshot`, 12-02 부터. '같은 테마' = 상위 보통주 중앙값 뺀 60일 상관 ≥ 0.3(키움 테마 분류는 주도주가 빠져 못 씀).
  **첫 개별주 멤버 — 거래세 0.20%(2026 코스피 0.05%+농특세 0.15% · 코스닥 0.20%) 포함 왕복 약 43bp** —
  [docs/2026-12-01-theme-leader.md](docs/2026-12-01-theme-leader.md))**.
  모두 **앞으로만** 기록. **12-17~ 종목을 고르는 SCAN·THEME 리그 기록에 `vs_random`**(같은 날 비교, 보고만 — 판정 조건 그대로:
  SCAN 은 다른 오른 범위 ETF 에 같은 규칙, THEME 은 10시→종가로 대장 vs 다른 강한 종목. THEME 종가는 `krx_daily` 파일 — 12-16 뒤는
  '종가 없음', 판정 전에 이어 받기 · [docs/2026-12-17-triple-ma.md](docs/2026-12-17-triple-ma.md) §6).
  FEAR-K2 는 11-06 정지선 도달. 2주 점검(11-11) 규칙 변경 없음 → **판정 2027-01-25**(ORB-B1·FEAR-V·K1) · 01-26(HH1) · 02-05(FEAR-P).
  **12-03 뺌(`aggr_shadow.RETIRED`, 운용자 "비슷하거나 성적이 안좋은 애들은 떨어트리고")**: ORB-B2·B3(B1 의 레버리지판, 상관 0.97·0.99,
  같은 구조 결함 — 손절폭 0.68% < 하루 폭 4.2%, 손실 60% 가 비용. B1 이 대표) · FEAR-K2(정지선 넘음, K1 의 2배판 0.999).
  `history.csv` 옛 열은 그대로, S2 의 멤버 수엔 뺀 멤버도 센다(`ALL_MEMBERS`). 판정 전 성적만으로는 빼지 않는다 — 판정일 = 정리일.
- **단타 대상 ETF 거르기 `lab_etf_universe.py`(12-01)**: 상장 1,191 → 25묶음([docs/2026-12-01-etf-universe.md](docs/2026-12-01-etf-universe.md)),
  분봉은 25 대표 다 모으고 조건식(스캐너 SCAN-S1·S2)은 국내 14묶음. **세금**(12-01 자료 확인 — 소득세법 시행규칙 제13조 ③·
  자본시장법 제238조 ⑦): 국내 주식형 1배 밖 ETF(인버스·레버리지·해외·금)는 min(매매차익, 과표기준가 상승분) × 15.4% — 과표기준가는
  매일 하나라 **같은 날 사고팔면 0**. 하루 넘게 드는 FLOW-S1·LLM-N1·FEAR 레버리지판·HH1 만 해당, 리그 비용엔 없음 → 실계좌 재검토 때 반영.
- 측정 끝난 세대(전부 탈락): A 양방향 `lab_aggr`(인버스 손실) · C 하락 예측 판정대 `lab_downside`(추세 밖 7개 — 가장 큰 상승일이 하락 신호
  켜진 날에 온다) · A2 레버리지 × 낙폭 예산 `lab_aggr_gen2`(연수익 ≈ MDD × 0.5~0.65 한 줄 — 레버리지는 자리만 옮김) · A3 한미 반반 ×
  한국 2배 `lab_aggr_gen3`(HH1 만 운용자 예외로 리그에) · **좁은 날 돌파 NR7 `lab_nr7`(12-04 — 한 거래 평균 비용 뒤 −0.14%, t −2.40:
  매매일을 줄여도 한 거래 비용은 그대로)** · **5·25·75일선 눌림목 MA3-F·H·T `lab_triple_ma`(12-17 — 유튜브 「테스타의 이평선 3개」,
  Claude 앱 코드 숫자 그대로 · 거래소 전 종목 상장폐지 포함 2015~2025: net R −0.09~−0.10, t −2.5~−4.2 · **비용 0 이어도 +0.01R**
  (3:1 승률 25.1% = 손익분기) · 같은 날 거래량 터진 아무 종목과 다르지 않음 · 지금 상장 종목만 써도 같은 답)**.

## 5. 시장 일지 · 수급 이력 ([docs/2026-11-06-market-journal.md](docs/2026-11-06-market-journal.md))

- `market_journal.py`: 아침(확정 수급 · 밤사이 미국 · 밤사이 뉴스 · 일정 `market_calendar.json`) + 판단 배치 close(뉴스 · DART · 잠정 수급).
  원자료 `data/market_journal/`, 규칙 기반 요약만(AI 해설 없음). Notion 「📰 시장 일지」DB 는 확정 수급 뒤라 하루 늦게.
- 연구용 수급 이력 `data/market_flows/daily.csv`(`market_flows.py`, 2010-01-04~, 4,000일+): 날짜 대조 가드(응답 지수 vs FDR ^KS11 0.5%) —
  **연구는 `check == ok` 만**. 대조값이 틀린 날은 `market_flows.VERIFIED`(다른 출처로 확인한 종가와 정확히 같을 때만 ok — 2021-05-06).
- **수급 판정대 `lab_flows.py`(11-16, 통과 없음)**: 외국인·기관·프로그램 수급의 5일 방향 신호 5개가 2010~2020·2021~ 두 구간을 못 버텼다
  ('쌍끌이'는 2020 까지만, 2021 이후 대량 매도 뒤 되돌림) — [docs/2026-11-16-flows-news-lab.md](docs/2026-11-16-flows-news-lab.md).
- **뉴스·경제 지표 일지 `market_features.py`(11-16~, 앞으로만)**: 판단 배치에서 일지 close 뒤 하루 1행(`data/market_features/daily.csv`).
  가설 N1~N3 **판정 2027-04-30(120거래일)** — 그 전엔 결과를 계산하지 않는다(`--judge` 도 해당 날 수만).
- **Claude 뉴스 판단 일지 `llm_news.py`(11-25~, 운용자 "시작하자", 앞으로만 — 매매엔 안 씀)**: 판단 배치 맨 끝, 그날 일지의 뉴스·공시 제목
  (정해진 규칙, 410개 안팎)만 headless Claude(**`claude-opus-5-5` 고정** · 도구·MCP·설정 없음 · 프로젝트 밖 `%TEMP%\llm_news_cwd` ·
  **구독 로그인만 — 자식 환경에서 `ANTHROPIC_API_KEY` 등을 뺀다(11-26 `child_env`: `.env` 키가 넘어가 API 계정 과금 → 잔액 부족 실패)**)에게 주고
  다음 5거래일 코스피 direction −2~+2 · risk 를 묻는다 → `data/llm_news/daily.csv` + 넣은 글 `inputs/`. 그날 안에만·하루 한 번·거래일만,
  지난 날은 안 채운다. 가설 L1(부정 → 뒤 5일 약함)·L2 — N2 와 같은 잣대 + 구간 섞기 p ≤ 0.01, **판정 120거래일(2027-05 무렵)** —
  [docs/2026-11-25-llm-news-lab.md](docs/2026-11-25-llm-news-lab.md). 실패 알림 뒤 그날 안에 `python scripts\llm_news.py` 재실행.
  **N2 `llm_news_n2.py`(12-03~, 운용자 "계속계속 발전")**: N1 이 첫 7거래일 전부 0(판단 유보)이라, N1 은 그대로 두고 **같은 글 · 질문 문단만
  다른** 깨끗한 호출을 N1 다음에 따로 — direction −1/+1 중 반드시 하나(스키마가 0 을 막는다) + confidence 50~100 → `data/llm_news/n2.csv`
  (글 `inputs/<날짜>.n2.txt`). 가설 L3(방향 적중 ≥ 다수 쪽 기저율 + 10%p · 오름·내림 각 15일+ · 구간 섞기 p ≤ 0.05/6), 판정 N2 120거래일
  (2027-06 무렵). N1 함수는 매개변수만 늘렸고 기본값이면 N1 글이 글자 하나 다르지 않다(12-03 SHA256 대조 · 시험이 잠근다).
  실패 알림 뒤 그날 안에 `python scripts\llm_news_n2.py` 재실행.
  **N3 `llm_news_n3.py`(12-08 선언, 12-09~ — 12-11 까지 실험 몫 종가매매가 실계좌로 썼고 12-11 부터 그림자 `--shadow`)**: 장중 14:50(`ExpClose` 가 부른다) 그날 아침 일지 + **그때까지**
  장중 뉴스·공시(N1 규칙, 원자료 `data/llm_news/intraday/`)로 **오늘 종가 → 내일 시가** ±1 + 확신도 → `data/llm_news/n3.csv`(글 `inputs/<날짜>.n3.txt`).
  첫 줄·질문만 N1 과 다르다(`build_prompt` 의 `lead` — 기본값이면 N1 글 그대로). 하루 한 번(재실행은 같은 답). 가설 L4(KODEX200 종가→다음 날
  시가 적중 · N2 와 같은 꼴 · p ≤ 0.05/7), 판정 120거래일(2027-06 무렵). 그림자 실패는 critical(15:20 전 `python scripts\llm_news_n3.py --shadow` 재실행).
  **N4 `llm_news_n4.py`(12-11 선언, 12-14~ — 실험 몫 아침 매매가 실계좌로 쓴다)**: 장 전 08:40(`ExpMorning` 이 아침 일지를 기다렸다가 부른다)
  N3 모으기(아침 일지 + 08:30~묻는 순간 뉴스·공시) + **숫자 두 줄**([밤사이 미국] · [전 거래일 한국] — 텔레그램 아침 요약과 같은 문구)으로
  **오늘 9시 시가 → 10시** ±1 + 확신도 → `data/llm_news/n4.csv`(글 `inputs/<날짜>.n4.txt`, 원자료 `data/llm_news/morning/`). 아침 일지가 없으면 묻지 않는다.
  가설 L5(KODEX200 1분봉 09:00 봉 시가 → 10:00 봉 시가 적중 · p ≤ 0.05/8), 판정 120거래일(2027-06~07 무렵). 실패하면 그날 실험 몫은 현금 + critical
  (08:55 전 `python scripts\exp_live.py --phase morning` 재실행).
  **꼬리표(12-18, 운용자 "기록해줘" — 보고만)**: 나흘 연속 −1 뒤 12-18 미국 +3% 날 인버스 −6,981원 → 판단 배치 끝 `llm_news_n4.py --tag` 가
  `data/llm_news/n4_tags.csv` 에 **결과 없이** 갭(전 거래일 15:30 봉 → 09:00 봉) 따라감/거스름 · 밤사이 S&P500 과 같음/반대. 꼬리표별 적중은
  판정 때만(`tag_report`) — 이것으로 규칙을 바꾸려면 새 선언 + 앞으로만. 전 거래일 분봉이 없으면 앞 날로 대신하지 않고 기다린다 —
  [docs/2026-12-08-experiment-sleeve.md](docs/2026-12-08-experiment-sleeve.md) §22.

## 6. Notion — 쓰기 전에 [docs/notion-guide.md](docs/notion-guide.md) 를 먼저 읽는다

- 트리 최상위 「📈 주식 자동 매매」(허브) → I3 대시보드(`4011459d6f5881b6a381ddb8bb623f8c`, 요약·바로가기만 — 손으로 늘리지 않는다) ·
  ⚔️ 공격형 트랙(공격형 리그 멤버DB) · 공통 장부DB · 종료한 추세추종(지우지 않는다).
- 매일 쌓이는 것은 **DB 행으로만**: 판단 배치 끝 `scripts\i3_notion.cmd`(prep `i3_notion_sync.py` → headless claude `i3_notion_task.md` →
  check)가 일일 기록DB(+「리그」·「공격형 리그」 한 줄)·매매일지DB(🛡️ I3)·월별 결산DB·시장 일지DB 에 **없는 행만**, 실패하면 텔레그램 critical.
- **줄임말 단독 금지 — 「풀네임(줄임말)」**(운용자 10-22, 용어표 notion-guide §1-7). 코드·텔레그램 문구는 그대로. 자동 문구는
  `i3_notion_sync.TRACK·MARK·DISPLAY·AGGR_DISPLAY`(새 멤버가 빠지면 테스트가 잡는다). 파일명은 백틱으로.
- 코드 변경·운용 결정·사고는 커밋할 때 **운영 이력DB 1행**, 연구 1회는 연구 기록DB, 할 일은 Flow Task(Project I3).

## 7. 작업 규칙 (사고들의 산물 — 반드시 지킨다)

1. **사전 선언.** 판정 기준을 측정 **전에** 코드 상수로 선언·커밋한다. 결과를 본 뒤 기준을 고치면 그 검증은 무효. 단일 구간 in-sample 채택 금지.
   같은 숫자로 다시 재지 않는다. 결과 표를 보고 떠올린 아이디어는 과거로 판정하지 않고 앞으로만 기록한다.
2. **검증 조건 = 운용 조건.** 예탁금(정수 주식수)·비용·데이터 출처·체결 시각이 하나라도 다르면 그 숫자는 다른 전략의 것이다.
3. **안전장치는 하는 일과 적힌 일이 같아야 한다** — 새 가드는 **일부러 깨뜨려** 발동을 확인한다. 테스트는 목 대신 실제 경계(writer→reader)를 지난다.
4. **실전 코드를 바꿀 때**: 옛 길 vs 새 길 실데이터 대조 → 일부러 깨뜨리기 → 전체 테스트 → 커밋. 주문 시간(**08:30~10:10 — I3 매매 + 실험 몫 아침 매매(12-11)** · 14:50~15:35 N3 그림자 · 15:50~16:00)엔
   배치 재실행·MCP 재시작을 하지 않는다 — **PreToolUse 훅 `scripts/claude_guard.py` 가 막는다**(11-19 ㉓, `.claude/settings.json`,
   평일 그 시간 배치·MCP·프로세스 종료·예약작업·git 작업 트리·`scripts/`·`src/`·`data/`·`.env` 쓰기 차단, 읽기는 됨. 사고 방지용 —
   보안 경계 아님). 막히면 우회하지 말고 시간 뒤에. `ClaudeCliDaily` 는 `--permission-mode default` 지만 **11-20 운용자 "권한 요청하지 말고
   진행"** → `.claude/settings.local.json` 허용 목록(PowerShell·Bash·Edit·Write·Notion 등)이라 승인 창이 없다. 훅은 그대로 막는다.
   **이 파일은 프로젝트 루트 `CLAUDE.md`**(11-23 `.claude/` 에서 옮김 — `.claude/` 안 파일 수정은 허용 목록과 무관하게 늘 승인을 묻는다
   (내장 안전 검사). 설정·훅은 일부러 `.claude/` 에 남겨 보호받게 둔다. 루트 `CLAUDE.md` 는 **11-23 운용자 "CLAUDE.md도 git에 올려줘" →
   git 에 올린다** — 비밀값(키·계좌번호·IP)을 이 파일에 적지 않는다).
5. **조회 실패를 0·보유 없음·휴장으로 믿지 않는다. 응답 불명 주문은 재전송하지 않는다.** 주문 거부·불명은 **키움 사유 문구를
   버리지 않는다**(`i3_live.order_reason` — 12-10 실험 몫 거부 원인을 못 찾은 사고). 키움 클라이언트는 주문 API 를 다시 보내지 않는다.
6. 커밋마다 문서(`docs/`)·Notion 운영 이력·메모리를 맞추고 push. `.env` 비밀값은 출력하지 않는다.
7. 수십 분 넘는 작업은 Windows 예약작업으로(세션에서 띄운 프로세스는 세션 종료 때 같이 죽는다). Bash 도구는 자주 멈춘다 → PowerShell·Grep·Read.

## 8. 장애 대응

- **키움 8050(IP 미등록)** — 11-09·11-12 두 번(공인 IP 변경). 연결 점검 알림 또는 15:50 「판단 중단 · 키움: 8050」 →
  공인 IP(`api.ipify.org`)를 운용자에게 알려 **키움 REST API 사용신청에 등록** → `cmd /c scripts\i3_decide.cmd` 재실행(약 5분) → 판단·두 리그 asof·
  분봉·`%TEMP%\i3_notion.log` 의 '재판단 갱신' 확인. 분봉은 다음 날 15:50 전까지 복구된다. **8050 은 앱키 만료 때도 같은 문구였다(10-06)** — 둘 다 확인.
- **키움 8001(App Key와 Secret Key 검증 실패)** — IP 문제가 아니다(알림에 IP 가 같이 찍혀 헷갈린다). 12-04: 전날 밤 `.env` 에 KRX 항목을
  적을 때 `KIWOOM_APP_KEY` 줄 끝에 글자 7개가 붙었다(43 → 50자). 토큰 캐시(하루) 덕에 다음 날 아침 08:23 연결 점검에서야 드러났다 —
  아침 일지 확정 수급만 빠짐. 진단: `.env.bak-*` 와 키 길이·앞부분 비교(값은 출력하지 않는다) → 고친 뒤 연결 점검 재실행 →
  **MCP 키움 5개 재시작**(아래) → 계좌 평가 응답 확인. 빠진 확정 수급은 다음 아침 일지가 최근 10거래일을 다시 채운다.
- **`.env` 키를 바꾸면 MCP 서버 재시작**(서버가 기동 때 키를 들고 있다 — 워치독은 포트가 살아 있으면 재시작하지 않는다). 이 환경에선
  `run_mcp_local.py stop`(taskkill)이 "액세스 거부" → `Stop-Process` 로 내리고 `start`, **재시작 후 도구 스키마로 새 코드 반영 확인**.
  trading-domain 코드를 바꿨으면 8030 재시작 필수.
- **Notion 자동 기록 실패 `Failed to authenticate: OAuth session expired`**(11-19 첫 발생): 배치가 띄우는 headless `claude` 의 로그인 만료 —
  대화 세션의 Notion 연결과 별개다. 운용자가 터미널에서 `claude` → `/login`. 그 뒤 `scripts\i3_notion.cmd` 재실행 또는 다음 배치가
  없는 행만 채운다(prep 창이 최근 ~10일). **미리 막기(12-07)**: 로그인은 약 30일마다 끝나고, 끝나기 6일 전부터 `%TEMP%\i3_notion.log` 에
  "this sign-in ends between …" 경고가 뜬다(Claude 뉴스 판단 N1·N2 도 같은 로그인). 만료 시각은 `claude auth status` 의 `loginExpiresAt`.
  12-07 운용자 `claude auth login` → **2027-01-06 12:38 만료** — 다음 갱신은 Flow Task(01-04).
- **09:00 원격 제어 창이 비었다(12-09)**: cmd 창에 「액세스가 거부되었습니다.」 한 줄 — `claude.exe` 가 시작 순간 막혔다(몇 분 뒤엔 같은 파일이
  정상 · 서명·권한 정상 · Windows 이벤트 없음). **이 PC 의 실시간 백신은 알약**(Defender 꺼짐, 알약 기록은 암호화라 차단 주체는 확인 못 함).
  → 런처 `claude_daily.cmd` 가 다시 해 본다(기록 rc 5 = 액세스 거부 · 9009 = 파일 없음). 창이 비었으면: 그 cmd 창을 닫고 `Start-ScheduledTask ClaudeCliDaily`
  (창이 열려 있으면 IgnoreNew 로 무시된다). 빈 창 화면 글자는 콘솔에 붙어 읽을 수 있다(읽기만). 같은 날 13:29 세션은 2.1.340 을 받고도 「Auto-update failed」 —
  쓰는 2.1.339 는 정상, 다음 날 다시 시도한다.
- **토큰 8005**: 클라이언트가 공유 캐시(`%TEMP%/kiwoom_token_cache/`) + 강제 재발급으로 자동복구. 안 되면 `KIWOOM_PRODUCTION_MODE` 와 키 종류
  (실거래/모의) 일치 확인, 캐시 삭제 후 재시도.
- 로그: `logs/i3/i3_live.log`(판단·매매·키움 조회 경고) · `logs/i3/i3_task.log`(배치 전체) · `%TEMP%\i3_notion.log` ·
  `logs/kiwoom_net/check.log` · `logs/market_journal/` · `%TEMP%/mcp_logs/`(MCP stdout).

## 9. 파일 지도 (운용 중인 것)

- **실전**: `i3_core.py`(판단) · `i3_live.py`(판단·매매 실행) · `i3_flows.py` · `i3_fills.py` · `kiwoom_read.py`(키움 조회) · `atomic_io.py`(파일 쓰기) ·
  **`exp_live.py`(실험 몫 — 12-14~ 아침 매매 morning · open·settle · 옛 종가매매 close, 12-08) · `exp_ledger.py`(실험 몫 장부 — I3 가 현금을 뺀다 · 정산 전이면 I3 판단 중단 · 쓰기는 `save`)** ·
  `bar_archive.py`(일봉 보관소 — FDR 3,000거래일 상한, `--status`·`--seed`) ·
  `market_session.py`(장 시간 — 일정 파일 open·close, 훅도 읽는다) ·
  `heartbeat.py`(무소식 감시) · `claude_guard.py`(주문 시간 훅) ·
  `ops_base.py`(I3 쪽이 부르는 공용 이름 — URL·계좌·`notify` 를 다시 내보낸다) · `trend_kiwoom_io.py`(MCP 계좌 평가·주문 헬퍼 —
  `_broker_holdings_checked` 는 실패를 None 으로) · `trend_config.py`(.env 로드·MCP URL·계좌 — 구현) · `trend_runtime.py`(`notify` 구현) ·
  `trend_lock.py` · `trend_watchdog.py`. trend_* 는 종료한 트랙 이름을 단 공용 기반이고, 구현은 옮기지 않았다(.env 로드 순서·
  `test_trend_config` reload 시험) — I3 쪽 새 코드는 `ops_base` 로 부른다.
- **리그·연구**: `i3_shadow.py` · `aggr_shadow.py` · `strategy_lab.py` · `cost_table.py`(날짜별 비용표, 12-01) · `lab_*.py`(세대·판정대 선언과 결과가 docstring 에) · `trend_paper.py`(리그의 추세추종 멤버).
- **수집·기록**: `market_journal.py` · `market_flows.py` · `market_features.py` · `llm_news.py`(Claude 뉴스 판단) · `llm_news_n2.py`(보합 없는 N2) · `llm_news_n3.py`(장중 14:50 N3 — 12-11~ 그림자) · `llm_news_n4.py`(장 전 08:40 N4 — 실험 몫 아침 매매가 쓴다) · `collect_i3_minutes.py` ·
  `theme_snapshot.py`(10시 주도 테마 스냅샷 — `data/theme/`) · `krx_daily.py`(거래소 날짜별 전 종목 시세 — 연구용·상장폐지 포함 ·
  휴장일에도 '등락 구분 0' 행을 줘서 등락·거래량으로 거래일 판별 · pykrx 로그인 ID 출력은 가림, 12-17) · `universe_snapshot.py`(종목형 리그 멤버의 시총 상위 스냅샷 — 리그가 매달, 12-07) · `market_breadth.py`(코스피 상승·하락 종목 수 — `data/market_breadth/`, 12-03) ·
  `league_similarity.py`(리그 멤버 설계 닮음 — 긴 과거 상관, 읽기만) · `i3_notion_sync.py` + `i3_notion_task.md` ·
  `kiwoom_net_check.py` · (중단 11-18 · 12-01 재개 안 함: `collect_foreign_flow.py` + `foreign_flow.cmd`).
- **배치**: `i3_decide.cmd` · `i3_trade.cmd` · `i3_notion.cmd` · `market_journal_morning.cmd` · `market_flows_backfill.cmd` · `kiwoom_net_check.cmd` ·
  `trend_watchdog.cmd` · `theme_snapshot.cmd` · `market_breadth.cmd` · `exp_morning.cmd`(실험 몫 아침 매매 08:40) · `exp_close.cmd`(14:50 N3 그림자) · `claude_daily.cmd`(09:00 원격 세션 런처 + `claude_daily_alert.py`).
- **데이터**: `data/i3/`(state·events·fills·shadow) · `data/exp/`(실험 몫 장부 state·history·fills — 지우면 I3 가 멈춘다, `.bak` 있음) · `data/bar_archive/`(일봉 보관 — 지우지 않는다, `.bak` 있음) · `data/llm_news/` · `data/aggr/` ·
  `data/market_journal/` · `data/market_flows/` · `data/minute/` · `data/kiwoom_net/` ·
  `docs_cache/lab/`(연구 캐시 — 커밋하지 않는다).
- **MCP 서버**(`src/mcp_servers/kiwoom_mcp/domains/`, `run_mcp_local.py`): 8030 trading(주문) · 8034 portfolio(계좌 평가) · 8033 investor(11-18 외인 수집 중단 뒤 운용 코드는 안 씀 — 워치독 목록은 그대로) ·
  8031 market · 8032 info. **워치독은 `run_mcp_local.py start live` 로 이 키움 5개만 띄운다**(11-12 — `LIVE` = `ESSENTIAL_PORTS`, 테스트가 맞춰 본다).
  **11-30 tavily·naver_news·stock·financial·macro 5개와 `utils` 는 `archive/src/mcp_servers/` 로 보관**(운용자 "옮겨줘" — 아무도 import 안 함,
  시장 일지는 네이버 API 직접). 남은 closing_bet·trend 는 서버로 안 띄우고 리그 `trend_paper` 가 코드로만 import. 종료 트랙 연구 하니스
  `backtest_trend`·`walkforward_trend`·`_universe_kiwoom` 도 같은 날 `archive/scripts/` — [archive/README.md](archive/README.md).
  MCP 클라이언트 `src/claude_agents/base/mcp_client.py`(`MCPManager`). 키움 도메인 URL 은 `/mcp/`(슬래시).

## 10. 개발 환경

- Python 3.12+ · `uv` · 실행 `D:\kiwoom_rest_study\multi_agent_kiwoom\.venv\Scripts\python.exe`.
- 테스트 `python -m pytest tests/ -q`(약 900개, 1분 남짓 — 실데이터 캐시가 없으면 일부 건너뜀).
- `.env`: `KIWOOM_APP_KEY`·`KIWOOM_APP_SECRET`·`KIWOOM_ACCOUNT_NO`(필수) · `KIWOOM_PRODUCTION_MODE`(실거래 키 + true 만, 모의 키면 false) ·
  `TELEGRAM_BOT_TOKEN`·`TELEGRAM_CHAT_ID`(+ `TELEGRAM_CRITICAL_CHAT_ID`) · `I3_DRY_RUN`·`I3_HALT` ·
  `EXP_DRY_RUN`(코드 기본 true · 12-08 운용자 결정으로 `false`)·`EXP_HALT`(실험 몫 — `I3_HALT` 도 실험 몫을 세운다) · `HEARTBEAT_TRADE_URL`·`HEARTBEAT_DECIDE_URL` · `NAVER_CLIENT_ID/SECRET` · `DART_API_KEY` ·
  `KRX_ID`·`KRX_PW`(12-03, 거래소 정보데이터시스템 — `market_breadth`) ·
  `TREND_WATCHDOG_DAEMON=off`.

## 스킬 자동 활성화

다음 작업 컨텍스트 감지 시 caveman 스킬을 **명시 호출 없이 자동 적용**한다:

- **코드 리뷰 / 분석** 요청 ("리뷰", "review", "분석", "분석해줘", "코드 봐줘", PR 리뷰, 함수 점검 등)
  → `caveman-review` 자동 활성화. 불필요한 칭찬·서론 제거, 핵심 이슈/리스크/개선점만 압축 출력.
- **프로젝트 통계 / 메트릭** 요청 ("통계", "메트릭", "stats", "코드 규모", "파일 개수", "복잡도", "테스트 커버리지", "프로젝트 현황" 등)
  → `caveman-stats` 자동 활성화. 수치 위주 압축 보고.

위 트리거에 해당하지 않으면 평소 톤 유지. 사용자가 "stop caveman" 또는 "normal mode" 명시 시 즉시 해제.
