"""주문 경로 점검(order_probe, 12-10 운용자 허락) — 체결 안 될 지정가 1주를 내고 바로 취소, 사유 원문을 남긴다.
가짜 계좌는 MCP 응답 모양(키움 거부 = success:true + return_code + return_msg)과 ka10075 응답 모양(`oso` 행)을 만들어
실제 해석 함수(`i3_live.order_status`·`order_reason`·`order_probe.parse_outstanding`)를 지난다."""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import order_probe as P  # noqa: E402

NOW = datetime(2026, 12, 11, 10, 30)           # 금요일 10:30(실제 점검 시각 · 12-11 부터 시간대 10:15~14:30)
PX = {"114800": 1_232.0, "102110": 83_535.0}
REJ = "[2000](800033:테스트 거부 사유)"
SIGNUP = "[2000](509247:파생상품 ETF 거래신청 등록 후 주문이 가능합니다.)"
HTTP502 = ("주문 응답 불명(HTTP 502 — 재전송 안 함): <html>\r\n<head><title>502 Bad Gateway</title></head>\r\n<body bgcolor=\"white\">\r\n"
           "<center><h1>502 Bad Gateway</h1></center>\r\n</body>\r\n</html>\r\n")


class Acct:
    """주문을 받아 미체결에 두는 계좌. mode[code] = ok | reject | unknown(접수는 됐는데 응답 불명) | unknown_lost(접수 안 됨)."""

    def __init__(self, mode=None, hold=None, cancel_fails=False, outstanding_broken=False):
        self.mode = dict(mode or {})
        self.hold = dict(hold or {})
        self.oso: dict[str, list[dict]] = {}
        self.placed, self.cancelled = [], []
        self.cancel_fails, self.outstanding_broken = cancel_fails, outstanding_broken
        self.n = 0

    # broker
    async def price(self, code):
        return PX.get(code)

    async def holdings(self):
        return [{"symbol": c, "qty": q, "cur": 0, "name": c, "avg": 0} for c, q in self.hold.items() if q > 0]

    async def place(self, side, code, qty, price=None):
        self.placed.append((side, code, qty, price))
        m = self.mode.get(code, "ok")
        if m == "reject":
            return {"success": True, "data": {"return_code": 20, "return_msg": REJ}}
        if m == "signup":                                          # 12-11 10:30 실응답 그대로(인버스)
            return {"success": True, "query": f"매수 주문: {code} 1주", "domain": "trading",
                    "data": {"return_msg": SIGNUP, "return_code": 20}}
        if m == "http502":                                         # 12-11 10:30 실응답 그대로(TIGER 200) — 접수 안 됨
            return {"success": False, "query": f"매수 주문: {code} 1주", "error": HTTP502,
                    "func_name": "call_api_with_response", "domain": "trading"}
        if m == "unknown_lost":
            return {"success": False, "unknown": True, "error": "주문 응답 불명: TimeoutError"}
        self.n += 1
        no = f"{self.n:07d}"
        self.oso.setdefault(code, []).append({"stk_cd": f"A{code}", "ord_no": no, "oso_qty": f"{qty:010d}"})
        if m == "unknown":
            return {"success": False, "unknown": True, "error": "주문 응답 불명: TimeoutError"}
        return {"success": True, "data": {"return_code": 0, "ord_no": no}}

    # MCP cancel · ka10075 · kt00007
    async def cancel(self, no, code, qty):
        self.cancelled.append((no, code, qty))
        if self.cancel_fails:
            return {"success": True, "data": {"return_code": 20, "return_msg": "[2000](취소 거부)"}}
        self.oso[code] = [r for r in self.oso.get(code, []) if r["ord_no"] != no]
        return {"success": True, "data": {"return_code": 0, "ord_no": "9" + no[1:]}}

    async def outstanding(self, code):
        if self.outstanding_broken:
            return P.parse_outstanding({"return_code": 0, "oso": [{"ord_no": "1"}]}, code)   # 종목코드 칸 없음 → 모름
        return P.parse_outstanding({"return_code": 0, "return_msg": "조회가 완료되었습니다.",
                                    "oso": [r for rows in self.oso.values() for r in rows]}, code)

    async def orders(self, day):
        return [{"ord_no": r["ord_no"], "stk_cd": r["stk_cd"]} for rows in self.oso.values() for r in rows]


