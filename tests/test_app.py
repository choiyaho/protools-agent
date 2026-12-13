"""PLAN Task 16 테스트: Streamlit 화면 (app.py). AppTest로 버튼을 누르며 데모 세션을 끝까지 돌린다.

Gemini·Pro Tools·휴지통은 가짜다. app.py는 실행할 때마다 다시 import하므로 원래 모듈을 바꿔 끼우면 적용된다.
"""
import copy
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import streamlit
import yaml
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Radio

import adapters.ptsl
import safety.writeguard
from agent.llm import FakeLLM, RealLLM
from agent.report import final_status
from conftest import _restore_perms
from demo.make_session import make_session
from eval.baseline import RuleBaselineLLM
from safety.writeguard import run_dir

ROOT = Path(__file__).parents[1]
APP = str(ROOT / "app.py")
SCENARIOS = ROOT / "eval/scenarios"


@pytest.fixture(autouse=True)
def ptsl_calls(tmp_path, monkeypatch):
    """저장소 밖에서 돌리고, LLM은 규칙 기준선으로, 실제 Pro Tools 연결은 실패로 바꾼다."""
    calls = []

    def blocked(*a, **k):
        calls.append(a)
        raise AssertionError("실제 Pro Tools에 연결하려고 했다")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(RealLLM, "from_env", lambda: RuleBaselineLLM())
    for target in ("adapters.ptsl.read_via_ptsl", "adapters.read_via_ptsl", "tools.verify.read_via_ptsl"):
        monkeypatch.setattr(target, blocked)
    yield calls
    _restore_perms(tmp_path / "demo")  # E17의 읽기 전용 폴더를 지울 수 있게


@pytest.fixture(autouse=True)
def trashed(monkeypatch):
    """실제 휴지통에 넣지 않고 경로만 기록한다."""
    calls = []
    monkeypatch.setattr(safety.writeguard, "send2trash", calls.append)
    return calls


@pytest.fixture
def no_last_run():
    """마지막 실행은 st.cache_resource에 있어 같은 프로세스의 다른 테스트로 넘어간다."""
    streamlit.cache_resource.clear()
    yield
    streamlit.cache_resource.clear()


# ---------------------------------------------------------------- 화면 다루기

class _Picked(Radio):
    """보이는 글로 고른 라디오. 구현이 format_func를 쓰든 안 쓰든 브라우저처럼 순서로 고른다."""

    @property
    def index(self):
        return self.__dict__["picked"]


def plain(text: str) -> str:
    """마크다운을 막으려고 붙인 역슬래시를 뺀 글."""
    return text.replace("\\", "")


def pick(at, key: str, label: str) -> None:
    """label이 들어간 선택지(하나여야 한다)를 고르고 화면을 다시 그린다."""
    radio = at.radio(key=key)
    (i,) = [n for n, o in enumerate(radio.options) if label in plain(o)]
    radio.__class__, radio.__dict__["picked"] = _Picked, i
    at.run()


def open_app():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    return at


def click(at, key: str) -> None:
    button = at.button(key=key)
    assert not button.disabled
    button.click().run()
    assert not at.exception


def keys(at) -> set:
    return {b.key for b in at.button}


def texts(at) -> list[str]:
    kinds = ("markdown", "text", "caption", "info", "warning", "error")
    return [str(e.value) for kind in kinds for e in getattr(at, kind)]


def shown(at, words: str) -> bool:
    return any(words in plain(t) for t in texts(at))


def run_of(at):
    return at.session_state["run"]


def demo(eid: str) -> Path:
    spec = yaml.safe_load((SCENARIOS / f"{eid}.yaml").read_text(encoding="utf-8"))
    return make_session(spec, Path("demo/out").resolve())


def start_demo(eid: str):
    """데모 사례를 골라 시작한다."""
    demo(eid)
    at = open_app()
    at.selectbox(key="demo").set_value(eid).run()
    click(at, "start")
    return at


def to_plan(eid: str = "E02"):
    """첫 후보를 미리듣기로 확인해 승인 대기까지."""
    at = start_demo(eid)
    assert run_of(at).status == "waiting_human"
    pick(at, "choice", "HH_01.wav")
    at.radio(key="basis").set_value("listen").run()
    click(at, "answer")
    assert run_of(at).status == "waiting_approval" and "approve" in keys(at)
    return at


def to_relink(eid: str = "E02"):
    at = to_plan(eid)
    click(at, "approve")
    assert run_of(at).status == "waiting_relink"
    return at


