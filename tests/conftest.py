"""공용 테스트 도우미 (PLAN Task 3).

- mini(**over): 최소 시나리오 dict (DESIGN 11절 형식)
- scn: fixture. scn(spec) -> 생성된 시나리오 폴더 Path
"""
import copy
import os
import stat
from pathlib import Path

import pytest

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
