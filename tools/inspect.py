"""후보 조사 도구 (PLAN Task 7). sha256을 계산하고 코드(evidence.judge)로 판정한다.

모델은 판정을 바꿀 수 없다. 이름·경로는 "data" 안에만 둔다.
"""
from __future__ import annotations

from adapters.audiofile import file_sha256
from tools.search import _summary, refresh_item


def inspect_candidate(state, candidate_id: str) -> dict:
    c = state.registry.get(candidate_id)
    if c is None:
        return {"error": f"unknown candidate_id: {candidate_id}"}
    if c["facts"].get("sha256") is None:
        try:
            c["facts"]["sha256"] = file_sha256(c["path"])
        except OSError as e:
            return {"error": f"read failed: {candidate_id}: {type(e).__name__}"}
    c["verdict"] = {"state": None}  # 판정 대상으로 표시; refresh_item이 judge로 채운다
    item_state = refresh_item(state, c["item_id"])
    data = {**_summary(c), "facts": dict(c["facts"])}
    return {"data": data, "candidate_id": candidate_id, "item_id": c["item_id"],
            "verdict": c["verdict"], "item_state": item_state}
