"""PTSL 어댑터: 사용자가 Pro Tools에 열어 둔 세션을 읽기만 한다 (PLAN Task 10, DESIGN 3절, SPEC F2).

세션을 열거나 닫거나 저장하지 않는다. 오류는 예외가 아니라 {"error", "detail"}로 돌려준다.
"""
from __future__ import annotations

import contextlib
import os
import threading
import time

import ptsl
from ptsl import PTSL_pb2 as pt
from ptsl.errors import CommandError

from adapters.sessiontext import clip_use, kst_iso, nfc, same, sections, snapshot

_PAGE = 1000  # py-ptsl의 get_file_location이 한 번에 주는 최대 개수


def _engine():
    return ptsl.Engine(company_name="DIGB339 student", application_name="protools-agent")


def _err(code: str, e: Exception) -> dict:
    return {"error": code, "detail": f"{type(e).__name__}: {e}"}


def _files(engine, kind) -> list[dict]:
    paths = [(nfc(f.path), f.file_id or None) for f in engine.get_file_location([kind])]
    return [{"name": os.path.basename(p), "path": p, "file_id": i} for p, i in paths]


def _read(session_path: str, factory) -> dict:
    try:
        engine = factory()
    except Exception as e:  # noqa: BLE001 — Pro Tools가 꺼져 있으면 grpc UNAVAILABLE
        return _err("connect_failed", e)
    try:
        opened = engine.session_path()
        if not same(os.path.realpath(opened), os.path.realpath(session_path)):
            return {"error": "wrong_session", "detail": f"열린 세션: {opened}"}
        offline, online = _files(engine, pt.Offline_Files), _files(engine, pt.Online_Files)
        b = engine.export_session_as_text()
        b.include_clip_list()
        b.include_track_edls()
        b.all_tracks()
        b.time_type("samples")
        cut = [k for k, files in (("missing", offline), ("online", online)) if len(files) >= _PAGE]  # 뒤가 잘렸을 수 있음
        return snapshot("ptsl", session_path, nfc(engine.session_name()), engine.session_sample_rate(),
                        offline, online, clip_use(sections(b.export_string())), kst_iso(time.time()), cut)
    except Exception as e:  # noqa: BLE001
        no_session = isinstance(e, CommandError) and e.error_type == pt.PT_NoOpenedSession
        return _err("no_session" if no_session else "read_failed", e)
    finally:
        with contextlib.suppress(Exception):
            engine.close()  # PTSL 연결만 닫는다. 세션은 그대로


def read_via_ptsl(session_path: str, *, engine_factory=None, timeout_s: int = 30) -> dict:
    # Pro Tools에 대화상자가 떠 있으면 호출이 돌아오지 않는다 (SPIKE 3단계)
    box: list[dict] = []
    t = threading.Thread(target=lambda: box.append(_read(session_path, engine_factory or _engine)), daemon=True)
    t.start()
    t.join(timeout_s)
    return box[0] if box else {"error": "timeout", "detail": f"{timeout_s}초 동안 응답 없음. Pro Tools에 열린 창이 있는지 확인"}
