"""후보 검색 도구 (PLAN Task 7 "검색 규칙"). 읽기만 한다.

이름·경로는 결과의 "data" 안에만 둔다 (DESIGN 4.3, 규칙 12). 모델에는 폴더 ID + 상대 경로만 보인다.
오류는 예외가 아니라 {"error": str}로 돌려준다.
"""
from __future__ import annotations

import os
import re
import time
import unicodedata
from pathlib import Path

from adapters.audiofile import neighbor_ptx, read_header
from safety.evidence import aggregate, judge

AUDIO_EXT = {".wav", ".aif", ".aiff"}
_VARIANT_TAIL = re.compile(r"^(?:[-_ .]\d{1,3}| ?copy(?: \d+)?| ?\(\d+\))+$")
_SUMMARY_FACTS = ("samples", "sample_rate", "bit_depth", "channels", "error")


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).casefold()


def _skip_dir(name: str) -> bool:
    return name.startswith(".") or name.startswith("Recovered by agent ") or name == "Session File Backups (agent)"


def _match(fname: str, target: str, variants: bool) -> str | None:
    if fname.startswith(".") or Path(fname).suffix.lower() not in AUDIO_EXT:
        return None
    f, t = _norm(fname), _norm(target)
    if f == t:
        return "exact_name"
    if not variants:
        return None
    (fs, fe), (ts, te) = os.path.splitext(f), os.path.splitext(t)
    if fe == te and fs.startswith(ts) and _VARIANT_TAIL.match(fs[len(ts):]):
        return "name_variant"
    return None


def _item(state, item_id: str) -> dict | None:
    for m in (state.snapshot or {}).get("missing") or []:
        if m.get("item_id") == item_id:
            return m
    return None


def _folder(state, folder_id: str) -> dict | None:
    for f in state.config.get("allowed_folders") or []:
        if f.get("id") == folder_id:
            return f
    return None


def _summary(c: dict) -> dict:
    v = c.get("verdict")
    return {"candidate_id": c["candidate_id"], "folder_id": c["folder_id"], "path": c["rel"],
            "match": c["match"], "facts": {k: c["facts"][k] for k in _SUMMARY_FACTS if k in c["facts"]},
            "state": v["state"] if v else None}


def _result(state, item_id: str, page: int, access_error: str | None = None) -> dict:
    p = state.registry.page(item_id, page)
    return {"data": {"candidates": [_summary(c) for c in p["candidates"]]},
            "item_id": item_id, "total": p["total"], "has_more": p["has_more"], "page": p["page"],
            "folders": dict(state.items[item_id]["folders"]), "access_error": access_error,
            "item_state": state.items[item_id]["state"]}


def refresh_item(state, item_id: str) -> str:
    """판정된 후보를 다시 판정하고 집계해 items[item_id]를 갱신한다."""
    item, status = _item(state, item_id), state.items[item_id]
    cands = state.registry.all(item_id)
    rate = ((state.snapshot or {}).get("session") or {}).get("sample_rate")
    for c in cands:
        if c["verdict"] is not None:
            c["verdict"] = judge(item, c, cands, state.answers, rate, status["folders"])
    answers = [a for a in state.answers if a.get("item_id") == item_id]
    status["state"] = aggregate(cands, answers, status["folders"])
    status["candidate_count"] = len(cands)
    status["warnings"] = sorted({w for c in cands if c["verdict"] for w in c["verdict"]["warnings"]})
    return status["state"]


def search_candidates(state, item_id: str, folder_id: str, include_name_variants: bool = False) -> dict:
    item, folder = _item(state, item_id), _folder(state, folder_id)
    if item is None or item_id not in state.items:
        return {"error": f"unknown item_id: {item_id}"}
    if folder is None:
        return {"error": f"unknown folder_id: {folder_id}"}

    root = Path(folder["path"])
    ptx = Path(state.config["session_path"]) if state.config.get("session_path") else None
    errors: list[OSError] = []
    status, access_error = "done", None

    if not root.is_dir():
        status, access_error = "access_error", "missing"
    else:
        for dirpath, dirnames, filenames in os.walk(root, onerror=errors.append, followlinks=False):
            if time.time() > state.deadline:
                status = "stopped_by_limit"
                break
            dirnames[:] = sorted(d for d in dirnames if not _skip_dir(d))
            for fname in sorted(filenames):
                match = _match(fname, item["name"], include_name_variants)
                if match is None:
                    continue
                p = Path(dirpath) / fname
                facts = {**read_header(p), "neighbor_ptx": neighbor_ptx(p, ptx), "sha256": None, "file_id": None}
                state.registry.add(item_id, folder_id, p, p.relative_to(root).as_posix(), match, facts)
        if status == "done" and errors:
            status = "access_error"
            access_error = "permission" if any(isinstance(e, PermissionError) for e in errors) else "missing"

    state.items[item_id]["folders"][folder_id] = status
    refresh_item(state, item_id)
    return _result(state, item_id, 0, access_error)


def list_candidates(state, item_id: str, page: int) -> dict:
    if item_id not in state.items:
        return {"error": f"unknown item_id: {item_id}"}
    if not isinstance(page, int) or page < 0:
        return {"error": f"page는 0 이상의 정수: {page}"}
    return _result(state, item_id, page)
