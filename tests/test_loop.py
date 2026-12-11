"""PLAN Task 12 테스트: 루프·trace·한도 (agent/llm.py, trace.py, prompt.py, loop.py).

실제 LLM 없이 FakeLLM의 대본으로 돌린다. 시나리오는 conftest의 e02 (평가 시나리오 E02).
finish·render_report는 Task 15라서 finished로 끝나는 경우는 보지 않는다.
"""
import itertools
import json
import time

import pytest

from agent.llm import FakeLLM
from agent.loop import resume, start_run, step_until_pause
from eval.responder import BankResponder
from safety.writeguard import run_dir

KINDS = {"config", "observation", "tool_call", "tool_result", "human", "gate", "state", "limit", "error", "finish"}
LISTEN_YES = {"answers": [{"candidate_id": "C001", "verdict": "confirm", "basis": "listen", "note": ""}]}

_ids = itertools.count(1)


# ---------------------------------------------------------------- FakeLLM이 돌려줄 응답

def call(name: str, **args) -> dict:
    """도구 하나를 부르는 응답."""
    return {"text": None, "tool_calls": [{"id": f"call-{next(_ids)}", "name": name,
                                          "arguments": {"reason": f"{name}을 고른 이유", **args}}]}


def text_only() -> dict:
    return {"text": "도구 없이 말만 한다", "tool_calls": []}


def search_call() -> dict:
    return call("search_candidates", item_id="M001", folder_id="F2")


_LOOK = [call("read_session"), call("run_check", check="C1"), search_call(), call("inspect_candidate", candidate_id="C001")]
_ASK = call("ask_human", item_id="M001", question="이 파일이 맞나요?", options=["맞다", "아니다", "모름"],
            listen=["C001"], kind="confirm_candidate")
_PLAN = call("propose_plan")
E02_SCRIPT = [*_LOOK, _ASK, _PLAN]


# ---------------------------------------------------------------- 실행과 기록 읽기

def run_e02(e02):
    st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
    step_until_pause(st, FakeLLM(E02_SCRIPT))
    return st


@pytest.fixture
def ran_e02(e02):
    return run_e02(e02)


def trace_text(st) -> str:
    return (run_dir(st.wctx) / "trace.jsonl").read_text(encoding="utf-8")


def trace_lines(st) -> list[dict]:
    return [json.loads(line) for line in trace_text(st).splitlines()]


def count(st, kind: str) -> int:
    return sum(line["kind"] == kind for line in trace_lines(st))


def tool_messages(st) -> list[dict]:
    return [m for m in st.messages if m["role"] == "tool"]


def result_of(st, n: int) -> dict:
    """n번째 도구 결과 (0부터)."""
    return json.loads(tool_messages(st)[n]["content"])


# ---------------------------------------------------------------- 테스트 (PLAN Task 12)

def test_e02_fake_to_plan(e02):  # 대본: read_session, run_check C1, search M001 F2, inspect C001, ask_human(listen C001), propose_plan + BankResponder
    st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
    assert step_until_pause(st, FakeLLM(E02_SCRIPT)) == "waiting_approval" and st.plan and len(st.plan["items"]) == 1


def test_trace_reasons(ran_e02):
    lines = trace_lines(ran_e02)
    assert all(l["reason"] for l in lines if l["kind"] == "tool_call") and {l["kind"] for l in lines} <= KINDS  # DESIGN 8.1
    assert count(ran_e02, "tool_call") == len(E02_SCRIPT)  # 12/11 추가: 줄이 없으면 위 all()은 그냥 통과한다


def test_tool_limit(e02):
    st = start_run({**e02.config, "limits": {"tool_calls": 40, "questions": 5, "seconds": 600}}, e02.runs)
    assert step_until_pause(st, FakeLLM([search_call()] * 41)) == "limit" and count(st, "tool_result") == 40


def test_time_limit(e02):
    st = start_run({**e02.config, "limits": {"tool_calls": 40, "questions": 5, "seconds": 0}}, e02.runs)
    assert step_until_pause(st, FakeLLM(E02_SCRIPT)) == "limit" and count(st, "tool_call") == 0


def test_no_tool_twice(e02):
    assert step_until_pause(start_run(e02.config, e02.runs), FakeLLM([text_only(), text_only()])) == "error"


def test_pause_resume(e02):
    st = start_run(e02.config, e02.runs)
    llm = FakeLLM(E02_SCRIPT)
    assert step_until_pause(st, llm) == "waiting_human"
    resume(st, {"type": "answer", "answer": LISTEN_YES})
    assert step_until_pause(st, llm) == "waiting_approval"


def test_no_secret_in_trace(e02, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-SENTINEL")
    st = run_e02(e02)
    assert "SENTINEL" not in trace_text(st)


def test_unknown_tool_continues(e02):
    st = start_run(e02.config, e02.runs)
    step_until_pause(st, FakeLLM([call("rm_rf"), *E02_SCRIPT]))
    assert result_of(st, 0)["error"] == "unknown_tool" and st.status in ("waiting_human", "waiting_approval")


# ---------------------------------------------------------------- 12/11 추가 (학생 결정)

def test_wait_time_not_counted(e02, monkeypatch):  # 사람을 기다린 시간은 limits.seconds에 넣지 않는다
    st = start_run(e02.config, e02.runs)
    llm = FakeLLM(E02_SCRIPT)
    assert step_until_pause(st, llm) == "waiting_human"
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 1000)  # 한도는 600초
    resume(st, {"type": "answer", "answer": LISTEN_YES})
    assert step_until_pause(st, llm) == "waiting_approval"


def test_rest_skipped_on_pause(e02):  # 한 응답의 호출 중간에 멈추면 나머지는 실행하지 않는다
    both = {"text": None, "tool_calls": _ASK["tool_calls"] + _PLAN["tool_calls"]}
    st = start_run(e02.config, e02.runs)
    assert step_until_pause(st, FakeLLM([*_LOOK, both])) == "waiting_human" and st.plan is None
    resume(st, {"type": "answer", "answer": LISTEN_YES})
    ask_id, plan_id = (c["id"] for c in both["tool_calls"])
    results = {i: [json.loads(m["content"]) for m in tool_messages(st) if m["tool_call_id"] == i] for i in (ask_id, plan_id)}
    assert len(results[ask_id]) == 1 and len(results[plan_id]) == 1  # 호출 하나에 결과 하나
    assert results[plan_id][0]["error"] == "skipped"
    assert st.counters["tool_calls"] == len(_LOOK) + 1  # 건너뛴 호출은 세지 않는다


def test_llm_exception(e02):  # CLAUDE.md 규칙 8
    class BrokenLLM:
        def chat(self, messages, tools):
            raise RuntimeError("LLM 연결 실패")

    st = start_run(e02.config, e02.runs)
    assert step_until_pause(st, BrokenLLM()) == "error" and count(st, "error") >= 1
