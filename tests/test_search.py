"""PLAN Task 7 테스트: 후보 검색·조사 (tools/search.py, tools/inspect.py, tools/registry.py, agent/state.py).

검색 규칙은 PLAN Task 7 "검색 규칙". 판정은 DESIGN 5.2·5.3 (Task 6 judge·aggregate).
시나리오는 conftest의 mini() 위에 폴더만 바꿔 만든다. 빠진 항목 M001 = HH_01.wav (48000샘플·48000Hz·24bit·mono).
"""
import json
import unicodedata

from conftest import mini
from tools.inspect import inspect_candidate
from tools.search import list_candidates, search_candidates

_ORIG = {"same_as": "HH_01.wav"}


def _files(*paths: str) -> list[dict]:
    return [{"path": p, **_ORIG} for p in paths]


def korean_nfd() -> dict:
    """빠진 이름은 NFC "드럼_01.wav", F2의 파일 경로는 NFD."""
    item = {"item": unicodedata.normalize("NFC", "드럼_01.wav"), "track": "DR", "samples": 48000,
            "sample_rate": 48000, "bit_depth": 24, "channels": 1}
    nfd = unicodedata.normalize("NFD", "Backup/드럼_01.wav")
    return mini(missing=[item],
                folders={"F2": {"files": [{"path": nfd, "same_as": item["item"]}]}})


def agent_copy_only() -> dict:
    """F1에 이전 실행의 복구 폴더 안 복사본만 있다."""
    return mini(folders={"F1": {"files": _files("Song/Recovered by agent R-20261207-0001/HH_01.wav")}})


def variants() -> dict:
    """F1에 이름 변형 3개만 (정확한 이름 없음)."""
    return mini(folders={"F1": {"files": _files("HH_01-01.wav", "HH_01 copy.wav", "HH_01 (1).wav")}})


def not_variants() -> dict:
    """F1에 변형 규칙에 맞지 않는 이름 2개만."""
    return mini(folders={"F1": {"files": _files("HH_011.wav", "HH_01_old.wav")}})


def nested() -> dict:
    """F1 = folders/F1 (root), F2 = folders/F1/Backup. 원본은 F1/Backup/HH_01.wav 하나."""
    return mini(folders={"F1": {"files": _files("Backup/HH_01.wav")}, "F2": {"files": []}},
                _folder_paths={"F2": "F1/Backup"})


def seven() -> dict:
    """F1에 같은 이름 7개 (a–g 하위 폴더)."""
    return mini(folders={"F1": {"files": _files(*(f"{c}/HH_01.wav" for c in "abcdefg"))}})


def test_finds_original(state_of):
    r = search_candidates(st := state_of(mini()), "M001", "F2")
    assert r["total"] == 1 and r["folders"]["F2"] == "done"


def test_nfd_name(state_of):  # 빠진 이름 NFC "드럼_01.wav", F2 파일 경로는 unicodedata.normalize("NFD", ...)
    assert search_candidates(state_of(korean_nfd()), "M001", "F2")["total"] == 1


def test_skips_agent_folders(state_of):  # F1에 "Song/Recovered by agent R-20261207-0001/HH_01.wav"만
    assert search_candidates(state_of(agent_copy_only()), "M001", "F1")["total"] == 0


def test_variants_opt_in(state_of):  # F1: "HH_01-01.wav", "HH_01 copy.wav", "HH_01 (1).wav"
    st = state_of(variants())
    assert search_candidates(st, "M001", "F1")["total"] == 0
    r = search_candidates(st, "M001", "F1", include_name_variants=True)
    assert r["total"] == 3


def test_variant_rule_strict(state_of):  # F1: "HH_011.wav", "HH_01_old.wav"
    assert search_candidates(state_of(not_variants()), "M001", "F1", include_name_variants=True)["total"] == 0


def test_no_duplicates(state_of):
    st = state_of(mini())
    search_candidates(st, "M001", "F2")
    assert search_candidates(st, "M001", "F2")["total"] == 1
    st = state_of(nested())  # F1 = folders/root, F2 = folders/root/Backup
    search_candidates(st, "M001", "F1")
    assert search_candidates(st, "M001", "F2")["total"] == 1


def test_paging(state_of):  # 같은 이름 7개 (a–g 하위 폴더)
    st = state_of(seven())
    r = search_candidates(st, "M001", "F1")
    assert (len(r["data"]["candidates"]), r["has_more"]) == (5, True)
    r = list_candidates(st, "M001", 1)
    assert (len(r["data"]["candidates"]), r["has_more"]) == (2, False)


def test_missing_folder(state_of):
    r = search_candidates(state_of(mini(folders={"F3": {"offline": True, "files": []}})), "M001", "F3")
    assert (r["access_error"], r["folders"]["F3"]) == ("missing", "access_error")


def test_permission_folder(state_of):
    st = state_of(mini(folders={"F4": {"unreadable": True, "files": []}}))
    search_candidates(st, "M001", "F2")
    r = search_candidates(st, "M001", "F4")
    assert r["access_error"] == "permission" and r["total"] == 1


def test_inspect_code_verdict(state_of):
    st = state_of(mini())
    search_candidates(st, "M001", "F2")
    r = inspect_candidate(st, "C001")
    assert (r["verdict"]["state"], r["item_state"], len(r["data"]["facts"]["sha256"])) == ("condition_match", "needs_human", 64)


def test_unknown_ids(state_of):
    st = state_of(mini())
    assert "error" in search_candidates(st, "M999", "F1") and "error" in inspect_candidate(st, "C999")


def test_names_inside_data(state_of):
    r = search_candidates(state_of(mini()), "M001", "F2")
    assert "HH_01" not in json.dumps({k: x for k, x in r.items() if k != "data"}, ensure_ascii=False)