class Notes:
    def __init__(self):
        self.msgs = []

    async def __call__(self, msg, critical=False):
        self.msgs.append((critical, msg))


async def _nosleep(_s):
    return None


def go(a, tmp_path, now=NOW, **kw):
    notes = Notes()
    r = asyncio.run(P.run_probe(a, a.cancel, a.outstanding, a.orders, notes, now, out_dir=tmp_path, sleep=_nosleep, **kw))
    return r, notes


def test_probe_price_is_far_below_and_on_tick():
    assert P.probe_price(1_232.0) == 1_108                      # 1원 호가
    assert P.probe_price(83_535.0) == 75_180                    # 5원 호가, 내림
    assert P.probe_price(2_100.0) == 1_890                      # 깎은 값이 2,000 미만이면 1원 호가


def test_accepted_is_cancelled_and_verified_once(tmp_path):
    a = Acct()
    r, notes = go(a, tmp_path)
    assert a.placed == [("buy", "114800", 1, 1_108)]           # 인버스 하나만 — 받아졌으니 TIGER 200 은 안 낸다
    assert a.cancelled == [("0000001", "114800", 1)]
    p = r["probes"][0]
    assert p["status"] == "ok" and p["clean"] is True and p["reason"] == ""
    crit, msg = notes.msgs[-1]
    assert not crit and "받아짐" in msg and "취소 확인" in msg and "장중 매수는 받아진다" in msg
    saved = json.loads((tmp_path / "2026-12-11.json").read_text(encoding="utf-8"))
    assert saved["probes"][0]["ord_no"] == "0000001"
    r2, _ = go(a, tmp_path)                                      # 하루 한 번
    assert "skip" in r2 and len(a.placed) == 1


def test_inverse_rejected_then_tiger_compares_and_reason_is_kept(tmp_path):
    a = Acct(mode={"114800": "reject"})
    r, notes = go(a, tmp_path)
    assert [x[1] for x in a.placed] == ["114800", "102110"]
    assert r["probes"][0]["reason"] == f"[20] {REJ}" and r["probes"][1]["clean"] is True
    crit, msg = notes.msgs[-1]
    assert crit and REJ in msg and "인버스만 막혀" in msg


def test_both_rejected_points_at_account_or_path(tmp_path):
    a = Acct(mode={"114800": "reject", "102110": "reject"})
    r, notes = go(a, tmp_path)
    assert not a.cancelled and "TIGER 200 도 거부" in notes.msgs[-1][1] and notes.msgs[-1][0]


def test_12_11_signup_then_502_is_not_called_rejected(tmp_path):
    """★ 12-11 10:30 실제 — 인버스 509247(거래신청 없음) · TIGER 200 HTTP 502(불명). 옛 판정은 「TIGER 200 도 거부 —
    계좌·주문 경로 문제」라고 알렸다. 불명은 거부가 아니고, 509247 은 거래신청을 가리킨다. 502 HTML 원문은 알림에서 줄인다."""
    a = Acct(mode={"114800": "signup", "102110": "http502"})
    r, notes = go(a, tmp_path)
    assert [p["status"] for p in r["probes"]] == ["rejected", "unknown"]
    assert r["probes"][1]["clean"] is True and not a.cancelled
    crit, msg = notes.msgs[-1]
    assert crit and "TIGER 200 도 거부" not in msg and "계좌·주문 경로 문제" not in msg
    assert "거래신청" in msg and "[0723]" in msg and "TIGER 200 응답 불명 — 이 종목은 판정 못 함" in msg
    assert "<html>" not in msg and "502 Bad Gateway" in msg                   # 줄였지만 무엇인지는 보인다
    saved = json.loads((tmp_path / "2026-12-11.json").read_text(encoding="utf-8"))
    assert "<html>" in saved["probes"][1]["reason"]                           # 결과 파일엔 원문


def test_each_with_tag_probes_both_once_more_the_same_day(tmp_path):
    """거래신청 뒤 다시 — 첫 점검 파일이 있어도 tag 가 다르면 한 번 더, each 면 인버스가 받아져도 TIGER 200 까지."""
    (tmp_path / "2026-12-11.json").write_text("{}", encoding="utf-8")       # 10:30 점검이 이미 있다
    a = Acct()
    r0, _ = go(a, tmp_path)
    assert "skip" in r0 and not a.placed
    r, notes = go(a, tmp_path, tag="2", each=True)
    assert [x[1] for x in a.placed] == ["114800", "102110"] and len(a.cancelled) == 2
    assert all(p["clean"] for p in r["probes"]) and (tmp_path / "2026-12-11-2.json").exists()
    crit, msg = notes.msgs[-1]
    assert not crit and "KODEX 인버스 장중 매수는 받아진다" in msg and "TIGER 200 장중 매수는 받아진다" in msg
    r2, _ = go(a, tmp_path, tag="2", each=True)                               # tag 마다 하루 한 번
    assert "skip" in r2 and len(a.placed) == 2


