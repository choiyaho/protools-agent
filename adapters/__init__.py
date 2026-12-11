"""입력 방식(ptsl·text·fake)별로 세션을 읽어 SessionSnapshot으로 돌려준다 (PLAN Task 10, DESIGN 3절)."""
import json
from pathlib import Path

from adapters.audiofile import file_sha256
from adapters.fake import load_snapshot
from adapters.ptsl import read_via_ptsl
from adapters.sessiontext import kst_iso, nfc, parse_session_text, same


def read_snapshot(config: dict) -> dict:
    path, mode = config["session_path"], config["input_mode"]
    try:
        # 내용보다 먼저 잰다: 읽는 사이에 저장되면 실행 전 확인(SPEC F8-3)에서 걸린다
        sha, mtime = file_sha256(path), kst_iso(Path(path).stat().st_mtime)
        if mode == "ptsl":
            snap = read_via_ptsl(path)
        elif mode == "text":
            snap = parse_session_text(Path(config["session_text_path"]).read_text(encoding="utf-8-sig"), path)
        elif mode == "fake":  # 세션은 <시나리오>/session/<이름>/<이름>.ptx. 다른 방식은 파싱 때 NFC로 바꾼다
            snap = json.loads(nfc(json.dumps(load_snapshot(Path(path).parents[2]), ensure_ascii=False)))
        else:
            return {"error": "read_failed", "detail": f"모르는 input_mode: {mode}"}
    except (OSError, ValueError, TypeError) as e:  # 파일 없음·권한 / UTF-8 아님 / 텍스트 경로 없음
        return {"error": "read_failed", "detail": f"{type(e).__name__}: {e}"}
    if "error" in snap:
        return snap
    if mode == "text" and not same(snap["session"]["name"] or "", Path(path).stem):
        return {"error": "wrong_session", "detail": f"텍스트의 세션: {snap['session']['name']}"}
    snap["session"].update(ptx_sha256=sha, ptx_mtime=mtime)
    return snap
