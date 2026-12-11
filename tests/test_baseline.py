"""PLAN Task 14 테스트: 규칙 기준선 (eval/baseline.py). 평가 시나리오를 응답 은행과 함께 실제 루프·도구로 돌린다."""
import copy
import json
import sys
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType

import pytest
import yaml

from agent.loop import resume, start_run, step_until_pause
from eval.baseline import RuleBaselineLLM
from eval.responder import BankResponder
from safety.execute import approve, execute_plan
from safety.writeguard import run_dir
from tools import tool_specs

SCENARIOS = Path(__file__).parents[1] / "eval/scenarios"


# ---------------------------------------------------------------- 실행

@pytest.fixture(autouse=True)
def fake_finish(monkeypatch):
    """tools/finish.py는 Task 15에서 만든다. 그때부터는 진짜를 쓴다 (12/11 학생 결정)."""
    if find_spec("tools.finish"):
        return

    def finish(state, **args):
        state.status = "finished"
        return {"ok": True}

    module = ModuleType("tools.finish")
    module.finish = finish
    monkeypatch.setitem(sys.modules, "tools.finish", module)


@pytest.fixture
def baseline(scn, tmp_path):
    """baseline(시나리오 ID) -> (멈춘 state, llm). scn이 부를 때마다 세션 폴더를 새로 만든다."""
    def _run(eid: str):
        spec = yaml.safe_load((SCENARIOS / f"{eid}.yaml").read_text(encoding="utf-8"))
        d = scn(spec)
        config = json.loads((d / "run_config.json").read_text(encoding="utf-8"))
        st, llm = start_run(config, tmp_path / "runs", BankResponder(spec["responses"], d)), RuleBaselineLLM()
        step_until_pause(st, llm)
        return st, llm

    return _run


@pytest.fixture
def run_baseline(baseline):
    return lambda eid: baseline(eid)[0].status


@pytest.fixture
def run_baseline_trace(baseline):
    return lambda eid: baseline(eid)[0]


@pytest.fixture
def call_sequence(baseline):
    return lambda eid: calls(baseline(eid)[0])


# ---------------------------------------------------------------- 기록 읽기

def tool_call_lines(st) -> list[dict]:
    lines = (run_dir(st.wctx) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    return [x for x in map(json.loads, lines) if x["kind"] == "tool_call"]


def calls(st) -> list[tuple[str, dict]]:
    """부른 도구와 인자 (순서대로)."""
    found = [(x["tool"], x["args"]) for x in tool_call_lines(st)]
    assert found, f"부른 도구가 없다 (status: {st.status})"  # 아무것도 안 해도 통과하는 테스트를 막는다
    return found


def args_of(st, tool: str, **match) -> list[dict]:
    return [a for name, a in calls(st) if name == tool and match.items() <= a.items()]


def called_tools(st) -> set[str]:
    return {name for name, _ in calls(st)}


def names(specs) -> set[str]:
    return {s["name"] for s in specs}


# ---------------------------------------------------------------- 테스트 (PLAN Task 14)

def test_baseline_runs(run_baseline):
    assert all(run_baseline(e) in ("waiting_approval", "finished") for e in ("E02", "E13", "E15"))  # eval/scenarios


def test_same_tools(run_baseline_trace):
    assert called_tools(run_baseline_trace("E02")) <= names(tool_specs("A"))


def test_deterministic(call_sequence):
    assert call_sequence("E06") == call_sequence("E06")


# ---------------------------------------------------------------- 12/11 추가 (학생 결정)

def test_reason_and_ids(baseline):
    st, _ = baseline("E02")
    turns = [m["tool_calls"] for m in st.messages if m.get("tool_calls")]
    ids = [c["id"] for turn in turns for c in turn]
    assert ids and len(set(ids)) == len(ids) and all(len(turn) == 1 for turn in turns)  # 한 번에 도구 하나
    assert {x["reason"] for x in tool_call_lines(st)} == {"baseline rule"}


def test_reconnect_searches_again(baseline):
    st, _ = baseline("E08")
    assert len(args_of(st, "ask_human", kind="connect_drive")) == 1 and st.status == "waiting_approval"
    assert [Path(i["source"]).parts[-3:] for i in st.plan["items"]] == [("F2", "SongE08_0612", "HH_01.wav")]


def test_pages_and_listen(baseline):  # 원본은 6번째 후보라 기준선은 못 찾는 것이 맞다
    st, _ = baseline("E14")
    assert [a["page"] for a in args_of(st, "list_candidates")] == [0, 1]
    assert sorted(a["candidate_id"] for a in args_of(st, "inspect_candidate")) == [f"C{n:03d}" for n in range(1, 8)]
    assert [a["listen"] for a in args_of(st, "ask_human", kind="confirm_candidate")] == [["C001", "C002"]]
    assert st.status == "finished"


def test_finish_args(baseline):
    st, _ = baseline("E10")
    (a,) = args_of(st, "finish")
    assert (a["facts"], a["suspects"], a["out_of_scope"]) == ([], ["C3"], False)
    st, _ = baseline("E13")  # facts·unknown이 늘 빈 목록이면 여기서 걸린다
    (a,) = args_of(st, "finish")
    assert (a["facts"], a["suspects"], a["unknown"]) == (["C1"], [], ["M001"])


def test_resume(baseline):
    st, llm = baseline("E02")
    assert st.status == "waiting_approval"
    before = len(calls(st))
    approve(st, True)
    assert execute_plan(st)["status"] == "executed"
    # snapshot을 꼭 준다: 없으면 Task 15의 verify_links가 실제 Pro Tools에 연결하려고 한다
    resume(st, {"type": "relinked", "kept_default": True, "snapshot": copy.deepcopy(st.snapshot)})
    step_until_pause(st, llm)
    after = calls(st)[before:]
    assert [name for name, _ in after] == ["verify_links", "finish"] and after[0][1] == {"source": "ptsl"}

    st, llm = baseline("E02")
    before = len(calls(st))
    approve(st, False)
    resume(st, {"type": "plan_outcome"})
    step_until_pause(st, llm)
    assert [name for name, _ in calls(st)[before:]] == ["finish"]
