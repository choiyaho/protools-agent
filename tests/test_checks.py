"""PLAN Task 5 테스트: 진단 검사 C1–C4 (safety/checks.py).

사용 중 파일 = snapshot["online"]의 경로 ∪ online_facts의 키 (12/08 학생 결정).
경로만 보면 되는 판단(C2 external, C4)은 online_facts에 그 파일이 없어도 한다.
"""
from safety.checks import run

FOLDER = "/Volumes/Work/SongX"
INSIDE = f"{FOLDER}/Audio Files/BASS_01.wav"
OUTSIDE = "/Volumes/Ext/Loops/PAD_01.wav"


def snap(missing=0, rate=48000):
    """DESIGN 2.2 SessionSnapshot. 사용 중 파일은 세션 폴더 안의 INSIDE 하나."""
    return {
        "source": "fake",
        "read_at": "2026-12-09T10:00:00+09:00",
        "session": {"name": "SongX", "path": f"{FOLDER}/SongX.ptx", "folder": FOLDER,
                    "sample_rate": rate, "ptx_sha256": None, "ptx_mtime": None},
        "missing": [
            {"item_id": f"M{i:03d}", "name": f"HH_{i:02d}.wav",
             "original_path": f"/Volumes/Old/SongX/Audio Files/HH_{i:02d}.wav",
             "expected": {"samples": None, "sample_rate": None, "bit_depth": None,
                          "channels": None, "file_id": None},
             "track": "HH", "clip_max_samples": 48000, "source_ranges": None}
            for i in range(1, missing + 1)
        ],
        "online": [{"name": "BASS_01.wav", "path": INSIDE, "track": "BASS"}],
        "unavailable": [] if rate else ["session.sample_rate"],
    }


def _header(rate, bits):
    return {"samples": 48000, "sample_rate": rate, "bit_depth": bits, "float": False,
            "channels": 1, "size": 144044, "mtime": "2026-12-01T10:00:00+09:00"}


def facts(rate=48000, bits=(24,), neighbor=(), outside=False):
    """online_facts. bits 하나당 파일 하나. outside=True면 첫 파일이 세션 폴더 밖."""
    out = {}
    for i, b in enumerate(bits):
        path = OUTSIDE if (outside and i == 0) else INSIDE.replace("01", f"{i + 1:02d}")
        out[path] = {**_header(rate, b), "neighbor_ptx": list(neighbor)}
    return out


def test_c1():
    r = run("C1", snap(missing=1), {})
    assert r["result"] == "fact" and r["findings"][0]["item_id"] == "M001"


def test_c1_none():
    assert run("C1", snap(missing=0), {})["result"] == "none"


def test_c3_unavailable():
    assert run("C3", snap(rate=None), facts(rate=48000))["result"] == "unavailable"


def test_c3_rate_mismatch():
    assert run("C3", snap(rate=48000), facts(rate=44100))["result"] == "suspect"


def test_c3_bitdepth_mix_ok():
    assert run("C3", snap(rate=48000), facts(rate=48000, bits=[16, 24]))["result"] == "none"


def test_c2_other_project():
    r = run("C2", snap(), facts(neighbor=["Other.ptx"]))
    assert (r["result"], r["findings"][0]["kind"]) == ("suspect", "other_project")


def test_c4_outside():
    r = run("C4", snap(), facts(outside=True))
    assert r["result"] == "fact" and "recommendation" in r["findings"][0]


def test_c4_outside_snapshot_only():  # 12/08 추가: 사용 중 파일 = online ∪ facts 키
    s = snap()
    s["online"].append({"name": "PAD_01.wav", "path": OUTSIDE, "track": "PAD"})
    assert run("C4", s, {})["result"] == "fact"
