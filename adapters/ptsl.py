"""PTSL 어댑터: 사용자가 Pro Tools에 열어 둔 세션을 읽는다 (PLAN Task 10, DESIGN 3절, SPEC F2).

예외는 refresh_files 하나: 원래 자리에 넣은 파일을 다시 읽게 한다 (SPEC F13, 사람 버튼).

세션을 열거나 닫거나 저장하지 않는다. 오류는 예외가 아니라 {"error", "detail"}로 돌려준다.
"""
from __future__ import annotations

import contextlib
import os
import threading
import time

import ptsl
from ptsl import PTSL_pb2 as pt
from ptsl import ops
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


def _with_session(session_path: str, factory, work) -> dict:
    """열린 세션이 session_path일 때만 work(engine)를 한다."""
    try:
        engine = factory()
    except Exception as e:  # noqa: BLE001 — Pro Tools가 꺼져 있으면 grpc UNAVAILABLE
        return _err("connect_failed", e)
    try:
        opened = engine.session_path()
        if not same(os.path.realpath(opened), os.path.realpath(session_path)):
            return {"error": "wrong_session", "detail": f"열린 세션: {opened}"}
        return work(engine)
    except Exception as e:  # noqa: BLE001
        no_session = isinstance(e, CommandError) and e.error_type == pt.PT_NoOpenedSession
        return _err("no_session" if no_session else "read_failed", e)
    finally:
        with contextlib.suppress(Exception):
            engine.close()  # PTSL 연결만 닫는다. 세션은 그대로


def _run(session_path: str, engine_factory, timeout_s: int, work) -> dict:
    # Pro Tools에 대화상자가 떠 있으면 호출이 돌아오지 않는다 (SPIKE 3단계)
    box: list[dict] = []
    t = threading.Thread(target=lambda: box.append(_with_session(session_path, engine_factory or _engine, work)), daemon=True)
    t.start()
    t.join(timeout_s)
    return box[0] if box else {"error": "timeout", "detail": f"{timeout_s}초 동안 응답 없음. Pro Tools에 열린 창이 있는지 확인"}


def read_via_ptsl(session_path: str, *, engine_factory=None, timeout_s: int = 30) -> dict:
    def read(engine) -> dict:
        offline, online = _files(engine, pt.Offline_Files), _files(engine, pt.Online_Files)
        b = engine.export_session_as_text()
        b.include_clip_list()
        b.include_track_edls()
        b.all_tracks()
        b.time_type("samples")
        cut = [k for k, files in (("missing", offline), ("online", online)) if len(files) >= _PAGE]  # 뒤가 잘렸을 수 있음
        return snapshot("ptsl", session_path, nfc(engine.session_name()), engine.session_sample_rate(),
                        offline, online, clip_use(sections(b.export_string())), kst_iso(time.time()), cut)

    return _run(session_path, engine_factory, timeout_s, read)


def refresh_files(session_path: str, paths: list[str], *, engine_factory=None, timeout_s: int = 30) -> dict:
    """paths 가운데 빠져 있는 파일만 Pro Tools가 다시 읽게 한다. 저장하지 않는다."""
    def refresh(engine) -> dict:
        # Pro Tools가 준 경로를 그대로 보낸다: 한글이 NFD다
        raw = [f.path for f in engine.get_file_location([pt.Offline_Files]) if any(same(f.path, p) for p in paths)]
        if raw:
            # engine.refresh_target_audio_files()는 다른 명령(RefreshAllModifiedAudioFiles)을 보낸다 (py-ptsl 602.0.1)
            engine.client.run(ops.CId_RefreshTargetAudioFiles(file_list=raw))
        online = [f.path for f in engine.get_file_location([pt.Online_Files])]
        ok = [p for p in paths if any(same(p, f) for f in online)]  # 응답이 아니라 다시 읽은 목록으로 판단한다
        return {"ok": ok, "failed": [p for p in paths if p not in ok]}

    return _run(session_path, engine_factory, timeout_s, refresh)
