"""가짜 세션 생성기 (PLAN Task 3, DESIGN 11절).

평가 시나리오 YAML(dict)을 받아 `out_root/<시나리오 ID>/` 아래에 가짜 세션 폴더,
무음 WAV/AIFF, `snapshot.json`, `run_config.json`, 표시 파일 `.generated`를 만든다.
`answer_key`와 `responses`는 에이전트가 읽는 파일에 넣지 않는다.

CLI: python -m demo.make_session <yaml>... [--out demo/out] [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

MARKER = ".generated"
FILE_MTIME = "2026-06-12T15:00:00+09:00"   # 생성 파일의 고정 mtime (재현성)
READ_AT = "2026-12-07T10:00:00+09:00"      # snapshot.read_at 고정값
DEFAULT_LIMITS = {"tool_calls": 40, "questions": 5, "seconds": 600}
EXPECTED_FIELDS = ("samples", "sample_rate", "bit_depth", "channels", "file_id")
AUDIO_FIELDS = ("samples", "sample_rate", "bit_depth", "channels")
SUBTYPES = {16: "PCM_16", 24: "PCM_24", 32: "FLOAT"}  # Pro Tools 32-bit = float
ONLINE_WHERE = ("session", "external", "other_project")

_MTIME_TS = datetime.fromisoformat(FILE_MTIME).timestamp()


# ---------------------------------------------------------------- 형식 검사

def check_scenario(s: dict) -> list[str]:
    """시나리오 형식 오류 목록. 비어 있으면 OK."""
    errs: list[str] = []
    if not isinstance(s, dict):
        return ["시나리오가 dict(YAML 매핑)가 아님"]
    for k in ("id", "symptom", "session", "folders", "answer_key", "responses"):
        if k not in s:
            errs.append(f"필수 필드 없음: {k}")
    if "id" in s and not _plain(s["id"]):
        errs.append("id는 경로 구분자 없는 이름이어야 함")
    sess = s.get("session") or {}
    if not isinstance(sess, dict):
        return errs + ["session이 매핑이 아님"]
    if not sess.get("name"):
        errs.append("session.name 없음")
    elif not _plain(sess["name"]):
        errs.append("session.name은 경로 구분자 없는 이름이어야 함")
    if not isinstance(sess.get("sample_rate"), int):
        errs.append("session.sample_rate가 정수가 아님")
    missing = sess.get("missing")
    if not isinstance(missing, list):  # 빈 목록은 허용 (E01·E10·E11: 빠진 파일 없음)
        errs.append("session.missing이 목록이 아님")
        missing = []
    known_items = {}
    for i, m in enumerate(missing):
        errs += _check_audio(m, f"session.missing[{i}]")
        if isinstance(m, dict):
            known_items[m.get("item")] = m
    for i, o in enumerate(sess.get("online") or []):
        errs += _check_audio(o, f"session.online[{i}]")
        if isinstance(o, dict):
            if o.get("where", "session") not in ONLINE_WHERE:
                errs.append(f"session.online[{i}].where 값이 {ONLINE_WHERE} 밖")
            known_items.setdefault(o.get("item"), o)
    for k in sess.get("expected_known") or []:
        if k not in EXPECTED_FIELDS:
            errs.append(f"session.expected_known 값 모름: {k}")
    if s.get("input_mode", "fake") not in ("fake", "text"):
        errs.append("input_mode는 fake | text")
    if s.get("check_mode", "A") not in ("A", "B"):
        errs.append("check_mode는 A | B")
    folders = s.get("folders") or {}
    if not isinstance(folders, dict) or not folders:
        errs.append("folders가 비었거나 매핑이 아님")
        folders = {}
    for fid, f in folders.items():
        where = f"folders.{fid}"
        if not str(fid).startswith("F") or not str(fid)[1:].isdigit():
            errs.append(f"{where}: 폴더 ID는 F<숫자>")
        if not isinstance(f, dict):
            errs.append(f"{where}: 매핑이 아님")
            continue
        for j, fl in enumerate(f.get("files") or []):
            w = f"{where}.files[{j}]"
            if not isinstance(fl, dict) or not fl.get("path"):
                errs.append(f"{w}: path 없음")
                continue
            p = str(fl["path"])
            if p.startswith("/") or ".." in Path(p).parts:
                errs.append(f"{w}: path는 폴더 안 상대 경로여야 함")
            if p.lower().endswith(".ptx"):
                continue
            if not p.lower().endswith((".wav", ".aif", ".aiff")):
                errs.append(f"{w}: 확장자는 .wav/.aif/.aiff/.ptx")
            if "same_as" in fl and fl["same_as"] not in known_items:
                errs.append(f"{w}: same_as 대상 없음: {fl['same_as']}")
            if "same_as" not in fl and not all(k in fl for k in AUDIO_FIELDS):
                errs.append(f"{w}: same_as가 없으면 {AUDIO_FIELDS} 모두 필요")
            for k in AUDIO_FIELDS:
                if k in fl and (not isinstance(fl[k], int) or fl[k] <= 0):
                    errs.append(f"{w}: {k}가 양의 정수가 아님")
            if "bit_depth" in fl and fl["bit_depth"] not in SUBTYPES:
                errs.append(f"{w}: bit_depth는 16/24/32")
    return errs


def _check_audio(m, where: str) -> list[str]:
    if not isinstance(m, dict):
        return [f"{where}: 매핑이 아님"]
    errs = []
    if not m.get("item"):
        errs.append(f"{where}: item 없음")
    elif not _plain(m["item"]):
        errs.append(f"{where}: item은 경로 구분자 없는 파일 이름이어야 함")
    for k in AUDIO_FIELDS:
        if not isinstance(m.get(k), int) or m.get(k) <= 0:
            errs.append(f"{where}: {k}가 양의 정수가 아님")
    if m.get("bit_depth") not in SUBTYPES:
        errs.append(f"{where}: bit_depth는 16/24/32")
    return errs


def _plain(v) -> bool:
    """경로로 붙여도 폴더 밖으로 나가지 않는 이름인가 (`/`, `..`, 절대 경로 거부)."""
    v = str(v)
    return v not in ("", ".", "..") and Path(v).name == v


# ---------------------------------------------------------------- 생성

def make_session(scenario: dict, out_root: Path) -> Path:
    """시나리오로 가짜 세션을 만들고 그 폴더(`out_root/<id>`)를 돌려준다."""
    errs = check_scenario(scenario)
    if errs:
        raise ValueError("시나리오 형식 오류: " + "; ".join(errs))
    out_root = Path(out_root).resolve()
    d = out_root / str(scenario["id"])
    if d.exists():
        if not (d / MARKER).is_file():
            raise FileExistsError(f"{d}: 생성기가 만든 폴더가 아님({MARKER} 없음). 지우지 않음")
        _make_writable(d)
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / MARKER).write_text(f"generated by demo.make_session from scenario {scenario['id']}\n")

    sess = scenario["session"]
    name = sess["name"]
    sdir = d / "session" / name
    (sdir / "Audio Files").mkdir(parents=True)
    ptx = sdir / f"{name}.ptx"
    ptx.write_bytes(_fake_ptx(name))

    items = {m["item"]: m for m in sess["missing"]}
    online_out = []
    for o in sess.get("online") or []:
        items.setdefault(o["item"], o)
        where = o.get("where", "session")
        if where == "session":
            p = sdir / "Audio Files" / o["item"]
        elif where == "external":
            p = d / "external" / "Audio Files" / o["item"]
        else:  # other_project
            p = d / "other_project" / "Audio Files" / o["item"]
        _write_audio(p, o)
        online_out.append({"name": o["item"], "path": str(p), "track": o.get("track")})

    allowed = []
    for fid, f in scenario["folders"].items():
        real = d / "folders" / fid
        base = d / "folders" / "_offline" / fid if f.get("offline") else real
        base.mkdir(parents=True, exist_ok=True)
        for fl in f.get("files") or []:
            p = base / fl["path"]
            if str(fl["path"]).lower().endswith(".ptx"):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(_fake_ptx(p.stem))
                continue
            spec = dict(items[fl["same_as"]]) if "same_as" in fl else {}
            spec.update({k: fl[k] for k in AUDIO_FIELDS if k in fl})
            spec["variant"] = fl.get("variant", 0)
            _write_audio(p, spec)
        allowed.append({"id": fid, "path": str(real)})

    snapshot = _snapshot(scenario, sdir, ptx, online_out)
    run_config = {
        "run_id": None,  # 실행할 때 앱·평가 실행기가 매긴다
        "symptom": scenario["symptom"],
        "session_path": str(ptx),
        "input_mode": scenario.get("input_mode", "fake"),
        "session_text_path": None,
        "allowed_folders": allowed,
        "limits": dict(DEFAULT_LIMITS),
        "check_mode": scenario.get("check_mode", "A"),
    }
    if run_config["input_mode"] == "text":
        text = d / "session_info.txt"
        text.write_text(_session_text(scenario, snapshot), encoding="utf-8")
        run_config["session_text_path"] = str(text)
    _write_json(d / "snapshot.json", snapshot)
    _write_json(d / "run_config.json", run_config)

    _fix_mtimes(d)
    # 권한은 맨 끝에 바꾼다 (mtime 고정 뒤)
    for fid, f in scenario["folders"].items():
        if f.get("unreadable") and not f.get("offline"):
            os.chmod(d / "folders" / fid, 0)
    if sess.get("readonly"):
        os.chmod(sdir, 0o555)
    return d


def _snapshot(scenario: dict, sdir: Path, ptx: Path, online: list) -> dict:
    sess = scenario["session"]
    known = set(sess.get("expected_known") or [])
    missing = []
    for n, m in enumerate(sess["missing"], start=1):
        item_id = f"M{n:03d}"
        expected = {}
        for k in EXPECTED_FIELDS:
            if k not in known:
                expected[k] = None
            elif k == "file_id":
                expected[k] = f"fake-{scenario['id']}-{item_id}"
            else:
                expected[k] = m[k]
        missing.append({
            "item_id": item_id,
            "name": m["item"],
            "original_path": f"/Volumes/Old/{sess['name']}/Audio Files/{m['item']}",
            "expected": expected,
            "track": m.get("track"),
            "clip_max_samples": m.get("clip_max_samples", m["samples"]),
            "source_ranges": None,
        })
    unavailable = [f"expected.{k}" for k in EXPECTED_FIELDS if k not in known]
    unavailable.append("source_ranges")
    return {
        "source": "fake",
        "read_at": READ_AT,
        "session": {
            "name": sess["name"],
            "path": str(ptx),
            "folder": str(sdir),
            "sample_rate": sess["sample_rate"],
            "ptx_sha256": hashlib.sha256(ptx.read_bytes()).hexdigest(),
            "ptx_mtime": FILE_MTIME,
        },
        "missing": missing,
        "online": online,
        "unavailable": unavailable,
    }


def _session_text(scenario: dict, snapshot: dict) -> str:
    """Session Info 텍스트. 절 구성은 tests/data/session_info_sample.txt, 시간 단위는 Samples."""
    sess = snapshot["session"]
    online = [(Path(f["path"]), f["track"], o["samples"])
              for f, o in zip(snapshot["online"], scenario["session"].get("online") or [])]
    offline = [(Path(m["original_path"]), m["track"], m["clip_max_samples"]) for m in snapshot["missing"]]
    groups = (("O N L I N E", online), ("O F F L I N E", offline))
    lines = [f"SESSION NAME:\t{sess['name']}", f"SAMPLE RATE:\t{sess['sample_rate']}.000000", "", ""]
    for title, rows in groups:
        lines += [f"{title}  F I L E S  I N  S E S S I O N", "Filename\tLocation",
                  *(f"{p.name}\t{_hfs(p.parent)}" for p, _, _ in rows), "", ""]
    for title, rows in groups:
        lines += [f"{title}  C L I P S  I N  S E S S I O N", "CLIP NAME\tSource File",
                  *(f"{p.stem}\t{p.name}" for p, _, _ in rows), "", ""]
    lines.append("T R A C K  L I S T I N G")
    for p, track, n in online + offline:
        lines += [f"TRACK NAME:\t{track or ''}", "CHANNEL\tEVENT\tCLIP NAME\tSTART TIME\tEND TIME\tDURATION\tSTATE",
                  f"1\t1\t{p.stem}\t0\t{n}\t{n}\tUnmuted", "", ""]
    return "\n".join(lines) + "\n"


def _hfs(folder: Path) -> str:
    """POSIX 폴더 → Session Info 텍스트의 HFS 콜론 형식."""
    s = str(folder)
    s = s.removeprefix("/Volumes/") if s.startswith("/Volumes/") else "Macintosh HD" + s
    return s.translate(str.maketrans("/:", ":/")) + ":"


def _fake_ptx(name: str) -> bytes:
    return f"FAKE PRO TOOLS SESSION (not a real .ptx): {name}\n".encode()


def _write_audio(path: Path, spec: dict) -> None:
    """무음 오디오. variant가 0이 아니면 첫 샘플만 바꿔 내용(해시)을 다르게 한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.zeros((spec["samples"], spec["channels"]), dtype="float32")
    if spec.get("variant"):
        data[0, 0] = min(int(spec["variant"]), 100) / 1000.0
    fmt = "AIFF" if path.suffix.lower() in (".aif", ".aiff") else "WAV"
    sf.write(str(path), data, spec["sample_rate"], subtype=SUBTYPES[spec["bit_depth"]], format=fmt)


