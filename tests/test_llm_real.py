"""PLAN Task 13 테스트: RealLLM(Gemini)과 load_env (agent/llm.py).

SDK(google.genai)를 import하지 않고 FakeClient로 본다. from_env는 SDK와 .env가 필요해 live 테스트만 부른다.
"""
import copy
import os
from types import SimpleNamespace
from unittest import mock

import pytest

from agent.llm import RealLLM, load_env
from agent.loop import start_run, step_until_pause
from eval.responder import BankResponder
from tools import tool_specs

MSGS = [{"role": "system", "content": "시스템 규칙"}, {"role": "user", "content": "하이햇이 안 나와요"}]


# ---------------------------------------------------------------- 가짜 Gemini 응답

def part(text=None, thought=None, thought_signature=None, function_call=None):
    return SimpleNamespace(text=text, thought=thought, thought_signature=thought_signature, function_call=function_call)


def fc(name, args, id=None, sig=None):
    """도구 호출 part."""
    return part(function_call=SimpleNamespace(id=id, name=name, args=args), thought_signature=sig)


def candidate(content, finish_reason="STOP"):
    return SimpleNamespace(candidates=[SimpleNamespace(content=content, finish_reason=finish_reason)])


def response(*parts):
    return candidate(SimpleNamespace(role="model", parts=list(parts)))


class FakeClient:
    """client.models.generate_content(**kwargs): kwargs를 기록하고 정해진 응답을 순서대로 준다."""

    def __init__(self, *responses):
        self.requests, self._responses = [], iter(responses)
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, **kwargs):
        self.requests.append(copy.deepcopy(kwargs))  # 나중에 바뀐 메시지를 보지 않게
        return next(self._responses)


def real(*responses) -> RealLLM:
    return RealLLM(client=FakeClient(*responses), model="test-model")


# ---------------------------------------------------------------- 요청과 메시지 읽기

def declarations(req) -> list[dict]:
    return [d for t in req["config"]["tools"] for d in t["function_declarations"]]


def tool_names(req) -> list[str]:
    return [d["name"] for d in declarations(req)]


def names(specs) -> list[str]:
    return [s["name"] for s in specs]


def calls_in(req) -> list[dict]:
    """요청에 들어 있는 도구 호출 part 전부 (순서대로)."""
    return [p for c in req["contents"] for p in c["parts"] if "function_call" in p]


def assistant(content, *calls) -> dict:
    m = {"role": "assistant", "content": content}
    return {**m, "tool_calls": list(calls)} if calls else m


def tool_call(id, name, **args) -> dict:
    return {"id": id, "name": name, "arguments": args}


# ---------------------------------------------------------------- 요청 만들기

def test_convert_tools():
    req = RealLLM(client=FakeClient(), model="test-model").build_request(MSGS, tool_specs("A"))
    assert tool_names(req) == names(tool_specs("A"))
    assert [d["parameters_json_schema"] for d in declarations(req)] == [s["parameters"] for s in tool_specs("A")]


def test_system_prompt_separate():
    req = real().build_request(MSGS, tool_specs("A"))
    assert req["model"] == "test-model" and req["config"]["system_instruction"] == "시스템 규칙"
    assert req["contents"] == [{"role": "user", "parts": [{"text": "하이햇이 안 나와요"}]}]
    assert req["config"]["automatic_function_calling"] == {"disable": True}


def test_signature_round_trip(e02):  # 서명을 돌려보내지 않으면 Gemini가 400 오류를 낸다
    client = FakeClient(
        response(fc("read_session", {"reason": "먼저 읽는다"}, id="g1", sig=b"SIG"),
                 fc("run_check", {"reason": "빠진 것 확인", "check": "C1"}, id="g2")),  # 서명은 첫 호출에만 온다
        response(fc("ask_human", {"reason": "여기서 멈춘다", "item_id": "M001", "question": "?", "options": [],
                                  "listen": [], "kind": "other"}, id="g3")))
    st = start_run(e02.config, e02.runs)
    assert step_until_pause(st, RealLLM(client=client, model="test-model")) == "waiting_human"
    first, second = calls_in(client.requests[1])
    assert first["function_call"]["name"] == "read_session" and first["thought_signature"] == b"SIG"
    assert second["function_call"]["name"] == "run_check" and second.get("thought_signature") is None


