"""계획 제안 (PLAN Task 9, DESIGN 7절). 확정된 항목(identity·human_confirmed)만 넣는다.

계획 파일은 writeguard로만 쓴다. 이름·경로는 결과의 "data" 안에만 둔다.
"""
from __future__ import annotations

import json
import unicodedata
from collections import Counter

from adapters.audiofile import file_sha256
from safety.writeguard import backup_dir, recovery_dir, safe_write_run_file

CONFIRMED = ("identity", "human_confirmed")
_REASON = {"needs_human": "사람 확인 필요", "hold": "판정 보류", "not_found": "못 찾음",
           "search_incomplete": "검색 미완료", "unsearched": "아직 찾지 않음"}


def _key(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def propose_plan(state) -> dict:
    if not state.snapshot or "session" not in state.snapshot:
        return {"error": "no_snapshot"}
    names = {m["item_id"]: m["name"] for m in state.snapshot.get("missing") or []}
    chosen, excluded = [], []
    for item_id, st in state.items.items():
        if st["state"] not in CONFIRMED:
            excluded.append({"item_id": item_id, "state": st["state"], "reason": _REASON.get(st["state"], st["state"])})
            continue
        c = next(c for c in state.registry.all(item_id) if c["verdict"] and c["verdict"]["state"] == st["state"])
        st["chosen"] = c["candidate_id"]
        chosen.append((item_id, c))

    version = state.plan["version"] + 1 if state.plan else 1
    if not chosen:
        return {"plan_id": None, "version": version, "included": 0, "data": {"items": [], "excluded": excluded}}

    dup = Counter(_key(names[i]) for i, _ in chosen)
    rec = recovery_dir(state.wctx)
    items = []
    for item_id, c in chosen:
        name = names[item_id]
        dest = rec / item_id / name if dup[_key(name)] > 1 else rec / name  # 같은 이름은 항목 ID 하위 폴더
        f = c["facts"]
        items.append({"item_id": item_id, "candidate_id": c["candidate_id"], "name": name, "source": c["path"],
                      "sha256": f.get("sha256"), "size": f.get("size"), "mtime": f.get("mtime"),
                      "state": c["verdict"]["state"], "dest": str(dest)})

    sess = state.snapshot["session"]
    ptx_sha = sess.get("ptx_sha256") or file_sha256(sess["path"])  # 읽을 때의 해시가 기준 (SPEC F8-3)
    plan = {"plan_id": f"P-{version:04d}", "version": version, "run_id": state.wctx.run_id,
            "session": {"path": sess["path"], "ptx_sha256": ptx_sha},
            "recovery_dir": str(rec), "backup_dir": str(backup_dir(state.wctx)),
            "items": items, "excluded": excluded, "status": "awaiting_approval"}
    w = safe_write_run_file(f"plan-v{version}.json", json.dumps(plan, ensure_ascii=False, indent=2), state.wctx)
    if not w["ok"]:
        return {"error": f"plan_write_failed: {w['reason']}"}
    state.plan, state.status = plan, "waiting_approval"
    return {"plan_id": plan["plan_id"], "version": version, "included": len(items),
            "data": {"items": items, "excluded": excluded}}
