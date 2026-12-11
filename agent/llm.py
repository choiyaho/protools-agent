"""LLM 어댑터 (PLAN Task 12, DESIGN 9.2절). LLM 호출은 이 파일에서만 한다. RealLLM은 Task 13."""
from __future__ import annotations


class LLM:
    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """{"text": str | None, "tool_calls": [{"id", "name", "arguments": dict}]}"""
        raise NotImplementedError


class FakeLLM(LLM):
    """정해진 응답을 순서대로 돌려준다 (루프·도구 테스트용)."""

    def __init__(self, script: list[dict]):
        self._script = iter(script)

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        return next(self._script, {"text": "script exhausted", "tool_calls": []})