def test_tool_results_grouped():
    req = real().build_request([
        *MSGS,
        assistant("", tool_call("a", "read_session", reason="x"), tool_call("b", "run_check", reason="y", check="C1")),
        {"role": "tool", "tool_call_id": "a", "content": '{"missing_count": 1}'},
        {"role": "tool", "tool_call_id": "b", "content": '{"result": "fact"}'}], tool_specs("A"))
    model, results = req["contents"][1:]
    assert model == {"role": "model", "parts": [
        {"function_call": {"id": "a", "name": "read_session", "args": {"reason": "x"}}},
        {"function_call": {"id": "b", "name": "run_check", "args": {"reason": "y", "check": "C1"}}}]}
    assert results == {"role": "user", "parts": [
        {"function_response": {"id": "a", "name": "read_session", "response": {"missing_count": 1}}},
        {"function_response": {"id": "b", "name": "run_check", "response": {"result": "fact"}}}]}


def test_no_empty_parts():
    req = real().build_request([
        *MSGS, assistant(""), {"role": "user", "content": "도구를 불러라"},
        assistant("", tool_call("a", "read_session", reason="x")),
        {"role": "tool", "tool_call_id": "a", "content": "{}"}], tool_specs("A"))
    assert all(c["parts"] for c in req["contents"])
    parts = [p for c in req["contents"] for p in c["parts"]]
    assert all(p["text"] for p in parts if "text" in p)
    assert len(calls_in(req)) == 1 and {"text": "도구를 불러라"} in parts  # 나머지는 빠지지 않는다


# ---------------------------------------------------------------- 응답 읽기

def test_response_parts():
    r = real(response(part(text="속으로 생각", thought=True), part(text="세션을 읽는다"),
                      fc("read_session", {"reason": "x"}, id="g1"),
                      fc("propose_plan", None, id="g2"))).chat(MSGS, tool_specs("A"))  # SDK의 args는 None일 수 있다
    assert r["text"] == "세션을 읽는다"
    assert r["tool_calls"] == [{"id": "g1", "name": "read_session", "arguments": {"reason": "x"}},
                               {"id": "g2", "name": "propose_plan", "arguments": {}}]


def test_missing_ids_are_unique():  # 화면은 다시 그릴 때 RealLLM을 새로 만들 수 있다. 그래도 겹치면 안 된다
    def two():
        return response(fc("read_session", {"reason": "x"}), fc("propose_plan", {"reason": "y"}))

    first, again = real(two(), two()), real(two())
    ids = [c["id"] for llm in (first, first, again) for c in llm.chat(MSGS, tool_specs("A"))["tool_calls"]]
    assert len(ids) == 6 and all(ids) and len(set(ids)) == 6


def test_malformed_call():
    for bad in (candidate(None, "MALFORMED_FUNCTION_CALL"), candidate(SimpleNamespace(role="model", parts=None)),
                SimpleNamespace(candidates=[]), SimpleNamespace(candidates=None)):
        assert real(bad).chat(MSGS, tool_specs("A")) == {"text": None, "tool_calls": []}


# ---------------------------------------------------------------- 설정과 실제 호출

def test_load_env(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# 주석\n\nPTA_TEST_NEW=a=b\n#PTA_TEST_OFF=1\nPTA_TEST_OLD=from-file\n", encoding="utf-8")
    with mock.patch.dict(os.environ, {"PTA_TEST_OLD": "already"}):  # 끝나면 os.environ을 되돌린다
        load_env(tmp_path / "missing.env")
        load_env(env)
        assert os.environ["PTA_TEST_NEW"] == "a=b" and os.environ["PTA_TEST_OLD"] == "already"
        assert not [k for k in os.environ if "PTA_TEST_OFF" in k]
    assert "PTA_TEST_NEW" not in os.environ


@pytest.mark.live
def test_live_e02(e02):
    st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
    assert step_until_pause(st, RealLLM.from_env()) in ("waiting_approval", "finished")
