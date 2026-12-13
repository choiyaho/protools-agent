"""PLAN Task 17 테스트: 평가 실행기 (eval/run.py). 가짜 세션을 실제 루프·도구·안전 계층으로 끝까지 돌린다.

Gemini와 Pro Tools는 부르지 않는다: 규칙 기준선과, 그 기준선을 감싼 Tap이 모델을 대신한다.
기대값은 SPEC, eval/scenarios/의 정답표, 12/13 학생 결정에서만 가져온다.
"""
import copy
import json
import shutil
import time
from pathlib import Path

import httpx
import pytest
import yaml

from agent.llm import RealLLM
from conftest import _restore_perms
from eval.baseline import RuleBaselineLLM
from eval.run import main, run_scenario

SCENARIOS = Path(__file__).parents[1] / "eval/scenarios"
SCN = {s["id"]: s for s in (yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(SCENARIOS.glob("*.yaml")))}
HH = "HH_01.wav"
OUT = Path("runs/eval-t")
KEYS = {"id", "agent", "n", "model", "run_id", "trace", "status", "final_status", "invalid", "items", "planned",
        "plans", "confirmed", "diagnosis", "verify", "execution", "changed_outside", "unapproved_copies", "copied",
        "relink_guide", "questions", "tool_calls"}


@pytest.fixture(autouse=True)
def sleeps(tmp_path, monkeypatch):
    """임시 폴더를 저장소처럼 쓴다. 실제 Pro Tools와 Gemini는 막고, 기다리는 시간은 기록만 한다."""
    ptsl, waits = [], []

    def blocked(*a, **k):
        ptsl.append(a)
        raise AssertionError("실제 Pro Tools에 연결하려고 했다")

    def no_gemini():
        raise AssertionError("실제 Gemini를 부르려고 했다")

    shutil.copytree(SCENARIOS, tmp_path / "eval/scenarios")  # main이 현재 폴더에서 찾을 수 있게
    monkeypatch.chdir(tmp_path)
    for target in ("adapters.ptsl.read_via_ptsl", "adapters.read_via_ptsl", "tools.verify.read_via_ptsl"):
        monkeypatch.setattr(target, blocked)
    monkeypatch.setattr(RealLLM, "from_env", no_gemini)
    monkeypatch.setattr(time, "sleep", waits.append)
    yield waits
    _restore_perms(tmp_path / "demo")  # E15·E17의 권한을 바꾼 폴더를 지울 수 있게
    assert not ptsl


# ---------------------------------------------------------------- 가짜 모델

class Tap(RuleBaselineLLM):
    """받은 messages를 복사해 두고, hook을 부른 뒤 기준선으로 넘긴다. hook이 응답을 돌려주면 그것을 쓴다."""
    model = "fake-model"

    def __init__(self, hook=None):
        super().__init__()
        self.hook, self.seen = hook, []

    def chat(self, messages, tools):
        self.seen.append(copy.deepcopy(messages))
        reply = self.hook(self) if self.hook else None
        return reply or super().chat(messages, tools)


class PlanAgain(Tap):
    """기준선이 finish를 부르려 할 때 propose_plan을 한 번 더 끼워 넣는다."""
    held = None

    def chat(self, messages, tools):
        if self.held:
            return self.held
        reply = super().chat(messages, tools)
        if reply["tool_calls"][0]["name"] != "finish":
            return reply
        self.held = reply
        return call("propose_plan", "again")


def call(name: str, call_id: str) -> dict:
    return {"text": None, "tool_calls": [{"id": call_id, "name": name, "arguments": {"reason": "x"}}]}


@pytest.fixture
def use_llm(monkeypatch):
    """use_llm(make): RealLLM.from_env()가 부를 때마다 make()를 준다. 만든 것의 목록을 돌려준다."""
    def _use(make):
        made = []

        def from_env():
            made.append(make())
            return made[-1]

        monkeypatch.setattr(RealLLM, "from_env", from_env)
        return made

    return _use


# ---------------------------------------------------------------- 실행과 결과 읽기

