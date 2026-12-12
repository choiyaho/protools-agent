"""fake 어댑터 (DESIGN 3절): 가짜 세션 폴더의 snapshot.json을 그대로 읽는다.

오류는 예외 대신 {"error": ..., "detail": ...}로 돌려준다 (W05).
"""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path

from adapters.sessiontext import kst_iso


def load_snapshot(scn_dir: Path) -> dict:
    p = Path(scn_dir) / "snapshot.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"error": "snapshot_missing", "detail": str(p)}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return {"error": "snapshot_unreadable", "detail": f"{p}: {e}"}


def relinked_snapshot(state) -> dict:
    """사용자가 계획대로 재연결한 것을 흉내 낸 새 스냅샷: 복사에 성공한 항목이 복사본에 연결돼 있다 (PLAN Task 16)."""
    snap = copy.deepcopy(state.snapshot)
    dests = {i["item_id"]: i["dest"] for i in state.plan["items"]
             if state.execution["items"].get(i["item_id"], {}).get("result") == "copied"}
    snap["online"] += [{"name": m["name"], "path": dests[m["item_id"]], "track": m["track"],
                        "file_id": m["expected"].get("file_id")} for m in snap["missing"] if m["item_id"] in dests]
    snap["missing"] = [m for m in snap["missing"] if m["item_id"] not in dests]
    snap["read_at"] = kst_iso(time.time())
    return snap
