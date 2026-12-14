"""실행 상태 (PLAN Task 7 RunState). 파일을 쓰지 않는다: 실행 폴더는 writeguard가 처음 쓸 때 생긴다."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from safety.writeguard import WriteContext
from tools.registry import CandidateRegistry


@dataclass
class RunState:
    config: dict
    wctx: WriteContext
    snapshot: dict | None = None
    registry: CandidateRegistry = field(default_factory=CandidateRegistry)
    answers: list[dict] = field(default_factory=list)
    items: dict[str, dict] = field(default_factory=dict)  # DESIGN 2.4 ItemStatus
    plan: dict | None = None
    execution: dict | None = None
    report: dict | None = None
    counters: dict = field(default_factory=lambda: {"tool_calls": 0, "questions": 0})
    deadline: float = 0.0
    paused_at: float = 0.0  # 사람을 기다리기 시작한 시각 (0이면 기다리지 않음)
    status: str = "running"
    pending: dict | None = None
    messages: list[dict] = field(default_factory=list)
    responder: object | None = None
    trace: object | None = None
    kept_default: bool | None = None
    relink_snapshot: dict | None = None
    links: dict | None = None  # verify_links의 마지막 결과
    restore: dict | None = None  # restore_in_place의 마지막 결과


def new_run_id(runs_dir: Path, now: datetime) -> str:
    """R-YYYYMMDD-NNNN. runs_dir에 있는 그날 번호의 다음."""
    day = now.strftime("%Y%m%d")
    pat = re.compile(rf"^R-{day}-(\d{{4}})$")
    try:
        nums = [int(m.group(1)) for p in Path(runs_dir).iterdir() if (m := pat.match(p.name))]
    except OSError:  # 아직 없는 폴더
        nums = []
    return f"R-{day}-{max(nums, default=0) + 1:04d}"


def new_state(config: dict, runs_dir: Path, responder=None) -> RunState:
    run_id = config.get("run_id") or new_run_id(runs_dir, datetime.now())
    config = {**config, "run_id": run_id}
    wctx = WriteContext(run_id, Path(config["session_path"]).parent, Path(runs_dir), {})
    seconds = (config.get("limits") or {}).get("seconds", 600)
    return RunState(config=config, wctx=wctx, deadline=time.time() + seconds, responder=responder)


def init_items(state: RunState) -> None:
    """빠진 항목마다 ItemStatus: 모든 허용 폴더 not_yet, state unsearched."""
    fids = [f["id"] for f in state.config.get("allowed_folders") or []]
    state.items = {
        m["item_id"]: {"item_id": m["item_id"], "state": "unsearched", "chosen": None,
                       "folders": {f: "not_yet" for f in fids}, "candidate_count": 0, "warnings": []}
        for m in (state.snapshot or {}).get("missing") or []
    }