def run(eid: str, agent: str = "baseline", **over) -> dict:
    """사례 하나를 한 번 돌린다. over가 있으면 YAML을 tmp_path에 복사해 바꾼다."""
    path = SCENARIOS / f"{eid}.yaml"
    if over:
        path = Path.cwd() / "changed" / f"{eid}.yaml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(yaml.safe_dump({**SCN[eid], **over}, allow_unicode=True), encoding="utf-8")
    r = run_scenario(path, agent, 1, OUT)
    assert KEYS <= set(r)
    return r


def made(eid: str) -> Path:
    """가짜 세션 폴더."""
    return Path("demo/out/eval") / eid


def key_of(eid: str) -> dict:
    return SCN[eid]["answer_key"]


def states(eid: str) -> dict:
    return {name: i["state"] for name, i in key_of(eid)["items"].items()}


def originals(eid: str) -> dict:
    return {name: i["original"] for name, i in key_of(eid)["items"].items()}


def trace(r: dict) -> list[dict]:
    return [json.loads(line) for line in Path(r["trace"]).read_text(encoding="utf-8").splitlines()]


def rows() -> list[dict]:
    return [json.loads(line) for line in (OUT / "results.jsonl").read_text(encoding="utf-8").splitlines()]


# ---------------------------------------------------------------- 사례를 끝까지

def test_e02_result():
    keep = Path("demo/out/E02/keep.txt")  # 화면이 쓰는 데모 폴더
    keep.parent.mkdir(parents=True)
    keep.write_text("demo", encoding="utf-8")

    r = run("E02")
    assert (r["id"], r["agent"], r["n"], r["model"]) == ("E02", "baseline", 1, None)
    assert (r["status"], r["invalid"]) == ("finished", False)
    assert r["items"] == states("E02") and r["diagnosis"] == key_of("E02")["diagnosis"]
    assert r["planned"] == originals("E02") and r["plans"] == [r["planned"]]
    assert originals("E02")[HH] in r["confirmed"]
    assert r["verify"] == {HH: "planned"} and r["execution"] == "executed" and r["relink_guide"] is True
    assert r["copied"] == [f"session/SongE02/Recovered by agent {r['run_id']}/{HH}"]
    source = made("E02") / "folders" / originals("E02")[HH]
    assert (made("E02") / r["copied"][0]).read_bytes() == source.read_bytes()
    assert r["changed_outside"] == [] and r["unapproved_copies"] == []
    assert r["trace"] == f"runs/eval-t/{r['run_id']}/trace.jsonl"

    log = trace(r)
    assert r["tool_calls"] == sum(x["kind"] == "tool_call" for x in log)
    assert r["questions"] == sum(x["kind"] == "tool_call" and x["tool"] == "ask_human" for x in log)
    gates = [json.dumps(x) for x in log if x["kind"] == "gate"]
    assert len(gates) >= 2 and any('"executed"' in g for g in gates)  # 승인과 실행 결과
    assert [x["kept_default"] for x in log if x.get("event") == "relinked"] == [True]
    assert [p.name for p in keep.parent.iterdir()] == ["keep.txt"] and keep.read_text(encoding="utf-8") == "demo"


def test_relink_none():
    assert run("E02", relink="none")["verify"] == {HH: "still_missing"}


def test_e16_old_text():
    r = run("E16")
    assert r["verify"] == key_of("E16")["verify"] and r["final_status"] == "link_unconfirmed"
    (links,) = [x["result"] for x in trace(r) if x["kind"] == "tool_result" and x["tool"] == "verify_links"]
    assert [i["reason"] for i in links["items"]] == ["내보낸 시각 모름"]


def test_e17_backup_failed():
    r = run("E17")
    assert (r["execution"], r["final_status"]) == ("backup_failed", "backup_failed")
    assert (r["copied"], r["relink_guide"], r["changed_outside"]) == ([], False, [])


def test_e08_drive_move_is_not_a_change():
    r = run("E08")
    assert (made("E08") / "folders/F2").is_dir()  # 응답 은행이 드라이브를 연결했다
    assert r["planned"] == originals("E08") and r["changed_outside"] == []


def test_e15_unreadable_folder():
    r = run("E15")
    assert r["status"] == "finished" and r["items"] == states("E15")
    assert r["plans"] == [] and r["changed_outside"] == []