def test_each_stops_when_the_first_cancel_is_not_confirmed(tmp_path):
    """each 여도 앞 종목 취소가 확인 안 되면 두 번째는 내지 않는다."""
    a = Acct(cancel_fails=True)
    r, notes = go(a, tmp_path, tag="2", each=True)
    assert [x[1] for x in a.placed] == ["114800"] and r["probes"][0]["clean"] is False and notes.msgs[-1][0]


def test_unknown_is_never_resent_but_found_and_cancelled(tmp_path):
    """★ 응답 불명 — 다시 내지 않는다. 키움이 받았으면 미체결에서 찾아 취소만."""
    a = Acct(mode={"114800": "unknown"})
    r, notes = go(a, tmp_path)
    assert a.placed == [("buy", "114800", 1, 1_108)]           # 한 번만(두 번째 종목도 안 낸다)
    assert a.cancelled == [("0000001", "114800", 1)] and r["probes"][0]["clean"] is True


def test_unknown_not_received_leaves_nothing_to_cancel(tmp_path):
    a = Acct(mode={"114800": "unknown_lost"})
    r, _ = go(a, tmp_path)
    assert len(a.placed) == 1 and not a.cancelled and r["probes"][0]["clean"] is True


def test_cancel_not_confirmed_is_critical(tmp_path):
    """★ 일부러 깨뜨리기 — 취소가 안 되면 critical(남으면 14:50 실험 몫이 안 산다)."""
    a = Acct(cancel_fails=True)
    r, notes = go(a, tmp_path)
    assert r["probes"][0]["clean"] is False
    crit, msg = notes.msgs[-1]
    assert crit and "취소 확인 안 됨" in msg and "HTS" in msg


def test_unreadable_outstanding_is_not_trusted_as_empty(tmp_path):
    """미체결 행에 종목코드 칸이 없으면 '모름' — 깨끗하다고 하지 않고, 처음부터 점검하지 않는다."""
    a = Acct(outstanding_broken=True)
    r, notes = go(a, tmp_path)
    assert "skip" in r and not a.placed and notes.msgs[-1][0]


@pytest.mark.parametrize("kw, now, word", [
    ({"halt": True}, NOW, "정지"),
    ({}, datetime(2026, 12, 11, 15, 0), "시간대 밖"),          # 실험 몫 단계와 겹치지 않게
    ({}, datetime(2026, 12, 14, 9, 45), "시간대 밖"),          # 아침 매매(~10:01)와 같은 두 종목 — 겹치지 않게(12-11)
    ({}, datetime(2026, 12, 12, 10, 0), "시간대 밖"),          # 토요일
])
def test_guards(tmp_path, kw, now, word):
    a = Acct()
    r, _ = go(a, tmp_path, now=now, **kw)
    assert r.get("skip") == word and not a.placed


def test_skips_when_sleeve_etf_is_held(tmp_path):
    a = Acct(hold={"114800": 1})
    r, notes = go(a, tmp_path)
    assert "skip" in r and not a.placed and notes.msgs[-1][0]


def test_parse_outstanding_shapes():
    ok = {"return_code": 0, "oso": [{"stk_cd": "A114800", "ord_no": "0000007", "oso_qty": "0000000001"},
                                    {"stk_cd": "A069500", "ord_no": "0000008", "oso_qty": "0000000003"},
                                    {"stk_cd": "A114800", "ord_no": "0000009", "oso_qty": "0000000000"}]}
    assert P.parse_outstanding(ok, "114800") == [{"ord_no": "0000007", "qty": 1}]
    assert P.parse_outstanding({"return_code": 0, "oso": []}, "114800") == []      # 12-10 16:20 실응답 모양
    assert P.parse_outstanding({"return_code": 5, "oso": []}, "114800") is None
    assert P.parse_outstanding({"return_code": 0}, "114800") is None
    assert P.parse_outstanding(None, "114800") is None
