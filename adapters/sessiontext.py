"""Session Info 텍스트 → SessionSnapshot (PLAN Task 10, DESIGN 2.2·3절, SPEC F2).

형식은 tests/data/session_info_sample.txt. PTSL이 내보내는 텍스트도 같은 형식이라 ptsl.py가 함께 쓴다.
"""
from __future__ import annotations

import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

_HEADING = re.compile(r"[A-Z](?: {1,2}[A-Z-]){5,}")  # 예: "T R A C K  L I S T I N G"
_HFS_TO_POSIX = str.maketrans(":/", "/:")  # HFS는 ":"가 구분자이고, 이름 속 "/"는 POSIX에서 ":"다
_ONLINE, _OFFLINE = "ONLINEFILESINSESSION", "OFFLINEFILESINSESSION"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def same(a: str, b: str) -> bool:
    return nfc(a).casefold() == nfc(b).casefold()


def kst_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone(timedelta(hours=9))).isoformat(timespec="seconds")


def sections(text: str) -> dict[str, list[list[str]]]:
    """절 제목(공백 뺌) → 탭으로 나눈 줄 목록 (NFC). 첫 제목 앞의 머리말은 ""."""
    rows: list[list[str]] = []
    out = {"": rows}
    for line in nfc(text).splitlines():
        if _HEADING.fullmatch(line.strip()):
            rows = out.setdefault("".join(line.split()), [])
        elif "\t" in line:
            rows.append([c.strip() for c in line.split("\t")])
    return out


def clip_use(sec: dict) -> dict[str, dict]:
    """소스 파일 이름 → {"track": 처음 쓰인 트랙, "samples": 가장 긴 클립의 샘플 수}."""
    sources = defaultdict(set)
    for title in ("ONLINECLIPSINSESSION", "OFFLINECLIPSINSESSION"):
        for clip, source, *_ in sec.get(title, []):
            sources[clip].add(source)
    use: dict[str, dict] = {}
    track = None
    for row in sec.get("TRACKLISTING", []):
        if row[0] == "TRACK NAME:":
            track = row[1] or None
        elif row[0].isdigit() and len(row) >= 6 and len(sources[row[2]]) == 1:  # 클립 이름이 파일 하나만 가리킬 때
            source, = sources[row[2]]
            u = use.setdefault(source, {"track": track, "samples": None})
            if row[5].isdigit():  # Samples 단위가 아니면(Bars|Beats 등) 모름으로 둔다
                u["samples"] = max(u["samples"] or 0, int(row[5]))
    return use


def snapshot(source: str, session_path: str, name: str | None, rate: int | None, offline: list[dict],
             online: list[dict], use: dict[str, dict], read_at: str | None, unavailable: list[str]) -> dict:
    """SessionSnapshot. offline·online은 {"name", "path", "file_id"(있으면)} 목록이고 이미 NFC다."""
    session_path = nfc(session_path)
    offline = list({f["path"]: f for f in offline}.values())  # SPEC F4: 항목 = (이름, 원래 경로)
    count = Counter(f["name"] for f in offline + online)

    def used(f: dict, key: str):
        # 클립 목록에는 파일 이름만 있다. 같은 이름이 둘이면 어느 파일의 클립인지 모른다
        return use.get(f["name"], {}).get(key) if count[f["name"]] == 1 else None

    missing = [{"item_id": f"M{n:03d}", "name": f["name"], "original_path": f["path"],
                "expected": {"samples": None, "sample_rate": None, "bit_depth": None, "channels": None,
                             "file_id": f.get("file_id")},
                "track": used(f, "track"), "clip_max_samples": used(f, "samples"), "source_ranges": None}
               for n, f in enumerate(offline, 1)]
    return {
        "source": source,
        "read_at": read_at,
        "session": {"name": name, "path": session_path, "folder": os.path.dirname(session_path),
                    "sample_rate": rate, "ptx_sha256": None, "ptx_mtime": None},  # ptx_*는 read_snapshot이 채운다
        "missing": missing,
        "online": [{"name": f["name"], "path": f["path"], "track": used(f, "track"),
                    "file_id": f.get("file_id")} for f in online],
        "unavailable": [*unavailable, "expected.samples", "expected.sample_rate", "expected.bit_depth",
                        "expected.channels", "source_ranges", *(["session.sample_rate"] if rate is None else []),
                        *(k for k in ("track", "clip_max_samples") if any(m[k] is None for m in missing))],
    }


def _posix(location: str, name: str) -> str:
    """HFS 폴더(`Macintosh HD:Users:…:`) + 이름 → POSIX 경로. 시동 디스크는 "/", 그 밖은 /Volumes/<볼륨>."""
    vol, _, rest = location.translate(_HFS_TO_POSIX).partition("/")
    boot = vol == "Macintosh HD" or os.path.realpath(f"/Volumes/{vol}") == "/"
    return os.path.join("/" if boot else f"/Volumes/{vol}", rest, name)


def parse_session_text(text: str, session_path: str) -> dict:
    sec = sections(text)
    if not sec.keys() & {_ONLINE, _OFFLINE}:  # 빠진 파일 0개로 잘못 읽지 않는다
        return {"error": "read_failed", "detail": "Session Info 텍스트에 파일 목록이 없다. File List를 넣어 다시 내보낸다"}
    online, offline = ([{"name": name, "path": _posix(loc, name)}
                        for name, loc, *_ in sec.get(t, []) if name != "Filename"] for t in (_ONLINE, _OFFLINE))
    broken = [f["name"] for f in online + offline if "___" in f["name"]]
    if broken and text.isascii():  # TextEdit 형식은 한글을 _로 바꾼다 (SPIKE 6단계)
        return {"error": "read_failed", "detail": f"이름이 _로 깨졌다({broken[0]}). UTF-8 형식으로 다시 내보낸다"}
    head = {row[0]: row[1] for row in sec[""]}
    rate = re.match(r"\d+", head.get("SAMPLE RATE:", ""))
    return snapshot("text", session_path, head.get("SESSION NAME:"), int(rate[0]) if rate else None,
                    offline, online, clip_use(sec), None, ["read_at", "expected.file_id"])
