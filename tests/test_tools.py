"""PLAN Task 11 테스트: 도구 묶음·사람 질문 (tools/__init__.py, session.py, human.py, eval/responder.py).

시나리오는 conftest의 mini() 위에 폴더와 응답 은행만 바꿔 만든다. 빠진 항목 M001 = HH_01.wav.
"""
import json
from pathlib import Path

import pytest

import tools.search
from conftest import mini
from eval.responder import BankResponder
from tools import dispatch, tool_specs
from tools.human import ask_human, record_answer
from tools.search import search_candidates
from tools.session import read_session

ARGS = {"reason": "x", "item_id": "M001", "folder_id": "F2"}


def names(specs: list[dict]) -> list[str]:
    return [s["name"] for s in specs]


def boom(*args, **kwargs):
    raise RuntimeError("boom")


# ---------------------------------------------------------------- 시나리오와 상태 만들기

def _bank(state_of, spec: dict):
    """state_of에 시나리오의 응답 은행을 붙인다. 시나리오 폴더 = <세션 .ptx>의 세 단계 위."""
    st = state_of(spec)
    st.responder = BankResponder(spec["responses"], Path(st.config["session_path"]).parents[2])
    return st


def _two_spec(c001_answer: str) -> dict:
    """후보 2개: C001 = F2/Backup (listen 맵에 있음), C002 = F2/Other (맵에 없음).

    정답표의 원본은 일부러 C002다. 응답 은행이 정답표를 본다면 C002에 "맞다"라고 답해 들킨다.
    """
    spec = mini(folders={"F2": {"files": [{"path": "Backup/HH_01.wav", "same_as": "HH_01.wav"},
                                          {"path": "Other/HH_01.wav", "same_as": "HH_01.wav", "variant": 1}]}})
    spec["answer_key"]["items"]["HH_01.wav"]["original"] = "F2/Other/HH_01.wav"
    spec["responses"]["listen"] = {"F2/Backup/HH_01.wav": c001_answer}
    return spec


def _searched(st):
    search_candidates(st, "M001", "F2")
    assert [(c["candidate_id"], c["rel"]) for c in st.registry.all("M001")] == [
        ("C001", "Backup/HH_01.wav"), ("C002", "Other/HH_01.wav")]
    return st


@pytest.fixture
def bank_state(state_of):
    return _searched(_bank(state_of, _two_spec("맞다")))


@pytest.fixture
def bank_state_unknown(state_of):
    return _searched(_bank(state_of, _two_spec("모름")))


@pytest.fixture
def bank_state_deny(state_of):
    return _searched(_bank(state_of, _two_spec("아니다")))


@pytest.fixture
def two_cands(state_of):
    """후보 2개, 응답 은행 없음."""
    return _searched(state_of(_two_spec("맞다")))


@pytest.fixture
def e08_state(state_of):
    """E08과 같은 모양: F2 드라이브가 미연결이고, 연결할 수 있다."""
    return _bank(state_of, mini(folders={"F2": {"offline": True, "files": [
        {"path": "Backup/HH_01.wav", "same_as": "HH_01.wav"}]}}))


def ask(st, kind: str = "other") -> dict:
    return ask_human(st, item_id="M001", question="질문", options=["예", "아니요", "모름"], listen=[], kind=kind)


def ask_listen(st, candidate_id: str) -> dict:
    return ask_human(st, item_id="M001", question="이 파일이 맞나요?", options=["맞다", "아니다", "모름"],
                     listen=[candidate_id], kind="confirm_candidate")


def confirm(st, candidate_id: str) -> None:
    record_answer(st, "M001", {"answers": [{"candidate_id": candidate_id, "verdict": "confirm",
                                            "basis": "listen", "note": ""}]})


def last_answer(st) -> dict:
    return st.answers[-1]


def states(st) -> dict[str, str]:
    return {c["candidate_id"]: c["verdict"]["state"] for c in st.registry.all("M001")}


# ---------------------------------------------------------------- 테스트 (PLAN Task 11)

def test_specs_have_reason():
    assert all("reason" in s["parameters"]["required"] for s in tool_specs("A"))


def test_mode_b(state_of):
    assert "run_check" not in names(tool_specs("B"))
    assert len(read_session(state_of(mini(check_mode="B")))["checks"]) == 4


