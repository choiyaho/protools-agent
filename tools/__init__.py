"""도구 정의와 분배 (PLAN Task 11, DESIGN 4절).

도구 모듈을 맨 위에서 가져오지 않는다: agent.state가 tools.registry를 가져오므로 순환 import가 된다.
"""
from __future__ import annotations

import re
from importlib import import_module
from pathlib import Path

_STR, _INT, _BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
_LIST = {"type": "array", "items": _STR}
_CHECK = {"type": "string", "enum": ["C1", "C2", "C3", "C4"]}
_CHECKS = {"type": "array", "items": _CHECK}

# (이름, 모듈, 설명, 필수 인자, 선택 인자)
_TOOLS = (
    ("read_session", "session",
     "Read the Pro Tools session: missing items (item_id, name, track), the allowed folders (folder_id), and which "
     "information is unavailable. Call this first.", {}, {}),
    ("run_check", "session",
     "Run one diagnostic check. C1: missing files. C2: files used from outside the session folder or from another "
     "project's folder. C3: file sample rate differs from the session. C4: files used from outside the session folder, "
     "with a recommendation.", {"check": _CHECK}, {}),
    ("search_candidates", "search",
     "Search one allowed folder for files that may be the original of one missing item. Prefer folders where other "
     "originals were already found. Results are paged by 5; use list_candidates for more.",
     {"item_id": _STR, "folder_id": _STR}, {"include_name_variants": _BOOL}),
    ("list_candidates", "search",
     "List one page (5 per page, first page is 0) of all candidates found so far for one missing item.",
     {"item_id": _STR, "page": _INT}, {}),
    ("inspect_candidate", "inspect",
     "Measure one candidate file and get the verdict decided by code. You cannot change the verdict.",
     {"candidate_id": _STR}, {}),
    ("ask_human", "human",
     "Ask the user about one missing item. Questions are limited. kind=confirm_candidate: the user listens to the "
     "candidates in `listen` and says which one is the original. kind=connect_drive: ask the user to connect a missing "
     "drive, then search that folder again. kind=other: anything else.",
     {"item_id": _STR, "question": _STR, "options": _LIST, "listen": _LIST,
      "kind": {"type": "string", "enum": ["confirm_candidate", "connect_drive", "other"]}}, {}),
    ("propose_plan", "plan",
     "Propose a copy plan from the confirmed items only. The user must approve it before anything is copied.", {}, {}),
    ("verify_links", "verify",
     "After the user relinked the files in Pro Tools, check what each missing item is linked to now.",
     {"source": {"type": "string", "enum": ["ptsl", "text"]}}, {}),
    ("finish", "finish",
     "End the run with a report. facts and suspects are check IDs. unknown lists what could not be confirmed. "
     "out_of_scope is true when the symptom is not about missing or mismatched files.",
     {"facts": _CHECKS, "suspects": _CHECKS, "unknown": _LIST, "out_of_scope": _BOOL, "summary": _STR}, {}),
)
_MODULE = {name: module for name, module, *_ in _TOOLS}
_REASON = {"type": "string", "description": "One line: why you chose this action now."}
_PY = {"string": str, "integer": int, "boolean": bool, "array": list}


def tool_specs(check_mode: str) -> list[dict]:
    return [{"name": name, "description": desc,
             "parameters": {"type": "object", "properties": {"reason": _REASON, **req, **opt},
                            "required": ["reason", *req]}}
            for name, _, desc, req, opt in _TOOLS if not (check_mode == "B" and name == "run_check")]


def _fits(value, schema: dict) -> bool:
    if type(value) is not _PY[schema["type"]] or value not in schema.get("enum", [value]):  # bool은 int가 아니다
        return False
    return schema["type"] != "array" or all(_fits(v, schema["items"]) for v in value)


def _bad_args(args, params: dict) -> str | None:
    if not isinstance(args, dict):
        return "인자가 객체가 아님"
    if missing := [k for k in params["required"] if k not in args]:
        return f"빠진 인자: {missing}"
    if wrong := [k for k, v in args.items() if k not in params["properties"] or not _fits(v, params["properties"][k])]:
        return f"모르는 인자이거나 값이 맞지 않음: {wrong}"
    return None


def _hide_paths(value, labels: list[tuple[str, str]]):
    """모델(외부 LLM)에 절대 경로를 보내지 않는다: 허용 폴더 → F1, 세션 폴더 → SESSION, 홈 → ~ (DESIGN 4.3)."""
    if isinstance(value, dict):
        return {k: _hide_paths(v, labels) for k, v in value.items()}
    if isinstance(value, list):
        return [_hide_paths(v, labels) for v in value]
    if isinstance(value, str):
        for path, label in labels:
            value = re.sub(re.escape(path) + r"(?=[/':\"]|$)", lambda _: label, value)
    return value


def dispatch(state, name: str, args: dict) -> dict:
    spec = next((s for s in tool_specs(state.config.get("check_mode", "A")) if s["name"] == name), None)
    if spec is None:
        return {"error": "unknown_tool"}
    if detail := _bad_args(args, spec["parameters"]):
        return {"error": "invalid_args", "detail": detail}
    try:
        fn = getattr(import_module(f"tools.{_MODULE[name]}"), name)
        result = fn(state, **{k: v for k, v in args.items() if k != "reason"})
    except Exception as e:  # noqa: BLE001 — 도구 오류로 루프를 멈추지 않는다 (CLAUDE.md 규칙 8)
        result = {"error": "tool_failed", "detail": f"{type(e).__name__}: {e}"}
    labels = [(f["path"], f["id"]) for f in state.config["allowed_folders"]]
    labels += [(str(Path(state.config["session_path"]).parent), "SESSION"), (str(Path.home()), "~")]
    return _hide_paths(result, sorted(labels, key=lambda x: -len(x[0])))  # 안쪽 폴더부터
