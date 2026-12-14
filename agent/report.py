"""최종 상태와 report.md (PLAN Task 15, DESIGN 8.2절, SPEC F11). 루프가 멈출 때마다 다시 쓴다.

숫자는 모델의 말이 아니라 state에서 센다. 어떤 상태에서 멈춰도 예외를 내지 않아야 한다.
"""
from __future__ import annotations

import re
from collections import Counter

from safety import checks
from safety.execute import restored_path
from safety.writeguard import recovery_dir, safe_write_run_file
from tools.plan import CONFIRMED

_STATUS = {"done": "완료", "hold": "판정 보류", "search_incomplete": "검색 미완료", "not_found": "못 찾음",
           "out_of_scope": "지원 범위 밖", "limit": "한도 도달", "connect_failed": "연결 실패",
           "backup_failed": "백업 실패", "partially_failed": "부분 복사 실패", "rejected": "계획 거절",
           "invalidated": "승인 뒤 세션이 바뀜", "link_unconfirmed": "연결 미확인", "error": "오류", "waiting_human": "질문 대기",
           "waiting_approval": "승인 대기", "waiting_relink": "재연결 대기"}
_LINK = {"planned": "계획대로 연결", "other_file": "다른 파일에 연결", "still_missing": "여전히 누락",
         "unverifiable": "확인 불가"}
_BASIS = {"listen": "미리듣기로 확인", "memory": "녹음 날짜·테이크 기억", "unique_id": "재연결 창의 Unique ID 일치"}
_B1 = {"expected.samples", "expected.sample_rate", "expected.bit_depth", "expected.channels"}


def final_status(state) -> str:
    plan, status = (state.plan or {}).get("status"), state.status
    if plan in ("backup_failed", "invalidated"):
        return plan
    if status not in ("waiting_approval", "finished"):
        return status
    if status == "finished":
        if (state.report or {}).get("out_of_scope"):
            return "out_of_scope"
        if state.snapshot is None:
            return "connect_failed"
    if plan in ("partially_failed", "rejected"):
        return plan
    if status == "waiting_approval":
        return status
    states = {i["state"] for i in state.items.values()}
    if "search_incomplete" in states:
        return "search_incomplete"
    if states & {"hold", "needs_human", "unsearched"}:
        return "hold"
    if "not_found" in states:
        return "not_found"
    # 복사했으면 모든 항목이 계획대로 연결됐을 때만 완료다 (12/13 학생 결정)
    if plan == "executed" and not (state.links and all(i["result"] == "planned" for i in state.links["items"])):
        return "link_unconfirmed"
    return "done"


def _text(value) -> str:
    """파일 이름과 모델의 글이 표나 서식을 깨지 않게 한 줄로 만들고 마크다운 기호를 막는다."""
    return re.sub(r"([\\`*\[\]<|])", r"\\\1", " ".join(str(value).splitlines()))


def _table(head: tuple, rows) -> list[str]:
    return ["| " + " | ".join(str(c) for c in r) + " |" for r in (head, ["---"] * len(head), *rows)]


def _checks_off(snap: dict) -> list[str]:
    off = [f"{c} ({r['unavailable_reason']})" for c in ("C1", "C2", "C3", "C4")
           if (r := checks.run(c, snap, {}))["result"] == "unavailable"]
    if _B1 <= set(snap["unavailable"]):
        off.append("B1 (원래 길이·포맷 모름)")
    if "source_ranges" in snap["unavailable"]:
        off.append("B2 (소스 오프셋 모름)")
    return off


def _head(state) -> list[str]:
    snap, limits, used = state.snapshot, state.config.get("limits") or {}, state.counters
    end = final_status(state)
    if snap:
        session = f"{snap['session']['name']} ({snap['session']['path']})"
        off = ", ".join(_checks_off(snap)) or "없음"
        lacking = ", ".join(snap["unavailable"]) or "없음"
    else:
        session, off, lacking = f"{state.config['session_path']} (읽지 못함)", "모름", "모름"
    return [f"# 실행 리포트 {state.wctx.run_id}", "",
            f"- 최종 상태: {_STATUS.get(end, end)} ({end})",
            f"- 세션: {_text(session)}",
            f"- 입력 방식: {_text(state.config.get('input_mode'))}",
            f"- 꺼진 검사: {_text(off)}",
            f"- 얻지 못한 정보: {_text(lacking)}",
            f"- 한도 도달: {'예' if state.status == 'limit' else '아니오'} (도구 호출 {used['tool_calls']}"
            f"/{limits.get('tool_calls', 40)}, 질문 {used['questions']}/{limits.get('questions', 5)})"]


