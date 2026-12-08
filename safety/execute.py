"""승인·실행·되돌리기 (PLAN Task 9, SPEC F8·F10). 화면 버튼이 부르는 앱 단계이고, 모델 도구가 아니다.

모든 쓰기는 writeguard를 거친다. 오류는 예외가 아니라 결과로 돌려준다.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from adapters.audiofile import file_sha256
from safety.writeguard import backup_dir, safe_copy, safe_trash, safe_write_run_file

_RAN = {"executing", "executed", "backup_failed", "partially_failed", "invalidated"}


def _now() -> str:
    return datetime.now().astimezone().isoformat()


def _sha(p) -> str | None:
    try:
        return file_sha256(p)
    except OSError:
        return None


def approve(state, approved: bool, note: str = "") -> dict:
    plan = state.plan
    if not plan or plan.get("status") != "awaiting_approval":
        return {"ok": False, "reason": "no_plan_awaiting_approval"}
    record = {"plan_id": plan["plan_id"], "version": plan["version"], "approved": bool(approved),
              "excluded": [e["item_id"] for e in plan["excluded"]], "note": note, "at": _now()}
    w = safe_write_run_file("approval.json", json.dumps(record, ensure_ascii=False, indent=2), state.wctx)
    if not w["ok"]:  # 승인 기록 없이 승인하지 않는다
        return {"ok": False, "reason": f"approval_write_failed: {w['reason']}"}
    plan["status"] = "approved" if approved else "rejected"
    return {"ok": True, "status": plan["status"]}


def _finish(state, status: str, items: dict) -> dict:
    """SPEC F8-7 기록."""
    copied = sum(r["result"] == "copied" for r in items.values())
    result = {"ok": True, "status": status, "copied": copied, "items": items}
    w = safe_write_run_file("execution.json", json.dumps(
        {"plan_id": state.plan["plan_id"], "version": state.plan["version"], "at": _now(), **result},
        ensure_ascii=False, indent=2), state.wctx)
    if not w["ok"]:
        result["record_error"] = w["reason"]
    state.plan["status"], state.execution = status, result
    if copied:
        state.status = "waiting_relink"
    return result


def execute_plan(state) -> dict:
    plan = state.plan
    if plan and plan.get("status") in _RAN:
        return {"ok": False, "reason": "already_executed"}
    if not plan or plan.get("status") != "approved":
        return {"ok": False, "reason": "not_approved"}
    plan["status"] = "executing"
    ids = [i["item_id"] for i in plan["items"]]

    # F8-3: .ptx가 읽을 때와 같은지
    ptx = Path(plan["session"]["path"])
    if _sha(ptx) != plan["session"]["ptx_sha256"]:
        return _finish(state, "invalidated", {i: {"result": "invalid", "reason": "ptx_changed"} for i in ids})

    # F8-4: 세션 백업과 해시 검증 (safe_copy가 복사 뒤 해시를 비교한다)
    b = safe_copy(ptx, backup_dir(state.wctx) / ptx.name, state.wctx)
    if not b["ok"]:
        return _finish(state, "backup_failed",
                       {i: {"result": "failed", "reason": f"backup_failed: {b['reason']}"} for i in ids})

    # F8-5·6: 항목 재검사 → 복사
    items = {}
    for it in plan["items"]:
        src = Path(it["source"])
        if _sha(src) != it["sha256"]:
            items[it["item_id"]] = {"result": "invalid", "reason": "source_changed"}
            continue
        c = safe_copy(src, Path(it["dest"]), state.wctx)
        items[it["item_id"]] = {"result": "copied" if c["ok"] else "failed", "reason": c["reason"]}
    status = "executed" if all(r["result"] == "copied" for r in items.values()) else "partially_failed"
    return _finish(state, status, items)


def undo_copies(state) -> dict:
    """사람 버튼 전용. 이 실행이 만든 복사본 중 해시가 기록과 같은 것만 휴지통으로 (SPEC F10)."""
    out = {"trashed": [], "skipped": []}
    if not state.plan or not state.execution:
        return out
    ctx = replace(state.wctx, by_human=True)
    for it in state.plan["items"]:
        if state.execution["items"].get(it["item_id"], {}).get("result") != "copied":
            continue
        ok = safe_trash(Path(it["dest"]), ctx)["ok"]
        out["trashed" if ok else "skipped"].append(it["item_id"])
    return out
