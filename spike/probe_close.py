"""SPIKE 5단계: 열린 세션을 저장하지 않고 닫는다.

실행: .venv/bin/python spike/probe_close.py "<닫을 것으로 기대하는 .ptx 경로>"
출력: 화면 + spike/out/close.json

안전: 열린 세션 경로가 인자와 정확히 같을 때만 close_session(save_on_close=False)를 부른다.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import ptsl

OUT = Path(__file__).parent / "out" / "close.json"


def mtime(p):
    try:
        return datetime.fromtimestamp(os.stat(p).st_mtime).astimezone().isoformat()
    except OSError as e:
        return f"stat 실패: {e}"


def err(e):
    return {"ok": False, "error_type": type(e).__name__, "error": str(e)}


def run(expected):
    result = {"expected": expected, "ptx_mtime_before": mtime(expected)}
    try:
        engine = ptsl.Engine(company_name="DIGB339 student", application_name="protools-agent spike")
    except Exception as e:  # noqa: BLE001
        result["connect"] = err(e)
        return result
    try:
        current = engine.session_path()
    except Exception as e:  # noqa: BLE001
        result["current"] = err(e)
        engine.close()
        return result
    result["current"] = current
    if current != expected:
        result["stopped"] = "열린 세션이 기대한 복제본이 아니라 닫지 않음"
        engine.close()
        return result
    try:
        engine.close_session(save_on_close=False)
        result["close"] = {"ok": True}
    except Exception as e:  # noqa: BLE001
        result["close"] = err(e)
    try:
        result["after"] = {"ok": True, "session_name": engine.session_name()}
    except Exception as e:  # noqa: BLE001 — 세션 없으면 PT_NoOpenedSession
        result["after"] = err(e)
    engine.close()
    result["ptx_mtime_after"] = mtime(expected)
    return result


def main():
    if len(sys.argv) != 2 or not sys.argv[1].endswith(".ptx"):
        sys.exit('사용법: probe_close.py "<.ptx 경로>"')
    result = run(sys.argv[1])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
