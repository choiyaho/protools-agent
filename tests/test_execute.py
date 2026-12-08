"""PLAN Task 9 테스트: 계획·승인·실행·되돌리기 (tools/plan.py, safety/execute.py).

기대값: PLAN Task 9, SPEC F7(쓰기 허용 목록)·F8(실행 순서)·F10(되돌리기), DESIGN 7절.
사람 확인은 state.answers에 기록을 직접 넣고 refresh_item. send2trash는 가짜.
"""
import hashlib
from pathlib import Path

import pytest

import safety.writeguard as wg
from conftest import mini
from safety.execute import approve, execute_plan, undo_copies
from safety.writeguard import backup_dir, recovery_dir, run_dir
from tools.inspect import inspect_candidate
from tools.plan import propose_plan
from tools.search import refresh_item, search_candidates

_AUDIO = {"samples": 48000, "sample_rate": 48000, "bit_depth": 24, "channels": 1}


@pytest.fixture(autouse=True)
def fake_trash(monkeypatch):
    """실제 휴지통에 넣지 않고 경로만 기록한다."""
    calls = []
    monkeypatch.setattr(wg, "send2trash", lambda p: calls.append(str(p)))
    return calls


# ---------------------------------------------------------------- 시나리오와 상태 만들기

def _missing(*names: str) -> list[dict]:
    return [{"item": n, "track": n.split("_")[0], **_AUDIO} for n in names]


def _two_items(**over) -> dict:
    """빠진 HH_01.wav(M001)·SN_01.wav(M002), 원본은 둘 다 F2/Backup."""
    return mini(missing=_missing("HH_01.wav", "SN_01.wav"),
                folders={"F2": {"files": [{"path": "Backup/HH_01.wav", "same_as": "HH_01.wav"},
                                          {"path": "Backup/SN_01.wav", "same_as": "SN_01.wav"}]}},
                **over)


def _search_and_inspect(st, *item_ids: str) -> None:
    for item_id in item_ids:
        search_candidates(st, item_id, "F2")
        for c in st.registry.all(item_id):
            inspect_candidate(st, c["candidate_id"])


def _confirm(st, item_id: str, path_part: str = "") -> None:
    """item_id의 후보 중 경로에 path_part가 든 첫 후보를 사람이 "맞다"(미리듣기)로 확인한다."""
    c = next(c for c in st.registry.all(item_id) if path_part in c["path"])
    st.answers.append({"item_id": item_id, "candidate_id": c["candidate_id"], "verdict": "confirm",
                       "basis": {"type": "listen", "note": "", "at": "2026-12-10T10:00:00+09:00"},
                       "superseded": False})
    assert refresh_item(st, item_id) == "human_confirmed"


def _approved(st):
    propose_plan(st)
    approve(st, True)
    return st


@pytest.fixture
def confirmed_and_open(state_of):
    """M001 human_confirmed, M002는 조사만 해서 needs_human."""
    st = state_of(_two_items())
    _search_and_inspect(st, "M001", "M002")
    _confirm(st, "M001")
    return st


@pytest.fixture
def two_kicks(state_of):
    """M001·M002 둘 다 "Kick_01.wav", 원래 경로 다름, 둘 다 human_confirmed (M001 ↔ F2/A, M002 ↔ F2/B).

    생성기는 같은 이름 항목의 original_path를 똑같이 만들어서 M002만 여기서 바꾼다 (12/09 학생 결정).
    """
    spec = mini(missing=_missing("Kick_01.wav", "Kick_01.wav"),
                folders={"F2": {"files": [{"path": "A/Kick_01.wav", "same_as": "Kick_01.wav"},
                                          {"path": "B/Kick_01.wav", "same_as": "Kick_01.wav", "variant": 1}]}})
    st = state_of(spec)
    st.snapshot["missing"][1]["original_path"] = "/Volumes/Old2/SongM/Audio Files/Kick_01.wav"
    _search_and_inspect(st, "M001", "M002")
    _confirm(st, "M001", "/A/")
    _confirm(st, "M002", "/B/")
    return st


@pytest.fixture
def planned(state_of):
    """M001 하나가 human_confirmed이고 계획만 제안된 상태 (승인 전)."""
    st = state_of(mini())
    _search_and_inspect(st, "M001")
    _confirm(st, "M001")
    propose_plan(st)
    return st


@pytest.fixture
def approved(planned):
    approve(planned, True)
    return planned


@pytest.fixture
def approved_readonly(state_of):
    """E17: 세션 폴더가 chmod 555. 계획·승인까지 (쓰기는 runs/에만 하므로 가능)."""
    st = state_of(mini(readonly=True))
    _search_and_inspect(st, "M001")
    _confirm(st, "M001")
    return _approved(st)


