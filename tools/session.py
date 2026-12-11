"""세션 읽기와 진단 검사 도구 (PLAN Task 11, DESIGN 4.2·5.1).

이름·경로는 "data" 안에만 둔다. 모델에는 절대 경로를 보여 주지 않는다 (DESIGN 4.3).
"""
from __future__ import annotations

from pathlib import Path, PurePath

from adapters import read_snapshot
from adapters.audiofile import neighbor_ptx, read_header
from agent.state import init_items
from safety import checks

_IDS = ("C1", "C2", "C3", "C4")
_MAX_FINDINGS = 20


def _online_facts(state) -> dict[str, dict]:
    ptx = Path(state.snapshot["session"]["path"])
    # 세션 폴더에 함께 저장한 다른 버전의 .ptx는 다른 프로젝트가 아니다 (C2 오탐 방지, 12/11 학생 결정)
    own = {p.name for p in ptx.parent.glob("*.ptx")}
    facts = {}
    for path in (f["path"] for f in state.snapshot["online"]):
        others = neighbor_ptx(path, ptx)
        if PurePath(path).is_relative_to(ptx.parent):
            others = [n for n in others if n not in own]
        facts[path] = {**read_header(path), "neighbor_ptx": others}
    return facts


def _for_model(r: dict) -> dict:
    """파일 이름만 남긴다. detail에는 절대 경로가 들어 있다."""
    findings = [{k: PurePath(v).name if k in ("path", "original_path") else v for k, v in f.items() if k != "detail"}
                for f in r["findings"]]
    return {"check": r["check"], "result": r["result"], "unavailable_reason": r["unavailable_reason"],
            "total": len(findings), "data": {"findings": findings[:_MAX_FINDINGS]}}


def read_session(state) -> dict:
    if state.snapshot is None:  # 한 번만 읽는다: 다시 읽으면 항목 상태와 F8-3의 기준 해시가 바뀐다
        snap = read_snapshot(state.config)
        if "error" in snap:
            return {"error": snap["error"], "hint": "Session Info 텍스트로 다시 시작",
                    "data": {"detail": snap.get("detail")}}
        state.snapshot = snap
        init_items(state)
    snap = state.snapshot
    out = {"source": snap["source"], "sample_rate": snap["session"]["sample_rate"],
           "missing_count": len(snap["missing"]), "online_count": len(snap["online"]),
           "unavailable": snap["unavailable"],
           "available_checks": [c for c in _IDS if checks.run(c, snap, {})["result"] != "unavailable"],
           "data": {"session": snap["session"]["name"],
                    "missing": [{k: m[k] for k in ("item_id", "name", "track")} for m in snap["missing"]],
                    "folders": [{"folder_id": f["id"], "name": Path(f["path"]).name}
                                for f in state.config["allowed_folders"]]}}
    if state.config.get("check_mode") == "B":
        facts = _online_facts(state)
        out["checks"] = [_for_model(checks.run(c, snap, facts)) for c in _IDS]
    return out


def run_check(state, check: str) -> dict:
    if state.snapshot is None:
        return {"error": "no_snapshot"}
    return _for_model(checks.run(check, state.snapshot, _online_facts(state)))
