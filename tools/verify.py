"""재연결 뒤 항목마다 무엇에 연결됐는지 확인한다 (PLAN Task 15, SPEC F9). 읽기만 한다.

이유에는 경로나 오류의 detail을 넣지 않는다: 결과가 모델에도 간다 (DESIGN 4.3).
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from adapters.ptsl import read_via_ptsl
from adapters.sessiontext import same
from safety.execute import restored_path


def _same_path(a: str, b: str) -> bool:
    return same(os.path.realpath(a), os.path.realpath(b))  # adapters/ptsl.py가 세션을 비교하는 방식과 같다


def _second(iso: str) -> datetime:
    return datetime.fromisoformat(iso).replace(microsecond=0)  # kst_iso는 초까지만 적는다


def _reread(state, source: str) -> dict | None:
    if state.relink_snapshot is not None:
        return state.relink_snapshot
    if source == "ptsl" and state.config["input_mode"] == "ptsl":
        return read_via_ptsl(state.config["session_path"])
    return None


def _unusable(state, snap: dict | None) -> str | None:
    """새로 읽은 정보로 확인할 수 없는 이유. 쓸 수 있으면 None."""
    if snap is None:
        return "재연결 뒤 다시 읽은 세션 정보가 없음"
    if "error" in snap:
        return f"세션을 다시 읽지 못함 ({snap['error']})"
    if not _same_path(snap["session"]["path"], state.snapshot["session"]["path"]):
        return "다른 세션의 정보"
    try:
        stale = _second(snap["read_at"]) < _second(state.execution["at"])
    except (TypeError, ValueError):  # read_at이 없거나 시각이 아님
        return "내보낸 시각 모름"
    return "복사하기 전에 읽은 정보" if stale else None


def _check(item: dict, files: list[dict], copy: str | None, restored: Path | None) -> tuple[str, str]:
    fid = item["expected"].get("file_id")
    hits = [f for f in files if fid and f["file_id"] == fid] or [f for f in files if same(f["name"], item["name"])]
    if len(hits) != 1:
        return "unverifiable", "같은 이름의 파일이 여럿이라 구별할 수 없음" if hits else "세션에서 이 파일을 찾지 못함"
    if not hits[0]["online"]:
        return "still_missing", "아직 연결되지 않음"
    if copy is None:
        return "other_file", "이 실행이 복사하지 않은 파일에 연결됨"
    if _same_path(hits[0]["path"], copy):
        return "planned", "계획한 복사본에 연결됨"
    if restored and _same_path(hits[0]["path"], str(restored)):
        return "planned", "원래 자리에 넣은 복사본에 연결됨"
    return "other_file", "계획한 복사본이 아닌 파일에 연결됨"


def verify_links(state, source: str) -> dict:
    if state.execution is None:
        return {"error": "not_executed"}
    snap = _reread(state, source)
    reason = _unusable(state, snap)
    files = [] if reason else [
        *({"name": f["name"], "path": f["path"], "file_id": f.get("file_id"), "online": True} for f in snap["online"]),
        *({"name": m["name"], "path": m["original_path"], "file_id": m["expected"].get("file_id"), "online": False}
          for m in snap["missing"])]
    copies = {i["item_id"]: i["dest"] for i in state.plan["items"]
              if str(Path(i["dest"]).resolve()) in state.wctx.recorded}  # 이 실행이 실제로 만든 복사본만
    items = []
    for m in state.snapshot["missing"]:
        result, why = ("unverifiable", reason) if reason else _check(
            m, files, copies.get(m["item_id"]), restored_path(state, m["item_id"]))
        items.append({"item_id": m["item_id"], "result": result, "reason": why})
    state.links = {"items": items, "pro_tools_id_condition":
                   state.kept_default is True and any(i["result"] == "planned" for i in items)}
    return state.links
