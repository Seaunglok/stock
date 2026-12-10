"""주문 API 는 한 번만 보낸다 (12-10 실험 몫 종가 매수 거부 사고 뒤 점검).

키움 클라이언트 `_make_request` 는 통신 예외·5xx 에 최대 3번 다시 보냈다 — 조회는 괜찮지만 **주문은 키움이 이미 받았는데
응답만 늦은 경우 두 번 산다**(MCP 쪽 `place()` 는 10초에 끊고 '응답 불명'으로 잔고 대조에 맡기지만, 서버 안 클라이언트는
그 뒤에도 60초 타임아웃 × 3번을 계속 돈다). 주문(kt10000~kt10003)은:
  · 통신 예외·5xx → 다시 보내지 않고 '주문 응답 불명'(ORDER_UNKNOWN) → `i3_live.order_status` = unknown(잔고로 확인)
  · 4xx(401 제외) → 키움이 받지 않았다 → '주문 거부(HTTP …)'(ORDER_REJECTED) = rejected
  · 401 · 본문 토큰 무효(8005) → 인증 전이라 처리되지 않았다 → 토큰 새로 받아 한 번 더(그대로)
실제 클라이언트를 httpx MockTransport 로 지나고, MCP 가 만드는 실패 응답 모양(`create_error_response` — error=str(예외))을
`order_status`·`order_reason` 이 어떻게 읽는지까지 본다."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx
import pytest

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from src.mcp_servers.kiwoom_mcp.common.client import kiwoom_restapi_client as C  # noqa: E402
import i3_live as IL  # noqa: E402

ORDER = {"dmst_stex_tp": "KRX", "stk_cd": "114800", "ord_qty": "293", "trde_tp": "0", "ord_uv": "1245"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(C.KiwoomEndpoints, "set_mode", classmethod(lambda cls, m: None))   # 전역 모드를 건드리지 않는다
    monkeypatch.setattr(C.asyncio, "sleep", _no_sleep)

    def make(handler):
        c = C.KiwoomRESTAPIClient(app_key="k", app_secret="s", account_no="0000", mode="production")
        c._client = httpx.AsyncClient(base_url="https://kiwoom.invalid", transport=httpx.MockTransport(handler))
        c.tokens = []

        async def tok(force=False):
            c.tokens.append(force)
            return f"tok{len(c.tokens)}"
        c._get_access_token = tok
        return c
    return make


async def _no_sleep(_s):
    return None


def _counting(fn):
    calls = []

    def handler(req: httpx.Request):
        calls.append(req)
        return fn(len(calls), req)
    return handler, calls


def _mcp_error(e: Exception) -> dict:
    """domain_base.call_api_with_response 의 `except KiwoomAPIError` 경로가 만드는 모양(error=str(e))."""
    return {"success": False, "query": "매수 주문: 114800 293주", "error": str(e), "func_name": "call_api_with_response"}


def test_order_timeout_is_sent_once_and_reads_unknown(client):
    def boom(n, req):
        raise httpx.ReadTimeout("timed out", request=req)
    handler, calls = _counting(boom)
    c = client(handler)
    with pytest.raises(C.KiwoomAPIError) as ei:
        asyncio.run(c.call_api("kt10000", ORDER))
    assert len(calls) == 1 and ei.value.error_code == "ORDER_UNKNOWN"
    resp = _mcp_error(ei.value)
    assert IL.order_status(resp) == "unknown" and "응답 불명" in IL.order_reason(resp)


def test_order_5xx_is_sent_once_and_reads_unknown(client):
    handler, calls = _counting(lambda n, req: httpx.Response(502, text="bad gateway"))
    c = client(handler)
    with pytest.raises(C.KiwoomAPIError) as ei:
        asyncio.run(c.call_api("kt10001", {**ORDER}))
    assert len(calls) == 1 and ei.value.error_code == "ORDER_UNKNOWN"
    assert IL.order_status(_mcp_error(ei.value)) == "unknown"


def test_order_4xx_is_a_rejection_with_the_body(client):
    handler, calls = _counting(lambda n, req: httpx.Response(429, json={"return_code": 5, "return_msg": "허용된 요청 개수를 초과"}))
    c = client(handler)
    with pytest.raises(C.KiwoomAPIError) as ei:
        asyncio.run(c.call_api("kt10000", ORDER))
    assert len(calls) == 1 and ei.value.error_code == "ORDER_REJECTED"
    resp = _mcp_error(ei.value)
    assert IL.order_status(resp) == "rejected"
    assert "429" in IL.order_reason(resp) and "허용된 요청 개수" in IL.order_reason(resp)


def test_order_kiwoom_refusal_returns_body_once_and_keeps_the_message(client):
    """키움 업무 거부는 HTTP 200 + return_code ≠ 0 — 클라이언트는 그대로 돌려주고(재시도 없음) 사유는 return_msg 에."""
    body = {"return_code": 20, "return_msg": "[2000](571489:주문가능금액을 초과합니다)"}
    handler, calls = _counting(lambda n, req: httpx.Response(200, json=body))
    c = client(handler)
    got = asyncio.run(c.call_api("kt10000", ORDER))
    assert len(calls) == 1 and got == body
    resp = {"success": True, "data": got}                                   # MCP 는 return_code 가 있어도 success True 로 싼다
    assert IL.order_status(resp) == "rejected"
    assert IL.order_reason(resp) == "[20] [2000](571489:주문가능금액을 초과합니다)"


def test_order_token_invalid_body_is_refreshed_and_sent_again(client):
    """8005(토큰 무효)는 인증 전이라 처리되지 않은 주문 — 토큰 새로 받아 한 번 더(12-10 전과 같음)."""
    def fn(n, req):
        if n == 1:
            return httpx.Response(200, json={"return_code": 3, "return_msg": "[8005:Token이 유효하지 않습니다]"})
        return httpx.Response(200, json={"return_code": 0, "ord_no": "0001234"})
    handler, calls = _counting(fn)
    c = client(handler)
    got = asyncio.run(c.call_api("kt10000", ORDER))
    assert len(calls) == 2 and got["ord_no"] == "0001234" and c.tokens == [False, True]
    assert calls[1].headers["authorization"].endswith("tok2")


def test_lookups_still_retry_transient_errors(client):
    """조회는 그대로 — 통신 예외는 3번까지(주문만 바꿨다)."""
    def fn(n, req):
        if n < 3:
            raise httpx.ConnectError("reset", request=req)
        return httpx.Response(200, json={"return_code": 0, "cur_prc": "+1230"})
    handler, calls = _counting(fn)
    c = client(handler)
    got = asyncio.run(c.call_api("ka10001", {"stk_cd": "114800"}))
    assert len(calls) == 3 and got["cur_prc"] == "+1230"