def press_relinked(at) -> None:
    pick(at, "kept_default", "예")
    click(at, "relinked")


def copy_of(at) -> Path:
    return Path(run_of(at).plan["items"][0]["dest"])


def source_of(at) -> Path:
    return Path(run_of(at).plan["items"][0]["source"])


def gates(at) -> int:
    lines = (run_dir(run_of(at).wctx) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    return sum(json.loads(line)["kind"] == "gate" for line in lines)


def files_in(folder: Path) -> dict[str, str]:
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file()}


def tool_result(at, n: int) -> dict:
    return json.loads([m for m in run_of(at).messages if m["role"] == "tool"][n]["content"])


# ---------------------------------------------------------------- 테스트 (PLAN Task 16)

def test_loads():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception


def test_no_approve_before_plan():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception and "승인" not in [b.label for b in at.button]


# ---------------------------------------------------------------- 12/13 추가 (학생 결정)

def test_demo_e02(ptsl_calls):
    at = to_relink()
    assert copy_of(at).read_bytes() == source_of(at).read_bytes()
    assert at.button(key="relinked").disabled  # "기본 조건을 유지했나요?"를 고르기 전
    before = shown(at, "데모: 재연결을 흉내 냄")
    press_relinked(at)
    assert final_status(run_of(at)) == "done" and ptsl_calls == []
    assert before or shown(at, "데모: 재연결을 흉내 냄")
    assert shown(at, "실행 리포트")


def test_answer_needs_choice_and_basis():
    at = start_demo("E02")
    radio = at.radio(key="choice")
    assert radio.index is None and at.button(key="answer").disabled
    folder = run_of(at).config["allowed_folders"][1]["path"]
    first = plain(radio.options[0])
    assert len(radio.options) == 3 and folder in first and "SongE02_0612/HH_01.wav" in first
    pick(at, "choice", "HH_01.wav")
    assert at.radio(key="basis").index is None and at.button(key="answer").disabled
    pick(at, "choice", "모두 아니다")
    assert not at.button(key="answer").disabled
    pick(at, "choice", "모름")
    click(at, "answer")
    assert [a["verdict"] for a in run_of(at).answers] == ["unknown"]


def test_answer_is_the_picked_candidate():  # 후보 2개(Take_A = C001, Take_B = C002). 다른 후보가 확정되면 틀린 파일이 복사된다
    at = start_demo("E06")
    pick(at, "choice", "Take_B/HH_01.wav")
    at.radio(key="basis").set_value("memory").run()
    at.get_by_key("note").set_value("둘째 테이크").run()
    click(at, "answer")
    (a,) = run_of(at).answers
    assert (a["candidate_id"], a["verdict"]) == ("C002", "confirm")
    assert (a["basis"]["type"], a["basis"]["note"]) == ("memory", "둘째 테이크")
    assert source_of(at).parts[-2:] == ("Take_B", "HH_01.wav")

    at = start_demo("E06")
    pick(at, "choice", "모두 아니다")
    click(at, "answer")
    assert [(a["candidate_id"], a["verdict"], a["basis"]) for a in run_of(at).answers] == [
        ("C001", "deny", None), ("C002", "deny", None)]


def test_demo_e06(monkeypatch):
    at = start_demo("E06")
    assert len(at.get("audio")) == 2 and not shown(at, "미리듣기 불가")
    with monkeypatch.context() as m:
        m.setattr("adapters.audiofile.preview_bytes", lambda *a, **k: b"")
        at.run()
        assert len(at.get("audio")) == 0 and shown(at, "미리듣기 불가")
    at.run()
    pick(at, "choice", "모름")
    click(at, "answer")
    assert final_status(run_of(at)) == "hold" and "approve" not in keys(at)


def test_demo_e17():
    at = to_plan("E17")
    click(at, "approve")
    assert final_status(run_of(at)) == "backup_failed"
    assert "relinked" not in keys(at) and not shown(at, "재연결 안내") and not copy_of(at).exists()


def test_reject():
    at = to_plan()
    folder = Path(run_of(at).config["session_path"]).parent
    before = files_in(folder)
    click(at, "reject")
    assert final_status(run_of(at)) == "rejected" and files_in(folder) == before
    assert gates(at) >= 1


