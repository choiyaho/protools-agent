"""LLM 어댑터 (PLAN Task 12·13, DESIGN 9.2절). LLM 호출은 이 파일에서만 한다."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from uuid import uuid4

_DEFAULT_MODEL = "gemini-3.5-flash-lite"
_TIMEOUT_MS = 60_000  # 호출 하나의 제한 시간. SDK의 단위는 밀리초 (12/11 학생 결정: 60초)
_RETRY_WAITS = (5, 10, 20, 40)  # 429·5xx일 때 다시 시도하기 전에 기다리는 초 (12/11 학생 결정)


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


class RealLLM(LLM):
    """Gemini (google-genai SDK의 generateContent)."""

    def __init__(self, client, model: str):
        self._client, self._model = client, model

    @classmethod
    def from_env(cls) -> RealLLM:
        from google import genai  # 가져오는 데 느려서 실제로 쓸 때만

        load_env(Path(__file__).parents[1] / ".env")
        key = os.environ.get("LLM_API_KEY")
        if not key:
            raise RuntimeError(".env에 LLM_API_KEY가 없다")
        # retry_options를 주지 않으면 SDK는 재시도하지 않는다. 주면 시간 초과·연결 실패까지 재시도해서 _generate가 직접 한다
        return cls(genai.Client(api_key=key, http_options={"timeout": _TIMEOUT_MS}),
                   os.environ.get("LLM_MODEL") or _DEFAULT_MODEL)

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        return _parse(self._generate(self.build_request(messages, tools)))

    def build_request(self, messages: list[dict], tools: list[dict]) -> dict:
        system, contents, names, prev = "", [], {}, None
        for m in messages:
            role = m["role"]
            if role == "system":
                system = m["content"]
                continue
            if role == "tool":
                call_id = m["tool_call_id"]
                parts = [{"function_response": {"id": call_id, "name": names[call_id],
                                                "response": json.loads(m["content"])}}]
            else:
                parts = [{"text": m["content"]}] if m["content"] else []  # 빈 글은 보내지 않는다
            for c in m.get("tool_calls", []):
                names[c["id"]] = c["name"]
                part = {"function_call": {"id": c["id"], "name": c["name"], "args": c["arguments"]}}
                if c.get("thought_signature"):  # 돌려보내지 않으면 400 오류
                    part["thought_signature"] = c["thought_signature"]
                parts.append(part)
            if not parts:
                continue
            if role == prev == "tool":  # 한 번에 부른 도구의 결과는 한데 묶는다
                contents[-1]["parts"] += parts
            else:
                contents.append({"role": "model" if role == "assistant" else "user", "parts": parts})
            prev = role
        declarations = [{"name": t["name"], "description": t["description"], "parameters_json_schema": t["parameters"]}
                        for t in tools]
        return {"model": self._model, "contents": contents,
                "config": {"system_instruction": system, "tools": [{"function_declarations": declarations}],
                           "automatic_function_calling": {"disable": True}}}

    def _generate(self, request: dict):
        for wait in (*_RETRY_WAITS, None):
            try:
                return self._client.models.generate_content(**request)
            except Exception as e:
                code = getattr(e, "code", None)  # SDK의 APIError에만 있다 (시간 초과·연결 실패에는 없다)
                if wait is None or not (code == 429 or isinstance(code, int) and 500 <= code < 600):
                    raise
            time.sleep(wait)


def _parse(response) -> dict:
    content = response.candidates[0].content if response.candidates else None  # 잘못된 도구 호출이면 내용이 없다
    parts = content.parts if content and content.parts else []
    calls = []
    for p in parts:
        if not p.function_call:
            continue
        call = {"id": p.function_call.id or f"call-{uuid4().hex}", "name": p.function_call.name,
                "arguments": dict(p.function_call.args or {})}
        if p.thought_signature:
            call["thought_signature"] = p.thought_signature
        calls.append(call)
    return {"text": "".join(p.text for p in parts if p.text and not p.thought) or None, "tool_calls": calls}


def load_env(path: Path) -> None:
    """.env의 이름=값을 os.environ에 넣는다 (trace의 키 가리기가 os.environ을 본다). 이미 있는 값은 바꾸지 않는다."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        name, eq, value = line.partition("=")
        if eq and not name.strip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("'\""))
