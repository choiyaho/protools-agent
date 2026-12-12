"""Streamlit 화면 (PLAN Task 16). 저장소 루트에서 `streamlit run app.py --server.address localhost`로 연다.

파일을 쓰지 않는다: 복사는 approve → execute_plan, 되돌리기는 undo_copies, 기록은 trace·render_report가 한다.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import streamlit as st

from adapters import read_snapshot
from adapters.audiofile import preview_bytes
from adapters.fake import relinked_snapshot
from adapters.ptsl import read_via_ptsl
from agent.llm import RealLLM
from agent.loop import resume, start_run, step_until_pause
from agent.report import _STATUS, _checks_off, final_status, render_report
from safety.execute import approve, execute_plan, undo_copies
from safety.writeguard import backup_dir, recovery_dir, run_dir

MANUAL, NONE, UNKNOWN = "직접 입력", "모두 아니다", "모름"
BASIS = {"listen": "미리듣기로 테이크 확인", "memory": "녹음 날짜·테이크 기억",
         "unique_id": "재연결 창에서 Unique ID 일치 확인"}
WARNINGS = {"W1": "다른 프로젝트 폴더", "W2": "세션 설정과 포맷이 다름", "W3": "이름이 조금 다름",
            "W4": "같은 조건의 후보가 여럿", "W5": "원래 길이·포맷을 모름", "W6": "검색을 다 하지 못함",
            "W7": "가장 긴 클립보다 짧음"}
ss = st.session_state


def md(text) -> str:
    """파일 이름·오류·모델의 글이 마크다운으로 해석되지 않게 한 줄로 만들고 기호를 막는다."""
    return re.sub(r"([!-/:-@\[-`{-~])", r"\\\1", " ".join(str(text).splitlines()))


def plain(text: str) -> None:
    """경로를 자르지 않고 글자 그대로 보여 준다."""
    st.code(text, language=None, wrap_lines=True)


def fresh(tag: tuple, **values) -> None:
    """tag가 바뀌면(새 질문·새 실행) 같은 key를 쓰는 위젯의 앞 답을 비운다."""
    if ss.get("fresh") != tag:
        ss["fresh"] = tag
        for k, v in values.items():
            ss[k] = v


# ---------------------------------------------------------------- 1. 시작

def start_screen() -> None:
    st.title("Pro Tools 누락 미디어 진단·복구 준비")
    st.info("증상과 답의 메모, 파일·폴더·트랙 이름이 Google Gemini로 전송된다. 오디오 파일은 보내지 않는다.")
    demos = {p.parent.name: p for p in sorted(Path("demo/out").glob("*/run_config.json"))}
    demo = st.selectbox("데모 사례", [MANUAL, *demos], key="demo")
    errors, config = [], {}
    if demo == MANUAL:
        config, errors = manual_inputs()
    else:
        try:
            config = json.loads(demos[demo].read_text(encoding="utf-8"))
            st.text(f"증상: {config['symptom']}")
            plain("\n".join([config["session_path"], *(f"{f['id']}  {f['path']}" for f in config["allowed_folders"])]))
        except (OSError, ValueError, KeyError, TypeError) as e:
            errors = [f"데모 설정을 읽지 못함: {type(e).__name__}: {e}"]
    cols = st.columns(3)
    config["limits"] = {
        "tool_calls": cols[0].number_input("도구 호출 한도", 1, value=40, key="limit_tool_calls"),
        "questions": cols[1].number_input("질문 한도", 0, value=5, key="limit_questions"),
        "seconds": cols[2].number_input("시간 한도(초)", 1, value=600, key="limit_seconds")}
    if not st.button("시작", key="start", type="primary"):
        return
    if not errors:
        try:
            llm = RealLLM.from_env()
        except Exception as e:  # noqa: BLE001 — 키가 없거나 SDK 오류: 이유를 보여 주고 시작하지 않는다
            errors = [f"LLM을 준비하지 못함: {e}"]
    if errors:
        for e in errors:
            st.error(md(e))
        return
    ss["llm"], ss["run"] = llm, start_run(config, Path("runs"))
    for k in ("notice", "relink_error", "undone"):
        ss.pop(k, None)
    st.rerun()


def manual_inputs() -> tuple[dict, list[str]]:
    symptom = st.text_area("증상", key="symptom", placeholder="외장하드를 바꾸고 열었더니 하이햇이 안 나와요")
    session = st.text_input("세션 파일 경로 (.ptx)", key="session_path").strip()
    mode = st.radio("입력 방식", ["ptsl", "text"], key="input_mode", horizontal=True, format_func={
        "ptsl": "Pro Tools에서 읽기 (PTSL)", "text": "Session Info 텍스트"}.get)
    text_path = None
    if mode == "ptsl":
        st.info("먼저 Pro Tools에서 세션을 연다. Missing Files 창에서 Skip All을 고른 뒤 시작한다 "
                "(기본 선택인 Automatically Find & Relink를 누르지 않는다).")
    else:
        st.info("Session Info는 UTF-8 형식, 시간 단위 Samples로 내보낸다. TextEdit 형식은 한글 파일 이름이 깨진다.")
        text_path = st.text_input("Session Info 텍스트 경로", key="session_text_path").strip()
    lines = st.text_area("검색을 허용할 폴더 (한 줄에 하나)", key="folders").splitlines()
    folders = [full(x) for x in lines if x.strip()]
    for f in folders:
        if not Path(f).is_dir():
            st.warning(f"지금 없는 폴더: {md(f)} (나중에 연결할 드라이브면 그대로 둔다)")

    errors = []
    if not symptom.strip():
        errors.append("증상이 비어 있다")
    if Path(session).suffix.lower() != ".ptx":
        errors.append("세션 경로가 .ptx 파일이 아니다")
    if not session or not Path(full(session)).is_file():
        errors.append(f"세션 파일이 없다: {session}")
    if not folders:
        errors.append("검색을 허용할 폴더가 비어 있다")
    if mode == "text" and not (text_path and Path(full(text_path)).is_file()):
        errors.append(f"Session Info 텍스트 파일이 없다: {text_path}")
    return {"symptom": symptom, "session_path": full(session), "input_mode": mode,
            "session_text_path": full(text_path) if text_path else None,
            "allowed_folders": [{"id": f"F{n}", "path": f} for n, f in enumerate(folders, 1)],
            "check_mode": "A"}, errors


def full(path: str) -> str:
    return str(Path(path.strip()).expanduser().absolute())


# ---------------------------------------------------------------- 2. 진행 기록

def progress(state) -> None:
    rows = []
    try:
        lines = (run_dir(state.wctx) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError as e:
        lines = []
        st.error(md(f"실행 기록을 읽지 못함: {e}"))
    for d in map(json.loads, lines):
        if d["kind"] == "tool_call":
            rows.append({"행동": d["tool"], "이유": d["reason"], "내용": json.dumps(d["args"], ensure_ascii=False),
                         "오류": ""})
        elif d["kind"] == "tool_result" and rows:
            rows[-1]["오류"] = str(d["result"].get("error") or "")
        elif d["kind"] in ("human", "gate", "limit", "error"):
            rest = {k: v for k, v in d.items() if k not in ("t", "run_id", "step", "kind")}
            rows.append({"행동": f"[{d['kind']}]", "이유": "", "내용": json.dumps(rest, ensure_ascii=False), "오류": ""})
    with st.expander(f"진행 기록 ({len(rows)}줄)", expanded=True):
        if state.snapshot:
            st.caption("꺼진 검사: " + (md(", ".join(_checks_off(state.snapshot))) or "없음"))
        st.table([{k: md(v) for k, v in r.items()} for r in rows])  # 긴 이유도 잘리지 않고 줄이 바뀐다


# ---------------------------------------------------------------- 3. 질문

def question_card(state) -> None:
    q = state.pending
    fresh((state.wctx.run_id, q["question_id"]), choice=None, basis=None, note="")
    item = next((m for m in state.snapshot["missing"] if m["item_id"] == q["item_id"]), {})
    st.markdown(f"## 빠진 파일 {md(item.get('name'))}")
    st.markdown(f"#### {md(q['question'])}")
    st.caption(f"트랙 {md(item.get('track') or '모름')}")
    cands = []
    if q["kind"] == "confirm_candidate":
        cands = [state.registry.get(c) for c in dict.fromkeys(q["listen"])]
        for i in range(0, len(cands), 2):  # 둘씩 나란히: 번갈아 들으며 비교한다
            for col, c in zip(st.columns(min(len(cands), 2), gap="large"), cands[i:i + 2]):
                with col:
                    candidate(c)
        labels = [*(c["path"] for c in cands), NONE, UNKNOWN]
    elif q["kind"] == "connect_drive":
        labels = ["연결했다", "연결할 수 없다"]
    else:
        labels = [*(o for o in q["options"] if o.strip() != UNKNOWN), UNKNOWN]
    # 값은 순서다: 같은 글의 선택지가 있어도 섞이지 않고, 답에는 원래 글과 후보 ID를 쓴다
    n = st.radio("답", range(len(labels)), index=None, key="choice", format_func=lambda i: md(labels[i]))
    picked = cands[n] if n is not None and n < len(cands) else None
    basis, note = None, ""
    if picked:
        basis = st.radio("근거", list(BASIS), index=None, key="basis", format_func=BASIS.get)
    if picked or (q["kind"] == "other" and n is not None and labels[n] != UNKNOWN):
        note = st.text_input("메모 (선택)", key="note")
    ready = n is not None and (picked is None or basis is not None)
    if not (st.button("답 보내기", key="answer", type="primary", disabled=not ready, width="stretch") and ready):
        return
    if picked:
        answer = {"answers": [{"candidate_id": picked["candidate_id"], "verdict": "confirm", "basis": basis,
                               "note": note}]}
    elif q["kind"] == "confirm_candidate" and labels[n] == NONE:
        answer = {"answers": [{"candidate_id": c["candidate_id"], "verdict": "deny", "basis": None} for c in cands]}
    elif q["kind"] == "connect_drive" and n == 0:
        answer = {"connected": True}
    elif q["kind"] == "other" and labels[n] != UNKNOWN:
        answer = {"choice": labels[n], "note": note}
    else:
        answer = {"unknown": True}
    resume(state, {"type": "answer", "answer": answer})
    st.rerun()


def candidate(c: dict) -> None:
    f = c["facts"]
    st.markdown(f"#### {md(c['folder_id'] + '/' + c['rel'])}")  # 후보끼리 다른 부분. 절대 경로는 아래 선택지에 있다
    length = f"{f['samples'] / f['sample_rate']:.1f}초" if f.get("samples") and f.get("sample_rate") else "길이 모름"
    warned = ", ".join(WARNINGS.get(w, w) for w in (c["verdict"] or {}).get("warnings", []))
    if audio := preview_bytes(c["path"]):
        st.audio(audio, format="audio/wav")
    else:
        st.warning("미리듣기 불가")
    modified = str(f.get("mtime") or "모름")[:16].replace("T", " ")
    st.text(f"수정일 {modified}\n{length} · {f.get('sample_rate')}Hz · {f.get('bit_depth')}bit"
            + (f"\n주의: {warned}" if warned else ""))


# ---------------------------------------------------------------- 4. 계획

def plan_card(state) -> None:
    plan = state.plan
    names = {m["item_id"]: m["name"] for m in state.snapshot["missing"]}
    st.markdown(f"## 파일 {len(plan['items'])}개를 복사할까요?")
    st.caption(f"복사 계획 {plan['plan_id']}")
    for i in plan["items"]:
        basis = (state.registry.get(i["candidate_id"])["verdict"] or {}).get("basis")
        why = BASIS.get(basis["type"], basis["type"]) + (f" ({basis['note']})" if basis["note"] else "") \
            if basis else "파일 ID 일치"
        st.markdown(f"#### {md(i['name'])}")
        for col, label, path in zip(st.columns(2, gap="large"), ("원본", "복사할 곳"), (i["source"], i["dest"])):
            with col:
                st.text(label)
                plain(path)
        st.text(f"근거: {why}\n항목 {i['item_id']} · 해시 {(i['sha256'] or '')[:8]}")
    if plan["excluded"]:
        st.text("뺀 항목\n" + "\n".join(f"- {e['item_id']}  {names.get(e['item_id'])}: {e['reason']}"
                                     for e in plan["excluded"]))
    no = st
    if state.execution is not None:
        st.warning("이 실행은 이미 계획을 실행했다. 새 실행을 시작하세요 (브라우저를 새로 고침).")
    else:
        st.text("승인하면 세션 파일을 먼저 백업하고, 원본은 그대로 둔 채 복사만 한다.")
        yes, no = st.columns([3, 1])
        if yes.button("승인", key="approve", type="primary", width="stretch"):
            if gate(state, "approve", approve(state, True))["ok"]:
                gate(state, "execute", execute_plan(state))
                if state.status != "waiting_relink":  # 복사한 것이 없다: 이유를 에이전트에 알리고 마무리한다
                    resume(state, {"type": "plan_outcome"})
            st.rerun()
    if no.button("거절", key="reject", width="stretch"):
        if gate(state, "reject", approve(state, False))["ok"]:
            resume(state, {"type": "plan_outcome"})
        st.rerun()


def gate(state, event: str, result: dict) -> dict:
    """사람이 누른 앱 단계를 trace에 남긴다. 실패하면 이유를 다음 화면에 보인다."""
    state.trace.log("gate", event=event, **result)
    ss["notice"] = None if result.get("ok", True) else f"{event} 실패: {result['reason']}"
    return result


# ---------------------------------------------------------------- 5. 실행 결과, 재연결, 되돌리기

def result_card(state) -> None:
    run = state.execution
    names = {m["item_id"]: m["name"] for m in state.snapshot["missing"]}
    st.subheader("실행 결과")
    st.text("\n".join(f"{i}  {names.get(i)}: {'복사함' if r['result'] == 'copied' else r['result'] + ' — ' + r['reason']}"
                      for i, r in run["items"].items()))
    if not run["copied"]:
        return
    if state.status == "waiting_relink" and not (ss.get("undone") or {}).get("trashed"):
        relink_card(state)
    undo_card(state)


def relink_card(state) -> None:
    fake = state.config["input_mode"] == "fake"
    fresh((state.wctx.run_id, "relink"), kept_default=None, new_text_path="")
    st.subheader("재연결 안내")
    st.text("Pro Tools의 재연결 창에서 아래 폴더를 검색 위치로 고르고, 검색 조건은 기본값(이름 + 파일 ID)을 그대로 둔다.\n"
            "Missing Files 창이 뜨면 Skip All을 고른다.")
    plain(str(recovery_dir(state.wctx)))
    if fake:
        st.info("데모: 재연결을 흉내 냄 (실제 Pro Tools에 연결하지 않는다)")
    kept = st.radio("기본 조건을 유지했나요?", ["예", "아니오"], index=None, key="kept_default", horizontal=True)
    new_text = ""
    if error := ss.get("relink_error"):
        st.error(md(f"세션을 다시 읽지 못함: {error}"))
        st.caption("Pro Tools를 확인하고 다시 누르거나, 새로 내보낸 Session Info 경로를 넣는다. "
                   "텍스트에는 내보낸 시각이 없어 결과는 \"확인 불가\"가 된다.")
        new_text = st.text_input("새 Session Info 텍스트 경로", key="new_text_path").strip()
    if not (st.button("재연결했어요", key="relinked", type="primary", disabled=kept is None) and kept):
        return
    with st.spinner("세션을 다시 읽는 중"):
        snap = relinked_snapshot(state) if fake else read_via_ptsl(state.config["session_path"])
        if "error" in snap and new_text:
            snap = read_snapshot({**state.config, "input_mode": "text", "session_text_path": full(new_text)})
    if "error" in snap:
        state.trace.log("error", event="relink_read", error=snap["error"], detail=snap.get("detail"))
        ss["relink_error"] = f"{snap['error']} — {snap.get('detail')}"
    else:
        ss["relink_error"] = None
        resume(state, {"type": "relinked", "kept_default": kept == "예", "snapshot": snap})
    st.rerun()


def undo_card(state) -> None:
    st.subheader("되돌리기")
    st.text("파일: 이 실행이 만든 복사본을 휴지통으로 옮긴다. 원본은 그대로다.")
    st.warning("Pro Tools가 이 복사본을 쓰고 있으면 다시 빠진다.")
    if undone := ss.get("undone"):
        st.text(f"휴지통으로 옮김: {', '.join(undone['trashed']) or '없음'}\n"
                f"옮기지 못함 (없거나 내용이 바뀜): {', '.join(undone['skipped']) or '없음'}")
    if not (undone or {}).get("trashed") and st.button("복사본 되돌리기", key="undo"):
        ss["undone"] = gate(state, "undo", undo_copies(state))
        st.rerun()
    st.text("세션 연결: 앱이 되돌리지 않는다. 아래의 백업한 .ptx를 Pro Tools에서 직접 연다.")
    plain(str(backup_dir(state.wctx) / Path(state.plan["session"]["path"]).name))


# ---------------------------------------------------------------- 화면 순서

def run_screen(state) -> None:
    st.title(_STATUS.get(final_status(state), "진행 중"))
    st.caption(f"Pro Tools 누락 미디어 진단·복구 준비 · 실행 {state.wctx.run_id}")
    if state.status == "running":
        with st.spinner("에이전트가 진행 중"):
            step_until_pause(state, ss["llm"])
        st.rerun()  # 도는 동안 한 번 더 누른 버튼이 다음 질문이나 계획에 쓰이지 않게 새로 그린다
    if notice := ss.get("notice"):
        st.error(md(notice))
    if card := {"waiting_human": question_card, "waiting_approval": plan_card}.get(state.status):
        with st.container(border=True):  # 사람이 정할 것이 맨 위에 온다 (12/13 학생 결정)
            card(state)
    progress(state)
    if state.execution is not None:
        result_card(state)
    st.divider()
    st.markdown(render_report(state))


st.set_page_config(page_title="Pro Tools 누락 미디어", layout="wide")
# Streamlit은 실행 중에 또 누르면 앞 스크립트가 끝나기 전에 새 스크립트를 함께 돌린다.
# 한 번에 하나만 돌게 해서 승인·실행·루프가 겹치지 않게 한다. 기다린 쪽은 바뀐 상태를 보고 그린다
with ss.setdefault("lock", threading.Lock()):
    if "run" in ss:
        run_screen(ss["run"])
    else:
        start_screen()
