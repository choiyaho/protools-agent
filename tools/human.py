"""사람에게 묻고 답을 기록한다 (PLAN Task 11, SPEC F12).

record_answer는 모델 도구가 아니다: 화면이나 응답 은행의 답만 들어온다.
"""
from __future__ import annotations

import time

from adapters.sessiontext import kst_iso
from tools.inspect import inspect_candidate
from tools.search import refresh_item

_VERDICTS = ("confirm", "deny", "unknown")
_BASES = ("listen", "memory", "unique_id", None)


def _not_of_item(state, item_id: str, candidate_ids: list) -> list:
    own = {c["candidate_id"] for c in state.registry.all(item_id)}
    return [c for c in candidate_ids if c not in own]


def ask_human(state, item_id: str, question: str, options: list[str], listen: list[str], kind: str) -> dict:
    if item_id not in state.items:
        return {"error": f"unknown item_id: {item_id}"}
    if bad := _not_of_item(state, item_id, listen):
        return {"error": f"{item_id}의 후보가 아님: {bad}"}
    if kind == "confirm_candidate" and not listen:
        return {"error": "confirm_candidate에는 listen에 후보 ID가 있어야 한다"}
    if state.counters["questions"] >= (state.config.get("limits") or {}).get("questions", 5):
        return {"error": "question_limit"}
    state.counters["questions"] += 1
    qid = f"Q{state.counters['questions']:03d}"
    state.pending = {"question_id": qid, "item_id": item_id, "question": question, "options": options,
                     "listen": listen, "kind": kind}
    if state.responder is None:
        return {"pause": "waiting_human", "question_id": qid}
    return {"question_id": qid, **record_answer(state, item_id, state.responder.answer(state.pending, state))}


def record_answer(state, item_id: str, answer: dict) -> dict:
    if item_id not in state.items:
        return {"error": f"unknown item_id: {item_id}"}
    given = answer.get("answers", [])
    if _not_of_item(state, item_id, [a.get("candidate_id") for a in given]) or any(
            a.get("verdict") not in _VERDICTS or a.get("basis") not in _BASES for a in given):
        return {"error": "invalid_answer"}

    pending, state.pending = state.pending or {}, None
    if answer.get("unknown"):
        given = [{"candidate_id": None, "verdict": "unknown"}]
    # "모름"은 후보 확인 질문일 때만 남긴다 (12/11 학생 결정). 후보 ID가 있는 답은 질문 기록이 없어도 후보 확인이다
    kind = pending.get("kind", "confirm_candidate" if "answers" in answer else None)
    if kind != "confirm_candidate":
        given = [a for a in given if a["verdict"] != "unknown"]

    for a in given:
        if a["verdict"] == "confirm":
            for old in state.answers:
                if old["item_id"] == item_id and old["verdict"] == "confirm":
                    old["superseded"] = True
        basis = a.get("basis")
        state.answers.append({
            "item_id": item_id, "candidate_id": a["candidate_id"], "verdict": a["verdict"],
            "basis": {"type": basis, "note": a.get("note", ""), "at": kst_iso(time.time())} if basis else None,
            "superseded": False})
    unreadable = [a["candidate_id"] for a in given
                  if a["candidate_id"] and "error" in inspect_candidate(state, a["candidate_id"])]
    out = {"item_id": item_id, "item_state": refresh_item(state, item_id), "data": {"answers": given}}
    if kind == "other" and answer.get("choice"):  # 자유 질문의 답은 모델에만 전달한다. 후보 상태는 바꾸지 않는다
        out["data"].update(choice=answer["choice"], note=answer.get("note", ""))
    if answer.get("connected"):
        out["connected"] = True
    if answer.get("unknown"):
        out["unknown"] = True
    if unreadable:
        out["unreadable"] = unreadable
    return out
