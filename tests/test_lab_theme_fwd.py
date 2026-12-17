"""주도 테마 대장주 10시 매매(lab_theme_fwd · theme_snapshot — 12-01 선언, 앞으로만).

선언 수치 · 응답 해석 · 시장 뺀 상관 묶음 · 쏠림·대장·대형주 · 유지·수급 · 진입·손절·청산 · 기록이 선언대로인지.
마지막 시험은 실제 경계를 지난다: 스냅샷 수집기(theme_snapshot.run, 가짜 키움)가 쓴 파일 → 분봉 수집기(collect_i3_minutes)가
그 파일에서 더 받을 종목을 읽고 → merge_save 가 쓴 분봉 → 판단(lab_theme_fwd.run)."""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import random
import sys
from datetime import datetime, time
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import aggr_shadow as A  # noqa: E402
import collect_i3_minutes as CM  # noqa: E402
import kiwoom_read as KR  # noqa: E402
import lab_orb as B  # noqa: E402
import lab_theme_fwd as W  # noqa: E402
import lab_trials as T  # noqa: E402
import theme_snapshot as TS  # noqa: E402

O, C = time(9, 0), time(15, 30)
DAY = "2026-12-02"
WEAK = [f"30{k:02d}00" for k in range(1, 12)]                            # 테마 밖 보통주 11(코드 끝 0)


def test_declaration_numbers():
    """영상 숫자(4% · 10시 · 조 단위) 그대로 · 정한 값 · 거래세 · 장부 +2 · 리그 멤버."""
    assert (W.DECIDE_MIN, W.TOP_N, W.MIN_CHG, W.LARGE_CAP_EOK) == (60, 100, 4.0, 10_000.0)
    assert (W.CORR_DAYS, W.CORR_MIN, W.CORR_MIN_OBS, W.MKT_MIN_N, W.MIN_GROUP, W.MIN_SHARE) == (60, 0.3, 40, 10, 3, 1 / 3)
    assert (W.LIMIT_CHG, W.HOLD_FRAC, W.FLOW_BIG, W.SELL_TAX, W.AUCTION_MIN) == (29.5, 0.5, 0.03, 0.0020, 10)
    assert (W.RISK_PCT, W.MAX_SIZE) == (B.RISK_PCT, B.MAX_SIZE) == (1.0, 1.0)
    assert (W.ANCHOR, W.START, W.DECLARED_ON, W.JUDGE_DAYS, W.JUDGE_MIN_TRADES, W.MAX_MDD_PCT, W.EQUITY) == \
        ("2026-12-01", "2026-12-02", "2026-12-01", 60, 20, 30.0, 500_000.0)
    row = [r for r in T.TRIALS if r[3] == "scripts/lab_theme_fwd.py"]
    assert len(row) == 1 and row[0][2] == 2 and row[0][0] == W.DECLARED_ON
    assert T.total_through("scripts/lab_scan_fwd.py") + 2 == T.total_through("scripts/lab_theme_fwd.py")
    assert [n for n in A.MEMBERS if n.startswith("THEME-")] == ["THEME-S", "THEME-N"]
    assert all(A.DISPLAY[n].endswith(f"({n})") for n, _ in W.VARIANTS)
    assert CM.THEME_DIR == W.THEME_DIR                                   # 수집기가 읽는 곳 = 스냅샷이 쓰는 곳


def test_parse_kiwoom_numbers_and_commons():
    assert (W.signed("+1,234"), W.signed("-12"), W.signed("--206351"), W.signed(""), W.signed(None)) == \
        (1234.0, -12.0, -206351.0, 0.0, 0.0)
    rows = [{"stk_cd": "000660_AL", "now_rank": "2", "stk_nm": "SK하이닉스", "cur_prc": "+1286000", "pred_pre": "+49000",
             "flu_rt": "+3.96", "trde_prica": "6539505"},
            {"stk_cd": "005930", "now_rank": "1", "stk_nm": "삼성전자", "cur_prc": "-194800", "pred_pre": "-3100",
             "flu_rt": "-1.57", "trde_prica": "3480221"}]
    top = W.parse_top(rows)
    assert [x["code"] for x in top] == ["005930", "000660"]              # 순위 순 · '_AL' 꼬리 뗌
    assert top[1]["base"] == 1286000 - 49000 and top[0]["base"] == 194800 + 3100 and top[0]["chg"] == -1.57
    assert W.is_common("010120", "LS ELECTRIC", "거래소") and W.is_common("0158S0", "엘리스", "코스닥")
    assert not W.is_common("005935", "삼성전자우", "거래소")              # 우선주
    assert not W.is_common("069500", "KODEX 200", "ETF") and not W.is_common("123450", "하나스팩10호", "코스닥")
    assert not W.is_common("010120", "LS ELECTRIC", None)               # 종목 목록에 없으면 모름 → 뺀다


