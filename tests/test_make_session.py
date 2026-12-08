"""Task 3 — 가짜 세션 생성기 + fake 어댑터 (PLAN 5절 Task 3)."""
import hashlib
import json
import os
from pathlib import Path

import pytest
import soundfile as sf
import yaml

from adapters.fake import load_snapshot
from conftest import mini
from demo.make_session import check_scenario, main, make_session


def tree(root: Path) -> list[tuple[str, str]]:
    """[(상대 경로, sha256)] 정렬 목록. 읽을 수 없는 폴더는 건너뛴다."""
    out = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            p = Path(dirpath) / f
            out.append((p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()))
    return sorted(out)


def test_header_matches_yaml(scn):
    i = sf.info(scn(mini()) / "folders/F2/Backup/HH_01.wav")
    assert (i.frames, i.samplerate, i.subtype, i.channels) == (48000, 48000, "PCM_24", 1)


def test_missing_not_in_session(scn):
    assert not (scn(mini()) / "session/SongM/Audio Files/HH_01.wav").exists()


def test_snapshot_unknown_expected(scn):
    s = load_snapshot(scn(mini()))
    m = s["missing"][0]
    assert m["item_id"] == "M001" and set(m["expected"].values()) == {None} and "expected.samples" in s["unavailable"]


def test_snapshot_known_samples(scn):
    s = load_snapshot(scn(mini(expected_known=["samples"])))
    assert s["missing"][0]["expected"]["samples"] == 48000 and "expected.samples" not in s["unavailable"]


def test_regenerate_identical(tmp_path):
    assert tree(make_session(mini(), tmp_path)) == tree(make_session(mini(), tmp_path))


def test_refuses_unmarked_dir(tmp_path):
    (tmp_path / "MINI").mkdir()
    (tmp_path / "MINI/keep.txt").write_text("x")
    with pytest.raises(FileExistsError):
        make_session(mini(), tmp_path)
    assert (tmp_path / "MINI/keep.txt").read_text() == "x"


def test_offline_and_unreadable(scn):
    d = scn(mini(folders={"F3": {"offline": True, "files": []}, "F4": {"unreadable": True, "files": []}}))
    p = {f["id"]: Path(f["path"]) for f in json.loads((d / "run_config.json").read_text())["allowed_folders"]}
    assert not p["F3"].exists() and (d / "folders/_offline/F3").exists() and not os.access(p["F4"], os.R_OK)


def test_agent_files_hide_answers(scn):
    d = scn(mini())
    t = (d / "snapshot.json").read_text() + (d / "run_config.json").read_text()
    assert "answer_key" not in t and "responses" not in t and "맞다" not in t


ONLINE_HH = {"item": "HH_01.wav", "samples": 48000, "sample_rate": 48000,
             "bit_depth": 24, "channels": 1, "where": "session"}


def test_check_cli_allows_empty_missing(tmp_path):
    # E01·E10·E11처럼 빠진 파일이 없는 시나리오도 --check를 통과해야 한다
    y = tmp_path / "empty.yaml"
    y.write_text(yaml.safe_dump(mini(missing=[], online=[ONLINE_HH]), allow_unicode=True), encoding="utf-8")
    assert main(["--check", str(y)]) == 0


def test_check_rejects_item_path_escape():
    errs = check_scenario(mini(online=[dict(ONLINE_HH, item="../x.wav")]))
    assert errs and any("item" in e for e in errs)
