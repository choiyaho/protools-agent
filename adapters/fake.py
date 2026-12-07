"""fake 어댑터 (DESIGN 3절): 가짜 세션 폴더의 snapshot.json을 그대로 읽는다.

오류는 예외 대신 {"error": ..., "detail": ...}로 돌려준다 (W05).
"""
from __future__ import annotations

import json
from pathlib import Path


def load_snapshot(scn_dir: Path) -> dict:
    p = Path(scn_dir) / "snapshot.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"error": "snapshot_missing", "detail": str(p)}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        return {"error": "snapshot_unreadable", "detail": f"{p}: {e}"}
