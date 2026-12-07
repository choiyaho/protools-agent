"""SPIKE 2단계: PTSL 연결 확인. 읽기 전용 명령만 쓴다 (저장·편집 없음).

실행: .venv/bin/python spike/probe_connect.py
출력: 화면 + spike/out/connect.json
"""
import json
from importlib import metadata
import platform
import sys
from datetime import datetime
from pathlib import Path

import ptsl

OUT = Path(__file__).parent / "out" / "connect.json"


def call(fn):
    # 오류는 예외로 멈추지 않고 결과로 남긴다 (CLAUDE.md 8)
    try:
        return {"ok": True, "value": fn()}
    except Exception as e:  # noqa: BLE001 — 스파이크라 응답 모양 그대로 기록
        return {"ok": False, "error_type": type(e).__name__, "error": str(e)}


def main():
    result = {
        "at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "macos": platform.mac_ver()[0],
        "python": sys.version.split()[0],
        "py_ptsl": metadata.version("py-ptsl"),
    }
    try:
        engine = ptsl.Engine(company_name="DIGB339 student", application_name="protools-agent spike")
    except Exception as e:  # noqa: BLE001
        result["connect"] = {"ok": False, "error_type": type(e).__name__, "error": str(e)}
    else:
        result["connect"] = {"ok": True}
        result["ptsl_version"] = call(engine.ptsl_version)
        result["host_ready_check"] = call(engine.host_ready_check)
        result["session_name"] = call(engine.session_name)
        result["session_path"] = call(engine.session_path)
        engine.close()  # PTSL 연결만 닫는다 (세션은 건드리지 않음)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