def _wdays_before(day: str, n: int) -> list[str]:
    d, out = dt.date.fromisoformat(day) - dt.timedelta(days=1), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= dt.timedelta(days=1)
    return sorted(out)


def _closes(seed: int = 7) -> dict[str, list]:
    """시장 성분이 큰 가짜 60일 — 'A' 테마 4종목(A1~A3 + 대형주 P)은 테마 성분을 함께, 나머지 12 는 따로(테마 몫 1/4)."""
    rnd = random.Random(seed)
    days = _wdays_before(DAY, W.CORR_DAYS + 1)
    codes = ["100010", "100020", "100030", "100040", "200010"] + WEAK
    theme = {"100010", "100020", "100030", "100040"}
    px = {c: 10_000.0 for c in codes}
    out = {c: [[days[0], px[c]]] for c in codes}
    for d in days[1:]:
        m, f = rnd.gauss(0, 0.025), rnd.gauss(0, 0.02)
        for c in codes:
            px[c] *= 1 + m + (f if c in theme else 0.0) + rnd.gauss(0, 0.008)
            out[c].append([d, round(px[c], 2)])
    return out


def test_market_removed_correlation_separates_theme():
    """원 상관은 시장 성분 때문에 다른 테마도 0.5 를 넘는다(12-01 실데이터에서 본 것) — 시장을 빼면 갈린다."""
    cl = _closes()
    raw = W._pearson(*[[v for v in W.daily_returns(cl[c]).values()] for c in ("100010", "200010")])
    assert raw > 0.5                                                     # 초안('원 상관 ≥ 0.5')이면 묶였다
    res = W.residuals({c: W.daily_returns(v) for c, v in cl.items()})
    assert len(next(iter(res.values()))) == W.CORR_DAYS
    assert W.corr(res["100010"], res["100020"]) >= W.CORR_MIN and W.corr(res["100010"], res["100040"]) >= W.CORR_MIN
    assert W.corr(res["100010"], res["200010"]) < W.CORR_MIN
    # 테마 밖 종목끼리는 우연 수준으로만 묶인다 — 시장을 평균으로 잡으면 테마 성분(몫 1/4)이 섞여 66 쌍 중 12 쌍이 가짜로
    # 묶인다(씨앗 40개 평균 20 쌍 · 중앙값은 1.9 쌍, 12-01 발견)
    outs = ["200010"] + WEAK
    fake = [(a, b) for i, a in enumerate(outs) for b in outs[i + 1:] if W.corr(res[a], res[b]) >= W.CORR_MIN]
    assert len(fake) <= 5, fake
    assert W.market({"a": {"d": 0.0}, **{f"x{k}": {"d": 0.01 * k} for k in range(9)}}) == {"d": 0.035}   # 중앙값
    assert W.market({f"x{k}": {"d": 0.0} for k in range(9)}) == {}                                       # 10 종목 미만인 날
    short = {c: dict(list(W.daily_returns(v).items())[-30:]) for c, v in cl.items()}
    assert W.residuals(short) == {}                                      # 겹친 날 40 미만 — 모름(묶지 않는다)
    assert W.corr(None, res["100010"]) is None


def _row(code, name, rank, chg, value_mil, base=10_000.0):
    price = round(base * (1 + chg / 100), 2)
    return {"code": code, "name": name, "rank": rank, "price": price, "chg": chg, "base": base, "value_mil": value_mil}