def test_second_plan():
    at = to_plan()
    run_of(at).execution = {"ok": True, "status": "executed", "copied": 1, "at": "2026-12-13T10:00:00+09:00",
                            "items": {"M001": {"result": "copied", "reason": "ok"}}}
    at.run()
    assert not at.exception and run_of(at).status == "waiting_approval"
    assert "approve" not in keys(at) and "reject" in keys(at) and shown(at, "새 실행을 시작하세요")


def test_relink_reads_ptsl(monkeypatch):
    at = to_relink()
    st, read = run_of(at), []
    st.config["input_mode"] = "ptsl"
    snap = copy.deepcopy(st.snapshot)
    snap["read_at"] = (datetime.now().astimezone() + timedelta(minutes=1)).isoformat(timespec="seconds")
    snap["missing"] = []
    snap["online"].append({"name": "HH_01.wav", "path": str(copy_of(at)), "track": None, "file_id": None})

    def fake_read(session_path, **k):
        read.append(session_path)
        return snap

    monkeypatch.setattr(adapters.ptsl, "read_via_ptsl", fake_read)
    at.run()
    press_relinked(at)
    assert read == [st.config["session_path"]] and run_of(at).relink_snapshot == snap
    assert final_status(run_of(at)) == "done"


def test_relink_fallback(monkeypatch):  # E16: Session Info 텍스트로 시작했고 PTSL을 쓸 수 없다
    at = to_relink("E16")
    read = []

    def broken(session_path, **k):
        read.append(session_path)
        return {"error": "connect_failed", "detail": "Pro Tools가 꺼져 있음"}

    monkeypatch.setattr(adapters.ptsl, "read_via_ptsl", broken)
    press_relinked(at)
    assert shown(at, "connect_failed") or shown(at, "Pro Tools가 꺼져 있음")
    assert run_of(at).status == "waiting_relink" and run_of(at).relink_snapshot is None
    at.text_input(key="new_text_path").set_value(run_of(at).config["session_text_path"]).run()
    press_relinked(at)
    assert len(read) == 2 and run_of(at).relink_snapshot["source"] == "text"
    assert final_status(run_of(at)) == "link_unconfirmed"


def test_undo(trashed):
    at = to_relink()
    original, before = source_of(at).read_bytes(), gates(at)
    assert before >= 1  # 승인·실행
    assert shown(at, "다시 빠진다") and shown(at, ".ptx")  # 파일과 세션 연결은 따로 되돌린다
    click(at, "undo")
    assert trashed == [str(copy_of(at).resolve())] and source_of(at).read_bytes() == original
    assert gates(at) > before


def _fill(at, session_path, folders, mode="ptsl", text_path=None) -> None:
    """"직접 입력"을 채운다."""
    at.get_by_key("input_mode").set_value(mode).run()
    at.get_by_key("symptom").set_value("하이햇이 안 나와요")
    at.get_by_key("session_path").set_value(str(session_path))
    at.get_by_key("folders").set_value("\n".join(map(str, folders)))
    if text_path:
        at.get_by_key("session_text_path").set_value(str(text_path))
    at.run()


def test_start_errors(tmp_path, monkeypatch):
    ptx = tmp_path / "Song.ptx"
    ptx.write_bytes(b"fake")
    wav = tmp_path / "Song.wav"
    wav.write_bytes(b"fake")

    def no_key():
        raise RuntimeError(".env에 LLM_API_KEY가 없다")

    for session, folders, broken, why in ((tmp_path / "none.ptx", [tmp_path], False, "없"),
                                          (wav, [tmp_path], False, ".ptx"), (ptx, [], False, "폴더"),
                                          (ptx, [tmp_path], True, "LLM_API_KEY")):
        with monkeypatch.context() as m:
            if broken:
                m.setattr(RealLLM, "from_env", no_key)
            at = open_app()
            _fill(at, session, folders)
            before = texts(at)
            at.button(key="start").click().run()
            new = [t for t in texts(at) if t not in before]
            assert not at.exception and any(why in plain(t) for t in new), (why, new)
            assert "run" not in at.session_state

    d = demo("E16")  # 지금 없는 폴더는 경고만 하고 시작한다
    at = open_app()
    here, gone = d / "folders/F2", tmp_path / "unplugged"
    _fill(at, d / "session/SongE16/SongE16.ptx", [here, gone], "text", d / "session_info.txt")
    warned = [w.value for w in at.warning]
    click(at, "start")
    assert any(str(gone) in plain(w) for w in warned + [w.value for w in at.warning])
    allowed = [(f["id"], f["path"]) for f in run_of(at).config["allowed_folders"]]
    assert allowed == [("F1", str(here)), ("F2", str(gone))]
    assert run_of(at).snapshot["source"] == "text" and run_of(at).pending["kind"] == "connect_drive"


