"""PLAN Task 10 테스트: Session Info 텍스트·PTSL 어댑터 (adapters/sessiontext.py, ptsl.py, __init__.py).

Pro Tools에 연결하지 않는다. FakeEngine이 py-ptsl Engine의 읽기 메서드를 흉내 낸다 (모양은 spike/probe_read.py).
"""
import hashlib
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import grpc
import pytest
from ptsl import PTSL_pb2 as pt
from ptsl.errors import CommandError

from adapters import read_snapshot
from adapters.ptsl import read_via_ptsl
from adapters.sessiontext import parse_session_text
from conftest import mini

DATA = Path(__file__).parent / "data"

# 학생이 샘플의 OFFLINE FILES 절과 머리말을 보고 정함 (12/11). 파싱 결과는 NFC다
EXPECTED_MISSING = [unicodedata.normalize("NFC", n) for n in ("Drum Guide_1.wav", "Bass DI_1.wav", "한글 드럼_1.wav")]
EXPECTED_RATE = 48000


def sample_without_file_ids() -> str:
    """Session Info 텍스트에는 원래 file ID가 없다 (SPIKE 6단계). 샘플 그대로."""
    return (DATA / "session_info_sample.txt").read_text()


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


class _Unavailable(grpc.RpcError):
    """Pro Tools가 꺼졌을 때 ptsl.Engine(...)이 던지는 것 (SPIKE: StatusCode.UNAVAILABLE)."""

    def code(self):
        return grpc.StatusCode.UNAVAILABLE


def boom():
    raise _Unavailable("Connection refused")


def _hfs_folder(path: str) -> str:
    """POSIX 파일 경로의 폴더를 Session Info 텍스트의 HFS 콜론 형식으로."""
    parts = path.split("/")[1:-1]
    parts = parts[1:] if parts[0] == "Volumes" else ["Macintosh HD", *parts]
    return ":".join(parts) + ":"


def _session_text(name: str, rate: int, online: list[str], offline: list[str]) -> str:
    """샘플과 같은 절 구성의 Session Info 텍스트."""
    def files(title, paths):
        return [title, "Filename              \tLocation",
                *(f"{Path(p).name}     \t{_hfs_folder(p)}" for p in paths), "", ""]

    def clips(title, paths):
        return [title, "CLIP NAME           \tSource File",
                *(f"{Path(p).stem}     \t{Path(p).name}" for p in paths), "", ""]

    lines = [f"SESSION NAME:\t{name}", f"SAMPLE RATE:\t{rate}.000000", "BIT DEPTH:\t24-bit",
             "SESSION START TIMECODE:\t00:00:00:00", "TIMECODE FORMAT:\t30 Frame",
             f"# OF AUDIO TRACKS:\t{len(online + offline)}", f"# OF AUDIO CLIPS:\t{len(online + offline)}",
             f"# OF AUDIO FILES:\t{len(online + offline)}", "", "",
             *files("O N L I N E  F I L E S  I N  S E S S I O N", online),
             *files("O F F L I N E  F I L E S  I N  S E S S I O N", offline),
             *clips("O N L I N E  C L I P S  I N  S E S S I O N", online),
             *clips("O F F L I N E  C L I P S  I N  S E S S I O N", offline),
             "T R A C K  L I S T I N G"]
    for p in online + offline:
        lines += [f"TRACK NAME:\t{Path(p).stem}", "COMMENTS:\t", "USER DELAY:\t0 Samples", "STATE: ",
                  "CHANNEL \tEVENT   \tCLIP NAME                     \tSTART TIME    \tEND TIME      \tDURATION      \tSTATE",
                  f"1       \t1       \t{Path(p).stem}     \t             0\t         48000\t         48000\tUnmuted", "", ""]
    return "\n".join(lines) + "\n"


class _TextBuilder:
    """export_session_as_text()의 빌더. 실제처럼 설정 메서드는 None을 돌려준다."""

    def __init__(self, engine):
        self._engine = engine

    def include_file_list(self):
        self._engine._record("include_file_list")

    def include_clip_list(self):
        self._engine._record("include_clip_list")

    def include_track_edls(self):
        self._engine._record("include_track_edls")

    def all_tracks(self):
        self._engine._record("all_tracks")

    def time_type(self, value):
        self._engine._record("time_type", value)

    def export_string(self):
        self._engine._record("export_string")
        return self._engine._text()


