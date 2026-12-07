"""SPIKE 3단계: 세션 복제본을 PTSL로 열고 이름을 출력한다. 저장·닫기 없음.

실행: .venv/bin/python spike/probe_open.py "<복제본 .ptx 경로>"
출력: 화면 + spike/out/open.json

안전: 이미 열린 세션이 있으면 열지 않고 멈춘다 (사용자가 연 세션을 닫게 하지 않기 위해).
"""
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import ptsl

TIMEOUT_S = 30
OUT = Path(__file__).parent / "out" / "open.json"


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def err(e):
    return {"ok": False, "error_type": type(e).__name__, "error": str(e)}


def run(path):
    result = {"started": now(), "path": path}
    try:
        engine = ptsl.Engine(company_name="DIGB339 student", application_name="protools-agent spike")
    except Exception as e:  # noqa: BLE001
        result["connect"] = err(e)
        return result
    result["connect"] = {"ok": True}

    # 열린 세션 확인: 응답을 그대로 남기고, 이름이 있으면 멈춘다
    try:
        before = engine.session_name()
        result["before"] = {"ok": True, "session_name": before}
    except Exception as e:  # noqa: BLE001 — 세션 없을 때 오류로 올 수 있음
        before = ""
        result["before"] = err(e)
    if before:
        result["stopped"] = f"이미 열린 세션이 있어 열지 않음: {before}"
        engine.close()
        return result

    box = {}

    def open_it():
        try:
            engine.open_session(path)
            box["open"] = {"ok": True}
        except Exception as e:  # noqa: BLE001
            box["open"] = err(e)

    t0 = time.monotonic()
    t = threading.Thread(target=open_it, daemon=True)
    t.start()
    t.join(TIMEOUT_S)
    result["open_seconds"] = round(time.monotonic() - t0, 1)
    if t.is_alive():
        result["open"] = {"ok": False, "error": f"{TIMEOUT_S}초 시간 초과 (호출이 돌아오지 않음)"}
        return result  # 블록된 gRPC 호출이 있으니 연결은 닫지 않고 끝낸다
    result["open"] = box["open"]

    try:
        result["after"] = {"ok": True, "session_name": engine.session_name()}
    except Exception as e:  # noqa: BLE001
        result["after"] = err(e)
    engine.close()  # PTSL 연결만 닫는다. 세션은 열어 둔다 (4단계에서 읽음)
    return result


def main():
    if len(sys.argv) != 2 or not sys.argv[1].endswith(".ptx"):
        sys.exit('사용법: probe_open.py "<복제본 .ptx 경로>"')
    result = run(sys.argv[1])
    result["finished"] = now()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.stdout.flush()
    import os
    os._exit(0)  # 시간 초과 시 남은 gRPC 스레드를 기다리지 않는다


if __name__ == "__main__":
    main()