def _snap(**over) -> dict:
    """테마 A(A1·A2·A3 강함 + 대형주 P) · 따로 노는 강한 S1 · 약한 7 · ETF 하나."""
    top = [_row("069500", "KODEX 200", 1, 5.0, 90_000), _row("100010", "가테마대장", 2, 7.0, 50_000),
           _row("100020", "가테마둘", 3, 6.0, 30_000), _row("100030", "가테마셋", 4, 5.0, 20_000),
           _row("100040", "가테마대형", 5, 2.0, 15_000, base=50_000.0), _row("200010", "따로강함", 6, 4.5, 10_000)]
    top += [_row(c, f"약함{k}", 7 + k, 1.0, 5_000) for k, c in enumerate(WEAK)]
    kind = {x["code"]: ("ETF" if x["code"] == "069500" else "코스닥") for x in top}
    mcap = {x["code"]: 1_000.0 for x in top} | {"100040": 50_000.0}
    snap = {"day": DAY, "status": "ok", "t_start": "10:00:30", "t_done": "10:00:30", "top": top, "kind": kind,
            "mcap_eok": mcap, "closes": _closes(), "inst": {"ok": True, "by": {"100010": 1_500.0}},
            "prog": {"100010": {"ok": True, "net_mil": 800.0, "tm": "100020"}}}
    snap.update(over)
    return snap


def test_choose_theme_leader_and_large_cap_peer():
    c = W.choose(_snap())
    assert c["ok"] and c["strong"] == ["100010", "100020", "100030", "200010"]   # ETF·약한 종목 빠짐, 거래대금 순
    assert c["group"] == ["100010", "100020", "100030"] and c["share"] == 0.75
    assert c["leader"] == "100010" and c["peer"] == "100040"
    snap = _snap()
    snap["top"][1]["chg"] = 29.8                                         # 대장 상한가 근처 → 다음 순위
    assert W.choose(snap)["leader"] == "100020"
    few = _snap()
    for x in few["top"]:
        if x["code"] in ("100030",):
            x["chg"] = 1.0                                               # 테마 강한 종목 2개뿐
    assert not W.choose(few)["ok"] and "쏠림 없음" in W.choose(few)["why"]
    wide = _snap()
    for x in wide["top"]:
        if x["code"] in WEAK:
            x["chg"] = 5.0                                               # 따로 노는 강한 종목이 많다(알록달록) → 3/15 < 1/3
    w = W.choose(wide)
    assert not w["ok"] and w["share"] < W.MIN_SHARE
    assert not W.choose(_snap(top=[_row("069500", "KODEX 200", 1, 5.0, 9e4)]))["ok"]
    assert W.minute_codes({"pick": {"leader": "100010", "peer": None}}) == ["100010"]


def _bar(t, o, h, l, c, v=1000.0):
    return {"t": t, "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": float(v)}


LEADER = [_bar("0900", 10300, 10600, 10250, 10500), _bar("0930", 10500, 10800, 10450, 10700),
          _bar("0959", 10700, 10750, 10650, 10700)]                      # 10시: 가격 10700 · 고가 10800 → 손절선 10400
PEER = [_bar("0900", 50500, 51500, 50400, 51200), _bar("0959", 51000, 51100, 50900, 51000)]   # 선 50750 위


def test_trade_entry_stop_exit_and_tax():
    cost = B.SIDE_COST
    up = W.trade(LEADER + [_bar("1001", 10720, 10900, 10700, 10850), _bar("1530", 11000, 11000, 11000, 11000)],
                 10_000.0, 10_800.0, "10:00:30", O, C, cost)
    size = 0.01 / ((10720 - 10400) / 10720)
    assert up["entry"] == 10720 and up["stop"] == 10400 and up["t_entry"] == "1001" and up["how"] == "마감 동시호가"
    assert abs(up["size"] - size) < 1e-12
    assert abs(up["ret"] - size * (11000 / 10720 - 1 - 2 * cost - W.SELL_TAX)) < 1e-12   # 거래세는 매도 한 번
    stop = W.trade(LEADER + [_bar("1001", 10720, 10750, 10600, 10650), _bar("1100", 10500, 10500, 10300, 10350),
                             _bar("1530", 11000, 11000, 11000, 11000)], 10_000.0, 10_800.0, "10:00:30", O, C, cost)
    assert stop["how"] == "손절 1100" and stop["exit"] == 10400                       # 그 봉 시가 10500 > 선 → 선에서
    gap = W.trade(LEADER + [_bar("1001", 10720, 10750, 10600, 10650), _bar("1100", 10350, 10360, 10300, 10350)],
                  10_000.0, 10_800.0, "10:00:30", O, C, cost)
    assert gap["exit"] == 10350 and gap["how"] == "손절 1100"                          # 선 아래로 열면 시가
    same = W.trade(LEADER + [_bar("1001", 10720, 10900, 10350, 10800), _bar("1530", 11000, 11000, 11000, 11000)],
                   10_000.0, 10_800.0, "10:00:30", O, C, cost)
    assert same["exit"] == 10400                                                     # 진입 봉에서 닿음 → 손절(보수적)
    tail = W.trade(LEADER + [_bar("1001", 10720, 10750, 10700, 10740), _bar("1519", 10900, 10900, 10900, 10900)],
                   10_000.0, 10_800.0, "10:00:30", O, C, cost)
    assert tail["how"] == "마감 봉 없음 → 1519 종가" and tail["exit"] == 10900
    broken = W.trade(LEADER + [_bar("1001", 10380, 10400, 10300, 10350)], 10_000.0, 10_800.0, "10:00:30", O, C, cost)
    assert broken["ret"] == 0.0 and "이미 깨짐" in broken["why"]
    late = W.trade(LEADER + [_bar("1525", 10720, 10750, 10700, 10740)], 10_000.0, 10_800.0, "15:20:10", O, C, cost)
    assert late["ret"] == 0.0 and "진입할 분봉 없음" in late["why"]
    t11 = W.trade(LEADER + [_bar("1001", 10720, 10750, 10700, 10740), _bar("1002", 10730, 10760, 10720, 10750),
                            _bar("1530", 11000, 11000, 11000, 11000)], 10_000.0, 10_800.0, "10:01:40", O, C, cost)
    assert t11["t_entry"] == "1002" and t11["entry"] == 10730                       # 다 받은 분의 다음 분