def test_guides():
    at = open_app()
    assert any("Google Gemini" in t and "전송" in t for t in texts(at))
    at.get_by_key("input_mode").set_value("ptsl").run()
    assert shown(at, "Skip All")
    at.get_by_key("input_mode").set_value("text").run()
    assert any("UTF-8" in t and "Samples" in t for t in texts(at))


def test_other_questions(monkeypatch):
    link, question = "[드럼](http://example.com)", "**굵게** 이 트랙이 맞나요?"

    def call(n, name, **args):
        return {"text": None, "tool_calls": [{"id": f"call-{n}", "name": name, "arguments": {"reason": "x", **args}}]}

    def ask(n, kind, question, options):
        return call(n, "ask_human", item_id="M001", question=question, options=options, listen=[], kind=kind)

    script = [call(1, "read_session"), ask(2, "connect_drive", "드라이브를 연결할 수 있나요?", []),
              ask(3, "other", question, [link, "베이스"]),
              call(4, "finish", facts=["C1"], suspects=[], unknown=["M001"], out_of_scope=False, summary="x")]
    monkeypatch.setattr(RealLLM, "from_env", lambda: FakeLLM(script))
    at = start_demo("E02")
    assert len(at.radio(key="choice").options) == 2
    pick(at, "choice", "연결했다")
    click(at, "answer")
    assert tool_result(at, 1)["connected"] is True

    radio = at.radio(key="choice")
    assert run_of(at).pending["kind"] == "other" and len(radio.options) == 3  # 모델의 선택지 2개 + 모름
    assert radio.index is None and at.button(key="answer").disabled  # 앞 질문의 답이 남지 않는다
    # 모델이 쓴 글은 마크다운으로 해석하지 않는다 (라디오의 이름·선택지는 늘 마크다운이라 기호를 막아야 한다)
    assert shown(at, "이 트랙이 맞나요?") and question not in [m.value for m in at.markdown]
    assert question not in radio.label and not any(link in o for o in radio.options)
    pick(at, "choice", "드럼")
    at.get_by_key("note").set_value("2절부터").run()
    click(at, "answer")
    assert {"choice": link, "note": "2절부터"}.items() <= tool_result(at, 2)["data"].items()
    assert run_of(at).answers == [] and run_of(at).status == "finished"


# ---------------------------------------------------------------- 12/13 추가: 입력과 실행 지키기

def test_new_run_keeps_inputs(no_last_run, tmp_path):
    d = demo("E02")
    not_session_info = tmp_path / "memo.txt"
    not_session_info.write_text("Session Info가 아닌 글", encoding="utf-8")
    entered = {"input_mode": "text", "symptom": "하이햇이 안 나와요", "session_path": str(d / "session/SongE02/SongE02.ptx"),
               "session_text_path": str(not_session_info), "folders": f"{d / 'folders/F1'}\n{d / 'folders/F2'}",
               "limit_tool_calls": 33, "limit_questions": 4, "limit_seconds": 555}
    at = open_app()
    _fill(at, entered["session_path"], entered["folders"].splitlines(), "text", not_session_info)
    for key in ("limit_tool_calls", "limit_questions", "limit_seconds"):
        at.number_input(key=key).set_value(entered[key])
    at.run()
    click(at, "start")
    assert final_status(run_of(at)) == "connect_failed"
    click(at, "new_run")
    assert "run" not in at.session_state and "resume" not in keys(at)
    assert {key: at.get_by_key(key).value for key in entered} == entered

    at = start_demo("E06")
    pick(at, "choice", "모름")
    click(at, "answer")
    assert final_status(run_of(at)) == "hold"
    click(at, "new_run")
    assert at.selectbox(key="demo").value == "E06"


def test_resume_after_refresh(no_last_run):
    before = to_relink()
    run_id, logged = run_of(before).wctx.run_id, gates(before)
    at = open_app()  # 새 세션 = 새로고침
    assert "run" not in at.session_state and {"resume", "start"} <= keys(at) and shown(at, "재연결이 필요합니다")
    click(at, "resume")
    assert run_of(at).wctx.run_id == run_id and gates(at) == logged  # 승인·실행을 다시 하지 않는다
    press_relinked(at)
    assert final_status(run_of(at)) == "done" and "undo" in keys(at)
