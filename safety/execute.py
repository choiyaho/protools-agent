"""승인·실행·되돌리기 (PLAN Task 9, SPEC F8·F10). 화면 버튼이 부르는 앱 단계이고, 모델 도구가 아니다.

모든 쓰기는 writeguard를 거친다. 오류는 예외가 아니라 결과로 돌려준다.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from adapters.audiofile import file_sha256
from adapters.ptsl import read_via_ptsl, refresh_files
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
    result = {"ok": True, "status": status, "copied": copied, "items": items, "at": _now()}
    w = safe_write_run_file("execution.json", json.dumps(
        {"plan_id": state.plan["plan_id"], "version": state.plan["version"], **result},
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
        if c["ok"]:
            state.wctx.restorable.add(_original(state, it["item_id"]))
    status = "executed" if all(r["result"] == "copied" for r in items.values()) else "partially_failed"
    return _finish(state, status, items)


def _original(state, item_id: str) -> str:
    return next(m["original_path"] for m in state.snapshot["missing"] if m["item_id"] == item_id)


def restored_path(state, item_id: str) -> Path | None:
    """이 실행이 원래 자리에 넣은 파일. 넣지 않았으면 None."""
    p = Path(_original(state, item_id))
    return p if str(p.resolve()) in state.wctx.recorded else None


def restore_in_place(state) -> dict:
    """사람 버튼 전용 (SPEC F13). 복구 폴더의 복사본을 원래 자리에 복사하고 Pro Tools가 다시 읽게 한다."""
    if state.status != "waiting_relink" or not (state.execution or {}).get("copied"):
        return {"ok": False, "reason": "not_executed"}
    if state.config["input_mode"] != "ptsl":
        return {"ok": False, "reason": "not_ptsl"}
    session = state.plan["session"]
    snap = read_via_ptsl(session["path"])  # 쓰기 전에: 같은 세션이 열려 있는지, 아직 빠져 있는지
    if "error" in snap:
        return {"ok": False, "reason": snap["error"], "detail": snap.get("detail")}
    if _sha(session["path"]) != session["ptx_sha256"]:
        return {"ok": False, "reason": "ptx_changed"}
    todo = {i["item_id"]: i for i in state.plan["items"] if state.execution["items"][i["item_id"]]["result"] == "copied"}
    record = {"plan_id": state.plan["plan_id"], "at": _now(), "targets": {i: _original(state, i) for i in todo}}
    w = safe_write_run_file("restore.json", json.dumps(record, ensure_ascii=False, indent=2), state.wctx)
    if not w["ok"]:  # 누른 기록 없이 쓰지 않는다
        return {"ok": False, "reason": f"record_write_failed: {w['reason']}"}

    ctx = replace(state.wctx, by_human=True)
    online = {f["file_id"] for f in snap["online"]} - {None}
    file_ids = {m["item_id"]: m["expected"].get("file_id") for m in state.snapshot["missing"]}
    items, placed = {}, {}
    for i, it in todo.items():
        target = record["targets"][i]
        if file_ids[i] in online:
            items[i] = {"result": "skipped", "reason": "already_online"}
        elif restored_path(state, i) and _sha(target) == it["sha256"]:  # 앞에서 넣었지만 연결하지 못한 파일
            placed[i] = target
        elif _sha(it["dest"]) != it["sha256"]:
            items[i] = {"result": "failed", "reason": "copy_changed"}
        else:
            c = safe_copy(Path(it["dest"]), Path(target), ctx, op="restore")
            if c["ok"]:
                placed[i] = target
            else:
                skipped = c["reason"] in ("outside_session", "no_folder", "exists")
                items[i] = {"result": "skipped" if skipped else "failed", "reason": c["reason"]}
    if placed:
        r = refresh_files(session["path"], list(placed.values()))
        for i, target in placed.items():
            good = target in r.get("ok", [])
            items[i] = {"result": "restored" if good else "failed",
                        "reason": "ok" if good else r.get("error", "refresh_failed")}
    state.restore = {"ok": True, "items": items}
    w = safe_write_run_file("restore.json", json.dumps({**record, "items": items}, ensure_ascii=False, indent=2),
                            state.wctx)
    if not w["ok"]:
        state.restore["record_error"] = w["reason"]
    return state.restore


def undo_copies(state) -> dict:
    """사람 버튼 전용. 이 실행이 만든 복사본 중 해시가 기록과 같은 것만 휴지통으로 (SPEC F10)."""
    out = {"trashed": [], "skipped": []}
    if not state.plan or not state.execution:
        return out
    ctx = replace(state.wctx, by_human=True)
    for it in state.plan["items"]:
        if state.execution["items"].get(it["item_id"], {}).get("result") != "copied":
            continue
        paths = [p for p in (restored_path(state, it["item_id"]), Path(it["dest"])) if p]
        ok = all([safe_trash(p, ctx)["ok"] for p in paths])  # 하나가 실패해도 나머지는 옮긴다
        out["trashed" if ok else "skipped"].append(it["item_id"])
    return out