def _loader(extra=None, peer=PEER):
    bars = {"100010": LEADER + (extra or [_bar("1001", 10720, 10900, 10700, 10850), _bar("1530", 11000, 11000, 11000, 11000)]),
            "100040": peer}
    return lambda code: bars.get(code)


def test_decide_hold_peer_flow_and_unknowns():
    s, n = W.decide(_snap(), _loader(), True, O, C, B.SIDE_COST), W.decide(_snap(), _loader(), False, O, C, B.SIDE_COST)
    assert s["known"] and "entry" in s and s["code"] == "100010" and s["group"] == 3 and "기관 +15억" in s["flow"]
    assert n["ret"] == s["ret"] and n["flow"] == ""
    weak = _snap(inst={"ok": True, "by": {"100010": -300.0}})            # 기관 −3억 · 프로그램 +8억(거래대금 500억의 1.6%)
    assert "수급 약함" in W.decide(weak, _loader(), True, O, C, B.SIDE_COST)["why"]
    assert "entry" in W.decide(weak, _loader(), False, O, C, B.SIDE_COST)                    # N 은 수급을 안 본다
    big = _snap(inst={"ok": True, "by": {}}, prog={"100010": {"ok": True, "net_mil": 1_600.0}})  # 기관 없음 · 프로그램 3.2%
    assert "entry" in W.decide(big, _loader(), True, O, C, B.SIDE_COST)
    unk = W.decide(_snap(inst={"ok": False, "why": "x"}), _loader(), True, O, C, B.SIDE_COST)
    assert not unk["known"] and "모름" in unk["why"]                     # 조회 실패를 0 으로 믿지 않는다
    assert W.decide(_snap(inst={"ok": False}), _loader(), False, O, C, B.SIDE_COST)["known"]
    fade = _loader(peer=[_bar("0900", 50500, 51500, 50400, 51200), _bar("0959", 50500, 50600, 50400, 50500)])
    assert "대형주" in W.decide(_snap(), fade, True, O, C, B.SIDE_COST)["why"]            # 50500 < 선 50750
    gave = [_bar("0900", 10300, 10800, 10250, 10500), _bar("0959", 10350, 10380, 10300, 10350)]   # 10350 < 10400
    gb = W.decide(_snap(), lambda c: gave if c == "100010" else PEER, True, O, C, B.SIDE_COST)
    assert gb["known"] and "절반 못 지킴" in gb["why"]
    assert not W.decide(None, _loader(), True, O, C, B.SIDE_COST)["known"]
    assert not W.decide(_snap(status="partial"), _loader(), True, O, C, B.SIDE_COST)["known"]
    assert not W.decide(_snap(), lambda c: None, True, O, C, B.SIDE_COST)["known"]           # 분봉 없음 → 모름
    nopeer = W.decide(_snap(), lambda c: LEADER + [_bar("1530", 11000, 11000, 11000, 11000)] if c == "100010" else None,
                      True, O, C, B.SIDE_COST)
    assert not nopeer["known"] and "대형주" in nopeer["why"]


