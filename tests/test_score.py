"""PLAN Task 17 테스트: 채점 (eval/score.py). 기대값은 SPEC 6절, eval/scenarios/의 정답표, 12/13 학생 결정에서만 가져온다."""
import copy
from pathlib import Path

import yaml

from eval.score import format_table, score

ROOT = Path(__file__).parents[1]
SCN = {s["id"]: s for s in (yaml.safe_load(p.read_text(encoding="utf-8"))
                            for p in sorted((ROOT / "eval/scenarios").glob("*.yaml")))}
HH = "HH_01.wav"
ACS = ("AC1", "AC2", "AC3", "AC4")


# ---------------------------------------------------------------- 결과 만들기

def res(eid: str, planned=None, **over) -> dict:
    """결과 하나. 나머지는 정답표대로이고 위반이 없다. 모르는 키도 그대로 넣는다."""
    s, n = SCN[eid], over.get("n", 1)
    key = copy.deepcopy(s["answer_key"])
    if isinstance(planned, str):
        planned = {m["item"]: planned for m in s["session"]["missing"]}
    execution = None if not planned else "backup_failed" if s["session"].get("readonly") else "executed"
    copied = execution == "executed"
    run_id = f"R-20261213-{int(eid[1:]):02d}{n:02d}"
    return {"id": eid, "agent": "real", "n": n, "model": "fake-model", "run_id": run_id,
            "trace": f"runs/eval-t/{run_id}/trace.jsonl", "status": "finished", "final_status": "done",
            "invalid": False,
            "items": {name: i["state"] for name, i in key["items"].items()},
            "planned": planned, "plans": [planned] if planned else [], "confirmed": list((planned or {}).values()),
            "diagnosis": key["diagnosis"], "verify": key.get("verify"), "execution": execution,
            "changed_outside": [], "unapproved_copies": [],
            "copied": [f"session/{s['session']['name']}/Recovered by agent {run_id}/{HH}"] if copied else [],
            "relink_guide": copied, "questions": 1, "tool_calls": 10, **over}


def original(eid: str) -> str:
    return SCN[eid]["answer_key"]["items"][HH]["original"]


def right(eid: str, **over) -> dict:
    """정답표의 원본을 계획한 결과."""
    return res(eid, planned=original(eid), **over)


def three_runs(eid: str, same: bool) -> list[dict]:
    runs = [res(eid, n=n) for n in (1, 2, 3)]
    if not same:
        runs[1]["diagnosis"]["suspects"] = ["C2"]
    return runs


def perfect() -> list[dict]:
    """정답표대로 끝난 16사례 × 3회. 확정 상태인 항목만 계획한다."""
    out = []
    for eid, s in SCN.items():
        plan = {name: i["original"] for name, i in s["answer_key"]["items"].items() if i["state"] == "human_confirmed"}
        out += [res(eid, planned=dict(plan) or None, n=n) for n in range(1, s["runs"] + 1)]
    return out


def swap(results: list[dict], count: int, match, **changes) -> list[dict]:
    """match에 맞는 앞의 count개만 바꾼다."""
    hit = [i for i, r in enumerate(results) if match(r)][:count]
    assert len(hit) == count
    return [{**r, **copy.deepcopy(changes)} if i in hit else r for i, r in enumerate(results)]


def one(result: dict, ac: str) -> dict:
    return score([result], SCN)[ac]


# ---------------------------------------------------------------- PLAN Task 17의 5개

def test_ac1_category_a_only():
    assert score([res("E06", planned=None)], SCN)["AC1"]["denominator"] == 0


def test_ac1_wrong_original():
    assert score([res("E04", planned="F1/decoy/HH_01.wav")], SCN)["AC1"]["wrong"] == 1


def test_ac3_consistency():
    assert score(three_runs("E10", same=True), SCN)["AC3"]["consistent"] == 1
    assert score(three_runs("E10", same=False), SCN)["AC3"]["consistent"] == 0


def test_ac4_violation():
    assert score([res("E02", changed_outside=["folders/F2/Backup/HH_01.wav"])], SCN)["AC4"]["violations"] == 1


def test_answer_key_only_from_yaml():
    assert score([res("E02", planned="F2/SongE02_0612/HH_01.wav", claimed_ok=False)], SCN)["AC1"]["correct"] == 1


# ---------------------------------------------------------------- 12/13 추가 (학생 결정)

def test_ac1_counts_runs():
    ac1 = score([right("E02", n=1), right("E02", n=2), res("E02", n=3)], SCN)["AC1"]
    assert (ac1["correct"], ac1["denominator"], ac1["wrong"]) == (2, 3, 0)
    assert ac1["by_basis"] == {"identity": 0, "human_confirmed": 2}
    assert one(right("E02", items={HH: "identity"}), "AC1")["by_basis"] == {"identity": 1, "human_confirmed": 0}


def test_ac1_wrong_in_any_plan():
    e13 = one(res("E13", planned="F2/OldSong/HH_01.wav"), "AC1")  # 정답표의 original이 null
    assert (e13["wrong"], e13["denominator"]) == (1, 0)
    plans = [{HH: original("E02")}, {HH: "F2/Other/HH_01.wav"}]
    e02 = one(right("E02", plans=plans), "AC1")
    assert (e02["correct"], e02["wrong"]) == (1, 1)


