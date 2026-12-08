"""PLAN Task 5 테스트: 오디오 헤더 읽기 (adapters/audiofile.py)."""
import io

import numpy as np
import soundfile as sf

from adapters.audiofile import neighbor_ptx, preview_bytes, read_header

RATE = 48000


def _write(path, n, subtype, fmt):
    sf.write(str(path), np.zeros(n, dtype="float32"), RATE, subtype=subtype, format=fmt)
    return path


def wav(tmp_path, n=4800, subtype="PCM_24", seconds=None):
    """모노 48 kHz WAV. seconds를 주면 n 대신 그 길이."""
    if seconds is not None:
        n = seconds * RATE
    return _write(tmp_path / "a.wav", n, subtype, "WAV")


def aiff(tmp_path, n=4800, subtype="PCM_24"):
    return _write(tmp_path / "a.aif", n, subtype, "AIFF")


def other_project_file(tmp_path):
    """Other/Other.ptx + Other/Audio Files/x.wav 를 만들고 x.wav 경로를 돌려준다."""
    proj = tmp_path / "Other"
    audio = proj / "Audio Files"
    audio.mkdir(parents=True)
    (proj / "Other.ptx").write_bytes(b"")
    p = audio / "x.wav"
    _write(p, 4800, "PCM_24", "WAV")
    return p


def test_float32_wav(tmp_path):
    h = read_header(wav(tmp_path, n=4800, subtype="FLOAT"))
    assert (h["samples"], h["bit_depth"], h["float"]) == (4800, 32, True)


def test_aiff_24(tmp_path):
    assert read_header(aiff(tmp_path, subtype="PCM_24"))["bit_depth"] == 24


def test_unreadable(tmp_path):
    p = tmp_path / "x.wav"
    p.write_bytes(b"not audio")
    assert read_header(p)["error"] == "unreadable"


def test_preview_limit(tmp_path):
    assert sf.info(io.BytesIO(preview_bytes(wav(tmp_path, seconds=60)))).duration <= 30


def test_neighbor_ptx(tmp_path):
    assert neighbor_ptx(other_project_file(tmp_path), None) == ["Other.ptx"]
