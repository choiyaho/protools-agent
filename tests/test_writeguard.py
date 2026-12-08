"""PLAN Task 8 테스트: 쓰기 검사 (safety/writeguard.py). 유일한 쓰기 창구.

규칙: PLAN Task 8, DESIGN 6절, SPEC F7(쓰기 허용 목록 4곳).
send2trash는 가짜로 바꾼다 (실제 휴지통에 넣지 않음).
"""
import hashlib
import re
from dataclasses import replace
from pathlib import Path

import pytest

import safety.writeguard as wg
from safety.writeguard import (WriteContext, backup_dir, check_write, recovery_dir,
                               run_dir, safe_append, safe_copy, safe_trash)

ROOT = Path(__file__).resolve().parent.parent
RUN_ID = "R-20261209-0001"


class _FakeTrash:
    """`send2trash(p)`로 불러도, `send2trash.send2trash(p)`로 불러도 된다. 지우지 않고 기록만."""

    def __init__(self):
        self.calls = []
        self.send2trash = self

    def __call__(self, path):
        self.calls.append(str(path))


@pytest.fixture(autouse=True)
def fake_trash(monkeypatch):
    fake = _FakeTrash()
    monkeypatch.setattr(wg, "send2trash", fake, raising=False)
    monkeypatch.setattr("send2trash.send2trash", fake)
    return fake


@pytest.fixture
def ctx(tmp_path):
    """세션 폴더 tmp/SongX, 앱의 runs 폴더 tmp/app/runs. 아직 복구·백업·run 폴더는 없다."""
    session = tmp_path / "SongX"
    session.mkdir()
    return WriteContext(run_id=RUN_ID, session_folder=session,
                        runs_dir=tmp_path / "app" / "runs", recorded={})


@pytest.fixture
def src(tmp_path):
    """허용 폴더 밖의 원본 (백업 드라이브 흉내)."""
    p = tmp_path / "Backup" / "HH_01.wav"
    p.parent.mkdir()
    p.write_bytes(b"RIFF-original-audio")
    return p


def other(src: Path) -> Path:
    """src와 내용이 다른 원본."""
    p = src.with_name("HH_01_other.wav")
    p.write_bytes(b"RIFF-different-audio")
    return p


def ptx(ctx) -> Path:
    """복구 폴더 안의 아직 없는 .ptx. 위치만 보면 create가 허용될 자리다."""
    return recovery_dir(ctx) / "SongX.ptx"


def symlink_out(d: Path) -> Path:
    """d 안에 d 밖(tmp/outside)을 가리키는 심볼릭 링크를 만들고 그 링크를 돌려준다."""
    outside = d.parent.parent / "outside"
    outside.mkdir(exist_ok=True)
    d.mkdir(parents=True, exist_ok=True)
    link = d / "link"
    link.symlink_to(outside, target_is_directory=True)
    return link


_TAMPERED = "tampered_HH_01.wav"


@pytest.fixture
def copied(ctx):
    """이 실행의 복구 폴더에 있는 복사본. recorded에 해시가 있다.

    옆에 tampered()가 쓸 자리도 같은 해시로 기록해 둔다 (내용이 바뀐 복사본 흉내).
    """
    d = recovery_dir(ctx)
    d.mkdir(parents=True)
    p = d / "HH_01.wav"
    data = b"RIFF-original-audio"
    p.write_bytes(data)
    h = hashlib.sha256(data).hexdigest()
    ctx.recorded[str(p)] = h
    ctx.recorded[str(d / _TAMPERED)] = h
    return p


def tampered(copied: Path) -> Path:
    """recorded 해시와 내용이 다른 복사본."""
    p = copied.with_name(_TAMPERED)
    p.write_bytes(b"RIFF-edited-after-copy")
    return p


_SCAN = ["agent", "tools", "safety", "adapters", "eval", "app.py"]
_EXCLUDE = {ROOT / "safety" / "writeguard.py", ROOT / "eval" / "responder.py"}


def grep_sources(patterns: list[str]) -> list[str]:
    """_SCAN의 .py에서 패턴에 걸리는 줄을 `경로:줄번호: 내용`으로 돌려준다."""
    files = []
    for name in _SCAN:
        p = ROOT / name
        files += [p] if p.is_file() else sorted(p.rglob("*.py"))
    hits = []
    for f in files:
        if f in _EXCLUDE:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if any(re.search(pat, line) for pat in patterns):
                hits.append(f"{f.relative_to(ROOT)}:{n}: {line.strip()}")
    return hits


def test_copy_ok(ctx, src):
    assert safe_copy(src, recovery_dir(ctx) / "HH_01.wav", ctx)["ok"] is True


def test_no_overwrite(ctx, src):
    d = recovery_dir(ctx) / "HH_01.wav"
    safe_copy(src, d, ctx)
    before = d.read_bytes()
    r = safe_copy(other(src), d, ctx)
    assert (r["ok"], r["reason"], d.read_bytes() == before) == (False, "exists", True)


def test_outside_refused(ctx, src):
    assert safe_copy(src, ctx.session_folder / "Audio Files/x.wav", ctx)["ok"] is False


def test_ptx_refused(ctx):
    assert all(not check_write(op, ptx(ctx), ctx)["ok"] for op in ("create", "run_file", "append", "trash"))


def test_ptx_only_new_in_backup_dir(ctx):  # 12/09 학생 결정 (Task 9): 이 실행의 백업 폴더에 새 .ptx만 허용 (SPEC F10)
    b = backup_dir(ctx) / "SongX.ptx"
    assert check_write("create", b, ctx)["ok"] is True
    refused = [("run_file", b), ("append", b), ("trash", b),
               ("create", ptx(ctx)), ("create", ctx.session_folder / "SongX.ptx"),
               ("create", backup_dir(ctx) / ".." / "x.ptx"), ("create", symlink_out(backup_dir(ctx)) / "x.ptx"),
               # 위치는 허용되는 run_dir: .ptx 규칙만으로 거부되어야 한다 (예외가 create·백업 폴더에만 걸림)
               ("run_file", run_dir(ctx) / "x.ptx"), ("append", run_dir(ctx) / "x.ptx")]
    b.parent.mkdir(parents=True, exist_ok=True)
    b.write_bytes(b"ptx")
    refused.append(("create", b))  # 덮어쓰기 금지
    assert [(op, str(t)) for op, t in refused if check_write(op, t, ctx)["ok"]] == []


def test_escape_refused(ctx, src):
    assert safe_copy(src, recovery_dir(ctx) / ".." / "x.wav", ctx)["ok"] is False
    assert safe_copy(src, symlink_out(recovery_dir(ctx)) / "x.wav", ctx)["ok"] is False


def test_append_only_run_dir(ctx):
    assert safe_append("trace.jsonl", "{}\n", ctx)["ok"] and not check_write("append", ctx.session_folder / "x.txt", ctx)["ok"]


def test_trash_rules(ctx, copied):  # copied: recorded에 해시가 있는 복사본
    assert not safe_trash(copied, ctx)["ok"]                                   # 사람 버튼 아님
    assert not safe_trash(tampered(copied), replace(ctx, by_human=True))["ok"]  # 해시 다름
    assert safe_trash(copied, replace(ctx, by_human=True))["ok"]


def test_no_other_module_writes():  # agent/ tools/ safety/ adapters/ eval/ app.py, 단 safety/writeguard.py·eval/responder.py 제외
    assert not grep_sources([r"open\([^)]*['\"][wax]", r"shutil\.(copy|move)", r"os\.(remove|rename)", r"\.unlink\(", r"\.write_(text|bytes)\(", r"send2trash"])