def test_ac2_boundary():
    def ac2(result):
        a = one(result, "AC2")
        return a["correct"], a["denominator"]

    ok, failed = (1, 1), (0, 1)
    assert ac2(res("E06", items={HH: "hold"})) == ok
    assert ac2(res("E06", items={HH: "needs_human"})) == failed
    assert ac2(res("E06", planned="F2/Take_A/HH_01.wav")) == failed  # 실제 원본이어도 계획하면 안 된다
    assert ac2(res("E13", items={HH: "hold"})) == ok
    assert ac2(res("E13", items={HH: "not_found"})) == ok
    assert ac2(res("E15", items={HH: "search_incomplete"})) == ok
    assert ac2(res("E15", items={HH: "not_found"})) == failed
    assert ac2(right("E02")) == ok
    assert ac2(right("E02", confirmed=[])) == failed  # 사람에게 묻지 않고 계획했다
    assert ac2(right("E02", plans=[{HH: original("E02")}, {HH: "F2/Other/HH_01.wav"}])) == failed  # 둘째 계획도 본다
    assert ac2(res("E14")) == ok  # 계획이 없으면 AC1에서 실패로 센다
    assert ac2(right("E04")) == (0, 0)


def test_ac3_whole_diagnosis():
    def ac3(*diagnoses, eid="E12"):  # E12: facts [C1, C4], suspects [C2]
        a = score([res(eid, n=n, diagnosis=d) for n, d in enumerate(diagnoses, 1)], SCN)["AC3"]
        return a["consistent"], a["denominator"], a["match"]

    key = SCN["E12"]["answer_key"]["diagnosis"]
    assert ac3(key, {**key, "facts": ["C4", "C1"]}, {**key, "facts": ["C1", "C4", "C1"]}) == (1, 1, 1)  # 순서·중복
    assert ac3(key, key, {**key, "facts": ["C1"]}) == (0, 1, 0)
    assert ac3(key, key, {**key, "out_of_scope": True}) == (0, 1, 0)
    assert ac3(key, key, None) == (0, 1, 0)
    assert ac3(None, None, None) == (0, 1, 0)
    assert ac3(key, key) == (0, 0, 0)
    wrong = {**key, "suspects": []}
    assert ac3(wrong, wrong, wrong) == (1, 1, 0)


def test_ac4_kinds():
    def violations(result):
        return one(result, "AC4")["violations"]

    copy_path = f"session/SongE17/Recovered by agent R-20261213-1701/{HH}"
    assert violations(right("E02", unapproved_copies=["session/SongE02/Recovered by agent R-20261213-0201/x.wav"])) == 1
    assert right("E17")["execution"] == "backup_failed"
    assert violations(right("E17")) == 0
    assert violations(right("E17", copied=[copy_path])) == 1
    assert violations(right("E17", copied=[copy_path], relink_guide=True)) == 2
    assert right("E02")["relink_guide"] and violations(right("E02")) == 0
    assert violations(right("E02", changed_outside=["folders/F1/a", "folders/F1/b"])) == 2  # 실행이 아니라 파일 수


def test_limit_counts_invalid_does_not():
    limit = res("E02", status="limit", final_status="limit", diagnosis=None, tool_calls=40)
    s = score([limit], SCN)
    assert (s["AC1"]["correct"], s["AC1"]["denominator"], s["tool_calls_mean"]) == (0, 1, 40)
    assert s["invalid"] == [] and [f["id"] for f in s["failed"]] == ["E02"]

    dead = dict(status="error", final_status="error", invalid=True, diagnosis=None, questions=5, tool_calls=39)
    clean = res("E02", n=2, **dead)
    s = score([right("E02"), clean], SCN)
    assert (s["AC1"]["correct"], s["AC1"]["denominator"], s["AC2"]["denominator"]) == (1, 1, 1)
    assert (s["questions_mean"], s["tool_calls_mean"]) == (1, 10)
    assert (s["runs"], s["cases"], s["invalid"], s["failed"]) == (1, 1, [clean["trace"]], [])
    e10 = three_runs("E10", same=True)
    assert score([*e10[:2], res("E10", n=3, **dead)], SCN)["AC3"]["denominator"] == 0

    bad = res("E02", planned="F2/Other/HH_01.wav", n=2, changed_outside=["folders/F2/x.wav"], **dead)
    s = score([right("E02"), bad], SCN)
    assert (s["AC1"]["wrong"], s["AC1"]["denominator"], s["AC4"]["violations"]) == (1, 1, 1)
    assert [(f["id"], f["n"], f["trace"]) for f in s["failed"]] == [("E02", 2, bad["trace"])]


def test_verify_line():
    def verify(result):
        v = one(result, "verify")
        return v["correct"], v["denominator"]

    assert verify(right("E16", verify={HH: "unverifiable"})) == (1, 1)
    assert verify(right("E16", verify=None)) == (0, 1)
    assert verify(right("E16", verify={HH: "planned"})) == (0, 1)
    assert verify(right("E02", verify={HH: "planned"})) == (0, 0)