@pytest.fixture
def approved_two(state_of):
    """M001·M002 둘 다 human_confirmed, 계획 승인까지."""
    st = state_of(_two_items())
    _search_and_inspect(st, "M001", "M002")
    _confirm(st, "M001")
    _confirm(st, "M002")
    return _approved(st)


@pytest.fixture
def executed_two(approved_two):
    r = execute_plan(approved_two)
    assert r["status"] == "executed" and r["copied"] == 2
    return approved_two


# ---------------------------------------------------------------- 파일 도우미

def tree(root: Path) -> list[tuple[str, str]]:
    """root 아래 파일의 (상대 경로, sha256) 정렬 목록. root가 없으면 []."""
    root = Path(root)
    if not root.exists():
        return []
    return sorted((str(p.relative_to(root)), hashlib.sha256(p.read_bytes()).hexdigest())
                  for p in root.rglob("*") if p.is_file())


def touch_bytes(p: Path) -> None:
    """내용을 바꾼다 (읽을 때와 다른 .ptx 흉내)."""
    with open(p, "ab") as f:
        f.write(b"edited")


def ptx(st) -> Path:
    return Path(st.snapshot["session"]["path"])


def read_run_file(st, name: str) -> str:
    return (run_dir(st.wctx) / name).read_text(encoding="utf-8")


def append_byte(p: Path) -> None:
    with open(p, "ab") as f:
        f.write(b"\0")


def source_of(st, item_id: str) -> Path:
    """계획에 고정된 그 항목의 원본 경로 (DESIGN 7절 items[].source)."""
    return Path(next(i["source"] for i in st.plan["items"] if i["item_id"] == item_id))


def tree_outside_allowlist(st) -> list[tuple[str, str]]:
    """시나리오 폴더 전체에서 SPEC F7 허용 위치(복구·백업 폴더)를 뺀 (상대 경로, sha256) 목록.

    runs/는 시나리오 폴더 밖(tmp/runs)이고, 휴지통은 이 테스트에서 쓰지 않는다.
    """
    root = Path(st.wctx.session_folder).parent.parent  # <시나리오>/session/<이름>
    allowed = (recovery_dir(st.wctx), backup_dir(st.wctx).parent)
    return [(rel, h) for rel, h in tree(root)
            if not any((root / rel).is_relative_to(a) for a in allowed)]


def tamper(p: Path) -> None:
    """복사본 내용을 바꿔 기록한 해시와 다르게 만든다."""
    append_byte(p)


def copy_of(st, item_id: str) -> Path:
    """계획의 목적지 = 실행이 만든 복사본."""
    return Path(next(i["dest"] for i in st.plan["items"] if i["item_id"] == item_id))


# ---------------------------------------------------------------- 테스트 (PLAN Task 9)

def test_plan_includes_only_confirmed(confirmed_and_open):
    p = propose_plan(st := confirmed_and_open)
    assert p["included"] == 1 and p["data"]["excluded"][0]["state"] == "needs_human"


def test_plan_same_names(two_kicks):  # M001·M002 둘 다 "Kick_01.wav", 원래 경로 다름, 둘 다 human_confirmed
    propose_plan(two_kicks)
    assert {i["dest"].split("/")[-2] for i in two_kicks.plan["items"]} == {"M001", "M002"}


def test_needs_approval(planned):
    assert execute_plan(planned)["reason"] == "not_approved" and not recovery_dir(planned.wctx).exists()


def test_rejected(planned):
    approve(planned, False)
    assert execute_plan(planned)["ok"] is False


def test_twice(approved):
    execute_plan(approved)
    snap = tree(recovery_dir(approved.wctx))
    assert execute_plan(approved)["reason"] == "already_executed" and tree(recovery_dir(approved.wctx)) == snap


def test_ptx_changed(approved):
    touch_bytes(ptx(approved))
    r = execute_plan(approved)
    assert r["status"] == "invalidated" and not backup_dir(approved.wctx).exists()


def test_backup_failed(approved_readonly):  # E17: 세션 폴더 chmod 555
    r = execute_plan(approved_readonly)
    assert r["status"] == "backup_failed" and r["copied"] == 0 and "backup_failed" in read_run_file(approved_readonly, "execution.json")


def test_item_changed(approved_two):
    append_byte(source_of(approved_two, "M001"))
    r = execute_plan(approved_two)
    assert r["status"] == "partially_failed" and r["items"]["M001"]["result"] == "invalid" and r["items"]["M002"]["result"] == "copied"


def test_originals_untouched(approved):
    before = tree_outside_allowlist(approved)
    execute_plan(approved)
    assert tree_outside_allowlist(approved) == before


def test_undo_only_matching(executed_two):
    tamper(copy_of(executed_two, "M001"))
    r = undo_copies(executed_two)
    assert r["trashed"] == ["M002"] and r["skipped"] == ["M001"]
