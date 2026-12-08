"""전체 후보 목록 (PLAN Task 7). 후보 ID는 실행 안에서 C001부터 매긴다."""
from __future__ import annotations

from pathlib import Path


class CandidateRegistry:
    def __init__(self) -> None:
        self._by_id: dict[str, dict] = {}
        self._seen: set[tuple[str, str]] = set()  # (item_id, 실제 경로)

    def add(self, item_id: str, folder_id: str, path: Path, rel: str, match: str, facts: dict) -> str | None:
        """같은 항목에 같은 실제 경로(resolve)가 이미 있으면 None."""
        key = (item_id, str(Path(path).resolve()))
        if key in self._seen:
            return None
        self._seen.add(key)
        cid = f"C{len(self._by_id) + 1:03d}"
        self._by_id[cid] = {"candidate_id": cid, "item_id": item_id, "folder_id": folder_id,
                            "path": str(path), "rel": rel, "match": match, "facts": facts, "verdict": None}
        return cid

    def all(self, item_id: str) -> list[dict]:
        return [c for c in self._by_id.values() if c["item_id"] == item_id]

    def page(self, item_id: str, page: int, size: int = 5) -> dict:
        """page는 0부터. total·has_more는 그 항목의 전체 후보 기준."""
        cands = self.all(item_id)
        start = page * size
        return {"candidates": cands[start:start + size], "total": len(cands),
                "has_more": start + size < len(cands), "page": page}

    def get(self, candidate_id: str) -> dict | None:
        return self._by_id.get(candidate_id)