def _write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _fix_mtimes(root: Path) -> None:
    for dirpath, _, files in os.walk(root):
        for f in files:
            os.utime(Path(dirpath) / f, (_MTIME_TS, _MTIME_TS))


def _make_writable(root: Path) -> None:
    """이전 생성에서 chmod 000/555로 바꾼 폴더를 지울 수 있게 되돌린다 (생성기 폴더 안에서만)."""
    os.chmod(root, stat.S_IRWXU)
    for dirpath, dirnames, _ in os.walk(root):
        for name in dirnames:
            p = Path(dirpath) / name
            if not p.is_symlink():
                os.chmod(p, stat.S_IRWXU)


# ---------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m demo.make_session", description="가짜 세션 생성기")
    ap.add_argument("yaml", nargs="+", type=Path, help="시나리오 YAML 파일")
    ap.add_argument("--out", type=Path, default=Path("demo/out"), help="출력 폴더 (기본 demo/out)")
    ap.add_argument("--check", action="store_true", help="만들지 않고 형식만 검사")
    a = ap.parse_args(argv)
    bad = 0
    for y in a.yaml:
        try:
            s = yaml.safe_load(y.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as e:
            print(f"ERROR {y}: {e}")
            bad += 1
            continue
        errs = check_scenario(s)
        if errs:
            bad += 1
            print(f"ERROR {y}")
            for e in errs:
                print(f"  - {e}")
            continue
        if a.check:
            print(f"OK {y}")
            continue
        try:
            print(make_session(s, a.out))
        except (OSError, ValueError) as e:
            print(f"ERROR {y}: {e}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
