# archive — 운영을 끝낸 트랙 보관 (2026-10-22)

운용자 결정(10-22): 운영이 끝난 트랙은 지우지 않고 여기로 옮겨 운영 코드와 분리한다. git 기록과 함께 그대로 남는다.

| 묶음 | 파일 | 운영 기간 · 끝난 이유 |
|---|---|---|
| 종가매매 | `scripts/direct_closing_bet.py`(데몬) · `backtest_closing_bet.py` · `backtest_hybrid.py` · `tune_weights.py` · `_dart_cache.py` · `dashboard.py`/`.html` · `_force_selection.py` · `_start_daemon.py` · `_kill_daemons.py` · `tests/test_closing_bet_helpers.py` | 2026-05~06. KOSPI 약세장 veto 로 검증 불가가 이어져 추세추종으로 전환 |
| 추세추종 데몬 | `scripts/trend_follow.py`(데몬) · `shadow_ledger.py` · `trend_journal.py` · `collect_minute_bars.py` · `trend_dashboard.py` · `trend_panic.py` · `kelly_monitor.py` · `notion_sync.py` · `notion_journal.cmd` · 데몬 전용 테스트 9개 | 2026-06~10-22. 시점별 재검증에서 ① 미달 → 신규진입 정지(10-21) → I3 로 교체(10-22). 기록은 docs/ |
| 추세추종 연구 하니스 (11-30, 운용자 "옮겨줘") | `scripts/backtest_trend.py`(거래당 백테스트) · `walkforward_trend.py`(워크포워드) · `_universe_kiwoom.py`(유니버스 수집) · `tests/test_walkforward.py` · `tests/test_pit_universe_walkforward.py`·`test_exit_ladder_parity_backtest.py`(tests/ 의 두 파일에서 이 코드 몫만 나눔) | 10-22 트랙 종료 뒤 테스트만 불렀다 — 운용·리그 코드는 import 하지 않는다(11-30 확인: 배치·import 0). **12-07: 스냅샷 받기는 `scripts/universe_snapshot.py`(kiwoom_read, 같은 칸)가 이었다 — 리그가 매달 받는다** |
| 안 쓰는 MCP 서버 (11-30) | `src/mcp_servers/financial_analysis_mcp` · `macroeconomic_analysis_mcp` · `naver_news_mcp` · `stock_analysis_mcp` · `tavily_search_mcp` · `utils` (약 9,400줄) | 옛 에이전트용. 운용 코드가 import 하지 않고 11-12 부터 띄우지도 않았다. `run_mcp_local.py`·`.sh`·docker compose 두 파일 목록에서도 뺐다 |

## 그대로 남긴 것 (I3·리그·인프라가 쓴다 — 옮기면 깨진다)

`trend_config` · `trend_kiwoom_io` · `trend_runtime` · `trend_lock` · `trend_watchdog`(MCP 유지, 예약 작업) ·
`collect_foreign_flow`(예약 작업 — 11-18 비활성) · `trend_paper` · `backtest_trend_portfolio` · `backtest_dynamic` · `backtest_walkforward`
(리그의 '추세추종' 멤버가 import) · `src/mcp_servers/closing_bet_mcp`·`trend_mcp`(`trend_paper` 가 신호·점수를 import — 서버로는 안 띄운다).

## 되살리기

```bash
git mv archive/scripts/<파일> scripts/<파일>      # 테스트도 archive/tests → tests
git mv archive/src/mcp_servers/<서버> src/mcp_servers/<서버>   # + run_mcp_local.py SERVERS 에 다시 넣기
```
여기 있는 코드는 `scripts/` 경로를 전제로 import 하므로, 그대로는 실행되지 않을 수 있다(보관용).
워치독은 `scripts/trend_follow.py` 가 없으면 데몬을 재기동하지 않는다(`TREND_WATCHDOG_DAEMON=off` 유지).
예약 작업 `TrendJournalNotion`(비활성)은 `scripts/notion_journal.cmd` 를 가리킨다 — 되살릴 때 경로도 되돌릴 것.
