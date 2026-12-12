"""실행을 끝내고 모델의 결론을 남긴다 (PLAN Task 15, DESIGN 4.2). 숫자는 agent/report.py가 센다."""
from __future__ import annotations


def finish(state, facts: list[str], suspects: list[str], unknown: list[str], out_of_scope: bool, summary: str) -> dict:
    state.report = {"facts": facts, "suspects": suspects, "unknown": unknown, "out_of_scope": out_of_scope,
                    "summary": summary}
    state.status = "finished"
    return {"ok": True}
