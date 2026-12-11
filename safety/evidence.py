"""증거 판정 (DESIGN 5.2 후보 판정, 5.3 항목 상태 집계). 순수 함수, 입력을 고치지 않는다."""

_FORMAT = ("sample_rate", "bit_depth", "channels")
_SIGNATURE = ("samples",) + _FORMAT


def _verdict(state, blocked=None, warnings=(), basis=None) -> dict:
    return {"blocked": blocked, "warnings": list(warnings), "state": state, "basis": basis}


def _last_answer(answers: list[dict], item_id: str, candidate_id: str) -> dict | None:
    """(항목, 후보)에 대한 마지막 유효(superseded 아님) 답."""
    hits = [a for a in answers if not a.get("superseded")
            and a.get("item_id") == item_id and a.get("candidate_id") == candidate_id]
    return hits[-1] if hits else None


def judge(item: dict, cand: dict, siblings: list[dict], answers: list[dict],
          session_rate: int | None, folders: dict[str, str]) -> dict:
    exp, f = item["expected"], cand["facts"]
    samples = f.get("samples")

    # 차단 (SPEC F6). 기대값이 없거나 후보 값을 못 읽었으면 그 검사는 끈다
    if exp.get("samples") is not None and samples != exp["samples"]:
        return _verdict("rejected", "B1")
    if any(exp.get(k) is not None and f.get(k) != exp[k] for k in _FORMAT):
        return _verdict("rejected", "B1")
    if samples is not None:
        if item.get("source_ranges"):
            if samples < max(r["end"] for r in item["source_ranges"]):
                return _verdict("rejected", "B2")

    sig = tuple(f.get(k) for k in _SIGNATURE)
    warnings = [w for w, on in (
        ("W1", bool(f.get("neighbor_ptx"))),
        ("W2", session_rate is not None and f.get("sample_rate") != session_rate),
        ("W3", cand.get("match") == "name_variant"),
        ("W4", sum(tuple(s["facts"].get(k) for k in _SIGNATURE) == sig for s in siblings) >= 2),
        ("W5", exp.get("samples") is None),
        ("W6", any(v != "done" for v in folders.values())),
        # 클립보다 짧아도 차단하지 않는다: Elastic Audio로 늘인 클립은 원본 파일보다 길 수 있다
        ("W7", samples is not None and samples < (item.get("clip_max_samples") or 0)),
    ) if on]

    ans = _last_answer(answers, item["item_id"], cand["candidate_id"])
    if ans and ans["verdict"] == "deny":
        return _verdict("rejected", "human", warnings)

    # 승격: 원본 대응 근거(file_id) 또는 근거 있는 사람 확인만
    if exp.get("file_id") is not None and f.get("file_id") == exp["file_id"]:
        return _verdict("identity", warnings=warnings)
    if ans and ans["verdict"] == "confirm" and ans.get("basis"):
        return _verdict("human_confirmed", warnings=warnings, basis=dict(ans["basis"]))
    return _verdict("condition_match", warnings=warnings)


def aggregate(cands: list[dict], answers: list[dict], folders: dict[str, str]) -> str:
    """한 항목의 후보 목록·사람 답(그 항목 것)·폴더 상태로 ItemStatus.state를 정한다."""
    states = {c["verdict"]["state"] if c.get("verdict") else None for c in cands}
    if "identity" in states:
        return "identity"
    if "human_confirmed" in states:
        return "human_confirmed"
    if any(a["verdict"] == "unknown" and not a.get("superseded") for a in answers):
        return "hold"  # "모름"은 항목 단위
    if "condition_match" in states:
        return "needs_human"
    if None in states:
        return "unsearched"  # 판정 전 후보가 남음
    if folders and all(v == "done" for v in folders.values()):
        return "not_found"
    if any(v in ("access_error", "stopped_by_limit") for v in folders.values()):
        return "search_incomplete"
    return "unsearched"
