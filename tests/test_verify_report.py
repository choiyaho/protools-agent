"""PLAN Task 15 테스트: 연결 확인·끝내기·리포트 (tools/verify.py, tools/finish.py, agent/report.py).

실제 Pro Tools에 연결하지 않는다: read_via_ptsl을 막아 두고, 재연결 뒤의 세션은 relinked()가 만든다.
"""
import copy
import json
import unicodedata
from datetime import datetime, timedelta

import pytest

from agent.llm import FakeLLM
from agent.loop import start_run, step_until_pause
from agent.report import final_status, render_report
from conftest import mini
from safety.execute import approve, execute_plan
from safety.writeguard import run_dir
from tools.finish import finish
from tools.inspect import inspect_candidate
from tools.plan import propose_plan
from tools.search import refresh_item, search_candidates
from tools.verify import verify_links

BEFORE_EXECUTION = "2000-01-01T00:00:00+09:00"
ELSEWHERE = "/elsewhere/HH_01.wav"
GUIDE, KEPT = "재연결 안내", "Pro Tools ID 조건으로 연결됨"


@pytest.fixture(autouse=True)
def no_pro_tools(monkeypatch):
    def blocked(*a, **k):
        raise AssertionError("실제 Pro Tools에 연결하려고 했다")

    monkeypatch.setattr("tools.verify.read_via_ptsl", blocked)


# ---------------------------------------------------------------- 상태 만들기

def _spec(**over) -> dict:
    """mini()에 세션 이름만 한글로: 복구 폴더 경로에 한글이 있어야 NFC·NFD가 달라진다."""
    s = mini(**over)
    s["session"]["name"] = "한글곡"
    return s


def _confirmed(st):
    """M001을 조사하고 사람이 들어서 확인한다."""
    search_candidates(st, "M001", "F2")
    (c,) = st.registry.all("M001")
    inspect_candidate(st, c["candidate_id"])
    st.answers.append({"item_id": "M001", "candidate_id": c["candidate_id"], "verdict": "confirm",
                       "basis": {"type": "listen", "note": "", "at": "2026-12-10T10:00:00+09:00"}, "superseded": False})
    assert refresh_item(st, "M001") == "human_confirmed"
    return st


def _approved(st):
    propose_plan(_confirmed(st))
    approve(st, True)
    return st


@pytest.fixture
def executed(state_of):
    """M001 하나를 복사했다."""
    st = _approved(state_of(_spec()))
    assert execute_plan(st)["status"] == "executed"
    return st


@pytest.fixture
def executed_one_of_two(state_of):
    """빠진 항목 2개(M001 HH, M002 SN) 중 M001만 복사했다."""
    audio = {"samples": 48000, "sample_rate": 48000, "bit_depth": 24, "channels": 1}
    st = _approved(state_of(_spec(missing=[{"item": n, "track": n[:2], **audio} for n in ("HH_01.wav", "SN_01.wav")])))
    assert execute_plan(st)["copied"] == 1
    return st


@pytest.fixture
def backup_failed_state(state_of):
    """E17 모양: 세션 폴더에 쓸 수 없다. id가 같으면 생성기가 executed의 세션 폴더를 지운다."""
    st = _approved(state_of(_spec(readonly=True, id="MINI_RO")))
    assert execute_plan(st)["status"] == "backup_failed"
    return st


def _nfd(s: str) -> str:
    out = unicodedata.normalize("NFD", s)
    assert out != s  # 한글이 없으면 NFD 테스트가 의미 없다
    return out


def _online(path: str, file_id=None) -> dict:
    return {"name": path.rsplit("/", 1)[-1], "path": path, "track": None, "file_id": file_id}


def relinked(st, as_planned=False, path=None, missing=False, duplicate_names=False, nfd=False,
             read_at=None, session_path=None) -> dict:
    """계획 항목을 재연결한 뒤의 스냅샷을 st.relink_snapshot에 넣는다. read_at 기본값은 실행 1분 뒤."""
    snap = copy.deepcopy(st.snapshot)
    snap["read_at"] = read_at or (datetime.now().astimezone() + timedelta(minutes=1)).isoformat(timespec="seconds")
    if session_path or nfd:
        snap["session"]["path"] = session_path or _nfd(snap["session"]["path"])
    if not missing:
        planned = st.plan["items"]
        snap["missing"] = [m for m in snap["missing"] if m["item_id"] not in {i["item_id"] for i in planned}]
        for i in planned:
            snap["online"].append(_online(path or (_nfd(i["dest"]) if nfd else i["dest"])))
        if duplicate_names:
            snap["online"].append(_online(ELSEWHERE))
    st.relink_snapshot = snap
    return snap


def result(r: dict, item_id: str) -> str:
    (found,) = [i["result"] for i in r["items"] if i["item_id"] == item_id]
    return found


def all_results(r: dict) -> set[str]:
    return {i["result"] for i in r["items"]}


def report(st) -> str:
    """리포트를 쓰고 파일 내용을 돌려준다."""
    md = render_report(st)
    assert (run_dir(st.wctx) / "report.md").read_text(encoding="utf-8") == md
    return md