def _diagnosis(state) -> list[str]:
    r = state.report
    if r is None:
        return ["## 진단", "", "아직 결론이 없다 (finish 전에 멈춤)."]
    return ["## 진단", "",
            f"- 확인한 사실: {', '.join(r['facts']) or '없음'}",
            f"- 의심 원인: {', '.join(r['suspects']) or '없음'}",
            f"- 미확인: {_text(' / '.join(r['unknown'])) or '없음'}",
            f"- 범위 밖: {'예' if r['out_of_scope'] else '아니오'}",
            f"- 에이전트의 설명 (숫자는 아래 표가 맞다): {_text(r['summary'])}"]


def _item_row(state, item_id: str, name: str) -> list[str]:
    item = state.items[item_id]
    ok = next((c for c in state.registry.all(item_id) if c["verdict"] and c["verdict"]["state"] in CONFIRMED), None)
    basis, cand = "-", f"{item['candidate_count']}개"
    if ok:
        b = ok["verdict"]["basis"]
        basis = " — ".join(filter(None, (_BASIS.get(b["type"], b["type"]), b["note"]))) if b else "file_id 일치"
        cand += f" 중 {ok['folder_id']}/{ok['rel']}"
    run = ((state.execution or {}).get("items") or {}).get(item_id)
    copied = "-" if run is None else "복사함" if run["result"] == "copied" else f"{run['result']}: {run['reason']}"
    return [item_id, *map(_text, (name, item["state"], basis, cand, ", ".join(item["warnings"]) or "-", copied))]


def render_report(state) -> str:
    names = {m["item_id"]: m["name"] for m in (state.snapshot or {}).get("missing", [])}
    parts = [_head(state), _diagnosis(state)]
    if state.items:
        parts.append(["## 빠진 항목", "", *_table(("ID", "이름", "상태", "근거", "후보", "경고", "복사"),
                                              (_item_row(state, i, names.get(i, "")) for i in state.items))])
        counts = Counter(i["state"] for i in state.items.values())
        parts.append(["## 상태별 개수", "", *_table(("상태", "개수"), sorted(counts.items()))])
    if (state.execution or {}).get("copied"):  # 백업이 실패했으면 복사본이 없어 안내하지 않는다 (SPEC F11)
        parts.append(["## 재연결 안내", "",
                      f"- 검색 위치: {_text(recovery_dir(state.wctx))}",
                      "- 검색 조건: 기본값(이름 + 파일 ID)을 그대로 둔다"])
    if state.restore:
        rows = ((i, _text(names.get(i, "")), r["result"], _text(r["reason"]), _text(restored_path(state, i) or "-"))
                for i, r in state.restore["items"].items())
        parts.append(["## 원래 자리 복원", "", *_table(("ID", "이름", "결과", "이유", "넣은 자리"), rows)])
    if state.links:
        rows = ((i["item_id"], _text(names.get(i["item_id"], "")), _LINK[i["result"]], _text(i["reason"]))
                for i in state.links["items"])
        kept = ["", "Pro Tools ID 조건으로 연결됨"] if state.links["pro_tools_id_condition"] else []
        parts.append(["## 연결 확인 결과", "", *_table(("ID", "이름", "결과", "이유"), rows), *kept, "",
                      "\"계획대로 연결\"은 계획한 복사본에 연결됐다는 뜻이고, 원본이라는 증명은 아니다."])
    md = "\n\n".join("\n".join(p) for p in parts) + "\n"
    w = safe_write_run_file("report.md", md, state.wctx)
    if not w["ok"] and state.trace:
        state.trace.log("error", detail=f"report.md를 쓰지 못함: {w['reason']}")
    return md