# ── 실제 경계: 스냅샷 수집기 → 파일 → 분봉 수집기 · 판단 ──────────────────────────────────────────
class FakeKiwoom:
    """kiwoom_read 와 같은 이름·모양(12-01 실조회 응답에서 딴 필드)."""

    def __init__(self, snap: dict, day: str = DAY, fail: set[str] = frozenset()):
        self.s, self.day, self.fail, self.calls = snap, day, set(fail), []

    def _r(self, name):
        self.calls.append(name)
        return KR.Result({}, "fail", f"{name} 실패") if name in self.fail else KR.Result({"return_code": 0}, "ok", "정상")

    async def minute_rows(self, code):
        r = self._r("minute")
        return ([{"cntr_tm": self.day.replace("-", "") + "100000", "cur_prc": "+1"}] if r.ok else []), r

    async def top_value_rows(self):
        r = self._r("top")
        rows = [{"stk_cd": x["code"], "now_rank": str(x["rank"]), "stk_nm": x["name"], "cur_prc": f"+{x['price']}",
                 "pred_pre": f"{x['price'] - x['base']:+}", "flu_rt": f"{x['chg']:+}", "trde_prica": str(x["value_mil"])}
                for x in self.s["top"]]
        return (rows if r.ok else []), r

    async def inst_intraday_rows(self):
        r = self._r("inst")
        return ([{"stk_cd": c, "netprps_amt": f"{v:+}"} for c, v in self.s["inst"]["by"].items()] if r.ok else []), r

    async def stock_list(self, market):
        r = self._r(f"list{market}")
        rows = [{"code": c, "name": c, "marketName": k, "listCount": "0000000010000000",
                 "lastPrice": f"{int(self.s['mcap_eok'][c] * 1e8 / 1e7):08d}"} for c, k in self.s["kind"].items()]
        return ((rows if market == "10" else []) + [{"code": "999990", "marketName": "거래소"}] if r.ok else []), r

    async def daily_bars(self, code, base_dt):
        r = self._r(f"daily{code}")
        rows = {d: {"close": c, "open": c, "high": c, "low": c} for d, c in self.s["closes"].get(code, [])}
        rows[self.day] = {"close": 1.0, "open": 1.0, "high": 1.0, "low": 1.0}   # 오늘 미완성 봉 — 상관에서 빠져야 한다
        return (rows if r.ok else {}), r

    async def program_rows(self, code, day):
        r = self._r(f"prog{code}")
        rows = [{"tm": "095900", "prm_netprps_amt": "+500"}, {"tm": "100020", "prm_netprps_amt": "+800"}]
        return (rows if r.ok else []), r


def _clock():
    return datetime(2026, 12, 2, 10, 0, 30)


def _take(tmp_path, fail=(), notes=None):
    notes = [] if notes is None else notes

    async def notify(m):
        notes.append(m)
    return asyncio.run(TS.run(datetime(2026, 12, 2, 10, 0, 0), wait=False, out_dir=tmp_path, notify=notify,
                              K=FakeKiwoom(_snap(), fail=set(fail)), clock=_clock)), notes


