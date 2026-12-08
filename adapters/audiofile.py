"""오디오 파일 헤더 읽기 (PLAN Task 5). 읽기 전용이다.

오류는 예외 대신 결과로 돌려준다 (CLAUDE.md 규칙 8).
"""
from __future__ import annotations

import hashlib
import io
from datetime import datetime
from pathlib import Path

import soundfile as sf

_BITS = {"PCM_16": 16, "PCM_24": 24, "PCM_32": 32, "FLOAT": 32, "DOUBLE": 64,
         "PCM_S8": 8, "PCM_U8": 8}


def read_header(path: Path) -> dict:
    try:
        info = sf.info(str(path))
        st = Path(path).stat()
    except (RuntimeError, OSError) as e:  # sf.LibsndfileError는 RuntimeError의 하위 클래스
        return {"error": "unreadable", "detail": f"{path}: {e}"}
    return {
        "samples": info.frames,
        "sample_rate": info.samplerate,
        "bit_depth": _BITS.get(info.subtype),
        "float": info.subtype in ("FLOAT", "DOUBLE"),
        "channels": info.channels,
        "size": st.st_size,
        "mtime": datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(),
    }


def file_sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def neighbor_ptx(path: Path, exclude: Path | None) -> list[str]:
    """파일이 있는 폴더와 그 상위 폴더의 .ptx 이름. exclude(현재 세션 .ptx)는 뺀다."""
    path = Path(path)
    skip = Path(exclude).resolve() if exclude else None
    names: list[str] = []
    for folder in (path.parent, path.parent.parent):
        try:
            found = sorted(p for p in folder.glob("*.ptx") if p.is_file())
        except OSError:  # 접근 못 하는 폴더는 건너뛴다
            continue
        for p in found:
            if p.resolve() != skip and p.name not in names:
                names.append(p.name)
    return names


def preview_bytes(path: Path, seconds: int = 30) -> bytes:
    """앞 seconds초를 메모리에서 WAV 바이트로. 못 읽으면 b""."""
    try:
        rate = sf.info(str(path)).samplerate
        data, rate = sf.read(str(path), frames=seconds * rate)
        buf = io.BytesIO()
        sf.write(buf, data, rate, format="WAV")
    except (RuntimeError, OSError):
        return b""
    return buf.getvalue()
