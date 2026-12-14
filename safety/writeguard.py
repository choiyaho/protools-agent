"""유일한 쓰기 창구 (DESIGN 6절, SPEC F7). 다른 모듈은 파일을 쓰지 않는다.

허용: 복구 폴더·백업 폴더에 새 파일, runs/<run_id>/ 안 기록, 빠진 항목의 원래 자리에 새 파일(사람 버튼, SPEC F13),
이 실행의 복사본을 휴지통으로(사람 버튼).
경로는 resolve() 뒤에 비교한다 (.. · 심볼릭 링크로 빠져나가기 방지). 오류는 예외가 아니라 결과로 돌려준다.
"""
import contextlib
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from send2trash import send2trash

from adapters.audiofile import file_sha256
from adapters.sessiontext import nfc


@dataclass
class WriteContext:
    run_id: str
    session_folder: Path
    runs_dir: Path
    recorded: dict[str, str]  # 복사본 경로 → sha256
    by_human: bool = False
    restorable: set[str] = field(default_factory=set)  # 복사에 성공한 항목의 원래 경로. execute_plan만 채운다


def recovery_dir(ctx: WriteContext) -> Path:
    return Path(ctx.session_folder) / f"Recovered by agent {ctx.run_id}"


def backup_dir(ctx: WriteContext) -> Path:
    return Path(ctx.session_folder) / "Session File Backups (agent)" / ctx.run_id


def run_dir(ctx: WriteContext) -> Path:
    return Path(ctx.runs_dir) / ctx.run_id


def _inside(t: Path, base: Path) -> bool:
    return t.is_relative_to(base.resolve())


def _real(p) -> Path:
    """링크를 푼 NFC 경로. 원래 경로는 NFC인데 사용자가 넣은 세션 경로는 NFD일 수 있다."""
    return Path(nfc(str(Path(p).resolve())))


def _restorable(t: Path, ctx: WriteContext) -> bool:
    return _real(t) in {_real(p) for p in ctx.restorable} and _real(t).is_relative_to(_real(ctx.session_folder))


def _res(ok: bool, reason: str = "ok") -> dict:
    return {"ok": ok, "reason": reason}


def check_write(op: str, target: Path, ctx: WriteContext) -> dict:
    target = Path(target)
    t = target.resolve()
    # .ptx는 거부한다. 예외: 이 실행의 백업 폴더에 새로 만드는 세션 백업 (SPEC F10 "백업한 .ptx를 사람이 연다")
    if ".ptx" in (target.suffix.lower(), t.suffix.lower()) and not (op == "create" and _inside(t, backup_dir(ctx))):
        return _res(False, "ptx")
    if op == "create":
        if not (_inside(t, recovery_dir(ctx)) or _inside(t, backup_dir(ctx))):
            return _res(False, "outside")
        return _res(False, "exists") if os.path.lexists(target) or t.exists() else _res(True)
    if op == "restore":
        if not ctx.by_human:
            return _res(False, "not_by_human")
        if not _restorable(t, ctx):
            return _res(False, "outside_session")
        if os.path.lexists(target):
            return _res(False, "exists")
        return _res(True) if t.parent.is_dir() else _res(False, "no_folder")
    if op in ("run_file", "append"):
        return _res(True) if _inside(t, run_dir(ctx)) else _res(False, "outside")
    if op == "trash":
        if not (_inside(t, recovery_dir(ctx)) or _restorable(t, ctx)):
            return _res(False, "outside")
        if not ctx.by_human:
            return _res(False, "not_by_human")
        recorded = {str(Path(k).resolve()): v for k, v in ctx.recorded.items()}
        try:
            same = t.is_file() and recorded.get(str(t)) == file_sha256(t)
        except OSError as e:
            return _res(False, f"read_error: {e}")
        return _res(True) if same else _res(False, "hash_mismatch")
    return _res(False, f"unknown_op: {op}")


def safe_copy(src: Path, dest: Path, ctx: WriteContext, op: str = "create") -> dict:
    c = check_write(op, dest, ctx)
    if not c["ok"]:
        return {**c, "sha256": None}
    t = Path(dest).resolve()
    made = False
    try:
        if op == "create":
            t.parent.mkdir(parents=True, exist_ok=True)
        with open(src, "rb") as fin, open(t, "xb") as fout:  # x: 덮어쓰지 않는다
            made = True
            shutil.copyfileobj(fin, fout)
        h = file_sha256(t)
        if h != file_sha256(Path(src)):
            _drop_partial(t, op)
            return {"ok": False, "sha256": h, "reason": "hash_mismatch"}
    except FileExistsError:
        return {"ok": False, "sha256": None, "reason": "exists"}
    except OSError as e:
        if made:
            _drop_partial(t, op)
        return {"ok": False, "sha256": None, "reason": f"io_error: {e}"}
    ctx.recorded[str(t)] = h
    return {"ok": True, "sha256": h, "reason": "ok"}


def _drop_partial(t: Path, op: str) -> None:
    """원래 자리에 방금 만들다 만 파일만 지운다. 남기면 다음에 세션을 열 때 Pro Tools가 잘린 파일에 연결한다."""
    if op == "restore":
        with contextlib.suppress(OSError):
            t.unlink()


def _write_run(op: str, mode: str, name: str, text: str, ctx: WriteContext) -> dict:
    target = run_dir(ctx) / name
    c = check_write(op, target, ctx)
    if not c["ok"]:
        return c
    t = target.resolve()
    try:
        t.parent.mkdir(parents=True, exist_ok=True)
        with open(t, mode, encoding="utf-8") as f:
            f.write(text)
    except OSError as e:
        return _res(False, f"io_error: {e}")
    return _res(True)


def safe_write_run_file(name: str, text: str, ctx: WriteContext) -> dict:
    return _write_run("run_file", "w", name, text, ctx)


def safe_append(name: str, text: str, ctx: WriteContext) -> dict:
    return _write_run("append", "a", name, text, ctx)


def safe_trash(target: Path, ctx: WriteContext) -> dict:
    c = check_write("trash", target, ctx)
    if not c["ok"]:
        return c
    try:
        send2trash(str(Path(target).resolve()))
    except OSError as e:
        return _res(False, f"trash_error: {e}")
    return _res(True)