# ---------------------------------------------------------------- 테스트 (PLAN Task 15)

def test_planned(executed):
    relinked(executed, as_planned=True)
    assert result(verify_links(executed, "ptsl"), "M001") == "planned"


def test_other_file(executed):
    relinked(executed, path="/elsewhere/HH_01.wav")
    assert result(verify_links(executed, "ptsl"), "M001") == "other_file"


def test_still_missing(executed):
    relinked(executed, missing=True)
    assert result(verify_links(executed, "ptsl"), "M001") == "still_missing"


def test_ambiguous(executed):
    relinked(executed, duplicate_names=True)
    assert result(verify_links(executed, "ptsl"), "M001") == "unverifiable"


def test_stale_text(executed):
    relinked(executed, as_planned=True, read_at=BEFORE_EXECUTION)
    assert all_results(verify_links(executed, "text")) == {"unverifiable"}  # E16


def test_other_session(executed):
    relinked(executed, as_planned=True, session_path="/x/Other.ptx")
    assert all_results(verify_links(executed, "ptsl")) == {"unverifiable"}


def test_nfd_dest(executed):
    relinked(executed, as_planned=True, nfd=True)
    assert result(verify_links(executed, "ptsl"), "M001") == "planned"


def test_id_condition(executed):
    relinked(executed, as_planned=True)
    executed.kept_default = False
    assert verify_links(executed, "ptsl")["pro_tools_id_condition"] is False


def test_report_counts_from_code(executed):
    finish(executed, ["C1"], [], [], False, "5개 복구 완료")
    md = render_report(executed)
    assert "| human_confirmed | 1 |" in md and all(h in md for h in ("확인한 사실", "의심 원인", "미확인", "범위 밖"))


def test_final_status_backup_failed(backup_failed_state):
    assert final_status(backup_failed_state) == "backup_failed"


# ---------------------------------------------------------------- 12/11 추가 (학생 결정)

def test_same_second(executed):  # read_at은 초까지만 적는다
    saved = json.loads((run_dir(executed.wctx) / "execution.json").read_text(encoding="utf-8"))
    assert executed.execution["at"] == saved["at"]
    executed.execution["at"] = "2026-12-11T01:00:00.900000+00:00"  # 한국 시각 10:00:00.9
    relinked(executed, as_planned=True, read_at="2026-12-11T10:00:00+09:00")
    assert result(verify_links(executed, "ptsl"), "M001") == "planned"
    relinked(executed, as_planned=True, read_at="2026-12-11T09:59:59+09:00")
    assert result(verify_links(executed, "ptsl"), "M001") == "unverifiable"


def test_unplanned_item(executed_one_of_two):  # 복사하지 않은 항목도 보고한다
    st = executed_one_of_two
    snap = relinked(st, as_planned=True)
    r = verify_links(st, "ptsl")
    assert (result(r, "M001"), result(r, "M002")) == ("planned", "still_missing")
    snap["missing"] = []
    snap["online"].append(_online("/elsewhere/SN_01.wav"))
    assert result(verify_links(st, "ptsl"), "M002") == "other_file"


def test_file_id_pairing(executed):
    executed.snapshot["missing"][0]["expected"]["file_id"] = "FID"
    snap = relinked(executed, as_planned=True)
    snap["online"] = [_online(ELSEWHERE, "OTHER"), _online(executed.plan["items"][0]["dest"], "FID")]
    assert result(verify_links(executed, "ptsl"), "M001") == "planned"
    snap["online"][0]["file_id"], snap["online"][1]["file_id"] = "FID", "OTHER"
    assert result(verify_links(executed, "ptsl"), "M001") == "other_file"


def test_no_real_ptsl(executed, monkeypatch):
    read = []

    def fake_read(session_path, **k):
        read.append(session_path)
        return {"error": "connect_failed", "detail": "x"}

    monkeypatch.setattr("tools.verify.read_via_ptsl", fake_read)
    assert executed.config["input_mode"] == "fake" and executed.relink_snapshot is None
    assert all_results(verify_links(executed, "ptsl")) == {"unverifiable"} and read == []
    executed.config["input_mode"] = "ptsl"
    assert all_results(verify_links(executed, "text")) == {"unverifiable"} and read == []
    assert all_results(verify_links(executed, "ptsl")) == {"unverifiable"}
    assert read == [executed.config["session_path"]]


def test_verify_before_execution(state_of):
    st = _approved(state_of(_spec()))  # 승인만 하고 실행하지 않았다
    assert st.execution is None and "error" in verify_links(st, "ptsl") and st.links is None


def test_relink_guide(executed, backup_failed_state):
    assert GUIDE in report(executed)
    assert GUIDE not in report(backup_failed_state)


