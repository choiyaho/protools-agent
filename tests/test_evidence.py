"""PLAN Task 6 테스트: 증거 판정 judge·aggregate (safety/evidence.py).

규칙: DESIGN 5.2(후보 판정), 5.3(항목 상태 집계).
후보 모양은 DESIGN 2.3 Candidate, 사람 답 기록 모양은 PLAN Task 6 인터페이스.
"""
import copy
import itertools

from safety.evidence import aggregate, judge

DONE = {"F1": "done", "F2": "done"}

# 빠진 항목 (DESIGN 2.2). expected 값은 모두 None, B2 관련 값도 없음
ITEM = {
    "item_id": "M001", "name": "HH_01.wav",
    "original_path": "/Volumes/Old/SongX/Audio Files/HH_01.wav",
    "expected": {"samples": None, "sample_rate": None, "bit_depth": None,
                 "channels": None, "file_id": None},
    "track": "HH", "clip_max_samples": None, "source_ranges": None,
}

_ids = itertools.count(2)  # C001은 C가 쓴다


def known(item, **expected):
    """item의 expected 값 일부를 채운 복사본."""
    out = copy.deepcopy(item)
    out["expected"].update(expected)
    return out


def cand(samples=48000, rate=48000, bits=24, channels=1, match="exact_name",
         neighbor_ptx=(), file_id=None, candidate_id=None):
    """DESIGN 2.3 Candidate. 기본값: 48000샘플·48000Hz·24bit·mono, exact_name, 판정 전."""
    cid = candidate_id or f"C{next(_ids):03d}"
    return {
        "candidate_id": cid, "item_id": ITEM["item_id"], "folder_id": "F1",
        "path": f"/Volumes/Backup/SongX/{cid}/HH_01.wav",
        "match": match,
        "facts": {"samples": samples, "sample_rate": rate, "bit_depth": bits,
                  "channels": channels, "size": samples * 3 + 44,
                  "mtime": "2026-06-12T15:02:00+09:00", "sha256": None,
                  "neighbor_ptx": list(neighbor_ptx), "file_id": file_id},
        "verdict": None,
    }


C = cand(candidate_id="C001")


def ans(verdict, basis=None, superseded=False, candidate_id=None):
    """사람 답 기록. basis는 None 또는 "unique_id"|"listen"|"memory"."""
    return {
        "item_id": ITEM["item_id"],
        "candidate_id": candidate_id or C["candidate_id"],
        "verdict": verdict,
        "basis": None if basis is None else
        {"type": basis, "note": "", "at": "2026-12-09T10:00:00+09:00"},
        "superseded": superseded,
    }


def v(state):
    """aggregate용 후보. state=None이면 판정 전(inspect 안 한) 후보."""
    c = cand()
    if state is not None:
        c["verdict"] = {"blocked": None, "warnings": [], "state": state, "basis": None}
    return c


def test_format_match_is_condition_match():
    assert judge(known(ITEM, samples=48000, sample_rate=48000), C, [C], [], 48000, {"F1": "done"})["state"] == "condition_match"


def test_single_candidate_no_promotion():
    v = judge(ITEM, C, [C], [], 48000, {"F1": "done"})
    assert v["state"] == "condition_match" and "W5" in v["warnings"]


def test_b1_mismatch():
    v = judge(known(ITEM, samples=96000), C, [C], [], 48000, {})
    assert (v["state"], v["blocked"]) == ("rejected", "B1")


def test_b1_needs_expected():
    assert judge(ITEM, C, [C], [], 48000, {})["blocked"] is None


def test_w7_shorter_than_clip():  # 12/11 학생 결정: B2-weak 차단 → 경고 W7
    v = judge({**ITEM, "clip_max_samples": 96000}, C, [C], [], 48000, {})
    assert (v["state"], v["blocked"]) == ("condition_match", None) and "W7" in v["warnings"]
    for clip, c in ((48000, C), (24000, C), (None, C), (96000, {**C, "facts": {**C["facts"], "samples": None}})):  # 같음·더 김·한쪽을 모름
        assert "W7" not in judge({**ITEM, "clip_max_samples": clip}, c, [c], [], 48000, {})["warnings"]


def test_b2_exact():
    assert judge({**ITEM, "source_ranges": [{"start": 0, "end": 60000}]}, C, [C], [], 48000, {})["blocked"] == "B2"


def test_w4_uses_all_siblings():
    sib = [cand(samples=s) for s in (1, 2, 3, 4, 5, 48000, 7)]
    assert "W4" in judge(ITEM, C, sib + [C], [], 48000, {})["warnings"]


def test_w1_w2_w3_w6():
    assert "W1" in judge(ITEM, cand(neighbor_ptx=["Other.ptx"]), [C], [], 48000, {})["warnings"]
    assert "W2" in judge(ITEM, cand(rate=44100), [C], [], 48000, {})["warnings"]
    assert "W3" in judge(ITEM, cand(match="name_variant"), [C], [], 48000, {})["warnings"]
    assert "W6" in judge(ITEM, C, [C], [], 48000, {"F1": "done", "F2": "access_error"})["warnings"]


def test_identity_by_file_id():
    assert judge(known(ITEM, file_id="A1"), cand(file_id="A1"), [C], [], 48000, {})["state"] == "identity"
    assert judge(known(ITEM, file_id="A1"), cand(file_id="B2"), [C], [], 48000, {})["state"] == "condition_match"


def test_human_confirm_needs_basis():
    assert judge(ITEM, C, [C], [ans("confirm", basis=None)], 48000, {})["state"] == "condition_match"
    v = judge(ITEM, C, [C], [ans("confirm", basis="listen")], 48000, {})
    assert v["state"] == "human_confirmed" and v["basis"]["type"] == "listen"


def test_human_deny():
    v = judge(ITEM, C, [C], [ans("deny")], 48000, {})
    assert (v["state"], v["blocked"]) == ("rejected", "human")


def test_superseded_ignored():
    assert judge(ITEM, C, [C], [ans("confirm", basis="listen", superseded=True)], 48000, {})["state"] == "condition_match"


def test_aggregate_order():  # 표: identity > human_confirmed > hold > needs_human > unsearched(판정 전 후보) > not_found > search_incomplete
    assert aggregate([v("identity"), v("human_confirmed")], [], DONE) == "identity"
    assert aggregate([v("condition_match")], [ans("unknown")], DONE) == "hold"
    assert aggregate([v("condition_match")], [], DONE) == "needs_human"
    assert aggregate([v("rejected"), v(None)], [], DONE) == "unsearched"


def test_not_found_needs_all_done():
    assert aggregate([v("rejected")], [], {"F1": "done", "F2": "done"}) == "not_found"
    assert aggregate([], [], {"F1": "done", "F2": "access_error"}) == "search_incomplete"
    assert aggregate([], [], {"F1": "done", "F2": "not_yet"}) == "unsearched"
