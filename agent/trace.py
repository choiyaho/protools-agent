"""실행 기록 trace.jsonl (PLAN Task 12, DESIGN 8.1절). 한 줄에 한 사건."""
from __future__ import annotations

import json
import os
import time

from adapters.sessiontext import kst_iso
from safety.writeguard import WriteContext, safe_append


class Trace:
    def __init__(self, ctx: WriteContext):
        self._ctx, self._step = ctx, 0
        self.error: str | None = None  # 기록하지 못한 이유. 루프가 보고 멈춘다 (기록 없이 실행하지 않는다)

    def log(self, kind: str, **fields) -> None:
        self._step += 1
        line = json.dumps({"t": kst_iso(time.time()), "run_id": self._ctx.run_id, "step": self._step, "kind": kind,
                           **fields}, ensure_ascii=False, default=str)
        if key := os.environ.get("LLM_API_KEY"):  # 오류 메시지에 섞인 키도 기록하지 않는다 (DESIGN 8.1)
            line = line.replace(key, "***")
        w = safe_append("trace.jsonl", line + "\n", self._ctx)
        if not w["ok"]:
            self.error = w["reason"]