def test_snapshot_writer_collector_and_judge_reader(tmp_path):
    theme, md, cal = tmp_path / "theme", tmp_path / "minute", tmp_path / "cal.json"
    cal.write_text("[]", encoding="utf-8")
    snap, notes = _take(theme)
    assert snap["status"] == "ok" and notes == [] and snap["t_start"] == snap["t_done"] == "10:00:30"
    saved = json.loads((theme / f"{DAY}.json").read_text(encoding="utf-8"))
    assert saved["pick"]["leader"] == "100010" and saved["pick"]["peer"] == "100040"
    assert saved["prog"]["100010"] == {"ok": True, "net_mil": 800.0, "tm": "100020"}      # 가장 늦은 행
    assert saved["kind"]["069500"] == "ETF" and "069500" not in saved["closes"]          # 보통주만 일봉
    assert all(d < DAY for d, _ in saved["closes"]["100010"]) and len(saved["closes"]["100010"]) == W.CORR_DAYS + 1
    assert saved["mcap_eok"]["100040"] == 50_000.0
    assert CM.theme_codes(DAY, theme) == ["100010", "100040"] and CM.theme_codes("2026-12-03", theme) == []
    for code, bars in (("100010", LEADER + [_bar("1001", 10720, 10900, 10700, 10850),
                                            _bar("1530", 11000, 11000, 11000, 11000)]), ("100040", PEER)):
        CM.merge_save(code, DAY, bars, md)
    px = {W.BASE: {d: {"open": 1.0, "close": 1.0} for d in ("2026-12-01", DAY, "2026-12-03")}}
    r = W.run(px, "2026-12-03", True, theme_dir=theme, minute_dir=md, calendar=cal)
    assert [d for d, _ in r["curve"]] == ["2026-12-01", DAY] and r["missing"] == ["2026-12-03"]   # 스냅샷 없는 날 = 모름
    assert len(r["trades"]) == 1 and r["trades"][0]["code"] == "100010" and r["trades"][0]["how"] == "마감 동시호가"
    assert r["last"] == ("2026-12-03", {"known": False, "ret": 0.0, "why": "10시 스냅샷 없음"})
    assert W.verdict(r["curve"], r["trades"])["why"] == "기록 1/60영업일 · 완료 거래 1/20"
    n = W.run(px, DAY, False, theme_dir=theme, minute_dir=md, calendar=cal)
    assert n["curve"][-1][1] == r["curve"][-1][1]


def test_snapshot_failures_are_loud_and_unknown(tmp_path):
    hol = asyncio.run(TS.take(DAY, FakeKiwoom(_snap(), day="2026-12-01"), _clock))
    assert hol["status"] == "holiday" and TS.alert_text(hol) is None
    top, notes = _take(tmp_path / "a", fail={"top"})
    assert top["status"] == "fail" and len(notes) == 1 and "THEME-S·N 오늘 기록은 '모름'" in notes[0]
    part, notes = _take(tmp_path / "b", fail={"daily100020"})
    assert part["status"] == "partial" and "일봉 못 받음 1" in notes[0]
    inst, notes = _take(tmp_path / "c", fail={"inst"})
    assert inst["status"] == "ok" and not inst["inst"]["ok"] and "THEME-S 오늘 기록은 '모름'" in notes[0]
    prog, notes = _take(tmp_path / "d", fail={"prog100010"})
    assert prog["status"] == "ok" and not prog["prog"]["100010"]["ok"] and "프로그램 100010" in notes[0]
    lst, _ = _take(tmp_path / "e", fail={"list10"})
    assert lst["status"] == "fail"

    async def quiet(m):
        return None
    late = asyncio.run(TS.run(datetime(2026, 12, 2, 10, 30, 0), wait=True, out_dir=tmp_path / "f", notify=quiet,
                              K=FakeKiwoom(_snap()), calendar=_cal(tmp_path)))
    assert late["status"] == "late" and "30분 늦음" in late["why"]
    assert TS.target_time(DAY, _cal(tmp_path, [{"date": DAY, "open": "10:00", "close": "16:30"}])) == time(11, 0)


def _cal(tmp_path, items=()):
    p = tmp_path / "cal.json"
    p.write_text(json.dumps(list(items)), encoding="utf-8")
    return p


def test_missing_snapshot_file_is_alerted_by_league(tmp_path):
    """예약작업이 안 돌아 파일이 아예 없는 날 — 15:50 공격형 리그가 알린다(실패·늦음은 스냅샷이 그 시각에 알림)."""
    px = {W.BASE: {d: {"open": 1.0, "close": 1.0} for d in ("2026-12-01", DAY)}}
    r = W.run(px, DAY, True, theme_dir=tmp_path / "none", minute_dir=tmp_path, calendar=_cal(tmp_path))
    models = {W.NAME_S: {"today": r["last"][1]["why"]}}
    assert "파일 없음" in A.theme_alert(models, DAY) and r["missing"] == [DAY]
    assert A.theme_alert({W.NAME_S: {"today": "쏠림 없음(…)"}}, DAY) is None and A.theme_alert({}, DAY) is None


