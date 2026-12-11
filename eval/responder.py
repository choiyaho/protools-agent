"""응답 은행으로 답하는 가짜 사용자 (PLAN Task 11). 정답표(answer_key)는 받지도 읽지도 않는다."""
from __future__ import annotations

from pathlib import Path

_VERDICT = {"맞다": "confirm", "아니다": "deny"}


class BankResponder:
    def __init__(self, responses: dict, scn_dir: Path) -> None:
        self._responses, self._dir = responses, Path(scn_dir)

    def answer(self, question: dict, state) -> dict:
        if question["kind"] == "connect_drive" and self._responses.get("drive_connectable") and self._connect():
            return {"connected": True}
        if question["kind"] == "confirm_candidate":
            return {"answers": [self._about(state.registry.get(c)) for c in question["listen"]]}
        return {"unknown": True}

    def _about(self, cand: dict) -> dict:
        key = f"{cand['folder_id']}/{cand['rel']}"
        for basis in ("listen", "memory"):
            verdict = _VERDICT.get((self._responses.get(basis) or {}).get(key))
            if verdict:
                return {"candidate_id": cand["candidate_id"], "verdict": verdict, "basis": basis, "note": ""}
        return {"candidate_id": cand["candidate_id"], "verdict": "unknown", "basis": None, "note": ""}

    def _connect(self) -> bool:
        """가짜 드라이브 연결: folders/_offline/<F#> → folders/<F#>. 옮긴 것이 있으면 True."""
        offline = self._dir / "folders" / "_offline"
        moved = sorted(offline.iterdir()) if offline.is_dir() else []
        for src in moved:
            src.rename(self._dir / "folders" / src.name)
        return bool(moved)