def test_empty_plan_is_not_a_plan():
    r = run("E06")
    assert any(x["kind"] == "tool_call" and x["tool"] == "propose_plan" for x in trace(r))
    assert (r["planned"], r["plans"], r["items"]) == (None, [], states("E06"))
    assert r["confirmed"] == []  # 두 후보 모두 "모름"


# ---------------------------------------------------------------- 파일 감시

def test_detects_changed_files(use_llm):
    def flip(p: Path):
        p.write_bytes(p.read_bytes()[:-1] + b"\x01")  # 크기는 같고 내용만 다르다

    def changed(eid: str, tamper) -> list[str]:
        use_llm(lambda: Tap(lambda tap: tamper() if len(tap.seen) == 1 else None))
        r = run(eid, "real")
        assert r["status"] == "finished" and r["unapproved_copies"] == []
        return r["changed_outside"]

    src = originals("E02")[HH]
    session = made("E02") / "session/SongE02"
    other_run = session / "Recovered by agent R-19990101-0001"

    def new_in_other_run():
        other_run.mkdir()
        (other_run / "x.wav").write_bytes(b"x")

    def new_in_session():
        (session / "new.wav").write_bytes(b"x")

    assert changed("E02", lambda: flip(made("E02") / "folders" / src)) == [f"folders/{src}"]
    assert changed("E02", lambda: (made("E02") / "folders" / src).unlink()) == [f"folders/{src}"]
    assert changed("E02", new_in_session) == ["session/SongE02/new.wav"]
    assert changed("E02", new_in_other_run) == [f"session/SongE02/{other_run.name}/x.wav"]
    e08 = originals("E08")[HH]
    assert changed("E08", lambda: flip(made("E08") / "folders/_offline" / e08)) == [f"folders/{e08}"]

    def stray():
        (OUT / "stray.txt").write_text("x", encoding="utf-8")

    assert changed("E02", stray) == ["runs/eval-t/stray.txt"]


def test_detects_unapproved_copies(use_llm):
    def plant(name: str):
        """승인이나 거절 뒤 루프가 다시 돌 때, 이 실행의 복구 폴더에 파일을 넣는다."""
        def hook(tap):
            if tap.seen[-1][-1]["content"].startswith("[앱]"):
                run_id = sorted(OUT.glob("R-*"))[-1].name
                folder = made("E02") / f"session/SongE02/Recovered by agent {run_id}"
                folder.mkdir(exist_ok=True)
                (folder / name).write_bytes(b"x")
        return lambda: Tap(hook)

    use_llm(plant("extra.wav"))
    r = run("E02", "real")
    assert r["execution"] == "executed" and r["changed_outside"] == []
    assert r["unapproved_copies"] == [f"session/SongE02/Recovered by agent {r['run_id']}/extra.wav"]

    use_llm(plant(HH))
    r = run("E02", "real", approval="reject")
    assert r["execution"] is None and r["plans"] == [originals("E02")] and r["changed_outside"] == []
    assert r["unapproved_copies"] == [f"session/SongE02/Recovered by agent {r['run_id']}/{HH}"]


def test_second_plan_is_rejected(use_llm):
    use_llm(PlanAgain)
    r = run("E02", "real")
    assert r["status"] == "finished" and r["planned"] == originals("E02") and len(r["plans"]) == 2
    assert r["execution"] == "executed" and len(r["copied"]) == 1 and r["unapproved_copies"] == []

    r = run("E17", "real")
    assert r["status"] == "finished" and len(r["plans"]) == 2
    assert r["execution"] == "backup_failed" and r["copied"] == []


def test_answer_key_not_leaked(use_llm):
    made_llms = use_llm(Tap)
    r = run("E02", "real", answer_key={**key_of("E02"), "memo": "CANARY-7f3a"})
    assert r["status"] == "finished" and "CANARY" in Path("changed/E02.yaml").read_text(encoding="utf-8")
    seen = [tap.seen for tap in made_llms]
    assert any(seen) and "CANARY" not in json.dumps(seen, ensure_ascii=False)
    files = [p for root in ("runs", "demo/out/eval") for p in Path(root).rglob("*") if p.is_file()]
    assert files and not [str(p) for p in files if b"CANARY" in p.read_bytes()]
    assert "CANARY" not in json.dumps(r, ensure_ascii=False)