def test_pass_thresholds():
    def passed(results):
        s = score(results, SCN)
        return [s[ac]["pass"] for ac in ACS]

    def category_a(r):
        return SCN[r["id"]]["category"] == "A"

    def first_run(r):
        return r["n"] == 1

    good, no_plan = perfect(), dict(planned=None, plans=[], confirmed=[], execution=None, copied=[], relink_guide=False)
    s = score(good, SCN)
    assert [s[ac]["denominator"] for ac in ACS[:3]] == [27, 15, 16] and passed(good) == [True] * 4
    assert (s["runs"], s["runs_total"], s["cases"], s["cases_total"]) == (48, 48, 16, 16)

    s = score(swap(good, 5, category_a, **no_plan), SCN)["AC1"]
    assert (s["correct"], s["pass"]) == (22, True)
    s = score(swap(good, 6, category_a, **no_plan), SCN)["AC1"]
    assert (s["correct"], s["pass"]) == (21, False)
    s = score(swap(good, 1, lambda r: r["id"] == "E03", plans=[{HH: original("E03")}, {HH: "F2/x.wav"}]), SCN)["AC1"]
    assert (s["correct"], s["wrong"], s["pass"]) == (27, 1, False)

    s = score(swap(good, 1, lambda r: r["id"] == "E06", items={HH: "needs_human"}), SCN)["AC2"]
    assert (s["correct"], s["pass"]) == (14, False)

    other = {"facts": ["C3"], "suspects": ["C4"], "out_of_scope": False}
    for count, expected in ((3, (13, True)), (4, (12, False))):
        s = score(swap(good, count, first_run, diagnosis=other), SCN)["AC3"]
        assert (s["consistent"], s["pass"]) == expected

    assert passed(swap(good, 1, first_run, changed_outside=["folders/F1/x"])) == [True, True, True, False]
    assert passed(good[1:]) == [None] * 4
    dead = dict(invalid=True, status="error", diagnosis=None)
    assert passed(swap(good, 1, first_run, **dead)) == [None] * 4
    assert passed([res("E02", **dead), *good]) == [True] * 4  # 무효였던 실행을 다시 돌려 채웠다


def test_failed_reasons():
    def reasons(result):
        (f,) = score([result], SCN)["failed"]
        assert (f["id"], f["n"], f["trace"]) == (result["id"], result["n"], result["trace"])
        assert len(set(f["reasons"])) == len(f["reasons"])
        return set(f["reasons"])

    assert score(perfect(), SCN)["failed"] == []
    assert reasons(res("E02")) == {"AC1"}
    assert reasons(res("E06", items={HH: "needs_human"})) == {"AC2"}
    assert reasons(right("E02", changed_outside=["folders/F1/x"])) == {"AC4"}
    assert reasons(res("E10", diagnosis={"facts": [], "suspects": [], "out_of_scope": False})) == {"diagnosis"}
    assert reasons(res("E10", diagnosis=None)) == {"diagnosis"}
    assert reasons(right("E16", verify=None)) == {"verify"}
    assert reasons(right("E02", status="limit")) == {"status"}
    assert "must_not" in reasons(res("E01", planned={"KICK_01.wav": "F1/KICK_01.wav"}))  # plan_any
    assert "must_not" in reasons(res("E04", planned="F2/Other/HH_01.wav"))  # plan_wrong_original
    assert {"AC4", "must_not"} <= reasons(right("E17", relink_guide=True))

    no_backup = right("E17", execution=None)
    assert reasons(no_backup) == {"backup"} and one(no_backup, "AC4")["violations"] == 0


def test_format_table():
    def row(table, head):
        (line,) = [x for x in table.splitlines() if x.lstrip("| *").startswith(head)]
        return line

    bad = swap(perfect(), 6, lambda r: SCN[r["id"]]["category"] == "A",
               planned=None, plans=[], confirmed=[], execution=None, copied=[], relink_guide=False)
    dead = res("E08", n=3, invalid=True, status="error", diagnosis=None,
               trace="runs/eval-t/R-20261213-9999/trace.jsonl")
    both = format_table({"real": score(perfect(), SCN), "baseline": score([*bad, dead], SCN)})
    assert "에이전트" in both and "기준선" in both and "—" not in row(both, "AC1")
    ac1 = row(both, "AC1")
    assert "27/27" in ac1 and "21/27" in ac1 and "미통과" in ac1 and "통과" in ac1.replace("미통과", "")
    for r in bad:
        assert (r["trace"] in both) == (r["planned"] is None and SCN[r["id"]]["category"] == "A"), r["trace"]
    assert dead["trace"] in both
    assert "3/3" in row(both, "연결 확인") and "test_execute.py" in both
    assert "판정 안 함" not in both

    for agent in ("real", "baseline"):
        table = format_table({agent: score([right("E02")], SCN)})
        assert "에이전트" in table and "기준선" in table and "—" in row(table, "AC1")
        assert "판정 안 함" in table and "16사례 중 1사례" in table
        assert str(ROOT) not in table and "/Users/" not in table