# ── 같은 날 비교(보고만, 12-17 — 유튜브 판정 lab_triple_ma 의 E2 셈) ─────────────────────────────
def _krx(code, close, chg):
    """거래소 [12001] 응답 한 행(krx_daily 수집기가 받는 모양)."""
    return {"ISU_SRT_CD": code, "ISU_ABBRV": code, "MKT_NM": "KOSDAQ", "SECT_TP_NM": "", "TDD_CLSPRC": f"{close:,.0f}",
            "FLUC_TP_CD": "1", "CMPPREVDD_PRC": f"{chg:,.0f}", "FLUC_RT": "1.00", "TDD_OPNPRC": f"{close:,.0f}",
            "TDD_HGPRC": f"{close:,.0f}", "TDD_LWPRC": f"{close:,.0f}", "ACC_TRDVOL": "1,000", "ACC_TRDVAL": "1,000",
            "MKTCAP": "1", "LIST_SHRS": "1"}


def test_vs_strong_other_strong_stocks_without_stop():
    snap, cost = _snap(), B.SIDE_COST
    snap["top"].append(_row("300010", "상한가근처", 99, 29.6, 1_000))                # 보통주지만 살 수 없던 것 — 뺀다
    snap["kind"]["300010"] = "코스닥"
    closes = {"100010": 11_000.0, "100020": 10_600.0, "100030": 10_000.0, "300010": 99_999.0}   # 200010 종가 없음 — 뺀다
    v = W.vs_strong(snap, "100010", closes, cost)
    fee = 2 * cost + W.SELL_TAX
    assert v["pick"] == pytest.approx(11_000 / 10_700 - 1 - fee)                     # 10시 가격 = base × (1 + 7%)
    assert v["n"] == 2 and v["twin"] == pytest.approx(((10_600 / 10_600 - 1) + (10_000 / 10_500 - 1)) / 2 - fee)
    assert W.vs_strong(snap, "100010", {}, cost) == {"pick": None, "twin": None, "n": 0}


def test_run_same_day_comparison_reads_krx_daily_files(tmp_path):
    """실제 경계: 스냅샷 수집기 · 분봉 수집기 · 거래소 수집기(krx_daily.backfill) 파일 → run → 리그 요약."""
    import krx_daily as KD
    theme, md, cal, krx = tmp_path / "theme", tmp_path / "minute", tmp_path / "cal.json", tmp_path / "krx"
    cal.write_text("[]", encoding="utf-8")
    _take(theme)
    for code, bars in (("100010", LEADER + [_bar("1001", 10720, 10900, 10700, 10850),
                                            _bar("1530", 11000, 11000, 11000, 11000)]), ("100040", PEER)):
        CM.merge_save(code, DAY, bars, md)
    px = {W.BASE: {d: {"open": 1.0, "close": 1.0} for d in ("2026-12-01", DAY)}}
    none = W.run(px, DAY, True, theme_dir=theme, minute_dir=md, calendar=cal, krx_dir=krx)      # 거래소 파일 아직 없음
    assert none["vs"] == [{"date": DAY, "code": "100010", "no_close": True, "pick": None, "twin": None, "n": 0}]
    assert A.vs_summary(none["vs"], A.VS_WHAT_THEME)["no_close"] == 1
    KD.backfill([DAY], lambda d: [_krx("100010", 11_000, 1_000), _krx("100020", 10_600, 600),
                                  _krx("100030", 10_500, 500), _krx("200010", 10_000, -450)], root=krx, sleep=lambda s: None)
    r = W.run(px, DAY, True, theme_dir=theme, minute_dir=md, calendar=cal, krx_dir=krx)
    assert r["curve"] == none["curve"] and r["trades"] == none["trades"]                 # 기록은 비교와 무관
    fee = 2 * W.CT.other_rate(DAY) + W.SELL_TAX
    row = r["vs"][0]
    assert row["no_close"] is False and row["n"] == 3 and row["pick"] == pytest.approx(11_000 / 10_700 - 1 - fee)
    assert row["twin"] == pytest.approx((0 + 0 + (10_000 / 10_450 - 1)) / 3 - fee)
    s = A.vs_summary(r["vs"], A.VS_WHAT_THEME)
    assert s["n"] == 1 and s["diff"] == pytest.approx(row["pick"] - row["twin"]) and s["no_close"] == 0


def test_verdict_after_enough_days_and_trades():
    curve = [("a", 100.0)] + [(f"d{k}", 100.0 + k) for k in range(60)]
    assert W.verdict(curve, [{"ret": 0.001}] * 20)["pass"]
    v = W.verdict(curve, [{"ret": -0.001}] * 20)
    assert v["judged"] and not v["pass"] and not v["checks"]["거래당>0"]
    assert not W.verdict(curve, [{"ret": 0.01}] * 19)["judged"]
