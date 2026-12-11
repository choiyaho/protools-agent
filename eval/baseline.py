"""규칙 기준선 (PLAN Task 14). 모델 대신 고정 순서로 도구를 부른다. 같은 루프·도구·안전 계층·응답 은행으로 돌려 에이전트와 비교한다.

chat에 들어오는 messages만 본다: 시나리오·정답표를 포함해 어떤 파일도 읽지 않는다.
"""
from __future__ import annotations

import json

from agent.llm import LLM

_CHECKS = ("C1", "C2", "C3", "C4")
_CONFIRMED = ("identity", "human_confirmed")
_RELINKED = "[앱] 사용자가 재연결함"  # agent/loop.py의 resume이 붙이는 메시지


class RuleBaselineLLM(LLM):
    """실행 하나에 하나를 만들고, resume 뒤에도 같은 것을 쓴다."""

    def __init__(self):
        self._steps, self._count = self._run(), 0
        self._states: dict[str, str] = {}  # 항목 → 도구가 마지막으로 알려 준 상태

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        try:
            name, args = self._steps.send(messages[-1] if self._count else None)
        except StopIteration:
            return {"text": "baseline done", "tool_calls": []}
        self._count += 1
        return {"text": None, "tool_calls": [{"id": f"baseline-{self._count}", "name": name,
                                              "arguments": {"reason": "baseline rule", **args}}]}

    def _call(self, name: str, **args):
        message = yield name, args
        if message["role"] != "tool":  # 멈췄다가 재개됨
            return {"resumed": message["content"]}
        result = json.loads(message["content"])
        if "item_state" in result:
            self._states[result["item_id"]] = result["item_state"]
        return result

    def _run(self):
        session = yield from self._call("read_session")
        data = session.get("data", {})
        items = [m["item_id"] for m in data.get("missing", [])]
        folders = [f["folder_id"] for f in data.get("folders", [])]

        checks = {}
        for c in _CHECKS:
            checks[c] = (yield from self._call("run_check", check=c)).get("result")

        verdicts = {i: {} for i in items}  # 항목 → {후보: 판정}
        missing = []  # 찾을 수 없던 (항목, 폴더)
        for i in items:
            missing += yield from self._look(i, folders, verdicts[i])
        if missing:
            reply = yield from self._call(
                "ask_human", item_id=missing[0][0], kind="connect_drive", listen=[],
                question="찾을 수 없는 폴더가 있습니다. 드라이브를 연결할 수 있나요?", options=["연결했다", "연결할 수 없다"])
            if reply.get("connected"):
                for i in items:
                    yield from self._look(i, [f for item, f in missing if item == i], verdicts[i])

        for i in items:
            match = [c for c, state in verdicts[i].items() if state == "condition_match"]
            if match:
                yield from self._call("ask_human", item_id=i, kind="confirm_candidate", listen=match[:2],
                                      question="이 파일 중 원래 녹음이 있나요?", options=["맞다", "아니다", "모름"])

        plan = yield from self._call("propose_plan")
        if plan.get("resumed", "").startswith(_RELINKED):
            yield from self._call("verify_links", source="text" if session.get("source") == "text" else "ptsl")
        yield from self._call(
            "finish", facts=[c for c in _CHECKS if checks[c] == "fact"],
            suspects=[c for c in _CHECKS if checks[c] == "suspect"],
            unknown=[i for i in items if self._states.get(i) not in _CONFIRMED],
            out_of_scope=False, summary="baseline rule")

    def _look(self, item: str, folders: list[str], verdicts: dict):
        """폴더를 모두 검색 → 모든 페이지 → 새 후보를 조사한다. 찾을 수 없던 (항목, 폴더)를 돌려준다."""
        missing = []
        for f in folders:
            r = yield from self._call("search_candidates", item_id=item, folder_id=f, include_name_variants=True)
            if r.get("access_error") == "missing":
                missing.append((item, f))
        new, page, more = [], 0, True
        while more:
            r = yield from self._call("list_candidates", item_id=item, page=page)
            new += [c["candidate_id"] for c in r.get("data", {}).get("candidates", [])
                    if c["candidate_id"] not in verdicts]
            page, more = page + 1, r.get("has_more")
        for c in new:
            r = yield from self._call("inspect_candidate", candidate_id=c)
            verdicts[c] = (r.get("verdict") or {}).get("state")
        return missing