def test_unknown_tool(state_of):
    assert dispatch(state_of(mini()), "rm_rf", {"reason": "x"})["error"] == "unknown_tool"


def test_missing_arg(state_of):
    assert dispatch(state_of(mini()), "search_candidates", {"reason": "x"})["error"] == "invalid_args"


def test_tool_exception(state_of, monkeypatch):
    monkeypatch.setattr(tools.search, "search_candidates", boom)
    assert dispatch(st := state_of(mini()), "search_candidates", ARGS)["error"] == "tool_failed"


def test_question_limit(bank_state):
    [ask(bank_state) for _ in range(5)]
    assert ask(bank_state)["error"] == "question_limit" and bank_state.counters["questions"] == 5


def test_bank_listen(bank_state):
    ask_listen(bank_state, "C001")
    assert bank_state.items["M001"]["state"] == "human_confirmed"


def test_bank_unknown(bank_state_unknown):
    ask_listen(bank_state_unknown, "C001")
    assert bank_state_unknown.items["M001"]["state"] == "hold"


def test_bank_deny(bank_state_deny):
    ask_listen(bank_state_deny, "C001")
    assert bank_state_deny.registry.get("C001")["verdict"]["state"] == "rejected"


def test_bank_connect(e08_state):
    ask(e08_state, kind="connect_drive")
    assert search_candidates(e08_state, "M001", "F2")["total"] == 1


def test_bank_ignores_answer_key(bank_state):
    ask_listen(bank_state, "C002")
    assert last_answer(bank_state)["verdict"] == "unknown"  # C002는 listen 맵에 없음


def test_latest_confirm_wins(two_cands):
    confirm(two_cands, "C001")
    confirm(two_cands, "C002")
    assert states(two_cands) == {"C001": "condition_match", "C002": "human_confirmed"}


def test_drive_unknown_not_hold(state_of):  # 12/11 추가 (학생 결정): E15 모양. 드라이브 질문의 "모름"은 hold가 아니다
    st = _bank(state_of, mini(folders={"F2": {"unreadable": True, "files": [
        {"path": "Backup/HH_01.wav", "same_as": "HH_01.wav"}]}}))
    for folder_id in ("F1", "F2"):
        search_candidates(st, "M001", folder_id)
    r = ask(st, kind="connect_drive")  # 옮길 _offline 폴더가 없으므로 drive_connectable: true여도 "모름"
    assert "error" not in r and "connected" not in r and st.counters["questions"] == 1
    assert st.items["M001"]["state"] == "search_incomplete"


def test_dispatch_hides_paths(bank_state):  # 12/11 추가 (Task 12 세션): 모델에 절대 경로를 보내지 않는다 (DESIGN 4.3)
    ask_listen(bank_state, "C001")
    r = dispatch(bank_state, "propose_plan", {"reason": "x"})
    folders = [f["path"] for f in bank_state.config["allowed_folders"]] + [str(bank_state.wctx.session_folder)]
    assert r["included"] == 1 and not [p for p in folders if p in json.dumps(r, ensure_ascii=False)]
    assert bank_state.plan["items"][0]["source"] == str(Path(folders[1]) / "Backup/HH_01.wav")


def test_c2_ignores_own_versions(state_of):  # 12/11 추가 (Task 12 세션): 같은 세션의 다른 버전은 다른 프로젝트가 아니다
    st = state_of(mini(online=[{"item": "BASS_01.wav", "samples": 48000, "sample_rate": 48000,
                                "bit_depth": 24, "channels": 1, "where": "session"}]))
    (Path(st.wctx.session_folder) / "SongM v2.ptx").write_bytes(b"other version")
    assert dispatch(st, "run_check", {"reason": "x", "check": "C2"})["result"] == "none"


def test_other_answer(two_cands):  # 12/13 추가 (Task 16): 자유 질문의 답을 모델에 전달하고, 후보 상태는 바꾸지 않는다
    for c in ("C001", "C002"):
        dispatch(two_cands, "inspect_candidate", {"reason": "x", "candidate_id": c})
    before = states(two_cands), two_cands.items["M001"]["state"]
    ask(two_cands, kind="other")
    r = record_answer(two_cands, "M001", {"choice": "베이스", "note": "2절부터"})
    assert (r["data"]["choice"], r["data"]["note"]) == ("베이스", "2절부터")
    assert (states(two_cands), two_cands.items["M001"]["state"]) == before and two_cands.answers == []
