"""주문 경로 점검 — 체결되지 않을 지정가 1주를 내고 곧바로 취소한다 (2026-12-10 운용자 허락, 12-11 10:00 한 번).

왜: 12-10 15:21 실험 몫 종가 매수(KODEX 인버스 114800 293주 · 지정가 1,245원)가 키움에서 거부됐는데 사유를 버렸다
(docs/2026-12-08-experiment-sleeve.md §11). 14:50 실험 몫 단계 전에, 장중에 같은 종목 매수가 받아지는지 · 거부면 키움이
뭐라고 하는지 본다. 운용자 12-10: 점검 제안("내일 장중 인버스 1주를 체결되지 않을 낮은 지정가로 냈다가 바로 취소") → "진행해줘".

  ① KODEX 인버스(114800) 1주 · 지정가 = 현재가 × 0.90(호가 단위 내림 — 체결되지 않는 값). 실전과 같은 길
     (`i3_live.KiwoomBroker.place` → MCP 8030 trading-domain → kt10000) → 응답 원문 · 상태 · 사유(`order_reason`).
  ② 받아졌으면(또는 응답 불명이면) 2초 뒤 미체결(ka10075)에서 그 종목 주문을 찾아 취소(kt10003) → 3초 뒤 미체결 0 ·
     잔고 0 이면 '깨끗'. 응답 불명은 **다시 내지 않는다** — 미체결에 있으면 취소만.
  ③ 인버스가 거부면 TIGER 200(102110) 1주로 같은 것 — 인버스만의 문제인지 가른다.
  ④ 결과 `logs/order_probe/<날짜>.json`(주문 내역 kt00007 원행 포함) + 텔레그램. 깨끗하지 않으면 critical
     (HTS 에서 취소 — 남으면 14:50 실험 몫이 '남은 보유'로 그날 사지 않는다).
안전: I3_HALT·EXP_HALT 면 안 함 · 실험 몫 ETF 가 이미 계좌에 있거나 그 종목 미체결이 있으면 안 함 · 평일 10:15~14:30 에만(12-11 — 아침 매매 뒤) ·
  하루 한 번(결과 파일이 있으면 안 함) · 주문은 종목마다 1주 한 번.
이 점검은 그날 장중 경로만 본다 — 동시호가(15:20~15:30) 주문이 원인이면 여기선 받아진다(그땐 15:21 거부 사유 알림으로 가른다).

**12-11 10:30 결과**: 인버스 → 키움 거부 `509247:파생상품 ETF 거래신청 등록 후 주문이 가능합니다.`(계좌 설정 — 12-10 거부의 원인으로 보임) ·
TIGER 200 → HTTP 502(응답 불명, 주문 내역·미체결·잔고 0 — 들어가지 않음). 옛 판정 문구가 불명을 거부로 읽어 「TIGER 200 도 거부」라고
알렸다 → `verdict` 가 종목마다 따로 말한다. 끝의 print 가 cp949 에 죽던 것(끝 코드 1)도 고침.

실행: 예약작업 OrderProbe(scripts\\order_probe.cmd, 12-11 10:30 한 번) · 수동 `python scripts\\order_probe.py`
  같은 날 다시(거래신청 뒤 두 종목 다): `python scripts\\order_probe.py --tag 2 --each`
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import sys
from datetime import datetime, time as dtime
from pathlib import Path
from typing import Any, Awaitable, Callable

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT), str(_ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import atomic_io as AIO  # noqa: E402
import i3_live as IL  # noqa: E402

CODES = (("114800", "KODEX 인버스"), ("102110", "TIGER 200"))   # 실험 몫 두 종목(exp_ledger.CODES) — 인버스 먼저
DISCOUNT = 0.10                  # 지정가 = 현재가 × (1 − 10%) — 장중 몇 초 안에 체결될 수 없는 값(하한가 −30% 안)
WINDOW = (dtime(10, 15), dtime(14, 30))  # 주문 시간 훅(08:30~10:10 · 14:50~15:35) 밖 — 12-11 실험 몫 아침 매매(~10:01, 같은 두 종목) 뒤
CANCEL_WAIT_S, VERIFY_WAIT_S = 2.0, 3.0
OUT_DIR = _ROOT / "logs" / "order_probe"
log = logging.getLogger("order_probe")

Outstanding = Callable[[str], Awaitable[list[dict] | None]]
Cancel = Callable[[str, str, int], Awaitable[Any]]
Orders = Callable[[str], Awaitable[list[dict] | None]]


def tick(price: float) -> int:
    """KRX ETF 호가 단위 — 2,000원 미만 1원 · 이상 5원."""
    return 1 if price < 2000 else 5


def probe_price(cur: float) -> int:
    t = tick(cur * (1 - DISCOUNT))
    return int(math.floor(cur * (1 - DISCOUNT) / t) * t)


def _int(v: Any) -> int:
    try:
        return int(str(v).strip().replace(",", "") or 0)
    except ValueError:
        return 0


def _ord_no(resp: Any) -> str:
    d = resp.get("data", resp) if isinstance(resp, dict) else None
    return str(d.get("ord_no") or d.get("odno") or "").strip() if isinstance(d, dict) else ""


def parse_outstanding(data: dict | None, code: str) -> list[dict] | None:
    """ka10075 응답 → 그 종목 미체결 [{ord_no, qty}]. 응답이 이상하거나 행에 종목코드 칸이 없으면 None(모름 — '없음'으로 믿지 않는다)."""
    if not isinstance(data, dict) or data.get("return_code") not in (0, "0") or not isinstance(data.get("oso"), list):
        return None
    out = []
    for r in data["oso"]:
        stk = r.get("stk_cd")
        if stk is None:
            return None
        if str(stk).lstrip("A") != code:
            continue
        qty = _int(r.get("oso_qty")) if "oso_qty" in r else 1      # 칸이 없으면 남은 것으로 본다
        if qty > 0:
            out.append({"ord_no": str(r.get("ord_no") or "").strip(), "qty": qty})
    return out


async def _probe_one(code: str, name: str, broker: Any, cancel: Cancel, outstanding: Outstanding,
                     sleep: Callable[[float], Awaitable[None]]) -> dict:
    p: dict[str, Any] = {"code": code, "name": name}
    cur = await broker.price(code)
    if not cur or cur <= 0:
        p.update(status="skip", reason="현재가 없음")
        return p
    px = probe_price(cur)
    resp = await broker.place("buy", code, 1, px)
    p.update(cur=cur, price=px, status=IL.order_status(resp), reason=IL.order_reason(resp), ord_no=_ord_no(resp),
             resp=resp if isinstance(resp, (dict, list)) else str(resp)[:300])
    if p["status"] == "rejected":
        return p                                           # 주문 없음 — 취소할 것도 없다
    await sleep(CANCEL_WAIT_S)
    rows = await outstanding(code)
    targets = {r["ord_no"] for r in rows or [] if r["ord_no"]}
    if p["ord_no"]:
        targets.add(p["ord_no"])
    p["cancels"] = []
    for no in sorted(targets):                             # 응답 불명이어도 다시 내지 않는다 — 미체결에 있으면 취소만
        c = await cancel(no, code, 1)
        p["cancels"].append({"ord_no": no, "status": IL.order_status(c), "reason": IL.order_reason(c)})
    await sleep(VERIFY_WAIT_S)
    left = await outstanding(code)
    hold = await broker.holdings()
    filled = None if hold is None else next((int(h["qty"]) for h in hold if h["symbol"] == code), 0)
    p.update(outstanding_after=left, filled=filled, clean=(left == [] and filled == 0))
    return p


NEED_SIGNUP = "509247"           # 키움: 「파생상품 ETF 거래신청 등록 후 주문이 가능합니다.」(12-11 10:30 인버스 점검 — 계좌 설정)


def _accepted(p: dict) -> bool:
    return p.get("status") == "ok" and bool(p.get("clean"))


def verdict(probes: list[dict]) -> str:
    """판정 — 종목마다 받아짐·거부·불명을 따로 말한다. 응답 불명은 거부가 아니다(12-11: TIGER 200 이 HTTP 502 였는데 옛 문구는
    「TIGER 200 도 거부 — 계좌·주문 경로 문제」라고 했다)."""
    by = {p["code"]: p for p in probes}
    out = []
    for code, name in CODES:
        p = by.get(code)
        if p is None:
            continue
        if _accepted(p):
            out.append(f"{name} 장중 매수는 받아진다")
        elif p["status"] == "rejected":
            out.append(f"{name} 거부" + (" — 계좌에 파생상품 ETF 거래신청이 없다(영웅문4 [0723]·영웅문S# 거래신청 > ETF거래신청)"
                                         if NEED_SIGNUP in (p.get("reason") or "") else ""))
        elif p["status"] == "unknown":
            out.append(f"{name} 응답 불명 — 이 종목은 판정 못 함")
        elif p["status"] == "skip":
            out.append(f"{name} 건너뜀")
        else:
            out.append(f"{name} 받아졌지만 취소 확인 안 됨")
    inv, tig = by.get("114800"), by.get("102110")
    if inv and tig and inv["status"] == "rejected":
        if _accepted(tig):
            out.append("인버스만 막혀 있다")
        elif tig["status"] == "rejected" and NEED_SIGNUP not in (inv.get("reason") or ""):
            out.append("TIGER 200 도 거부 — 종목이 아니라 계좌·주문 경로 문제")
    if inv and _accepted(inv) and len(probes) == 1:
        out.append("12-10 거부는 동시호가 주문·결제 전 돈·일시 오류 쪽(오늘 15:21 거부면 사유가 온다)")
    return " · ".join(out) or "판정 못 함 — 결과 파일 확인"


async def run_probe(broker: Any, cancel: Cancel, outstanding: Outstanding, orders: Orders, notify: IL.Notifier,
                    now: datetime, out_dir: Path = OUT_DIR, halt: bool = False,
                    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                    tag: str = "", each: bool = False) -> dict:
    """tag 가 있으면 결과 `<날짜>-<tag>.json`(같은 날 다른 점검 — 12-11 거래신청 뒤 다시) · each 면 앞 종목이 받아져도 두 종목 다
    (앞 종목 취소가 확인 안 되면 멈춘다)."""
    day = now.strftime("%Y-%m-%d")
    out = Path(out_dir) / (f"{day}-{tag}.json" if tag else f"{day}.json")
    if out.exists():
        return {"skip": "오늘 이미 점검함"}
    if halt:
        await notify("⏸️ [점검] I3_HALT·EXP_HALT — 주문 경로 점검 안 함")
        return {"skip": "정지"}
    if now.weekday() >= 5 or not WINDOW[0] <= now.time() <= WINDOW[1]:
        await notify(f"⚠️ [점검] {now:%H:%M} — 주문 경로 점검 시간대({WINDOW[0]:%H:%M}~{WINDOW[1]:%H:%M}) 밖이라 안 함", critical=True)
        return {"skip": "시간대 밖"}
    hold = await broker.holdings()
    if hold is None:
        await notify("⛔ [점검] 계좌 조회 실패 — 주문 경로 점검 안 함", critical=True)
        return {"abort": "계좌 조회 실패"}
    have = {h["symbol"]: int(h["qty"]) for h in hold}
    busy = [c for c, _ in CODES if have.get(c, 0) > 0]
    for c, _ in CODES:
        rows = await outstanding(c)
        if rows is None or rows:
            busy.append(f"{c} 미체결 {'조회 실패' if rows is None else len(rows)}")
    if busy:
        await notify(f"⚠️ [점검] 실험 몫 종목이 계좌·미체결에 있다({', '.join(busy)}) — 주문 경로 점검 안 함", critical=True)
        return {"skip": "계좌·미체결에 있음", "busy": busy}
    res: dict[str, Any] = {"date": day, "at": now.isoformat(timespec="seconds"), "probes": []}
    for code, name in CODES:
        p = await _probe_one(code, name, broker, cancel, outstanding, sleep)
        res["probes"].append(p)
        log.info("[probe] %s", json.dumps({k: v for k, v in p.items() if k != "resp"}, ensure_ascii=False, default=str))
        if p["status"] in ("ok", "unknown") and not p.get("clean"):
            break                                          # 취소가 확인 안 됐다 — 더 내지 않는다
        if not each and p["status"] != "rejected":
            break                                          # 받아졌거나 불명·건너뜀이면 두 번째는 내지 않는다
    res["orders_kt00007"] = await orders(now.strftime("%Y%m%d"))
    AIO.write_text(out, json.dumps(res, ensure_ascii=False, indent=1, default=str))

    def short(s: str | None) -> str:                       # 502 HTML 같은 긴 원문은 알림에선 줄인다(원문은 결과 파일에)
        s = " ".join(re.sub(r"<[^>]*>", " ", s or "").split())
        return s if len(s) <= 120 else s[:120] + "…"

    def line(p: dict) -> str:
        if p["status"] == "skip":
            return f"{p['name']} 건너뜀({p['reason']})"
        head = f"{p['name']}({p['code']}) 1주 지정가 {p['price']:,}원(현재가 {p['cur']:,.0f})"
        if p["status"] == "rejected":
            return f"{head} → **거부** — {short(p['reason']) or '사유 없음'}"
        tail = "취소 확인(미체결 0 · 잔고 0)" if p.get("clean") else \
            f"**취소 확인 안 됨** — 미체결 {p.get('outstanding_after')} · 잔고 {p.get('filled')}"
        return f"{head} → {'받아짐' if p['status'] == 'ok' else '응답 불명(' + short(p['reason']) + ')'}" \
               f"(주문 {p.get('ord_no') or '?'}) → {tail}"
    dirty = [p for p in res["probes"] if p["status"] in ("ok", "unknown") and not p.get("clean")]
    await notify("🔎 [점검] 주문 경로(실험 몫 종목, 장중) — " + " · ".join(line(p) for p in res["probes"])
                 + f" ⇒ {verdict(res['probes'])}" + (" · ⛔ HTS 에서 미체결 취소 필요(남으면 14:50 실험 몫이 안 산다)" if dirty else ""),
                 critical=bool(dirty) or any(p["status"] == "rejected" for p in res["probes"]))
    return res


# ── 실제 연결 ────────────────────────────────────────────────────────────────
async def _mcp_call(tool: str, args: dict) -> Any:
    from src.claude_agents.base.mcp_client import MCPManager
    from ops_base import TRADING_URL
    try:
        async with MCPManager({"trading-domain": TRADING_URL}) as mcp:
            raw = await asyncio.wait_for(mcp.call_tool(tool, args), timeout=15.0)
        return json.loads(raw) if isinstance(raw, str) else raw
    except Exception as e:      # noqa: BLE001 — 취소도 다시 보내지 않는다(미체결로 확인)
        return {"success": False, "unknown": True, "error": f"응답 불명: {type(e).__name__}: {e}"}


async def _cancel(no: str, code: str, qty: int) -> Any:
    from ops_base import ACCOUNT_NO
    return await _mcp_call("cancel_order", {"order_no": no, "stock_code": code, "quantity": qty, "account_no": ACCOUNT_NO})


async def _outstanding(code: str) -> list[dict] | None:
    """ka10075 — `kiwoom_read.call`(간격 0.3초 · 실패 재시도: 12-10 빠른 연속 조회에 키움이 HTTP 429 를 줬다)."""
    import kiwoom_read as KR
    r = await KR.call("ka10075", {"all_stk_tp": "1", "trde_tp": "0", "stex_tp": "0", "stk_cd": code})
    rows = parse_outstanding(r.data, code) if r.ok else None
    if rows is None:
        log.warning("[probe] 미체결 조회 실패 %s: %s", code, r.why() if not r.ok else str(r.data)[:200])
    return rows


async def _orders(day: str) -> list[dict] | None:
    import kiwoom_read as KR
    r = await KR.call("kt00007", {"ord_dt": day, "qry_tp": "1", "stk_bond_tp": "1", "sell_tp": "0", "stk_cd": "",
                                  "fr_ord_no": "", "dmst_stex_tp": "%"})
    if not r.ok:
        return None
    return [x for x in (r.data.get("acnt_ord_cntr_prps_dtl") or []) if str(x.get("stk_cd", "")).lstrip("A") in dict(CODES)]


async def _notify(msg: str, critical: bool = False) -> None:
    from ops_base import notify
    await notify(msg, critical=critical)


def _setup_logging() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    h = logging.FileHandler(OUT_DIR / "probe.log", encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s %(message)s"))
    for name in ("order_probe", "i3", "kiwoom_read"):
        lg = logging.getLogger(name)
        lg.addHandler(h)
        lg.setLevel(logging.INFO)


async def _main(tag: str = "", each: bool = False) -> int:
    import ops_base  # noqa: F401 — .env 로드
    _setup_logging()
    halt = any(os.getenv(k, "false").strip().lower() == "true" for k in ("I3_HALT", "EXP_HALT"))
    r = await run_probe(IL.KiwoomBroker(), _cancel, _outstanding, _orders, _notify, datetime.now(), halt=halt,
                        tag=tag, each=each)
    print(json.dumps({k: v for k, v in r.items() if k != "orders_kt00007"}, ensure_ascii=False, indent=1, default=str))
    return 0 if "abort" not in r else 1


if __name__ == "__main__":
    # 12-11: 예약작업 출력은 cp949 — 결과의 '—' 하나에 마지막 print 가 죽어 끝 코드 1(알림·결과 파일은 이미 나간 뒤)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="", help="같은 날 다른 점검 — 결과 <날짜>-<tag>.json (하루 한 번은 tag 마다)")
    ap.add_argument("--each", action="store_true", help="앞 종목이 받아져도 두 종목 다 점검")
    a = ap.parse_args()
    sys.exit(asyncio.run(_main(a.tag, a.each)))
