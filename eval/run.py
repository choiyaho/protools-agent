"""평가 실행기 (PLAN Task 17, DESIGN 12절). 화면의 사람 대신 응답 은행과 사례에 적힌 승인·재연결로 루프를 끝까지 돌린다.

여기서는 사실만 모은다. 정답표(answer_key)와 비교하는 일은 eval/score.py만 한다.

CLI: python -m eval.run --agent real|baseline [--runs 3] [--only E02,E06] [--out runs/eval-…]
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import time
from pathlib import Path

import httpx
import yaml

from adapters import read_snapshot
from adapters.audiofile import file_sha256
from adapters.fake import relinked_snapshot
from adapters.sessiontext import kst_iso
from agent.llm import LLM, RealLLM
from agent.loop import resume, start_run, step_until_pause
from agent.report import final_status
from demo.make_session import make_session
from eval.baseline import RuleBaselineLLM
from eval.responder import BankResponder
from eval.score import format_table, score
from safety.execute import approve, execute_plan
from safety.writeguard import WriteContext, backup_dir, recovery_dir, run_dir, safe_append, safe_write_run_file

_SCENARIOS = Path(__file__).parent / "scenarios"
_SESSIONS = Path("demo/out/eval")  # demo/out/<사례>는 화면이 쓰는 데모라 건드리지 않는다
_INTERVAL = 4  # 무료 등급은 분당 15회 (12/13 학생 결정: 호출 사이 4초)


class _Real(LLM):
    """실제 모델. 호출 사이를 띄우고, 루프가 글로만 남기는 예외를 그대로 들고 있는다."""

    def __init__(self):
        self._llm, self.error = RealLLM.from_env(), None
        self.model = self._llm.model

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        time.sleep(_INTERVAL)
        try:
            return self._llm.chat(messages, tools)
        except Exception as e:
            self.error = e
            raise


def _not_models_fault(error: Exception | None) -> bool:
    """429·5xx·시간 초과·연결 실패인가. 모델의 판단이 아니므로 무효로 하고 다시 돌린다."""
    code = getattr(error, "code", None)
    return isinstance(error, httpx.TransportError) or code == 429 or (isinstance(code, int) and 500 <= code < 600)


# ---------------------------------------------------------------- 파일 감시

def _fingerprint(path: str) -> str:
    """내용의 해시. 읽을 수 없으면 권한·크기·시각: 권한을 풀거나 안의 이름을 바꾸면 달라진다."""
    try:
        return file_sha256(path)
    except OSError:
        s = os.lstat(path)
        return f"unreadable {s.st_mode} {s.st_size} {s.st_mtime_ns} {s.st_ctime_ns}"


def _files(root: Path, base: Path) -> dict[str, str]:
    """root 안의 모든 파일: base 기준 상대 경로 → 지문. 들어갈 수 없는 폴더는 폴더 자체를 적는다 (E15)."""
    if not Path(root).exists():  # 첫 실행 전의 결과 폴더
        return {}
    paths, found = [], {}
    for folder, _, names in os.walk(root, onerror=lambda e: paths.append(e.filename)):
        paths += [os.path.join(folder, name) for name in names]
    for p in paths:
        key = os.path.relpath(p, base).replace("folders/_offline/", "folders/", 1)  # 드라이브 연결은 변경이 아니다 (E08)
        found[key] = found.get(key, "") + _fingerprint(p)
    return found


# ---------------------------------------------------------------- 실행 하나

def _label(state, candidate_id: str) -> str:
    c = state.registry.get(candidate_id)
    return f"{c['folder_id']}/{c['rel']}"  # 정답표·응답 은행과 같은 표기


def _approve_and_copy(state, approved: bool) -> set[str]:
    """화면의 [승인]·[거절]과 같은 순서. 승인한 계획의 목적지를 돌려준다."""
    approved = approved and state.execution is None  # 이미 실행했으면 거절한다 (화면과 같다)
    dests = set()
    done = approve(state, approved)
    state.trace.log("gate", event="approve" if approved else "reject", **done)
    if approved and done["ok"]:
        dests = {i["dest"] for i in state.plan["items"]}
        state.trace.log("gate", event="execute", **execute_plan(state))
    if state.status != "waiting_relink":
        resume(state, {"type": "plan_outcome"})
    return dests


def _relink(state, how: str) -> None:
    snapshot = {"as_planned": lambda: relinked_snapshot(state),
                "none": lambda: {**state.snapshot, "read_at": kst_iso(time.time())},
                "stale_text": lambda: read_snapshot(state.config)}[how]()
    resume(state, {"type": "relinked", "kept_default": True, "snapshot": snapshot})


def run_scenario(yaml_path: Path, agent: str, n: int, runs_dir: Path) -> dict:
    """사례 하나를 한 번 끝까지 돌리고 사실만 돌려준다. n은 몇 번째 실행인지 (1부터)."""
    llm = _Real() if agent == "real" else RuleBaselineLLM()
    scenario = yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8"))
    home = make_session(scenario, _SESSIONS)
    config = json.loads((home / "run_config.json").read_text(encoding="utf-8"))

    before = _files(home, home) | _files(runs_dir, Path())
    state = start_run(config, runs_dir, BankResponder(scenario["responses"], home))
    plans, dests = [], set()
    while state.status == "running":
        step_until_pause(state, llm)
        if state.status == "waiting_approval":
            plans.append({i["name"]: _label(state, i["candidate_id"]) for i in state.plan["items"]})
            dests |= _approve_and_copy(state, scenario.get("approval", "approve") == "approve")
        if state.status == "waiting_relink":
            _relink(state, scenario.get("relink", "as_planned"))
    after = _files(home, home) | _files(runs_dir, Path())

    run = run_dir(state.wctx)
    recovery = os.path.relpath(recovery_dir(state.wctx), home) + "/"
    ours = (recovery, os.path.relpath(backup_dir(state.wctx), home) + "/", os.path.relpath(run) + "/")
    recovered = [k for k in sorted(after) if k.startswith(recovery)]
    planned_dests = {os.path.relpath(d, home) for d in dests}
    names = {m["item_id"]: m["name"] for m in (state.snapshot or {}).get("missing", [])}
    return {
        "id": scenario["id"], "agent": agent, "n": n, "model": getattr(llm, "model", None),
        "run_id": state.wctx.run_id, "trace": os.path.relpath(run / "trace.jsonl"),
        "status": state.status, "final_status": final_status(state),
        "invalid": _not_models_fault(getattr(llm, "error", None)),
        "items": {names[i]: item["state"] for i, item in state.items.items()},
        "planned": plans[0] if plans else None, "plans": plans,
        "confirmed": list(dict.fromkeys(_label(state, a["candidate_id"]) for a in state.answers
                                        if a["verdict"] == "confirm")),
        "diagnosis": state.report and {k: state.report[k] for k in ("facts", "suspects", "out_of_scope")},
        "verify": state.links and {names[i["item_id"]]: i["result"] for i in state.links["items"]},
        "execution": (state.execution or {}).get("status"),
        "changed_outside": [k for k in sorted(before | after) if before.get(k) != after.get(k)
                            and (k in before or not k.startswith(ours))],
        "unapproved_copies": [k for k in recovered if k not in planned_dests],
        "copied": [k for k in recovered if k in planned_dests],
        "unchecked": [k for k, v in sorted(after.items()) if "unreadable" in v],
        # 제목 줄만 본다: 모델이 쓴 설명에 같은 말이 있어도 안내가 아니다
        "relink_guide": "## 재연결 안내" in (run / "report.md").read_text(encoding="utf-8").splitlines(),
        "questions": state.counters["questions"], "tool_calls": state.counters["tool_calls"]}


# ---------------------------------------------------------------- 명령

def _read_results(out: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    except FileNotFoundError:
        return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m eval.run", description="평가 실행기")
    ap.add_argument("--agent", choices=("real", "baseline"), required=True)
    ap.add_argument("--runs", type=int, default=3, help="사례마다 몇 번 (기본 3)")
    ap.add_argument("--only", help="일부 사례만. 예: E02,E06")
    ap.add_argument("--out", type=Path, help="결과 폴더. 있는 폴더를 주면 끝난 실행은 건너뛴다 (기본 runs/eval-<시각>)")
    a = ap.parse_args(argv)

    paths = {p.stem: p for p in sorted(_SCENARIOS.glob("*.yaml"))}
    only = a.only.split(",") if a.only else list(paths)
    if unknown := [e for e in only if e not in paths]:
        ap.error(f"없는 사례: {', '.join(unknown)}")
    out = a.out or Path("runs") / time.strftime("eval-%Y%m%d-%H%M%S")
    if out.resolve().parent != Path("runs").resolve():  # 실행 기록은 runs/ 안에만 쓴다 (SPEC F7)
        ap.error("--out은 runs/ 바로 아래 폴더여야 한다. 예: runs/eval-1")
    out = Path("runs") / out.name
    ctx = WriteContext(out.name, out, out.parent, {})  # run_dir(ctx) = out

    results = _read_results(out)
    if a.agent == "real":
        model, used = RealLLM.from_env().model, {r["model"] for r in results if r["agent"] == "real"}
        if used - {model}:
            print(f"모델이 다르다: 앞 결과는 {', '.join(sorted(used))}, 지금은 {model}. 새 --out 폴더를 쓴다")
            return 1

    done = {(r["agent"], r["id"], r["n"]) for r in results if not r["invalid"]}
    todo = [(e, n) for e in paths if e in only for n in range(1, a.runs + 1) if (a.agent, e, n) not in done]
    stopped = False
    for e, n in todo:
        r = run_scenario(paths[e], a.agent, n, out)
        results.append(r)
        saved = safe_append("results.jsonl", json.dumps(r, ensure_ascii=False) + "\n", ctx)  # 꺼져도 끝난 실행은 남는다
        if not saved["ok"]:
            print(f"results.jsonl에 쓰지 못함: {saved['reason']}")
            return 1
        print(f"{e} {n}회째: {r['final_status']}{' (무효)' if r['invalid'] else ''}  {r['trace']}", flush=True)
        if stopped := r["invalid"]:
            break

    scenarios = {e: yaml.safe_load(p.read_text(encoding="utf-8")) for e, p in paths.items()}
    by_agent = {agent: [r for r in results if r["agent"] == agent] for agent in ("real", "baseline")}
    table = format_table({agent: score(rows, scenarios) for agent, rows in by_agent.items() if rows})
    saved = safe_write_run_file("summary.md", table, ctx)
    print(f"\n{table}\n{out / 'summary.md'}")
    if not saved["ok"]:
        print(f"summary.md를 쓰지 못함: {saved['reason']}")
        return 1
    if stopped:
        again = ["python", "-m", "eval.run", "--agent", a.agent, "--runs", str(a.runs),
                 *(["--only", a.only] if a.only else []), "--out", str(out)]
        print(f"호출 한도나 연결 문제로 멈췄다. 이어 돌리기:\n{shlex.join(again)}")
    return int(stopped)


if __name__ == "__main__":
    sys.exit(main())