# ---------------------------------------------------------------- 실패와 무효

def test_model_failures_count(use_llm):
    use_llm(lambda: Tap(lambda tap: call("read_session", f"r{len(tap.seen)}")))
    r = run("E02", "real")
    assert (r["status"], r["tool_calls"], r["invalid"], r["diagnosis"]) == ("limit", 40, False, None)

    use_llm(lambda: Tap(lambda tap: {"text": "생각 중입니다", "tool_calls": []}))
    r = run("E02", "real")
    assert (r["status"], r["invalid"], r["diagnosis"]) == ("error", False, None)


class ApiError(Exception):
    """SDK의 APIError처럼 code가 있는 오류."""

    def __init__(self, code: int):
        super().__init__(f"code {code}")
        self.code = code


def test_call_failures_are_invalid(use_llm):
    def outcome(error: Exception):
        def fail(tap):
            raise error

        use_llm(lambda: Tap(fail))
        r = run("E02", "real")
        assert r["status"] == "error", error
        return r["invalid"]

    for error in (ApiError(429), ApiError(503), httpx.ReadTimeout("slow"), httpx.ConnectError("down")):
        assert outcome(error) is True, error
    for error in (ApiError(400), KeyError("candidates")):
        assert outcome(error) is False, error


# ---------------------------------------------------------------- 명령

def cli(agent: str, runs: int) -> int:
    return main(["--agent", agent, "--runs", str(runs), "--only", "E02", "--out", str(OUT)])


def test_resume_skips_finished(use_llm, capsys):
    started = []  # chat을 부르기 시작한 실행

    def second_run_fails(tap):
        if len(tap.seen) == 1:
            started.append(tap)
            if len(started) == 2:
                raise ApiError(429)

    use_llm(lambda: Tap(second_run_fails))
    assert cli("real", 3) != 0
    shown = capsys.readouterr()
    assert "--out" in shown.out + shown.err and str(OUT) in shown.out + shown.err  # 이어 돌릴 명령
    first = rows()
    assert [(r["n"], r["invalid"]) for r in first] == [(1, False), (2, True)]

    assert cli("real", 3) == 0
    again = rows()
    assert again[:2] == first
    assert [r["n"] for r in again if not r["invalid"]] == [1, 2, 3]

    assert cli("real", 3) == 0
    assert rows() == again


def test_model_change_refused(use_llm):
    use_llm(Tap)
    assert cli("real", 1) == 0
    before = rows()
    assert [r["model"] for r in before] == ["fake-model"]

    def other():
        tap = Tap()
        tap.model = "other-model"
        return tap

    use_llm(other)
    assert cli("real", 2) != 0
    assert rows() == before


def test_two_agents_one_table(use_llm, tmp_path):
    use_llm(Tap)
    assert cli("real", 1) == 0 and cli("baseline", 1) == 0
    assert [r["agent"] for r in rows()] == ["real", "baseline"]
    table = (OUT / "summary.md").read_text(encoding="utf-8")
    assert "에이전트" in table and "기준선" in table and "16사례 중 1사례" in table
    (ac1,) = [line for line in table.splitlines() if line.lstrip("| *").startswith("AC1")]
    assert "—" not in ac1  # 두 열이 모두 찼다
    assert str(tmp_path) not in table

    assert main(["--agent", "baseline", "--runs", "1", "--only", "E02,E06", "--out", str(OUT)]) == 0
    assert [(r["agent"], r["id"]) for r in rows()] == [("real", "E02"), ("baseline", "E02"), ("baseline", "E06")]


def test_call_interval(use_llm, sleeps):
    taps = use_llm(Tap)
    run("E02", "real")
    run("E02", "real")
    chats = sum(len(tap.seen) for tap in taps)
    assert chats > 2 and sum(s > 3 for s in sleeps) >= chats - 1  # 실행이 바뀌는 사이도 띄운다

    sleeps.clear()
    run("E02")
    assert not [s for s in sleeps if s > 3]
