"""SPIKE 4단계(7단계 재사용): 열린 세션에서 읽기만 한다. 저장·편집 없음.

실행: .venv/bin/python spike/probe_read.py [출력 폴더, 기본 spike/out]
쓰는 py-ptsl 메서드(모두 읽기): session_name, session_path, session_sample_rate,
get_session_ids, get_file_location, export_session_as_text().export_string
"""
import json
import sys
from pathlib import Path

import ptsl
from ptsl import PTSL_pb2 as pt
from google.protobuf.json_format import MessageToDict


def call(fn):
    # 오류는 예외로 멈추지 않고 결과로 남긴다 (CLAUDE.md 8)
    try:
        return {"ok": True, "value": fn()}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error_type": type(e).__name__, "error": str(e)}


def locations(engine, flt):
    return [MessageToDict(x, preserving_proto_field_name=True) for x in engine.get_file_location([flt])]


def session_text(engine):
    b = engine.export_session_as_text()
    b.include_file_list()
    b.include_clip_list()
    b.include_track_edls()
    b.all_tracks()
    b.time_type("samples")  # 소스 오프셋을 샘플 단위로 보기 위해
    return b.export_string()


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "out"
    out.mkdir(parents=True, exist_ok=True)
    engine = ptsl.Engine(company_name="DIGB339 student", application_name="protools-agent spike")

    reads = {
        "session.json": lambda: {
            "name": call(engine.session_name),
            "path": call(engine.session_path),
            "sample_rate": call(engine.session_sample_rate),
            "ids": call(lambda: MessageToDict(engine.get_session_ids(), preserving_proto_field_name=True)),
        },
        "files_offline.json": lambda: call(lambda: locations(engine, pt.Offline_Files)),
        "files_online.json": lambda: call(lambda: locations(engine, pt.Online_Files)),
        "files_all.json": lambda: call(lambda: locations(engine, pt.All_Files)),
    }
    for name, fn in reads.items():
        (out / name).write_text(json.dumps(fn(), ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    text = call(lambda: session_text(engine))
    if text["ok"]:
        (out / "session_info.txt").write_text(text["value"], encoding="utf-8")
    else:
        (out / "session_info_error.json").write_text(json.dumps(text, ensure_ascii=False, indent=2), encoding="utf-8")

    engine.close()  # PTSL 연결만 닫는다. 세션은 그대로
    for p in sorted(out.glob("*")):
        if p.is_file():
            print(f"{p.name}\t{p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
