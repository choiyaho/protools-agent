"""진단 검사 C1–C4 (SPEC 4절, DESIGN 5.1, PLAN Task 5).

SessionSnapshot과 파일 헤더(online_facts)만 보는 순수 함수다. 디스크를 읽지 않는다.
사용 중 파일 = snapshot["online"]의 경로 ∪ online_facts의 키 (PLAN Task 5, 12/08 결정).
"""
from __future__ import annotations

import unicodedata
from pathlib import PurePath

C4_RECOMMENDATION = "세션 폴더 밖 파일이다. 세션 폴더의 Audio Files로 복사해 두기를 권한다 (원본은 그대로 둔다)."


def _nfc(p: str) -> str:
    return unicodedata.normalize("NFC", p)  # Pro Tools 경로는 NFD로 온다 (SPIKE)


def _used_paths(snapshot: dict, online_facts: dict) -> list[str]:
    paths = [f["path"] for f in snapshot.get("online") or [] if f.get("path")]
    return paths + [p for p in online_facts if p not in paths]


def _inside(path: str, folder: str) -> bool:
    return PurePath(_nfc(path)).is_relative_to(PurePath(_nfc(folder)))


def _result(check_id, result, findings=(), reason=None) -> dict:
    return {"check": check_id, "result": result, "findings": list(findings),
            "unavailable_reason": reason}


def _c1(snapshot, _facts):
    findings = [{"item_id": m.get("item_id"), "name": m.get("name"),
                 "original_path": m.get("original_path")}
                for m in snapshot.get("missing") or []]
    return _result("C1", "fact" if findings else "none", findings)


def _c2(snapshot, facts):
    folder = (snapshot.get("session") or {}).get("folder")
    findings = []
    for p in _used_paths(snapshot, facts):
        if folder and not _inside(p, folder):
            findings.append({"kind": "external", "path": p})
        others = (facts.get(p) or {}).get("neighbor_ptx") or []
        if others:
            findings.append({"kind": "other_project", "path": p, "neighbor_ptx": list(others)})
    return _result("C2", "suspect" if findings else "none", findings)


def _c3(snapshot, facts):
    rate = (snapshot.get("session") or {}).get("sample_rate")
    if not rate:
        return _result("C3", "unavailable", reason="세션 샘플레이트 없음")
    findings, mismatch = [], False
    for p in _used_paths(snapshot, facts):
        h = facts.get(p)
        if h is None:
            continue  # 헤더를 읽지 않은 파일은 판단하지 않는다
        if "error" in h:
            findings.append({"kind": "unreadable", "path": p, "detail": h.get("detail")})
        elif h.get("sample_rate") and h["sample_rate"] != rate:
            mismatch = True
            findings.append({"kind": "rate_mismatch", "path": p,
                             "session_rate": rate, "file_rate": h["sample_rate"]})
    return _result("C3", "suspect" if mismatch else "none", findings)


def _c4(snapshot, facts):
    folder = (snapshot.get("session") or {}).get("folder")
    if not folder:
        return _result("C4", "unavailable", reason="세션 폴더 없음")
    findings = [{"path": p, "recommendation": C4_RECOMMENDATION}
                for p in _used_paths(snapshot, facts) if not _inside(p, folder)]
    return _result("C4", "fact" if findings else "none", findings)


_CHECKS = {"C1": _c1, "C2": _c2, "C3": _c3, "C4": _c4}


def run(check_id: str, snapshot: dict, online_facts: dict[str, dict]) -> dict:
    fn = _CHECKS.get(check_id)
    if fn is None:
        return _result(check_id, "unavailable", reason=f"알 수 없는 검사: {check_id}")
    return fn(snapshot, online_facts or {})
