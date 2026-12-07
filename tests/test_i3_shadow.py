"""I3 도전자 리그(i3_shadow) — 챔피언 모델이 실전 판단과 같은지, 승격 규칙이 적힌 대로 판정하는지."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import i3_core as K  # noqa: E402
import i3_shadow as S  # noqa: E402

START, UPTO = "2024-09-02", "2026-08-24"     # 머니마켓(488770) 상장 뒤 — 실전 현금 자리 그대로


@pytest.fixture(scope="module")
def real():
    import strategy_lab as L
    cache = _ROOT / "docs_cache" / "lab"
    need = ("069500_2026-08-24.json", "IDX_KS11_2026-08-24.json", "488770_2026-10-21.json")
    if not all((cache / n).exists() for n in need):
        pytest.skip("검증 캐시 없음")
    k = L.load_bars("069500", "2014-01-01", "2026-08-24")
    ks = L.load_bars("^KS11", "1996-01-01", "2026-08-24")
    c = L.load_bars("488770", "2014-01-01", "2026-10-21")
    return k, ks, c, S.run_models(k, ks, c, START, 3_640_000.0, UPTO)


def test_champion_model_matches_live_decisions(real):
    """★ 챔피언 모델의 매매일·목표 비중 == 실전 판단 코드(i3_core) — 같은 자산 이력이면 같아야 한다.
    어긋나면 '모델 vs 실계좌'·'도전자 vs 챔피언' 비교가 전부 무의미해진다."""
    k, ks, _, res = real
    ch = res[S.CHAMPION]
    navs, prev, checked = [], None, 0
    for d, nav in ch["nav_hist"].items():
        if d >= UPTO:
            break
        navs.append(nav)
        eng = K.engine_state(k, ks, d)
        w, need, _ = K.decide(eng, navs, prev)
        assert need == (d in ch["trade_days"]), f"{d} 매매 여부 불일치"
        if need:
            assert w == pytest.approx(ch["w_hist"][d], abs=1e-6), f"{d} 비중 불일치"
            prev = w
        checked += 1
    assert checked > 400 and len(ch["trade_days"]) >= 10


def test_challenger_equals_champion_until_first_reentry(real):
    """R1 은 '손실 뒤 재진입'에서만 달라진다 — 그 전까지는 챔피언과 비중이 같아야 한다(다르면 구현 결함)."""
    k, ks, _, res = real
    flips = []
    prev_hold = None
    for d in sorted(res[S.CHAMPION]["w_hist"]):
        hold = K.engine_state(k, ks, d).holding
        if prev_hold is False and hold:
            flips.append(d)
        prev_hold = hold
    assert flips, "이 구간에 재진입이 없다 — 시험 구간을 바꿀 것"
    first = flips[0]
    for d, w in res[S.CHAMPION]["w_hist"].items():
        if d < first:
            assert res["R1"]["w_hist"][d] == pytest.approx(w)
    assert any(abs(res["R1"]["w_hist"][d] - res[S.CHAMPION]["w_hist"][d]) >= S.DIVERGE_PP
               for d in res[S.CHAMPION]["w_hist"] if d >= first)


def _curve(days, vals):
    return [(f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", v) for i, v in zip(range(days), vals)]


def _model(vals, ws):
    curve = _curve(len(vals), vals)
    return {"curve": curve, "w_hist": {d: w for (d, _), w in zip(curve, ws)}}


def test_promotion_rule_as_declared():
    """★ 일부러 깨뜨리기 — 조건 하나씩 빼면 승격되지 않는다."""
    n = S.PROMO_MIN_DAYS + 5
    champ = _model([100 + i * 0.01 for i in range(n)], [0.5] * n)
    good = _model([100 + i * 0.05 for i in range(n)], [1.0] * n)
    assert S.promotion(champ, good, "2026-01-01")["ok"]
    short = _model([100 + i * 0.05 for i in range(30)], [1.0] * 30)
    assert not S.promotion(champ, short, "2026-01-01")["ok"]                          # 기록 부족
    same = _model([100 + i * 0.05 for i in range(n)], [0.5] * n)
    assert not S.promotion(champ, same, "2026-01-01")["ok"]                           # 다르게 행동한 날 부족
    small = _model([100 + i * 0.0105 for i in range(n)], [1.0] * n)
    assert not S.promotion(champ, small, "2026-01-01")["ok"]                          # 수익 차 부족
    crash = _model([100 + i * 0.05 if i < n - 10 else 75 + i * 0.05 for i in range(n)], [1.0] * n)
    assert not S.promotion(champ, crash, "2026-01-01")["ok"]                          # MDD 초과


def _curve_from(start_idx, vals):
    return [(f"2027-{1 + (start_idx + i) // 28:02d}-{1 + (start_idx + i) % 28:02d}", v) for i, v in enumerate(vals)]


def _res(vals, w=None):
    c = _curve_from(0, vals)
    return {"curve": c, "w_hist": {d: (w if w is not None else 1.0) for d, _ in c}}


def _m(name, reg="2027-01-01"):
    return S.Member(name, "시험", reg, "시험", "", (), lambda *a: {})


def test_relegation_rules_as_declared():
    """★ 일부러 깨뜨리기 — 위험(MDD>25%)은 언제든, 부진(−10%p)은 월간 점검 + 60일 뒤에만."""
    champ = _res([100 + i * 0.01 for i in range(80)])
    crash = _res([100.0] * 10 + [70.0] * 70)                      # MDD 30%
    assert "위험" in S.relegation(champ, crash, "2027-01-01", review=False)
    lag = _res([100 - i * 0.2 for i in range(80)])                # 약 −16%, MDD 16% (위험 아님)
    assert S.relegation(champ, lag, "2027-01-01", review=False) is None           # 월간 점검 아님
    assert "부진" in S.relegation(champ, lag, "2027-01-01", review=True)
    short = _res([100 - i * 0.2 for i in range(40)])
    assert S.relegation(champ, short, "2027-01-01", review=True) is None          # 60일 전
    ok = _res([100 + i * 0.02 for i in range(80)])
    assert S.relegation(champ, ok, "2027-01-01", review=True) is None


def test_duplicates_are_only_suspected_never_retired():
    """중복은 알림만 — 재진입 때만 다른 R1·R6 가 차이가 드러나기 전에 잘리면 안 된다."""
    same = [100 + (i % 3) for i in range(80)]
    res = {"I3": _res(same), "R6": _res(same), "B": _res([100 + (i % 5) * 0.7 for i in range(80)])}
    members = (_m("I3"), _m("R6"), _m("B"))
    st, msgs = S.govern({}, res, members, "2027-03-25", [])
    assert "R6" not in st["retired"] and any("중복 의심" in t and "R6" in t for t, _ in msgs)
    assert st["reviews"]["2027-03"]["duplicate_suspects"][0][:2] == ["R6", "I3"]


def test_operator_retired_enter_league_status_once_and_stop_running():
    """★ 12-03 운용자 결정 탈락 4명 — 결정일 이후 첫 실행에 league_status.retired 로(알림 1번), 다음 날은 조용히,
    결정일 전 날짜엔 넣지 않는다. 넣은 뒤 govern 은 그들을 다시 다루지 않고, main_async 는 돌리지 않는다."""
    assert set(S.OPERATOR_RETIRED) == {"X10a", "R6", "V7a", "R1"}
    assert S.CHAMPION not in S.OPERATOR_RETIRED and {"I1a", "T6c"} & set(S.OPERATOR_RETIRED) == set()   # 짝의 남는 쪽
    assert all(name in {m.name for m in S.MEMBERS} for name in S.OPERATOR_RETIRED)                     # 정의는 남긴다(기록 해석)
    old = {"retired": {}, "errors": {"R1": 0}, "last_review": "2026-12-01"}
    st, msgs = S.apply_operator_retired(old, "2026-12-04")
    assert set(st["retired"]) == set(S.OPERATOR_RETIRED) and len(msgs) == 4 and all("🚪" in t and not c for t, c in msgs)
    assert st["retired"]["R1"]["decided"] == "2026-12-03" and "I1a" in st["retired"]["R1"]["reason"]
    assert old["retired"] == {}                                                       # 입력은 건드리지 않는다
    assert S.apply_operator_retired(st, "2026-12-05") == (st, [])
    assert S.apply_operator_retired({}, "2026-12-02") == ({"retired": {}}, [])
    same = [100 + (i % 3) for i in range(80)]                                        # 남은 멤버와 똑같이 움직여도
    res = {"I3": _res(same), "B": _res(same)}
    members = (_m("I3"), _m("R6"), _m("B"))
    st2, msgs2 = S.govern(st, res, members, "2027-03-02", [])
    assert st2["retired"]["R6"] == st["retired"]["R6"] and st2["reviews"]["2027-03"]["active"] == 2
    assert not any("R6" in t for t, _ in msgs2)


def test_promotion_needs_two_consecutive_monthly_reviews():
    n = S.PROMO_MIN_DAYS + 5
    champ = {"curve": _curve_from(0, [100 + i * 0.01 for i in range(n)]), "w_hist": {}}
    champ["w_hist"] = {d: 0.5 for d, _ in champ["curve"]}
    good = {"curve": _curve_from(0, [100 + i * 0.05 for i in range(n)]), "w_hist": {d: 1.0 for d, _ in champ["curve"]}}
    members = (_m("I3"), _m("X"))
    st, msgs = S.govern({}, {"I3": champ, "X": good}, members, "2027-06-01", [])
    assert st["promo_streak"]["X"] == 1 and not any("승격 후보" in t for t, _ in msgs)
    st, msgs = S.govern(st, {"I3": champ, "X": good}, members, "2027-06-15", [])          # 같은 달 — 점검 아님
    assert st["promo_streak"]["X"] == 1
    st, msgs = S.govern(st, {"I3": champ, "X": good}, members, "2027-07-01", [])
    assert any("승격 후보" in t and c for t, c in msgs)                                   # critical


def test_down_runs_retire_and_champion_alert():
    members = (_m("I3"), _m("X"))
    st = {}
    for i in range(S.DOWN_RUNS):
        st, msgs = S.govern(st, {"I3": _res([100, 101]), "X": {"error": "데이터 없음"}}, members,
                            f"2027-01-{10 + i:02d}", [])
    assert "운용 불가" in st["retired"]["X"]["reason"]
    navs = [["2027-01-02", 100.0], ["2027-02-02", 120.0], ["2027-03-02", 95.0]]           # 낙폭 20.8%
    _, msgs = S.govern({}, {"I3": _res([100, 101])}, (members[0],), "2027-03-02", navs)
    assert any("챔피언 긴급 점검" in t and c for t, c in msgs)


def test_registry_respects_capacity_and_monthly_intake():
    """정원·월 신규 상한. 상한 밖 멤버는 INTAKE_EXCEPTIONS 에 운용자 예외로 적힌 것만(조용히 넘치지 않게)."""
    from collections import Counter
    assert len(S.MEMBERS) <= S.CAPACITY
    names = {m.name for m in S.MEMBERS}
    assert set(S.INTAKE_EXCEPTIONS) <= names and all("운용자 예외" in v for v in S.INTAKE_EXCEPTIONS.values())
    by_month = Counter(m.registered[:7] for m in S.MEMBERS
                       if m.registered != S.FOUNDING_DATE and m.name not in S.INTAKE_EXCEPTIONS)
    assert all(n <= S.MAX_NEW_PER_MONTH for n in by_month.values()), by_month


def test_history_is_one_row_per_day(tmp_path):
    p = tmp_path / "h.csv"
    S.append_history({"date": "2026-10-22", "i3_nav": 1}, p)
    S.append_history({"date": "2026-10-22", "i3_nav": 2}, p)
    S.append_history({"date": "2026-10-21", "i3_nav": 3}, p)
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    assert [r["date"] for r in rows] == ["2026-10-21", "2026-10-22"] and rows[1]["i3_nav"] == "2"


@pytest.fixture(scope="module")
def league_data():
    import strategy_lab as L
    cache = _ROOT / "docs_cache" / "lab"
    codes = {"069500": "2026-08-24", "133690": "2026-08-24", "114260": "2026-08-24", "148070": "2026-08-24",
             "132030": "2026-08-24", "138230": "2026-08-24", "488770": "2026-10-21"}
    if not all((cache / f"{c}_{e}.json").exists() for c, e in codes.items()) or \
            not (cache / "IDX_KS11_2026-08-24.json").exists():
        pytest.skip("검증 캐시 없음")
    data = {c: L.load_bars(c, "2010-01-01", e) for c, e in codes.items()}
    data[S.KOSPI] = L.load_bars("^KS11", "1996-01-01", "2026-08-24")
    if not (cache / "ohlc_069500_2026-10-21.json").exists():
        pytest.skip("OHLC 캐시 없음")
    import lab_classics as C
    data["ohlc:069500"] = C.load_ohlc("069500", "2010-01-01", "2026-10-21")
    # 고정 기준일(HOLDOUT 끝 이하) 캐시만 쓴다 — 날짜별 캐시(11-18 등)는 리그가 매일 받으며 prune_live_cache 가 지운다(11-19 발견).
    # 시작일 = 캐시 첫날(상장일) — 더 이르면 meta 없는 옛 캐시라 네트워크로 앞쪽을 다시 받는다.
    if not (cache / "223190_2026-10-21.json").exists():
        pytest.skip("223190 고정 캐시 없음(「가치저변동」)")
    data["223190"] = {d: b for d, b in L.load_bars("223190", "2015-06-26", "2026-10-21").items() if d <= "2026-08-24"}
    # M11a(11-23) — 미국 S&P500(H). lab_gen11 측정 때 받은 고정 기준일 캐시(2014-01-01~2026-10-21)
    data["219480"] = {d: b for d, b in L.load_bars("219480", "2014-01-01", "2026-10-21").items() if d <= "2026-08-24"}
    return data


def test_audit_catches_source_mismatch():
    """★ 일부러 깨뜨리기 — 키움 원자료가 장기 이력과 1% 어긋나면 잡아낸다(한도 0.5%)."""
    hist = {f"2026-10-{d:02d}": {"open": 100.0, "close": 100.0} for d in range(1, 21)}
    same = {k: dict(v) for k, v in hist.items()}
    off = {k: {"open": 101.0, "close": 101.0} for k in hist}
    assert S.audit_sources(hist, same, "2026-10-30") == 0.0
    gap = S.audit_sources(hist, off, "2026-10-30")
    assert gap == pytest.approx(0.01) and gap > S.AUDIT_TOL
    assert S.audit_sources(hist, {k: hist[k] for k in list(hist)[:3]}, "2026-10-30") is None
    assert S.audit_sources(hist, {}, "2026-10-30") is None                       # 11-09: 키움 응답이 비었다
    # ★ 대조를 못 한 것은 통과가 아니다 — None 인 출처는 따로 모아 critical 로 알린다
    assert S.audit_gaps({"069500": None, "^KS11": 0.0, "488770": None}) == ["069500", "488770"]
    assert S.audit_gaps({"069500": 0.001}) == []


def test_every_member_starts_from_the_same_line(league_data):
    """★ 공정한 경쟁 — 모든 멤버가 실전 시작일에 같은 자산으로 출발하고, 비중은 0~100% 안이다(실데이터)."""
    eq = 3_640_000.0
    members = tuple(m for m in S.MEMBERS if m.name not in ("추세추종", "저베타", "퀄리티", S.MIX))   # 종목형은 별도 시험
    #                                                                       MIX-F 는 혼자 돌지 않는다(test_lab_mix)
    res = S.run_league(league_data, START, eq, UPTO, members)
    for m in members:
        r = res[m.name]
        assert "error" not in r, f"{m.name}: {r.get('error')}"
        assert r["curve"][0] == (START, round(eq)), f"{m.name} 출발선이 다르다"
        assert all(v > 0 for _, v in r["curve"]) and len(r["curve"]) > 400
        assert all(-1e-9 <= w <= 1 + 1e-9 for w in r["w_hist"].values()), f"{m.name} 비중 범위"
    assert res["I3"]["curve"] == S.run_models(league_data["069500"], league_data[S.KOSPI], league_data["488770"],
                                              START, eq, UPTO)["I3"]["curve"]


def test_r6_member_is_the_declared_design_and_marked_as_exception(league_data):
    """R6 는 lab_challengers 선언(a580dbe)의 설계 그대로이고, 입장이 규칙 밖 결정임이 기록돼 있어야 한다."""
    import lab_challengers as CH
    r6 = next(m for m in S.MEMBERS if m.name == "R6")
    assert CH.SPECS["R6"] == {"reset": "once", "reset_trend_ma": 250, "reset_trend_lag": 20}
    assert "예외" in r6.admitted and "규칙 밖" in r6.admitted
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (S.MEMBERS[0], r6))
    i3, x = res["I3"]["w_hist"], res["R6"]["w_hist"]
    assert x[START] == pytest.approx(i3[START])            # 출발일 판단은 같다(리셋은 재진입 때만)


def test_d5a_member_is_the_declared_design_and_marked_as_exception(league_data):
    """D5a 는 lab_gen5 선언(c9f5dfd)의 결합 그대로 — KODEX200 비중은 **매일 챔피언 I3 와 같고**(같은 계좌 자산 경로를 주면),
    남는 돈만 방어 자산·현금 자리로 간다. 연구 현금(153130)이 리그로 새면 안 되고, 입장이 규칙 밖 결정임이 기록돼 있어야 한다."""
    import lab_gen5 as G5
    d5a = next(m for m in S.MEMBERS if m.name == "D5a")
    assert S._DEF3 == G5.DEF3 and "예외" in d5a.admitted and "규칙 밖" in d5a.admitted
    dates = S._calendar(league_data, UPTO)
    _, i3, _ = S._b_i3("I3")(league_data, dates)
    codes, t, needs_nav = S._b_d5a(league_data, dates)
    assert needs_nav and set(codes) == {K.BASE, K.CASH, *G5.DEF3}
    k = league_data[K.BASE]
    w_i3, checked, held_def, partial = None, 0, 0, 0
    for i, d in enumerate(dates):
        nav = 3_640_000.0 * k[d]["close"] / k[dates[0]]["close"]      # 둘 다 같은 경로 — 낙폭 예산이 실제로 깎이는 구간 포함
        a, b = i3(i, d, nav), t(i, d, nav)
        if a is not None:
            w_i3 = a.get(K.BASE, 0.0)
        if b is None:
            continue
        assert b.get(K.BASE, 0.0) == pytest.approx(w_i3), d
        assert set(b) <= set(codes) and "153130" not in b, d
        assert sum(b.values()) == pytest.approx(1.0) and all(w >= -1e-12 for w in b.values()), d
        checked += 1
        held_def += any(b.get(x, 0) > 0 for x in G5.DEF3)
        partial += 0 < w_i3 < 1
    assert checked > 50 and held_def > 0 and partial > 0, (checked, held_def, partial)


def test_t6c_member_is_the_declared_gen6_design(league_data):
    """T6c 는 lab_gen6 선언(1406001)의 설계 그대로 — 같은 i3x 에 선언한 배수만 얹는다. 등록일은 선언(11-02)이 아니라
    운용자 예외로 10-26 — 그 사실이 INTAKE_EXCEPTIONS 와 admitted 에 남아 있어야 한다.
    배수만 다르므로 엔진이 빠져 있는 날(비중 0)은 챔피언과 같아야 한다."""
    import lab_gen6 as G6
    t6c = next(m for m in S.MEMBERS if m.name == "T6c")
    assert G6.REGISTER_ON == "2026-11-02" and t6c.registered == "2026-10-26"
    assert "T6c" in S.INTAKE_EXCEPTIONS and "운용자 예외" in t6c.admitted
    assert G6.SPECS6["T6c"] == {"reset": "none", "m_up": 8, "m_down": 4, "m_trend_ma": 250, "m_trend_lag": 20}
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (S.MEMBERS[0], t6c))
    i3, x = res["I3"]["w_hist"], res["T6c"]["w_hist"]
    assert set(i3) == set(x) and all((i3[d] == 0) == (x[d] == 0) for d in i3)
    assert any(abs(i3[d] - x[d]) > 0.05 for d in i3)              # 그리고 실제로 다르게 행동한 날이 있다


def test_v7a_member_is_the_declared_gen7_design(league_data):
    """V7a 는 lab_gen7 선언(ef2d207) 그대로 — T6c 에 브레이크만 얹는다. 등록일은 선언한 11월 첫 영업일.
    배수만 다르므로 엔진이 빠져 있는 날은 챔피언과 같고, T6c 와 실제로 다르게 행동한 날이 있어야 한다."""
    import lab_gen6 as G6
    import lab_gen7 as G7
    v7a = next(m for m in S.MEMBERS if m.name == "V7a")
    assert v7a.registered == G7.REGISTER_ON == "2026-11-02"
    assert G7.SPECS7["V7a"] == {**G6.SPECS6["T6c"], "vol_short": 20, "vol_long": 252, "m_min": 2}
    t6c = next(m for m in S.MEMBERS if m.name == "T6c")
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (S.MEMBERS[0], t6c, v7a))
    i3, t6, x = res["I3"]["w_hist"], res["T6c"]["w_hist"], res["V7a"]["w_hist"]
    assert all((i3[d] == 0) == (x[d] == 0) for d in i3)
    assert any(abs(t6[d] - x[d]) > 0.05 for d in t6)


def test_value_member_is_the_declared_design(league_data):
    """「가치저변동」은 lab_value_etf 선언(525b308) 그대로 — I3 엔진을 223190 자기 가격으로, 등록일 11-20, 월 상한 안(예외 아님).
    엔진이 ETF 가격을 보므로 챔피언과 실제로 다르게 행동한 날이 있어야 한다(그래야 승격 조건 '다르게 행동 20일'을 잴 수 있다)."""
    import lab_value_etf as VE
    m = next(x for x in S.MEMBERS if x.name == VE.NAME)
    assert (m.family, m.registered) == (VE.FAMILY, VE.REGISTER_ON) and m.name not in S.INTAKE_EXCEPTIONS
    assert set(m.codes) == {VE.ETF, K.CASH, S.KOSPI} and "525b308" in m.admitted and "fb77fa5" in m.admitted
    dates = S._calendar(league_data, UPTO)
    codes, t, needs_nav = S._b_value(league_data, dates)
    _, ref, _ = VE.build(league_data, dates)
    assert codes == (VE.ETF, K.CASH) and needs_nav
    for i, d in enumerate(dates[:400]):
        assert t(i, d, 3_640_000.0) == ref(i, d, 3_640_000.0), d          # 다시 구현하지 않았다
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (S.MEMBERS[0], m))
    i3, x = res["I3"]["w_hist"], res[VE.NAME]["w_hist"]
    assert res[VE.NAME]["curve"][0] == (START, 3_640_000)
    assert sum(1 for d in i3 if abs(i3[d] - x.get(d, 0.0)) >= S.DIVERGE_PP) >= S.PROMO_MIN_DIVERGE_DAYS


def test_x10a_member_runs_the_declared_design(league_data):
    """「X10a」(lab_gen10, ㉕) — 리그 실행기(std_run → shadow_target → simulate)를 그대로 지나고 같은 출발선.
    빌더는 선언 함수를 그대로 부른다(다시 구현하지 않았다). 엔진이 빠진 날은 챔피언과 같다(이탈폭만 다르다)."""
    import lab_gen10 as G10
    m = next(x for x in S.MEMBERS if x.name == G10.NAME)
    dates = S._calendar(league_data, UPTO)
    _, t, needs_nav = S._b_x10a(league_data, dates)
    _, ref, _ = G10.build(league_data, dates)
    assert needs_nav
    for i, d in enumerate(dates[:400]):
        assert t(i, d, 3_640_000.0) == ref(i, d, 3_640_000.0), d
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (S.MEMBERS[0], m))
    assert "error" not in res[G10.NAME] and res[G10.NAME]["curve"][0] == (START, 3_640_000)
    assert set(res[G10.NAME]["w_hist"]) == set(res["I3"]["w_hist"])


def test_factor_members_start_from_the_same_line(league_data, monkeypatch):
    """종목형 팩터 멤버(저베타·퀄리티) — 대형주 데이터는 합성으로 바꿔 끼워 배선만 시험: 같은 출발선, 월말에만 매매,
    주식 비중 0~100%, 매도세 있는 자산으로 취급."""
    import backtest_trend_portfolio as P
    days = sorted(d for d in league_data["069500"] if "2023-01-01" <= d <= UPTO)
    synth = {f"S{i:02d}": {d: {"open": 1000 + i + k * (0.1 + i / 100), "close": 1000 + i + k * (0.1 + i / 100)}
                           for k, d in enumerate(days)} for i in range(25)}
    # 12-07: 전엔 옛 이름 `_load` 를 바꿔 끼워 실제로는 FDR 실데이터로 돌았다(리그는 load_ohlcv 를 부른다)
    monkeypatch.setattr(P, "load_ohlcv", lambda *a, **k: (days, synth, {}, {}))
    monkeypatch.setattr(P, "dated_schedule", lambda top_n, since: [("2000-01-01", list(synth))])
    import lab_factors as F
    monkeypatch.setattr(F, "load_fund", lambda: {c: {"2022": {"avail": "2023-03-01", "equity": 100 + i,
                                                              "net_income": 10 + i, "assets": 300, "op_income": 12 + i,
                                                              "liabilities": 100 - i}} for i, c in enumerate(synth)})
    eq = 3_640_000.0
    res = S.run_league(league_data, START, eq, UPTO, tuple(m for m in S.MEMBERS if m.name in ("저베타", "퀄리티")))
    for name in ("저베타", "퀄리티"):
        r = res[name]
        assert "error" not in r, r.get("error")
        assert r["curve"][0] == (START, round(eq)) and all(0 <= w <= 1 + 1e-9 for w in r["w_hist"].values())
        assert r["trade_days"] and all(d == START or d in S.month_ends_live(sorted(league_data["069500"]))
                                       for d in r["trade_days"])


def test_factor_members_stop_where_stock_data_ends(league_data, monkeypatch):
    """★ 10-23 결함 — 종목 시세가 KODEX 달력보다 하루 늦으면 그 날까지만 돈다(기준일 = 시세 마지막 날).
    전엔 오늘 칸을 가격 없이 채워 수익 0·기준일 '오늘'로 보였다. 시세가 출발일 이전에 끝나면 출발선 한 점만."""
    import backtest_trend_portfolio as P
    import lab_factors as F
    days = sorted(d for d in league_data["069500"] if "2023-01-01" <= d <= UPTO)
    synth = {f"S{i:02d}": {d: {"open": 1000 + i + k * (0.1 + i / 100), "close": 1000 + i + k * (0.1 + i / 100)}
                           for k, d in enumerate(days[:-1])} for i in range(25)}          # 마지막 날 시세 없음
    monkeypatch.setattr(P, "load_ohlcv", lambda *a, **k: (days[:-1], synth, {}, {}))
    monkeypatch.setattr(P, "dated_schedule", lambda top_n, since: [("2000-01-01", list(synth))])
    monkeypatch.setattr(F, "load_fund", lambda: {c: {"2022": {"avail": "2023-03-01", "equity": 100 + i,
                                                              "net_income": 10 + i, "assets": 300, "op_income": 12 + i,
                                                              "liabilities": 100 - i}} for i, c in enumerate(synth)})
    members = tuple(m for m in S.MEMBERS if m.name in ("저베타", "퀄리티"))
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, members)
    for name in ("저베타", "퀄리티"):
        assert res[name]["curve"][-1][0] == days[-2], name                    # 오늘(UPTO)이 아니라 시세 마지막 날
    late = S.run_league(league_data, UPTO, 3_640_000.0, UPTO, members)        # 출발일(오늘)에 시세가 아직 없다
    for name in ("저베타", "퀄리티"):
        assert late[name]["curve"] == [(UPTO, 3_640_000)], name                # 출발선 한 점 — 오류 아님


def test_one_failing_member_does_not_stop_the_league(league_data):
    def boom(*a):
        raise RuntimeError("데이터 없음")
    bad = S.Member("고장", "시험", "2026-10-22", "시험", "", ("069500",), boom)
    res = S.run_league(league_data, START, 3_640_000.0, UPTO, (bad, S.MEMBERS[0]))
    assert "error" in res["고장"] and "curve" in res["I3"]


def test_cash_fill_and_remap():
    t = S.cash_fill(lambda i, d: {"069500": 0.6})
    assert t(0, "d") == {"069500": 0.6, S.K.CASH: pytest.approx(0.4)}
    assert S.cash_fill(lambda i, d: None)(0, "d") is None
    r = S.remap(lambda i, d: {"153130": 0.3, "069500": 0.7}, {"153130": S.K.CASH})
    assert r(0, "d") == {S.K.CASH: 0.3, "069500": 0.7}


def test_summary_line_ranks_members():
    rec = {"asof": "2026-10-23", "start": "2026-10-22", "live": {"ret": 0.1},
           "models": {"I3": {"ret": 0.1}, "R1": {"ret": 0.5}, "고장": {"error": "x"}}}
    line = S.summary_line(rec)
    assert line.index("R1") < line.index("👑I3") and "오류 고장" in line


def test_weekly_table_marks_members_whose_data_lags():
    """주간표 — 데이터가 하루 늦은 멤버(종목형)는 '(MM-DD 기준)' 을 단다. 표시가 없으면 0% 가 '오늘 0%' 로 읽힌다."""
    rec = {"asof": "2026-10-23", "start": "2026-10-22", "live": {"ret": -0.03},
           "models": {"I3": {"ret": -0.11, "mdd": 0.1, "w": 0.0, "asof": "2026-10-23"},
                      "추세추종": {"ret": 0.0, "mdd": 0.0, "w": None, "asof": "2026-10-22"}}}
    lines = S.weekly_table(rec).splitlines()
    assert any("추세추종 +0.00% (10-22 기준)" in ln for ln in lines)
    assert not any("I3" in ln and "기준)" in ln for ln in lines)


def test_decide_task_runs_league_after_decide_and_keeps_its_exit_code():
    """리그는 판단 뒤에 돌고, 작업 결과 코드는 판단의 것이어야 한다(리그 실패가 판단 실패로 보이면 안 된다)."""
    txt = (_ROOT / "scripts" / "i3_decide.cmd").read_text(encoding="utf-8")
    i_decide, i_rc, i_shadow = txt.index("--phase decide"), txt.index("set RC=%ERRORLEVEL%"), txt.index("i3_shadow.py")
    assert i_decide < i_rc < i_shadow and txt.rstrip().endswith("exit /b %RC%")