class FakeEngine:
    """py-ptsl Engine 흉내. 부른 메서드와 인자를 calls에 순서대로 기록한다."""

    def __init__(self, open_session="/x/Song.ptx", offline=("/x/Audio Files/HH_01.wav",),
                 online=("/x/Audio Files/BASS_01.wav",)):
        self.calls = []
        self._open = open_session
        self._offline, self._online = list(offline), list(online)

    def __getattr__(self, name):
        # 흉내 내지 않는 메서드(save_session 등)도 기록해서, 구현이 예외를 삼켜도 금지 검사가 잡게 한다
        if not name.startswith("_"):
            self._record(name)
        raise AttributeError(name)

    def _record(self, name, *args):
        self.calls.append(SimpleNamespace(name=name, args=args))

    def called(self, name) -> bool:
        return any(c.name == name for c in self.calls)

    def _read(self, name, *args):
        self._record(name, *args)
        if self._open is None:
            raise CommandError([pt.CommandError(command_error_type=pt.PT_NoOpenedSession,
                                                command_error_message="There is no open session.")])

    def _text(self):
        return _session_text(Path(self._open).stem, 48000, self._online, self._offline)

    def session_path(self):
        self._read("session_path")
        return self._open

    def session_name(self):
        self._read("session_name")
        return Path(self._open).stem

    def session_sample_rate(self):
        self._read("session_sample_rate")
        return 48000

    def get_file_location(self, filters=None):
        self._read("get_file_location", filters)
        filters = filters or [pt.All_Files]
        out = []
        for paths, is_online, kind in ((self._online, True, pt.Online_Files), (self._offline, False, pt.Offline_Files)):
            if kind in filters or pt.All_Files in filters:
                out += [SimpleNamespace(path=p, info=SimpleNamespace(is_online=is_online), file_id=f"id-{Path(p).name}")
                        for p in paths]
        return out

    def export_session_as_text(self):
        self._read("export_session_as_text")
        return _TextBuilder(self)

    def close(self):
        """PTSL 연결만 닫는다 (세션은 그대로)."""
        self._record("close")


def test_parse_sample():  # 기대값은 학생이 샘플을 보고 적는다
    s = parse_session_text((DATA / "session_info_sample.txt").read_text(), "/x/Song.ptx")
    assert [m["name"] for m in s["missing"]] == EXPECTED_MISSING and s["session"]["sample_rate"] == EXPECTED_RATE
    # 12/11 추가 (학생 결정): HFS → POSIX 경로, 내보낸 시각이 없으므로 read_at은 None
    assert s["missing"][0]["original_path"] == "/Users/user/Music/Demo Song/Audio Files/Drum Guide_1.wav"
    assert s["read_at"] is None and "read_at" in s["unavailable"]


def test_text_unavailable():
    s = parse_session_text(sample_without_file_ids(), "/x/Song.ptx")
    assert "expected.file_id" in s["unavailable"]


def test_roundtrip_generated_text(scn):
    d = scn(mini(input_mode="text"))
    s = parse_session_text((d / "session_info.txt").read_text(), str(d / "session/SongM/SongM.ptx"))
    assert s["missing"][0]["name"] == "HH_01.wav"


def test_ptsl_read_only():
    e = FakeEngine(open_session="/x/Song.ptx")
    read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
    assert not any(w in c.name for c in e.calls for w in ("open_session", "close_session", "save", "relink", "import", "delete"))


def test_ptsl_no_session():
    e = FakeEngine(open_session=None)   # session_path()가 PT_NoOpenedSession을 낸다
    assert read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)["error"] == "no_session"


def test_ptsl_user_session_untouched():
    e = FakeEngine(open_session="/x/Other.ptx")
    r = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
    assert r["error"] == "wrong_session" and not e.called("close_session")


def test_ptsl_connect_fail():
    assert read_via_ptsl("/x/Song.ptx", engine_factory=boom)["error"] == "connect_failed"


def test_nfc_paths():
    s = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: FakeEngine(offline=[nfd("/Volumes/작업/드럼_01.wav")]))
    assert s["missing"][0]["name"] == unicodedata.normalize("NFC", "드럼_01.wav")


def test_snapshot_text_fills_ptx(tmp_path):  # 12/11 학생 결정으로 추가: SPEC F8-3의 "읽을 때" 해시
    ptx = tmp_path / "Demo Song.ptx"
    ptx.write_bytes(b"fake ptx")
    s = read_snapshot({"input_mode": "text", "session_path": str(ptx),
                       "session_text_path": str(DATA / "session_info_sample.txt")})
    mtime = datetime.fromisoformat(s["session"]["ptx_mtime"])
    assert s["session"]["ptx_sha256"] == hashlib.sha256(b"fake ptx").hexdigest()
    assert mtime.utcoffset() == timedelta(hours=9)
    assert mtime.timestamp() == pytest.approx(ptx.stat().st_mtime, abs=1)


def test_online_file_id():  # 12/11 추가 (Task 15): 연결 확인이 재연결된 파일을 file_id로 짝짓는다
    s = read_via_ptsl("/x/Song.ptx", engine_factory=FakeEngine)
    assert [f["file_id"] for f in s["online"]] == ["id-BASS_01.wav"]
    t = parse_session_text(_session_text("Song", 48000, ["/x/Audio Files/BASS_01.wav"], []), "/x/Song.ptx")
    assert [f["file_id"] for f in t["online"]] == [None]
