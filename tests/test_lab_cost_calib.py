"""체결 비용 보정 선언(lab_cost_calib, 11-30) — 상수 · 실전 장부 수수료 · 수집기 → 읽기 경계 · 조각 규칙."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import collect_i3_minutes as CM  # noqa: E402
import i3_fills as FL  # noqa: E402
import i3_flows as F  # noqa: E402
import i3_notion_sync as N  # noqa: E402
import lab_cost_calib as X  # noqa: E402
import lab_trials as T  # noqa: E402
import market_session as MS  # noqa: E402


def test_declaration_constants():
    assert (X.DECLARED_ON, X.SAMPLE_FROM, X.FIRST_REVIEW) == ("2026-11-30", "2026-12-01", "2027-01")
    assert X.FEE_BPS_MEASURED == 3.0 and X.C_PLACEHOLDER_BP == 10.0 and X.OTHER_SLIPPAGE_BP == 10.0
    assert (X.B_MIN_FILLS, X.C_MIN_DAYS, X.C_MAX_SE_BP, X.TICK_WON) == (5, 20, 3.0, 5.0)
    assert X.CODES == ("069500", "488770")
    assert X.BUY_OFFSET.total_seconds() == MS.BUY_FROM_OPEN.total_seconds() // 60 * 60   # 매수 시각이 든 분봉
    assert not [r for r in T.TRIALS if r[3] == "scripts/lab_cost_calib.py"]               # 수익 후보가 아니다


def test_live_ledgers_use_measured_fee():
    """실전 장부 둘이 실측 수수료와 같고, 10-23 거래내역 1,080원이 그대로 나온다 — 체결 기록 writer(fill_record) →
    매매일지(trade_rows)·입출금 장부(apply_trades). 반올림이면 1,081원이 된다(11-30 고침)."""
    assert F.FEE_BPS == N.FEE_BPS == X.FEE_BPS_MEASURED
    amount = 34 * 105_932
    assert F.fee_won(amount) == 1_080 and round(amount * F.FEE_BPS / 1e4) == 1_081
    rec = FL.fill_record("2026-10-23", "buy", "488770", 34, "지정가", 106_990, 105_930.0, (34, 34, 105_932.0))
    rows, warns = N.trade_rows([rec], "2026-10-01", {})
    assert warns == [] and rows[0]["매매비용"] == 1_080 and rows[0]["총체결금액"] == amount
    after = F.apply_trades({"q": {}, "px": {}, "cash": 3_647_503.0}, [rec])
    assert after["q"] == {"488770": 34.0} and after["cash"] == 3_647_503 - amount - 1_080


def _bars(open_hhmm: str, o: float, o5: float, c5: float, skip5: bool = False) -> list[dict]:
    h, m = int(open_hhmm[:2]), int(open_hhmm[2:])
    out = []
    for k in range(10):
        t = f"{h + (m + k) // 60:02d}{(m + k) % 60:02d}"
        if k == 5 and skip5:
            continue
        oo, cc = (o5, c5) if k == 5 else (o, o)
        out.append({"t": t, "o": oo, "h": max(oo, cc), "l": min(oo, cc), "c": cc, "v": 1.0})
    return out


def test_gaps_through_collector_files_and_shifted_open(tmp_path):
    """수집기 merge_save 가 쓴 파일 → load_gaps. 개장이 바뀐 날(10:00)은 10:05 봉 · 선언 전 날 · 5분 봉 없는 날은 빠진다."""
    cal = tmp_path / "cal.json"
    cal.write_text(json.dumps([{"date": "2027-01-04", "open": "10:00", "close": "15:30", "event": "새해"}]), encoding="utf-8")
    md = tmp_path / "minute"
    CM.merge_save("069500", "2026-11-27", _bars("0900", 100.0, 101.0, 101.0), md)       # 선언 전 — 빠진다
    CM.merge_save("069500", "2026-12-01", _bars("0900", 100.0, 100.1, 100.3), md)       # (100.1+100.3)/2 = 100.2 → +20bp
    CM.merge_save("069500", "2026-12-02", _bars("0900", 100.0, 100.0, 100.0, skip5=True), md)
    CM.merge_save("069500", "2027-01-04", _bars("1000", 200.0, 199.0, 199.0), md)       # −50bp, 10:05 봉
    g = X.load_gaps("069500", minute_dir=md, calendar=cal)
    assert sorted(g) == ["2026-12-01", "2027-01-04"]
    assert g["2026-12-01"][0] == 100.0 and abs(g["2026-12-01"][1] - 20.0) < 1e-9
    assert g["2027-01-04"][0] == 200.0 and abs(g["2027-01-04"][1] + 50.0) < 1e-9


def test_sell_friction_uses_open_not_prior_close(tmp_path):
    """매도 기록의 slippage_bp 는 전날 종가 기준이라 밤사이 변동이 섞인다 — B 는 그날 시가로 다시 잰다."""
    rows = [FL.fill_record("2026-12-03", "sell", "069500", 10, "시장가", None, 100.0, (10, 10, 95.0)),
            FL.fill_record("2026-12-03", "buy", "488770", 30, "지정가", 106_990, 106_000.0, (30, 30, 106_005.0))]
    assert rows[0]["slippage_bp"] == 500.0                                       # 밤사이 −5% 가 비용처럼 보인다
    p = tmp_path / "fills.jsonl"
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    fills = X.load_fills(p)
    assert X.friction(fills, "069500", "sell", {"2026-12-03": 95.0}) == [0.0]
    assert X.friction(fills, "069500", "sell", {}) == []                         # 시가를 모르면 뺀다
    assert abs(X.friction(fills, "488770", "buy", {})[0] - (106_005 / 106_000 - 1) * 1e4) < 1e-9
    old = FL.fill_record("2026-10-23", "buy", "488770", 34, "지정가", 106_990, 105_930.0, (34, 34, 105_932.0))
    p.write_text(json.dumps(old) + "\n", encoding="utf-8")
    assert X.load_fills(p) == []                                                 # 선언 전 체결은 판정에 안 넣는다


def test_piece_rules():
    b = X.piece_b([0.2] * 4, 100_000.0)
    assert b["bp"] == X.tick_bp(100_000.0) == 0.5 and "1틱" in b["how"]
    assert X.piece_b([0.2] * 5, 100_000.0)["bp"] == 0.2
    c19 = X.piece_c([0.1, 0.2] * 9 + [0.1])
    assert not c19["judged"] and c19["bp"] == X.C_PLACEHOLDER_BP                  # 19일 — 판정 전
    c20 = X.piece_c([0.1, 0.2] * 10)
    assert c20["judged"] and abs(c20["bp"] - 0.15) < 1e-9
    noisy = X.piece_c([45.0, -45.0] * 50)                                        # 100일 · 표준오차 4.5bp > 3
    assert not noisy["judged"] and noisy["bp"] == X.C_PLACEHOLDER_BP and "표준오차" in noisy["how"]


def test_table_marks_missing_minutes_instead_of_dropping(tmp_path, capsys, monkeypatch):
    """분봉이 없는 종목은 표에서 조용히 빠지지 않고 '분봉 없음' 으로 남는다 — 1월 보고에 보인다."""
    cal = tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    t = X.table(minute_dir=tmp_path / "empty", fills_path=tmp_path / "none.jsonl", calendar=cal)
    assert {k for k, v in t.items() if v["bp"] is None} == {(c, s) for c in X.CODES for s in ("sell", "buy")}
    assert t[("기타", "both")]["bp"] == 13.0
    monkeypatch.setattr(X, "MINUTE_DIR", tmp_path / "empty")
    monkeypatch.setattr(X, "FILLS_FILE", tmp_path / "none.jsonl")
    assert X.main(["--asof", "2027-01-04"]) == 0
    out = capsys.readouterr().out
    assert out.count("분봉 없음") == 4 and "기타 both: 13.00bp" in out


def test_table_and_main_before_review(tmp_path, capsys, monkeypatch):
    cal = tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    md = tmp_path / "minute"
    for i in range(1, 23):
        day = f"2026-12-{i:02d}"
        CM.merge_save("488770", day, _bars("0900", 100_000.0, 100_001.0, 100_001.0), md)   # +0.1bp 매일
        CM.merge_save("069500", day, _bars("0900", 80_000.0, 80_000.0 + (800 if i % 2 else -800), 80_000.0), md)
    t = X.table(minute_dir=md, fills_path=tmp_path / "none.jsonl", calendar=cal)
    assert t[("기타", "both")]["bp"] == 13.0
    mm = t[("488770", "buy")]
    assert mm["C"]["judged"] and abs(mm["bp"] - (3.0 + 0.5 + 0.1)) < 1e-6
    assert t[("488770", "sell")]["bp"] == 3.0 + 0.5 and t[("069500", "sell")]["C"]["bp"] == 0.0
    k = t[("069500", "buy")]                                                     # 흔들림 ±50bp → 표준오차 > 3 → 10bp
    assert not k["C"]["judged"] and abs(k["bp"] - (3.0 + X.tick_bp(80_000.0) + 10.0)) < 1e-6
    monkeypatch.setattr(X, "MINUTE_DIR", md)
    monkeypatch.setattr(X, "FILLS_FILE", tmp_path / "none.jsonl")
    assert X.main(["--asof", "2026-12-31"]) == 0
    out = capsys.readouterr().out
    assert "점검 전" in out and "bp =" not in out                                 # 1월 전엔 값을 보지 않는다
