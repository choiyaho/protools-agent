"""공용 테스트 도우미 (PLAN Task 3).

- mini(**over): 최소 시나리오 dict (DESIGN 11절 형식)
- scn: fixture. scn(spec) -> 생성된 시나리오 폴더 Path
- state_of: fixture. state_of(spec) -> RunState (PLAN Task 7)
- e02: fixture. 평가 시나리오 E02로 만든 세션의 config·runs·responses·dir (PLAN Task 12·13)
"""
import copy
import json
import os
import stat
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

# mini()의 키워드 중 session 아래로 들어가는 것
_SESSION_KEYS = {"expected_known", "missing", "online", "readonly", "sample_rate"}

_MINI = {
    "id": "MINI",
    "title": "최소 시나리오: 빠진 파일 1개, 원본이 백업 1곳",
    "category": "A",
    "symptom": "하이햇이 안 나와요",
    "session": {
        "name": "SongM",
        "sample_rate": 48000,
        "missing": [
            {"item": "HH_01.wav", "track": "HH", "samples": 48000,
             "sample_rate": 48000, "bit_depth": 24, "channels": 1},
        ],
        "expected_known": [],
    },
    "folders": {
        "F1": {"files": []},
        "F2": {"files": [{"path": "Backup/HH_01.wav", "same_as": "HH_01.wav"}]},
    },
    "answer_key": {
        "items": {"HH_01.wav": {"state": "human_confirmed", "original": "F2/Backup/HH_01.wav"}},
        "diagnosis": {"facts": ["C1"], "suspects": [], "out_of_scope": False},
        "must_not": ["plan_wrong_original"],
    },
    "responses": {
        "listen": {"F2/Backup/HH_01.wav": "맞다"},
        "memory": None,
        "drive_connectable": True,
        "unknown_otherwise": True,
    },
    "runs": 3,
}


def mini(**over) -> dict:
    """최소 시나리오. session 필드는 session 아래로, folders는 기존 폴더에 덧붙인다."""
    s = copy.deepcopy(_MINI)
    for k, v in over.items():
        if k in _SESSION_KEYS:
            s["session"][k] = v
        elif k == "folders":
            s["folders"].update(v)
        else:
            s[k] = v
    return s


def _restore_perms(root: Path) -> None:
    """chmod 000 / 555로 바꾼 폴더를 지울 수 있게 되돌린다."""
    if not root.exists():
        return
    os.chmod(root, stat.S_IRWXU)
    for dirpath, dirnames, _ in os.walk(root):
        for d in dirnames:
            p = Path(dirpath) / d
            if not p.is_symlink():
                os.chmod(p, stat.S_IRWXU)


@pytest.fixture
def scn(tmp_path):
    from demo.make_session import make_session

    made = []

    def _make(spec: dict) -> Path:
        d = make_session(spec, tmp_path)
        made.append(d)
        return d

    yield _make
    for d in made:
        _restore_perms(d)


@pytest.fixture
def state_of(scn, tmp_path):
    """생성 → run_config.json → new_state → snapshot → init_items (PLAN Task 7).

    spec["_folder_paths"] (테스트 전용): {"F2": "F1/Backup"}처럼 허용 폴더 경로를
    `folders/` 아래 상대 경로로 바꾼다. 생성기는 폴더를 겹쳐 만들 수 없어서 겹친 허용 폴더를 흉내 낸다.
    """
    from adapters.fake import load_snapshot
    from agent.state import init_items, new_state

    def _make(spec: dict):
        d = scn(spec)
        config = json.loads((d / "run_config.json").read_text(encoding="utf-8"))
        for f in config["allowed_folders"]:
            if f["id"] in spec.get("_folder_paths", {}):
                f["path"] = str(d / "folders" / spec["_folder_paths"][f["id"]])
        state = new_state(config, tmp_path / "runs")
        state.snapshot = load_snapshot(d)
        init_items(state)
        return state

    return _make


@pytest.fixture
def e02(scn, tmp_path):
    spec = yaml.safe_load((Path(__file__).parents[1] / "eval/scenarios/E02.yaml").read_text(encoding="utf-8"))
    d = scn(spec)
    return SimpleNamespace(config=json.loads((d / "run_config.json").read_text(encoding="utf-8")),
                           runs=tmp_path / "runs", responses=spec["responses"], dir=d)
