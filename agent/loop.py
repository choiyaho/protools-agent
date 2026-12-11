"""에이전트 루프 (PLAN Task 12, DESIGN 9.1절). 화면(app.py)과 평가 실행기(eval/run.py)가 같이 쓴다."""
from __future__ import annotations

import json
import time
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

from agent.prompt import SYSTEM_PROMPT
from agent.state import RunState, new_state
from agent.trace import Trace
from tools import dispatch, tool_specs
from tools.human import record_answer

_NUDGE = "도구를 부르거나, 끝났으면 finish를 불러라."


def start_run(config: dict, runs_dir: Path, responder=None) -> RunState:
    state = new_state(config, runs_dir, responder)
    state.trace = Trace(state.wctx)
    state.trace.log("config", config=state.config)
    state.messages = [{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": state.config["symptom"]}]
    return state


def step_until_pause(state, llm) -> str:
    no_tool = 0  # 도구 없는 응답이 연속으로 나온 횟수
    while state.status == "running":
        if state.trace.error:
            state.status = "error"
        elif not _over_limit(state):
            no_tool = 0 if _turn(state, llm) else no_tool + 1
            if no_tool == 2 and state.status == "running":
                state.status = "error"
                state.trace.log("error", detail="도구 없는 응답이 2번 연속")
    state.paused_at = state.paused_at or time.time()
    state.trace.log("finish" if state.status == "finished" else "state", status=state.status)
    if find_spec("agent.report"):  # Task 15에서 만든다
        import_module("agent.report").render_report(state)
    return state.status


def _over_limit(state) -> bool:
    limits = state.config.get("limits") or {}
    if state.counters["tool_calls"] >= limits.get("tool_calls", 40):
        hit = "tool_calls"
    elif time.time() >= state.deadline:
        hit = "seconds"
    else:
        return False
    state.status = "limit"
    state.trace.log("limit", limit=hit)
    return True


def _turn(state, llm) -> bool:
    """모델에 한 번 묻고 부른 도구를 실행한다. 도구를 부르지 않았으면 False."""
    try:
        reply = llm.chat(state.messages, tool_specs(state.config.get("check_mode", "A")))
    except Exception as e:  # noqa: BLE001 — LLM 오류로 앱을 멈추지 않는다 (CLAUDE.md 규칙 8)
        state.status = "error"
        state.trace.log("error", detail=f"{type(e).__name__}: {e}")
        return False
    message = {"role": "assistant", "content": reply["text"] or ""}
    if not reply["tool_calls"]:
        state.messages += [message, {"role": "user", "content": _NUDGE}]
        return False
    state.messages.append({**message, "tool_calls": reply["tool_calls"]})
    for call in reply["tool_calls"]:
        result = _run_tool(state, call)
        state.messages.append({"role": "tool", "tool_call_id": call["id"], "content": _dumps(result)})
    return True


def _run_tool(state, call: dict) -> dict:
    if state.status != "running" or _over_limit(state):  # 앞의 호출에서 멈췄다 (12/11 학생 결정)
        return {"error": "skipped"}
    name, args = call["name"], dict(call["arguments"])
    state.counters["tool_calls"] += 1
    state.trace.log("tool_call", tool=name, reason=args.pop("reason", None), args=args)
    result = dispatch(state, name, call["arguments"])
    state.trace.log("tool_result", tool=name, result=result)
    if result.get("pause"):
        state.status = result["pause"]
        state.pending["tool_call_id"] = call["id"]  # 답이 오면 이 호출의 결과를 답으로 바꾼다
    return result


def resume(state, event: dict) -> None:
    """사람이 답·승인·재연결을 마친 뒤 루프를 다시 돌 수 있게 한다. 기다리던 중이 아니면 아무것도 하지 않는다."""
    kind = event["type"]
    if not state.status.startswith("waiting_") or (kind == "answer") != (state.status == "waiting_human"):
        return
    if kind == "answer":
        pending = state.pending
        result = record_answer(state, pending["item_id"], event["answer"])
        state.trace.log("human", event=kind, answer=event["answer"], result=result)
        if result.get("error"):  # 잘못된 답: 계속 기다린다
            return
        message = next(m for m in state.messages if m.get("tool_call_id") == pending["tool_call_id"])
        message["content"] = _dumps({"question_id": pending["question_id"], **result})
    elif kind == "plan_outcome":
        outcome = _plan_outcome(state)
        state.trace.log("gate", **outcome)
        state.messages.append({"role": "user", "content": "[앱] 복사 계획 결과: " + _dumps(outcome)})
    else:  # relinked
        state.kept_default, state.relink_snapshot = event["kept_default"], event["snapshot"]
        outcome = _plan_outcome(state)
        state.trace.log("human", event=kind, kept_default=state.kept_default, **outcome)
        state.messages.append({"role": "user", "content": "[앱] 사용자가 재연결함. 복사 계획 결과: " + _dumps(outcome)})
    if state.paused_at:  # 기다린 시간은 한도에 넣지 않는다 (12/11 학생 결정)
        state.deadline += time.time() - state.paused_at
        state.paused_at = 0.0
    state.status = "running"


def _plan_outcome(state) -> dict:
    """이유는 앞부분만 준다: 뒤에는 절대 경로가 들어 있을 수 있다."""
    plan, run = state.plan or {}, state.execution or {}
    items = run["items"] if run and run["status"] == plan.get("status") else {}  # 이전 계획의 실행 결과는 뺀다
    return {"plan_id": plan.get("plan_id"), "plan_status": plan.get("status"),
            "items": {i: {"result": r["result"], "reason": r["reason"].split(":")[0]} for i, r in items.items()}}


def _dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