# (state.status, plan.status, 세션을 읽었나, out_of_scope, 항목 상태들) → final_status. 위에 있는 규칙이 먼저다
FINAL_STATUS = [
    # 1) plan이 backup_failed·invalidated
    (("waiting_approval", "backup_failed", True, None, ["human_confirmed"]), "backup_failed"),
    (("waiting_approval", "invalidated", True, None, ["human_confirmed"]), "invalidated"),
    (("limit", "backup_failed", True, None, ["hold"]), "backup_failed"),
    (("finished", "invalidated", True, True, ["hold"]), "invalidated"),
    # 2) limit·error·waiting_human·waiting_relink
    (("limit", None, False, None, []), "limit"),
    (("error", None, True, None, ["hold"]), "error"),
    (("waiting_human", None, True, None, ["needs_human"]), "waiting_human"),
    (("waiting_relink", "executed", True, None, ["human_confirmed"]), "waiting_relink"),
    (("waiting_relink", "partially_failed", True, None, ["human_confirmed"]), "waiting_relink"),
    (("limit", "rejected", True, None, ["human_confirmed"]), "limit"),
    # 3) waiting_approval
    (("waiting_approval", "awaiting_approval", True, None, ["human_confirmed"]), "waiting_approval"),
    (("waiting_approval", "approved", True, None, ["human_confirmed"]), "waiting_approval"),
    (("waiting_approval", "partially_failed", True, None, ["human_confirmed"]), "partially_failed"),
    (("waiting_approval", "rejected", True, None, ["human_confirmed"]), "rejected"),
    # 4) finished
    (("finished", None, False, False, []), "connect_failed"),
    (("finished", None, False, True, []), "out_of_scope"),  # 세션을 읽지 않고 범위 밖으로 끝냄 (E11)
    (("finished", None, True, True, ["hold"]), "out_of_scope"),
    (("finished", "rejected", True, True, ["human_confirmed"]), "out_of_scope"),
    (("finished", "partially_failed", True, False, ["search_incomplete"]), "partially_failed"),
    (("finished", "rejected", True, False, ["hold"]), "rejected"),
    (("finished", None, True, False, ["hold", "search_incomplete"]), "search_incomplete"),
    (("finished", None, True, False, ["hold"]), "hold"),
    (("finished", None, True, False, ["needs_human"]), "hold"),
    (("finished", None, True, False, ["unsearched"]), "hold"),
    (("finished", "executed", True, False, ["human_confirmed", "not_found", "hold"]), "hold"),
    (("finished", "executed", True, False, ["human_confirmed", "not_found"]), "not_found"),
    (("finished", "executed", True, False, ["human_confirmed", "identity"]), "link_unconfirmed"),  # links 없음 = 확인 안 함
    (("finished", None, True, False, []), "done"),
    # 5) 그 밖
    (("running", None, True, None, ["hold"]), "running"),
]


def test_final_status_table(state_of):
    st = state_of(mini())
    snapshot, wrong = st.snapshot, []
    for (status, plan, read, out_of_scope, items), want in FINAL_STATUS:
        st.status = status
        st.plan = {"status": plan} if plan else None
        st.snapshot = snapshot if read else None
        st.report = None if out_of_scope is None else {"out_of_scope": out_of_scope}
        st.items = {f"M{n:03d}": {"state": s} for n, s in enumerate(items, 1)}
        if (got := final_status(st)) != want:
            wrong.append((status, plan, read, out_of_scope, items, f"기대 {want}", f"실제 {got}"))
    assert wrong == []


def test_final_status_links(executed):  # 12/13 학생 결정: 복사한 뒤에는 모두 계획대로 연결됐을 때만 done
    for after, want in (({"as_planned": True}, "done"), ({"path": ELSEWHERE}, "link_unconfirmed"),
                        ({"missing": True}, "link_unconfirmed"),
                        ({"as_planned": True, "read_at": BEFORE_EXECUTION}, "link_unconfirmed")):
        relinked(executed, **after)
        verify_links(executed, "ptsl")
        finish(executed, ["C1"], [], [], False, "x")
        assert (after, final_status(executed)) == (after, want)
        assert ("연결 미확인" in report(executed)) == (want == "link_unconfirmed")


def test_report_any_state(scn, tmp_path):  # 세션을 읽기 전에 시간 한도로 멈춘다
    config = json.loads((scn(mini()) / "run_config.json").read_text(encoding="utf-8"))
    st = start_run({**config, "limits": {"tool_calls": 40, "questions": 5, "seconds": 0}}, tmp_path / "runs")
    assert step_until_pause(st, FakeLLM([])) == "limit" and st.snapshot is None
    md = (run_dir(st.wctx) / "report.md").read_text(encoding="utf-8")
    assert md.strip() and GUIDE not in md


def test_links_in_report(executed):
    relinked(executed, as_planned=True)
    executed.kept_default = True
    r = verify_links(executed, "ptsl")
    assert r["pro_tools_id_condition"] is True and executed.links == r
    md = report(executed)
    assert KEPT in md and any(w in md for w in ("planned", "계획대로 연결"))  # SPEC F9의 말

    executed.kept_default = False
    verify_links(executed, "ptsl")
    assert KEPT not in report(executed)

    relinked(executed, path=ELSEWHERE)  # 기본 조건을 유지했어도 계획한 복사본이 아니면 표시하지 않는다
    executed.kept_default = True
    assert verify_links(executed, "ptsl")["pro_tools_id_condition"] is False
    md = report(executed)
    assert KEPT not in md and any(w in md for w in ("other_file", "다른 파일에 연결"))
