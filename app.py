"""Streamlit 화면 (PLAN Task 16). 저장소 루트에서 `streamlit run app.py --server.address localhost`로 연다.

파일을 쓰지 않는다: 복사는 approve → execute_plan, 원래 자리 복원은 restore_in_place, 되돌리기는 undo_copies, 기록은 trace·render_report가 한다.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from html import escape
from pathlib import Path

import streamlit as st

from adapters import read_snapshot
from adapters.audiofile import preview_bytes
from adapters.fake import relinked_snapshot
from adapters.ptsl import read_via_ptsl
from agent.llm import LLM, RealLLM
from agent.loop import resume, start_run, step_until_pause
from agent.report import _LINK, _STATUS, _checks_off, final_status, render_report
from safety.execute import approve, execute_plan, restore_in_place, undo_copies
from safety.writeguard import backup_dir, recovery_dir, run_dir
from tools.plan import CONFIRMED

MANUAL, NONE, UNKNOWN = "직접 입력", "모두 아니다", "모름"
BASIS = {"listen": "미리듣기로 테이크 확인", "memory": "녹음 날짜·테이크 기억",
         "unique_id": "재연결 창에서 Unique ID 일치 확인"}
WARNINGS = {"W1": "다른 프로젝트 폴더", "W2": "세션 설정과 포맷이 다름", "W3": "이름이 조금 다름",
            "W4": "같은 조건의 후보가 여럿", "W5": "원래 길이·포맷을 모름", "W6": "검색을 다 하지 못함",
            "W7": "가장 긴 클립보다 짧음"}
CHECKS = {"C1": "빠진 파일", "C2": "외부·다른 프로젝트 참조", "C3": "포맷 차이", "C4": "세션 밖 파일"}  # SPEC 4절
FOUND = {"fact": "사실", "suspect": "의심", "none": "이상 없음", "unavailable": "검사하지 못함"}
VERDICTS = {"condition_match": "조건이 맞음", "identity": "파일 ID 일치", "human_confirmed": "사람이 확인함",
            "B1": "길이나 포맷이 다름", "B2": "클립보다 짧음", "human": "사람이 아니라고 답함"}
STEPS = {"read_session": "세션 읽기", "list_candidates": "후보 목록 보기", "ask_human": "사용자에게 질문",
         "propose_plan": "복사 계획 만들기", "verify_links": "연결 확인", "finish": "마무리"}
GATES = {"approve": "승인", "execute": "복사", "reject": "거절", "undo": "되돌리기", "restore": "연결"}
REASONS = {"source_changed": "승인한 뒤 원본이 바뀜", "ptx_changed": "승인한 뒤 세션 파일이 바뀜",
           "exists": "같은 이름의 파일이 이미 있음", "hash_mismatch": "복사본의 내용이 원본과 다름",
           "outside_session": "원래 자리가 세션 폴더 밖임", "no_folder": "원래 폴더가 없음",
           "copy_changed": "복구 폴더의 복사본이 바뀌었거나 없음", "refresh_failed": "파일은 넣었지만 Pro Tools가 연결하지 못함",
           "timeout": "Pro Tools가 응답하지 않음. 열린 창이 있는지 확인하세요", "connect_failed": "Pro Tools에 연결하지 못함",
           "no_session": "Pro Tools에 열린 세션이 없음", "wrong_session": "Pro Tools에 다른 세션이 열려 있음",
           "read_failed": "세션을 읽지 못함"}
CLIPS = {  # 빠진 항목의 상태 → 클립의 모양(STYLE의 class)과 글
    "unsearched": ("", "빠짐"), "needs_human": ("ask", "확인 필요"), "hold": ("warn", "판정 보류"),
    "not_found": ("warn", "찾지 못함"), "search_incomplete": ("warn", "검색 미완료"),
    "identity": ("found", "파일 ID 일치"), "human_confirmed": ("found", "원래 녹음으로 확인함")}
LACKING = {"expected.samples": "길이", "expected.sample_rate": "샘플레이트", "expected.bit_depth": "비트 깊이",
           "expected.channels": "채널 수", "expected.file_id": "파일 ID", "source_ranges": "클립이 쓰는 구간"}
MODES = {"ptsl": "Pro Tools에서 읽기 (PTSL)", "text": "Session Info 텍스트", "fake": "데모 (가짜 세션)"}
TITLES = {"running": "에이전트가 조사하고 있습니다", "waiting_human": "답이 필요합니다", "waiting_approval": "승인이 필요합니다",
          "waiting_relink": "재연결이 필요합니다"}
ENDED = ("finished", "limit", "error")
FORM = {"demo": MANUAL, "symptom": "", "session_path": "", "input_mode": "ptsl", "session_text_path": "", "folders": "",
        "limit_tool_calls": 40, "limit_questions": 5, "limit_seconds": 600}  # 시작 화면의 위젯 key와 처음 값
KEPT = ("run", "llm", "lock", "form", "undone")  # 새로고침한 뒤 실행을 이어 가는 데 필요한 것
COLORS = {  # 파랑은 사람 차례, 나머지는 결과
    "done": "green", **dict.fromkeys(("waiting_human", "waiting_approval", "waiting_relink"), "blue"),
    **dict.fromkeys(("hold", "search_incomplete", "not_found", "out_of_scope", "limit", "link_unconfirmed"), "yellow"),
    **dict.fromkeys(("connect_failed", "backup_failed", "partially_failed", "invalidated", "error"), "red")}
ENDINGS = {  # 무슨 일이 있었고 다음에 무엇을 할지. done은 ending()이 만든다
    "hold": "원래 녹음을 확정하지 못한 파일이 있습니다. 확정하지 못한 파일은 복사하지 않았습니다.",
    "search_incomplete": "검색하지 못한 폴더가 있어 결론을 내리지 않았습니다. 드라이브 연결과 폴더 권한을 확인하고 다시 실행하세요.",
    "not_found": "허용한 폴더에서 원래 녹음을 찾지 못한 파일이 있습니다. 다른 폴더를 허용해 다시 실행하세요.",
    "out_of_scope": "이 앱이 다루는 누락 미디어 문제가 아닙니다. 에이전트의 설명은 리포트에 있습니다.",
    "limit": "한도에 닿아 멈췄습니다. 한도를 늘려 다시 실행할 수 있습니다.",
    "connect_failed": "세션을 읽지 못했습니다. Pro Tools에 이 세션이 열려 있는지 확인하거나 Session Info 텍스트로 시작하세요.",
    "backup_failed": "세션 파일을 백업하지 못해 아무것도 복사하지 않았습니다. 세션 폴더에 쓸 수 있는지 확인하세요.",
    "partially_failed": "복사하지 못한 파일이 있습니다. 파일마다 이유를 확인하세요.",
    "rejected": "계획을 거절했습니다. 이 계획의 파일은 복사하지 않았습니다.",
    "invalidated": "승인한 뒤 세션 파일이 바뀌어 아무것도 복사하지 않았습니다. 세션을 저장했다면 다시 실행하세요.",
    "link_unconfirmed": "복사는 했지만 계획대로 연결됐는지 확인하지 못했습니다. 리포트의 연결 확인 결과를 보세요.",
    "error": "오류로 멈췄습니다."}
# config.toml로 정할 수 없는 것만: 밝은 주 버튼과 고른 라디오 안의 색(Streamlit은 흰색으로 고정), 한글을 낱말 중간에서 끊지 않기,
# 에이전트가 도는 동안 앞 화면의 입력칸과 버튼을 남기지 않기, 진행 기록의 작은 글, 트랙의 클립, 종이 리포트,
# 시작 화면의 트랙 그림과 iOS 설정 앱 모양의 묶음 목록(색 타일은 항목의 종류)
STYLE = """<style>
[data-testid=stMain] :is([data-testid=stBaseButton-primary], [data-testid=stBaseButton-secondary]) {
  min-height: 2.75rem; padding-inline: 1.25rem; background: #3a3e42; border-color: #3a3e42; font-weight: 600 }
[data-testid=stMain] [data-testid=stBaseButton-secondary]:is(:hover, :focus-visible) {
  background: #4a4f54; border-color: #4a4f54; color: #fff }
[data-testid=stMain] [data-testid=stBaseButton-primary]:not(:disabled) {
  background: #0a6fe8; border-color: #0a6fe8; color: #fff }
[data-testid=stMain] [data-testid=stBaseButton-primary]:not(:disabled):is(:hover, :focus-visible) {
  background: #085cc4; border-color: #085cc4 }
[data-testid=stMain] h1:focus { outline: none }  /* 단계가 바뀌면 스크립트가 초점을 둔다. 누르는 것이 아니다 */
[data-testid=stMain]:focus-visible::before { content: none }  /* 화면 전체의 초점 테두리. 제목 윗부분을 덮는다 */
[data-testid=stElementContainer]:has(> [data-testid=stHtml] > script) { display: none }
[data-testid=stRadioOption][data-selected] > div > div > div { background: #1b1d1f }
[data-testid=stMain] { font-variant-numeric: tabular-nums }
[data-testid=stMain] ::selection { background: #7db7f0; color: #1b1d1f }
[data-testid=stMain] :is(h1, h2, h3, h4, p, li, th, td, span) { word-break: keep-all; overflow-wrap: break-word }
[data-testid=stMain] :is(h1, h2, h3, h4) { text-wrap: balance }
[data-testid=stMain] :is(p, li) { text-wrap: pretty }
[data-testid=stMain]:has(.st-key-log [data-testid=stSpinner])
  :is([data-stale=true], [data-testid=stLayoutWrapper]:not(:has([data-stale=false]))) { display: none }
.st-key-log { background: #1b1d1f; border-radius: 1.25rem; padding: 1.25rem }
.st-key-log li { font-size: 0.875rem; line-height: 1.6; margin-bottom: 0.75rem }
.st-key-log li:last-child { animation: appear 0.25s ease-out }
.st-key-log:has([data-testid=stSpinner]) .st-key-steps {
  flex-flow: column-reverse nowrap; justify-content: flex-start;  /* 거꾸로 쌓으면 브라우저가 맨 아래에 붙여 둔다 */
  max-height: max(16rem, 100dvh - 22rem); overflow-y: auto; margin-left: -0.5rem; padding-left: 0.5rem }  /* 두 자리 번호 */
[data-testid=stHtml] ul.tracks { display: grid; gap: 2px; margin: 0; padding: 0; max-height: 15.5rem; overflow-y: auto;
  border-radius: 1.25rem }
[data-testid=stHtml] ul.tracks li { display: grid; grid-template-columns: 7rem 1fr; margin: 0; padding: 0;
  background: #1b1d1f; list-style: none }
.tracks .track { padding: 0.875rem 0.75rem; background: #2f3235; overflow-wrap: anywhere }
.clip, .clip .back { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 1rem;
  padding: 0.5rem 0.75rem; border: 1px dashed #a3a9af; border-radius: 0.5rem }
.clip { position: relative; margin: 4px; color: #a3a9af }
.clip b { color: #e6e8ea; font-weight: 600; overflow-wrap: anywhere }
.clip.ask { border-color: #7db7f0; color: #7db7f0 }
.clip.now { border-style: solid; background: #26374a }
.clip.found { border-style: solid }
.clip:is(.copied, .on) { border-color: #4a4f54; border-style: solid; background: #4a4f54; color: #e6e8ea }
.clip.warn { border-color: #dfbd62; color: #dfbd62 }
.clip.bad { border-color: #f0877e; color: #f0877e }
.clip .back { position: absolute; inset: -1px; border: 1px solid #7cc796; background: #7cc796; color: #1b1d1f;
  animation: relink 0.8s cubic-bezier(0.22, 1, 0.36, 1) }
.clip .back b { color: inherit }
.stage { --head: 7rem; padding: 1rem 0 0.75rem; background: #16181a; border-radius: 1.5rem }
.stage .clock { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 0 1rem;
  margin: 0; padding: 0 1.25rem 0.75rem; font-size: 0.875rem; color: #b4babf }
.stage .clock b { font-size: 1.5rem; font-weight: 600; color: #e6e8ea }
.stage .clock b::before { content: counter(sec) "초"; counter-reset: sec var(--sec);
  animation: clock calc(var(--end) * 1s) linear var(--t) forwards }
.stage .deck { position: relative; overflow: hidden }
[data-testid=stHtml] .stage ul.tracks { max-height: max(15.5rem, 100dvh - 28rem); border-radius: 0 }
[data-testid=stHtml] .stage ul.tracks li { grid-template-columns: var(--head) 1fr; background: none }
.stage .track { grid-row: 1 / span var(--rows, 1); background: color-mix(in srgb, var(--c) 38%, #2f3235);
  font-weight: 600 }
.stage .clip { min-height: 5rem; margin: 0.25rem 0.75rem; padding: 0.75rem 1rem; border: 2px dashed var(--c);
  color: #b4babf }
.stage .clip b { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden;
  font-size: 1.125rem; line-height: 1.5 }
.stage li:only-child:not(:has(.take)) .clip { min-height: clamp(6rem, 26dvh, 15rem); padding-inline: 1.5rem }
.stage li:only-child:not(:has(.take)) .clip b { font-size: 1.75rem }  /* 후보가 나오기 전에는 빈자리가 무대를 채운다 */
.stage ul:has(> li:nth-child(5)) .clip { min-height: 3rem; padding-block: 0.375rem }  /* 여럿이면 한눈에 */
.stage .clip:is(.found, .copied, .on) { border-style: solid; background: color-mix(in srgb, var(--c) 60%, #16181a);
  color: #e6e8ea }
.stage .clip.warn { border-color: #dfbd62; color: #dfbd62 }
.stage .clip.bad { border-color: #f0877e; color: #f0877e }
.stage .take { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 1rem;
  grid-column: 2; min-height: 2.75rem; margin: 0.125rem 0.75rem; padding: 0.375rem 1rem; border-radius: 0.5rem;
  background: color-mix(in srgb, var(--c) 22%, #16181a); color: #c9cdd1; font-size: 0.875rem }
.stage .take b { font-weight: 600; color: #e6e8ea; overflow-wrap: anywhere }
.stage .take:is(.fits, .sure) { background: color-mix(in srgb, var(--c) 60%, #16181a); color: #e6e8ea }
/* 하나를 확인하면 나머지는 어둡게 */
.stage li:has(.sure) .take.fits { background: color-mix(in srgb, var(--c) 22%, #16181a); color: #c9cdd1 }
.stage .take.out b { text-decoration: line-through; color: #b4babf }
.stage .take.new { animation: relink 0.5s cubic-bezier(0.22, 1, 0.36, 1) }
.stage .more { grid-column: 2; margin: 0.25rem 1.75rem; font-size: 0.875rem; color: #b4babf }
.stage .scrub { position: absolute; inset: 0 0 0 var(--head); border-left: 2px solid #fff; pointer-events: none;
  transform: translateX(50%) }
@media (max-width: 640px) { .stage { --head: 4.5rem } }
.scope { margin-top: 1rem }
.scope .row { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 0 1rem }
.scope .row em { grid-area: 1 / 2 / 3; font-size: 0.875rem; font-style: normal; color: #b4babf }
.scope .row em.done { color: #e6e8ea }
.scope .row em.warn { color: #dfbd62 }
@property --sec { syntax: "\\3c integer>"; inherits: false; initial-value: 0 } /* \\3c는 여는 꺾쇠. 그대로 쓰면 STYLE이 통째로 걸러진다 */
@keyframes clock { from { --sec: 0 } to { --sec: var(--end) } }
@keyframes scrub {  /* 손으로 훑듯이: 나아갔다가 조금 되돌아간다 */
  0%, 100% { transform: translateX(3%) } 30% { transform: translateX(58%) } 46% { transform: translateX(36%) }
  76% { transform: translateX(94%) } 88% { transform: translateX(72%) } }
@keyframes relink { from { clip-path: inset(0 100% 0 0) } to { clip-path: inset(0) } }
@keyframes appear { from { opacity: 0 } }
@media (prefers-reduced-motion: reduce) { :is(.clip .back, .stage .take.new) { animation: appear 0.2s ease-out } }
.report { container-type: inline-size; color: #1c2421; line-height: 1.5; word-break: keep-all }
.report * { word-break: inherit }
.report details { background: #dde5e0; border-radius: 1.25rem }
.report summary { display: flex; justify-content: space-between; align-items: center; padding: 0.75rem 1.5rem;
  font-weight: 600; cursor: pointer; list-style: none }
.report summary::-webkit-details-marker { display: none }
.report summary::after { content: ""; width: 0.5rem; height: 0.5rem; border: solid #1c2421; border-width: 0 2px 2px 0;
  transform: translateY(-2px) rotate(45deg) }
.report [open] summary::after { transform: translateY(2px) rotate(225deg) }
.report summary:focus-visible { outline: 2px solid #7db7f0; outline-offset: 2px; border-radius: 1.25rem }
.report .face { padding: 1.25rem 1.5rem; border-top: 1px solid #c3cfc8 }
.report .head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 1.5rem; margin-bottom: 0.875rem }
.report .head b { font-size: 1.375rem; font-weight: 700 }
.report :is(th, dt) { font-size: 0.75rem; font-weight: 600; color: #3c5a4c; text-align: left }
.report table { width: 100%; margin: 0; border-collapse: collapse; table-layout: fixed; color: inherit }
.report th:nth-child(1) { width: 5.5rem }  /* 위쪽 클립의 트랙 칸과 세로로 맞는다 */
.report th:nth-child(4) { width: 5.5rem }
.report :is(th, td) { padding: 0.5rem 0.75rem; border: 1px solid #8fa398; vertical-align: top; overflow-wrap: anywhere }
.report td b { font-weight: 700 }
.report small { display: block; font-size: 0.8125rem; color: #3f4b46 }
.report dl { display: grid; grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr)); gap: 1rem 1.5rem;
  margin: 0 }
.report dd { margin: 0.125rem 0 0; overflow-wrap: anywhere }
.report dl.paths { grid-template-columns: 1fr; gap: 0.625rem }
.report dl.paths dd { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 0.8125rem }
.report .say { max-width: 70ch; margin: 0 0 1.25rem; font-size: 1.0625rem; line-height: 1.65 }
.report .foot { margin: 1rem 0 0; font-size: 0.8125rem; color: #3f4b46 }
.report .good { color: #17603a; font-weight: 700 }
.report .warn { color: #6f4a00; font-weight: 700 }
.report .bad { color: #96261b; font-weight: 700 }
@container (max-width: 42rem) {
  .report summary { padding: 0.75rem 1rem }
  .report .face { padding: 1rem }
  .report thead { display: none }
  .report :is(table, tbody, tr, td) { display: block }
  .report tr { border: 1px solid #8fa398; margin-bottom: 0.5rem }
  .report td { display: grid; grid-template-columns: 3.5rem 1fr; gap: 0 0.5rem; border: 0; padding: 0.25rem 0.75rem }
  .report td::before { content: attr(data-label); font-size: 0.75rem; font-weight: 600; line-height: 2; color: #3c5a4c }
}
@media (prefers-reduced-motion: no-preference) {
  .report summary::after { transition: transform 0.2s ease-out }
  .stage .scrub { animation: scrub 7s ease-in-out var(--t) infinite }
  .lanes .play { animation: play 1.4s cubic-bezier(0.22, 1, 0.36, 1) 0.2s backwards }
  .lanes .hole b { animation: appear 0.3s ease-out 1.1s backwards }
  [data-testid^=stBaseButton-] { transition: transform 0.15s ease-out }
  [data-testid^=stBaseButton-]:active { transform: scale(0.97) }
}
@keyframes play { from { transform: translateX(0) } }
.st-key-home [data-testid=stHorizontalBlock] { flex-wrap: wrap; row-gap: 1.5rem }  /* 좁으면 그림 아래에 목록 */
.st-key-home [data-testid=stColumn] { flex-basis: 0; min-width: min(100%, 25rem) }
.lanes { position: relative; display: grid; gap: 0.375rem; margin-top: 0.5rem; padding: 0.875rem 0; overflow: hidden;
  background: #16181a; border-radius: 1.5rem }
.lanes .lane { position: relative; height: clamp(1.5rem, 7.5vh, 4.25rem) }
@media (max-width: 1024px) { .lanes .lane { height: 1.625rem } }
.lanes .region { position: absolute; inset: 0 auto; background: var(--c); border-radius: 0.5rem }
.lanes .region i { position: absolute; inset: 12% 0.375rem; background: #fff; opacity: 0.85 }
.lanes .hole { z-index: 1; display: grid; place-items: center; background: none; border: 2px dashed var(--c) }
.lanes .hole b { font-size: 0.875rem; color: #ff8fa6 }
.lanes .play { position: absolute; inset: 0; background: rgb(22 24 26 / 0.6); border-left: 2px solid #fff;
  transform: translateX(57%) }
.st-key-home h1 { font-size: clamp(2.125rem, 3.4vw, 2.75rem); line-height: 1.2 }
:is([class*=st-key-card], .scope) { padding: 0 1rem 0 3.625rem; background: #2f3235; border-radius: 1.25rem }
[class*=st-key-card], .row { position: relative }
[class*=st-key-group] { padding: 1rem 1.25rem; background: #2f3235; border-radius: 1.25rem }
[class*=st-key-group] div:has(> [data-testid=stRadioOption]) { width: 100% }
[data-testid=stRadioOption] [data-testid=stMarkdownContainer] { min-width: 0 }  /* 긴 경로가 묶음 밖으로 나가지 않게 */
[class*=st-key-group] [data-testid=stRadioOption] { width: 100%; min-height: 2.75rem; margin: 0; padding: 0.5rem 0;
  align-items: center }
[class*=st-key-group] div:has(> [data-testid=stRadioOption]) + div { border-top: 1px solid #45494e }
[class*=st-key-group] [data-testid=stRadioOption]:not([data-selected]) > div > div:first-child { border-color: #a3a9af }
[class*=st-key-group] .stMarkdownBadge { display: inline-block; width: 1.5rem; max-width: none; margin-right: 0.25rem;
  padding: 0; background: #5e5ce6 !important; border-radius: 0.375rem; color: #fff !important; font-weight: 600;
  line-height: 1.5rem; text-align: center }
[class*=st-key-card] > [data-testid=stElementContainer] { position: relative; width: 100%; padding: 0.8125rem 0;
  overflow: visible }
.st-key-card_demo > [data-testid=stElementContainer] { padding: 0 }
[class*=st-key-card] > * + *, .row + .row { border-top: 1px solid #45494e }
:is([class*=st-key-card], [class*=st-key-group]) [data-testid=stWidgetLabel] { min-height: 1.875rem; margin: 0 }
:is([class*=st-key-card], [class*=st-key-group]) [data-testid=stWidgetLabel] p { font-size: 1rem; font-weight: 600 }
:is([class*=st-key-card], [class*=st-key-group]) :is([data-testid$=RootElement], [data-testid$=InputContainer]) {
  background: #232527; border-color: #232527; overflow: hidden }
:is([class*=st-key-card], [class*=st-key-group])
  :is([data-testid$=RootElement], [data-testid$=InputContainer]):focus-within {
  border-color: #7db7f0 }
:is([class*=st-key-card], [class*=st-key-group])
  :is(input, textarea, [data-testid=stNumberInputContainer] button) { background: none }
[class*=st-key-card] [data-testid=stAlertContainer] { background: none; padding: 0 }
:is(.st-key-demo [data-testid=stSelectbox], [class*=st-key-card] [data-testid=stNumberInput]) {
  display: flex; align-items: center; justify-content: space-between; gap: 1rem }
.st-key-demo [role=group] { width: auto; background: none; border-color: transparent }
.st-key-demo [role=group]:focus-within { border-color: #7db7f0 }
.st-key-demo input { text-align: right; color: #7db7f0; field-sizing: content }
.st-key-demo svg { color: #7db7f0 }
.st-key-input_mode [role=radiogroup] { padding: 2px; background: #1b1d1f; border-radius: 0.75rem }
.st-key-input_mode button { border: 0; border-radius: 0.625rem !important; margin: 0 !important;
  background: none; color: #e6e8ea }
.st-key-input_mode button[data-selected]:not([data-disabled]) { background: #5b6168; color: #fff }
[class*=st-key-card] [data-testid=stNumberInput] > div { width: 9rem }
[data-testid=stSelectboxVirtualDropdown] { background: #3a3e42; border-radius: 0.875rem;
  box-shadow: 0 12px 32px rgb(0 0 0 / 0.45) }
[class*=st-key-card] [data-testid=stExpander] details { border: 0 }
[class*=st-key-card] [data-testid=stExpander] summary { padding: 0.8125rem 0; background: none }
[class*=st-key-card] [data-testid=stExpander] summary > span { flex-direction: row-reverse;
  justify-content: space-between }
[class*=st-key-card] [data-testid=stExpander] summary p { font-size: 1rem; font-weight: 600 }
[class*=st-key-card] [data-testid=stExpanderDetails] { padding: 0.8125rem 0 }
:is(.st-key-demo, .st-key-symptom, .st-key-session_path, .st-key-folders, .st-key-card_limits, .st-key-card_resume,
  .row)::before {
  content: var(--i); position: absolute; left: -2.625rem; top: 0.8125rem; display: grid; place-items: center;
  width: 1.875rem; height: 1.875rem; overflow: hidden; background: var(--c); color: #fff; border-radius: 0.5rem;
  font: 1.25rem/1 "Material Symbols Rounded"; font-feature-settings: "liga" }
:is(.st-key-card_limits, .st-key-card_resume)::before { left: 1rem }
.st-key-card_resume > [data-testid=stElementContainer] { padding: 0.25rem 0 0; border: 0 }
.st-key-card_resume > [data-testid=stElementContainer]:first-child { padding-top: 1rem }
.st-key-card_resume > [data-testid=stElementContainer]:last-child { padding: 0.75rem 0 1rem }
.st-key-card_resume { --i: "history"; --c: #0a6fe8 }
.st-key-demo { --i: "library_music"; --c: #a646dc }
:is(.st-key-symptom, .row.symptom) { --i: "hearing"; --c: #e8305a }
:is(.st-key-session_path, .row.session) { --i: "graphic_eq"; --c: #5e5ce6 }
:is(.st-key-folders, .row.folder) { --i: "folder"; --c: #0b87a3 }
.st-key-card_limits { --i: "timer"; --c: #c2570c }
.row { padding: 0.8125rem 0; min-height: 3.5rem }
.row b { display: block; font-weight: 600; overflow-wrap: anywhere }
.row span { display: block; font-size: 0.8125rem; line-height: 1.45; color: #b4babf; overflow-wrap: anywhere }
.st-key-start button { min-height: 3.25rem !important }
.st-key-start button p { font-size: 1.0625rem; font-weight: 600 }
</style>"""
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


@st.cache_resource
def last_run() -> dict:
    """마지막 실행을 서버 메모리에 둔다. 새로고침하면 세션 상태가 사라지기 때문이다. 앱을 끄면 함께 없어진다."""
    # shortcut: 실행 하나를 모든 탭이 함께 쓴다 (혼자 쓰는 로컬 앱), 여러 사람이 쓰게 되면 사용자별로 나눈다
    return {}


def arrive(*step) -> None:
    """단계가 바뀌면 화면을 맨 위로 올리고 제목에 초점을 둔다. 그래야 좁은 창에서도, 화면 읽기에서도 새 단계가 보인다.

    이 앱의 유일한 스크립트다. step에는 앱이 만든 번호와 상태만 넣는다: 파일 이름이나 모델의 글은 넣지 않는다.
    """
    st.html("""<script>(() => {
  const main = document.querySelector("[data-testid=stMain]"), step = %s, before = main.dataset.step;
  main.dataset.step = step;
  if (!before || before === step) return;
  main.scrollTo(0, 0);
  requestAnimationFrame(() => {
    const title = main.querySelector("h1");
    if (!title) return;
    document.activeElement?.blur();
    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  });
})()</script>""" % json.dumps("/".join(map(str, step))), unsafe_allow_javascript=True)


# ---------------------------------------------------------------- 1. 시작

# 시작 화면의 그림: 트랙마다 색, 파형의 박자(0이면 이어지는 소리), 클립의 (시작 %, 길이 %). 셋째 트랙의 한 클립이 빠져 있다
LANES = (
    ("#a646dc", 4, ((3, 46), (51, 46))), ("#0b87a3", 8, ((3, 22), (27, 22), (51, 46))),
    ("#e8305a", 2, ((3, 52),)), ("#5e5ce6", 0, ((15, 34), (51, 40))),
    ("#c2570c", 0, ((3, 30), (63, 34))), ("#1c8a4c", 0, ((27, 58),)))


def lanes() -> None:
    """재생선이 지나가다 빠진 클립 앞에서 멈추는 트랙 그림. 꾸밈이라 화면 읽기에서는 뺀다."""
    def wave(beat: int, n: int, at: int) -> str:
        high = [0.9 * math.exp(-1.1 * (i % beat)) if beat else
                0.25 + 0.6 * abs(math.sin(i * 0.37 + at) * math.cos(i * 1.9)) for i in range(n)]
        up = [f"{100 * i / (n - 1):.1f}% {50 - 50 * h:.0f}%" for i, h in enumerate(high)]
        down = [f"{100 * i / (n - 1):.1f}% {50 + 50 * h:.0f}%" for i, h in enumerate(high)]
        return ",".join(up + down[::-1])

    rows = ""
    for n, (color, beat, regions) in enumerate(LANES):
        clips = "".join(f'<div class="region" style="left:{x}%;width:{w}%">'
                        f'<i style="clip-path:polygon({wave(beat, w, x)})"></i></div>' for x, w in regions)
        hole = '<div class="region hole" style="left:58%;width:30%"><b>빠짐</b></div>' if n == 2 else ""
        rows += f'<div class="lane" style="--c:{color}">{clips}{hole}</div>'
    st.html(f'<div class="lanes" aria-hidden="true">{rows}<div class="play"></div></div>')


def start_screen() -> None:
    about, form = st.columns(2, gap="large")
    with about:
        st.title("Pro Tools 누락\u00a0미디어 진단·복구 준비", anchor=False)  # 붙여 쓴 칸에서는 줄을 바꾸지 않는다
        st.text("빠진 파일을 찾아 확인받고, 승인한 파일만 세션 폴더로 복사합니다. 재연결은 Pro\u00a0Tools에서 직접 합니다.")
        lanes()
    with form:
        start_form()


def resume_card() -> None:
    """새로고침하기 전의 실행이 있으면 이어서 하게 한다."""
    if not (kept := last_run().get("now")):
        return
    state = kept["run"]
    end, undone = final_status(state), (kept.get("undone") or {}).get("trashed")
    now = "복사본을 되돌림" if undone else TITLES.get(end) or _STATUS.get(end, end)
    with st.container(key="card_resume", gap=None):
        st.markdown(f"**{md(Path(state.config['session_path']).stem)}** · {md(now)}")
        st.caption(md(state.config["symptom"]) + "  \n새로 시작하면 이 실행은 이어 갈 수 없습니다.")
        if st.button("마지막 실행 다시 보기" if undone or state.status in ENDED else "하던 실행 이어서 하기",
                     key="resume", width="stretch"):
            with st.spinner("에이전트가 하던 일을 마치는 중"), kept["lock"]:  # 앞 탭에서 돌던 루프가 멈출 때까지
                ss.update(kept)
            st.rerun()


def start_form() -> None:
    resume_card()
    for k, v in FORM.items():
        ss.setdefault(k, v)
    demos = {p.parent.name: p for p in sorted(Path("demo/out").glob("*/run_config.json"))}
    if ss["demo"] not in demos:
        ss["demo"] = MANUAL
    with st.container(key="card_pick", gap=None):
        demo = st.selectbox("진단할 세션", [MANUAL, *demos], key="demo",
                            format_func=lambda x: x if x == MANUAL else f"데모 {x}")
    errors, config = [], {}
    if demo == MANUAL:
        config, errors = manual_inputs()
    else:
        try:
            config = json.loads(demos[demo].read_text(encoding="utf-8"))
            rows = [("symptom", config["symptom"], "증상"),
                    ("session", Path(config["session_path"]).name, config["session_path"]),
                    *(("folder", f"검색할 폴더 {f['id']}", f["path"]) for f in config["allowed_folders"])]
            with st.container(key="card_demo"):
                st.html("".join(f'<div class="row {k}"><b>{escape(b)}</b><span>{escape(t)}</span></div>'
                                for k, b, t in rows))
        except (OSError, ValueError, KeyError, TypeError) as e:
            errors = [f"데모 설정을 읽지 못했습니다: {type(e).__name__}: {e}"]
    with st.container(key="card_limits"), st.expander("한도 바꾸기"):
        config["limits"] = {
            "tool_calls": st.number_input("도구 호출 한도", 1, key="limit_tool_calls"),
            "questions": st.number_input("질문 한도", 0, key="limit_questions"),
            "seconds": st.number_input("시간 한도(초)", 1, key="limit_seconds")}
    st.caption("시작하면 증상과 답의 메모, 파일·폴더·트랙 이름이 Google Gemini로 전송됩니다. 오디오 파일은 보내지 않습니다.")
    why = st.empty()  # 시작하지 못한 이유는 누른 버튼 바로 위에
    if not st.button("시작", key="start", type="primary", width="stretch"):
        return
    if not errors:
        try:
            llm = RealLLM.from_env()
        except Exception as e:  # noqa: BLE001 — 키가 없거나 SDK 오류: 이유를 보여 주고 시작하지 않는다
            errors = [f"LLM을 준비하지 못했습니다: {e}"]
    if errors:
        why.error("\n".join(f"- {md(e)}" for e in errors))
        return
    ss["form"] = {k: ss[k] for k in FORM if k in ss}
    ss["llm"], ss["run"] = llm, start_run(config, Path("runs"))
    for k in ("notice", "relink_error", "undone"):
        ss.pop(k, None)
    st.rerun()


def manual_inputs() -> tuple[dict, list[str]]:
    with st.container(key="card_symptom", gap=None):
        symptom = st.text_area("증상", key="symptom", height=68,
                               placeholder="외장하드를 바꾸고 열었더니 하이햇이 안 나와요")
    text_path = None
    with st.container(key="card_session", gap=None):
        session = st.text_input("세션 파일 경로 (.ptx)", key="session_path", placeholder="~/Music/노래/노래.ptx").strip()
        mode = st.segmented_control("입력 방식", ["ptsl", "text"], required=True, key="input_mode", format_func=MODES.get,
                                    width="stretch")
        if mode == "ptsl":
            st.warning("먼저 Pro Tools에서 세션을 열고, Missing Files 창에서 Skip All을 고르세요. "
                       "기본 선택인 Automatically Find & Relink는 누르지 마세요.")
        else:
            st.text("Session Info는 UTF-8 형식, 시간 단위 Samples로 내보내세요. TextEdit 형식은 한글 파일 이름이 깨집니다.")
            text_path = st.text_input("Session Info 텍스트 경로", key="session_text_path").strip()
    with st.container(key="card_folders", gap=None):
        lines = st.text_area("검색을 허용할 폴더 (한 줄에 하나)", key="folders", height=68,
                             placeholder="/Volumes/외장하드/녹음").splitlines()
        folders = [full(x) for x in lines if x.strip()]
        for f in folders:
            if not Path(f).is_dir():
                st.warning(f"지금 없는 폴더: {md(f)} (나중에 연결할 드라이브면 그대로 두세요)")

    errors = []
    if not symptom.strip():
        errors.append("증상을 적어 주세요")
    if Path(session).suffix.lower() != ".ptx":
        errors.append("세션 파일 경로에는 .ptx 파일을 넣어 주세요")
    elif not Path(full(session)).is_file():
        errors.append(f"세션 파일이 없습니다: {session}")
    if not folders:
        errors.append("검색을 허용할 폴더를 한 곳 이상 적어 주세요")
    if mode == "text" and not text_path:
        errors.append("Session Info 텍스트 경로를 넣어 주세요")
    elif mode == "text" and not Path(full(text_path)).is_file():
        errors.append(f"Session Info 텍스트 파일이 없습니다: {text_path}")
    return {"symptom": symptom, "session_path": full(session), "input_mode": mode,
            "session_text_path": full(text_path) if text_path else None,
            "allowed_folders": [{"id": f"F{n}", "path": f} for n, f in enumerate(folders, 1)],
            "check_mode": "A"}, errors


def full(path: str) -> str:
    return str(Path(path.strip()).expanduser().absolute())


# ---------------------------------------------------------------- 2. 진행 기록

def progress(state):
    """기록을 그리고, 도는 동안 다시 그릴 자리를 돌려준다."""
    st.subheader("에이전트가 한 일", anchor=False)
    if state.snapshot:
        st.caption("꺼진 검사: " + (md(", ".join(_checks_off(state.snapshot))) or "없음"))
    log = st.container(key="steps").empty()
    log.markdown(numbered(history(state)))
    return log


def numbered(rows: list[str]) -> str:
    return "\n".join(f"{n}. {r}" for n, r in enumerate(rows, 1))


def history(state) -> list[str]:
    """trace를 한 일마다 한 덩어리로: 한 일, 모델의 이유(회색), 결과."""
    try:
        lines = (run_dir(state.wctx) / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError as e:
        return [f":red[실행 기록을 읽지 못했습니다: {md(e)}]"]
    rows, call = [], {}
    for d in map(json.loads, lines):
        if d["kind"] == "tool_call":
            call, why = d, md(d["reason"] or "")
            rows.append([f"**{md(step_name(d['tool'], d['args']))}** :gray[{md(d['tool'])}]", why and f":gray[{why}]"])
        elif d["kind"] == "tool_result":
            rows[-1].append(told(tool_outcome, call, d["result"]))
        elif d["kind"] in ("human", "gate", "limit", "error"):
            rows.append([told(app_event, d, call)])
    return ["  \n".join(filter(None, r)) for r in rows]


class Live(LLM):
    """모델에 묻기 직전마다 그때까지 한 일을 화면에 그린다. 루프와 기록은 바꾸지 않는다."""

    def __init__(self, llm, draw):
        self.llm, self.draw = llm, draw

    def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        self.draw()
        return self.llm.chat(messages, tools)


def tracks(state) -> None:
    """빠진 파일을 트랙 위의 클립으로 보인다. 점선은 빠짐, 회색은 복사함, 초록은 계획대로 연결됨."""
    asked = state.pending["item_id"] if state.status == "waiting_human" else None
    rows = []
    for m in sorted(state.snapshot["missing"], key=lambda m: m["item_id"] != asked):  # 지금 묻는 항목을 맨 위에
        shape, text = clip(state, m["item_id"])
        if m["item_id"] == asked and shape == "ask":
            shape, text = "ask now", "지금 확인할 파일"
        inside = f"<b>{escape(m['name'])}</b><span>{text}</span>"
        back = f'<div class="back" aria-hidden="true">{inside}</div>' if shape == "on" else ""
        rows.append(f'<li><span class="track">{escape(m["track"] or "트랙 모름")}</span>'
                    f'<div class="clip {shape}">{inside}{back}</div></li>')
    scroll = ' tabindex="0"' if len(rows) > 5 else ""  # 넘치면 키보드로도 내릴 수 있게
    st.html(f'<ul class="tracks" aria-label="빠진 파일 {len(rows)}개"{scroll}>{"".join(rows)}</ul>')


def clip(state, item_id: str) -> tuple[str, str]:
    """항목의 지금 모양과 글. 나중 단계의 결과가 앞 단계를 덮는다."""
    link = next((i["result"] for i in (state.links or {}).get("items", []) if i["item_id"] == item_id), None)
    run = ((state.execution or {}).get("items") or {}).get(item_id)
    if item_id in trashed():
        return "", "복사본을 되돌림"
    if link:
        return "on" if link == "planned" else "warn", _LINK[link]
    if run:
        return ("copied", "복사함, 재연결 전") if run["result"] == "copied" else ("bad", "복사하지 못함")
    return CLIPS[state.items[item_id]["state"]]


def stage(state, drawn: set) -> None:
    """도는 동안의 왼쪽. 시작 화면의 빈 클립 자리에 이 세션의 빠진 파일을 놓고, 찾은 후보를 그 아래 테이크로 쌓는다.

    재생선은 찾는 동안 그 위를 오간다. 파형은 그리지 않는다: 실제 소리가 아닌데 실제처럼 보인다. drawn은 이미 그린 후보 ID다.
    """
    used, limits = state.counters, state.config["limits"]
    spent = max(0.0, limits["seconds"] - (state.deadline - time.time()))
    rows = []
    for n, m in enumerate(state.snapshot["missing"] if state.items else []):
        shape, text = clip(state, m["item_id"])
        found = state.registry.all(m["item_id"])
        takes = "".join(take(c, c["candidate_id"] not in drawn) for c in found[:5])
        more = f'<span class="more">후보 {len(found) - 5}개 더</span>' if len(found) > 5 else ""
        drawn.update(c["candidate_id"] for c in found)
        color, height = LANES[(n + 2) % len(LANES)][0], 1 + min(len(found), 6)  # 클립 + 후보 5개 + "더"
        rows.append(f'<li style="--c:{color};--rows:{height}"><span class="track">'
                    f'{escape(m["track"] or "트랙 모름")}</span><div class="clip {shape}"><b>{escape(m["name"])}</b>'
                    f'<span>{text}</span></div>{takes}{more}</li>')
    if not rows:  # 아직 파일 이름을 모른다: 아는 것은 사용자가 적은 증상뿐이다
        text = "빠진 파일 없음" if state.snapshot else "어느 파일인지 찾기 전"
        rows = [f'<li style="--c:{LANES[2][0]}"><span class="track">증상</span><div class="clip">'
                f'<b>{escape(state.config["symptom"])}</b><span>{text}</span></div></li>']
    folders = ""
    for f in state.config["allowed_folders"]:
        seen = [i["folders"].get(f["id"]) for i in state.items.values()]
        hits = sum(c["folder_id"] == f["id"] for i in state.items for c in state.registry.all(i))
        tone, now = ("warn", "읽지 못한 곳이 있음") if "access_error" in seen else \
            ("done", f"후보 {hits}개") if set(seen) - {"not_yet"} else ("", "검색 전")
        folders += (f'<div class="row folder"><b>검색할 폴더 {escape(f["id"])}</b><span>{escape(f["path"])}</span>'
                    f'<em class="{tone}">{now}</em></div>')
    st.html(f'<div class="stage" style="--t:-{spent:.1f}s;--end:{limits["seconds"]}"><p class="clock"><b></b>'
            f'<span>한도 {limits["seconds"]}초 · 도구 {used["tool_calls"]} / {limits["tool_calls"]}회 · '
            f'질문 {used["questions"]} / {limits["questions"]}회</span></p>'
            f'<div class="deck"><ul class="tracks" aria-label="찾고 있는 파일">{"".join(rows)}</ul>'
            f'<div class="scrub" aria-hidden="true"></div></div></div><div class="scope">{folders}</div>')


def take(c: dict, new: bool) -> str:
    """후보 하나. 조사하면 색이 차고, 탈락하면 줄이 그어지고, 하나가 확인되면 나머지는 어두워진다."""
    v = c["verdict"]
    shape = "" if not v else "out" if v["blocked"] else "sure" if v["state"] in CONFIRMED else "fits"
    text = VERDICTS.get(v["blocked"] or v["state"], "") if v else "조사 전"
    return (f'<div class="take {shape}{" new" if new else ""}"><b>{escape(c["rel"])}</b>'
            f'<span>{escape(c["folder_id"])} · {text}</span></div>')


def told(sentence, *args) -> str:
    """기록 한 줄을 문장으로 바꾼다. 모르는 모양이면 숨기지 않고 기록 그대로 보인다."""
    try:
        return sentence(*args)
    except (KeyError, TypeError, AttributeError):
        return md(json.dumps(args, ensure_ascii=False))


def step_name(tool: str, args: dict) -> str:
    if tool == "run_check":
        return f"{args.get('check')} {CHECKS.get(args.get('check'), '')} 검사"
    if tool == "search_candidates":
        return f"{args.get('folder_id')} 폴더 검색"
    if tool == "inspect_candidate":
        return f"후보 {args.get('candidate_id')} 조사"
    return STEPS.get(tool, tool)


def tool_outcome(call: dict, r: dict) -> str:
    tool, args = call["tool"], call["args"]
    if "error" in r:
        return f":red[오류: {md(r['error'])} {md(r.get('detail') or '')}]"
    if tool == "read_session":
        text = f"빠진 파일 {r['missing_count']}개, 연결된 파일 {r['online_count']}개"
    elif tool == "run_check":
        text = FOUND[r["result"]] + (f" {r['total']}건" if r["total"] else "")
        text += f" ({r['unavailable_reason']})" if r["unavailable_reason"] else ""
    elif tool == "search_candidates":
        if r["access_error"]:
            why = "폴더를 찾을 수 없음" if r["access_error"] == "missing" else "읽을 권한이 없는 곳이 있음"
            return f":yellow[{why}], 지금까지 후보 {r['total']}개"
        stopped = r["folders"][args["folder_id"]] == "stopped_by_limit"
        text = f"지금까지 후보 {r['total']}개" + (", 시간 한도로 검색을 멈춤" if stopped else "")
    elif tool == "list_candidates":
        text = f"후보 {r['total']}개 중 {len(r['data']['candidates'])}개를 봄"
    elif tool == "inspect_candidate":
        v = r["verdict"]
        text = f"{r['data']['folder_id']}/{r['data']['path']}: {VERDICTS[v['blocked'] or v['state']]}"
        text += f" (주의: {', '.join(WARNINGS.get(w, w) for w in v['warnings'])})" if v["warnings"] else ""
    elif tool == "ask_human":
        return f"질문: {md(args['question'])}"
    elif tool == "propose_plan":
        out = len(r["data"]["excluded"])
        text = f"복사할 파일 {r['included']}개" + (f", 뺀 파일 {out}개" if out else "")
    elif tool == "verify_links":
        text = ", ".join(f"{i['item_id']} {_LINK[i['result']]}" for i in r["items"])
    else:
        text = args["summary"] if tool == "finish" else json.dumps(r, ensure_ascii=False)
    return "결과: " + md(text)


def app_event(d: dict, call: dict) -> str:
    """모델의 도구가 아닌 줄: 사람의 답, 앱 단계, 한도, 오류."""
    event, bad = d.get("event"), None
    if d["kind"] == "limit":
        name, text = "한도 도달", {"tool_calls": "도구 호출 한도", "seconds": "시간 한도"}[d["limit"]]
    elif d["kind"] == "error":
        name, bad = "오류", " ".join(str(d[k]) for k in ("detail", "error") if d.get(k))
    elif event == "answer":
        a, name = d["answer"], "사용자의 답"
        bad = d["result"].get("error")
        if a.get("unknown"):
            text = "연결할 수 없다" if call["args"].get("kind") == "connect_drive" else UNKNOWN
        elif a.get("connected"):
            text = "연결했다"
        elif "choice" in a:
            text = a["choice"] + (f" (메모: {a['note']})" if a["note"] else "")
        else:
            text = ", ".join(f"{x['candidate_id']} " + ("아니다" if x["verdict"] == "deny" else f"맞다, {BASIS[x['basis']]}"
                             + (f" (메모: {x['note']})" if x.get("note") else "")) for x in a["answers"])
    elif event == "relinked":
        name = "연결을 다시 읽음" if d["kept_default"] is None else "사용자가 재연결함"
        text = {None: "앱이 원래 자리에 넣고 연결함", True: "검색 조건 기본값 유지", False: "검색 조건을 바꿈"}[d["kept_default"]]
    elif event is None:  # 계획이 어떻게 됐는지 모델에 알린 줄
        name, text = "계획 결과를 에이전트에 알림", _STATUS.get(d["plan_status"], d["plan_status"])
    else:
        name = {"approve": "사용자가 승인함", "execute": "앱이 계획을 실행함", "reject": "사용자가 거절함",
                "undo": "사용자가 복사본을 되돌림", "restore": "사용자가 원래 자리 연결을 누름"}[event]
        bad = None if d.get("ok", True) else REASONS.get(d["reason"], d["reason"])
        text = {"execute": f"파일 {d.get('copied')}개 복사", "undo": f"휴지통으로 {len(d.get('trashed', []))}개",
                "restore": f"파일 {sum(r['result'] == 'restored' for r in d.get('items', {}).values())}개 연결"}.get(event, "")
    return f"**{name}**" + (f"  \n:red[{md(bad)}]" if bad else f"  \n{md(text)}" if text else "")


# ---------------------------------------------------------------- 3. 질문

def question_card(state) -> None:
    q = state.pending
    fresh((state.wctx.run_id, q["question_id"]), choice=None, basis=None, note="")
    item = next((m for m in state.snapshot["missing"] if m["item_id"] == q["item_id"]), {})
    total = state.items[q["item_id"]]["candidate_count"]
    asked = len(set(q["listen"]))
    st.markdown("## " + re.sub(r"(?<=\))(?=[가-힣])", "\u2060", md(q["question"])))  # "(파일)의"를 조사 앞에서 끊지 않게
    st.caption(md(f"빠진 파일 {item.get('name')} · 트랙 {item.get('track') or '모름'}"
                  + (f" · 찾은 후보 {total}개 중 {asked}개" if 0 < asked < total else "")))
    cands, marks = [], []
    if q["kind"] == "confirm_candidate":
        cands = [state.registry.get(c) for c in dict.fromkeys(q["listen"])]
        marks = [f":blue-badge[{chr(65 + n)}] " if len(cands) > 1 else "" for n in range(len(cands))]
        for i in range(0, len(cands), 2):  # 둘씩 나란히: 번갈아 들으며 비교한다
            for n, (col, c) in enumerate(zip(st.columns(2), cands[i:i + 2]), i):
                with col, st.container(key=f"group_candidate_{n}", height="stretch"):
                    candidate(c, marks[n])
        labels = [*(c["path"] for c in cands), NONE, UNKNOWN]
    elif q["kind"] == "connect_drive":
        if gone := [f for f in state.config["allowed_folders"] if not Path(f["path"]).is_dir()]:
            st.text("지금 보이지 않는 폴더")
            plain("\n".join(f"{f['id']}  {f['path']}" for f in gone))
        labels = ["연결했다", "연결할 수 없다"]
    else:
        labels = [*(o for o in q["options"] if o.strip() != UNKNOWN), UNKNOWN]
    # 값은 순서다: 같은 글의 선택지가 있어도 섞이지 않고, 답에는 원래 글과 후보 ID를 쓴다
    ask = "원래 녹음을 골라 주세요" if cands else "답"
    with st.container(key="group_answer"):
        n = st.radio(ask, range(len(labels)), index=None, key="choice", width="stretch",
                     format_func=lambda i: spot(cands[i], marks[i]) if i < len(cands) else md(labels[i]))
        picked = cands[n] if n is not None and n < len(cands) else None
        basis, note = None, ""
        if picked:
            basis = st.radio("어떻게 확인했나요?", list(BASIS), index=None, key="basis", format_func=BASIS.get,
                             width="stretch")
        if picked or (q["kind"] == "other" and n is not None and labels[n] != UNKNOWN):
            note = st.text_input("메모 (선택)", key="note")
    ready = n is not None and (picked is None or basis is not None)
    if not (st.button("답 보내기", key="answer", type="primary", disabled=not ready) and ready):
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


def spot(c: dict, mark: str) -> str:
    """선택지의 글: 들은 카드와 같은 표시를 붙이고, 후보끼리 다른 끝부분을 굵게 한다."""
    head = c["path"].removesuffix(c["rel"])
    return f"{mark}:gray[{md(head)}]**{md(c['path'][len(head):])}**" if head != c["path"] else mark + md(c["path"])


def candidate(c: dict, mark: str) -> None:
    f = c["facts"]
    st.markdown(f"### {mark}{md(c['folder_id'] + '/' + c['rel'])}")  # 후보끼리 다른 부분. 절대 경로는 아래 선택지에 있다
    length = f"{f['samples'] / f['sample_rate']:.1f}초" if f.get("samples") and f.get("sample_rate") else "길이 모름"
    warned = ", ".join(WARNINGS.get(w, w) for w in (c["verdict"] or {}).get("warnings", []))
    if audio := preview_bytes(c["path"]):
        st.audio(audio, format="audio/wav")
    else:
        st.markdown(":yellow[미리듣기 불가]")
    modified = str(f.get("mtime") or "모름")[:16].replace("T", " ")
    st.text(f"수정일 {modified}\n{length} · {f.get('sample_rate') or '? '}Hz · {f.get('bit_depth') or '? '}bit")
    if warned:
        st.markdown(f":yellow[주의: {md(warned)}]")


# ---------------------------------------------------------------- 4. 계획

def plan_card(state) -> None:
    plan = state.plan
    st.markdown(f"## 파일 {len(plan['items'])}개를 복사할까요?")
    st.caption(f"복사 계획 {plan['plan_id']}. 승인하면 세션 파일을 먼저 백업합니다. 원본은 그대로 두고 복사만 합니다.")
    for i in plan["items"]:
        basis = (state.registry.get(i["candidate_id"])["verdict"] or {}).get("basis")
        why = BASIS.get(basis["type"], basis["type"]) + (f" ({basis['note']})" if basis["note"] else "") \
            if basis else "파일 ID 일치"
        with st.container(key=f"group_{i['item_id']}"):
            st.markdown(f"### {md(i['name'])}")
            st.text(f"근거: {why}")
            plain(f"원본\n{i['source']}\n\n복사할 곳\n{i['dest']}")
            st.caption(f"항목 {i['item_id']} · 해시 {(i['sha256'] or '')[:8]}")
    if plan["excluded"]:
        st.text("뺀 항목\n" + "\n".join(f"- {e['item_id']}  {names(state).get(e['item_id'])}: {e['reason']}"
                                     for e in plan["excluded"]))
    if state.execution is not None:
        st.warning("이 실행에서는 이미 한 번 복사했습니다. 이 계획을 거절하고 새 실행을 시작하세요.")
    buttons = st.container(horizontal=True)
    if state.execution is None:
        if buttons.button("승인", key="approve", type="primary"):
            if gate(state, "approve", approve(state, True))["ok"]:
                gate(state, "execute", execute_plan(state))
                if state.status != "waiting_relink":  # 복사한 것이 없다: 이유를 에이전트에 알리고 마무리한다
                    resume(state, {"type": "plan_outcome"})
            st.rerun()
    if buttons.button("거절", key="reject"):
        if gate(state, "reject", approve(state, False))["ok"]:
            resume(state, {"type": "plan_outcome"})
        st.rerun()


def gate(state, event: str, result: dict) -> dict:
    """사람이 누른 앱 단계를 trace에 남긴다. 실패하면 이유를 다음 화면에 보인다."""
    state.trace.log("gate", event=event, **result)
    ss["notice"] = None if result.get("ok", True) else f"{GATES[event]}하지 못했습니다: {REASONS.get(result['reason'], result['reason'])}"
    return result


# ---------------------------------------------------------------- 5. 실행 결과, 재연결, 되돌리기

def result_card(state) -> None:
    if state.status == "waiting_relink":
        relink_card(state)
    failures(state)
    undo_button(state, st.container(horizontal=True))


def failures(state) -> None:
    for i, r in state.execution["items"].items():
        if r["result"] != "copied":
            why = r["reason"].removeprefix("backup_failed: ").removeprefix("io_error: ")
            st.markdown(f":red[{md(names(state).get(i))}: 복사하지 못함]  \n{md(REASONS.get(why, why))}")


def names(state) -> dict:
    return {m["item_id"]: m["name"] for m in (state.snapshot or {}).get("missing", [])}


def trashed() -> list:
    return (ss.get("undone") or {}).get("trashed") or []


def relink_card(state) -> None:
    fake = state.config["input_mode"] == "fake"
    fresh((state.wctx.run_id, "relink"), kept_default=None, new_text_path="")
    if state.config["input_mode"] == "ptsl":
        restore_button(state)
    st.markdown("## Pro Tools에서 재연결하세요")
    st.text("재연결 창에서 아래 폴더를 검색 위치로 고르고, 검색 조건은 기본값(이름 + 파일 ID)을 그대로 두세요. "
            "Missing Files 창이 뜨면 Skip All을 고르세요.")
    plain(str(recovery_dir(state.wctx)))
    if fake:
        st.caption("데모: 재연결을 흉내 냄 (실제 Pro Tools에 연결하지 않습니다)")
    new_text = ""
    with st.container(key="group_relink"):
        kept = st.radio("검색 조건을 기본값 그대로 두었나요?", ["예", "아니오"], index=None, key="kept_default",
                        width="stretch")
        if error := ss.get("relink_error"):
            st.error(md(f"세션을 다시 읽지 못했습니다: {error}"))
            st.text("Pro Tools를 확인하고 다시 누르거나, 새로 내보낸 Session Info 경로를 넣으세요. "
                    "텍스트에는 내보낸 시각이 없어 결과는 \"확인 불가\"가 됩니다.")
            new_text = st.text_input("새 Session Info 텍스트 경로", key="new_text_path").strip()
    if not (st.button("재연결했어요", key="relinked", type="primary", disabled=kept is None) and kept):
        return
    with st.spinner("세션을 다시 읽는 중"):
        snap = relinked_snapshot(state) if fake else read_via_ptsl(state.config["session_path"])
        if "error" in snap and new_text:
            snap = read_snapshot({**state.config, "input_mode": "text", "session_text_path": full(new_text)})
    if "error" in snap:
        state.trace.log("error", event="relink_read", error=snap["error"], detail=snap.get("detail"))
        ss["relink_error"] = f"{snap.get('detail') or ''} ({snap['error']})"
    else:
        ss["relink_error"] = None
        resume(state, {"type": "relinked", "kept_default": kept == "예", "snapshot": snap})
    st.rerun()


def restore_button(state) -> None:
    """[원래 자리에 넣고 연결] (SPEC F13). 모두 연결되면 바로 확인으로 가고, 아니면 이유와 수동 안내를 보인다."""
    st.markdown("## 앱이 연결하기")
    st.text("파일이 원래 있던 자리에 복사본을 넣고 Pro Tools가 다시 읽게 합니다. 그 자리에 파일이 이미 있으면 건드리지 않고, "
            "세션은 저장하지 않습니다. 원래 자리가 세션 폴더 밖이면 아래 방법으로 직접 재연결하세요.")
    for i, r in ((state.restore or {}).get("items") or {}).items():
        if not _linked(r):
            st.markdown(f":yellow[{md(names(state).get(i))}: 연결하지 못함]  \n"
                        f"{md(REASONS.get(r['reason'], r['reason'].removeprefix('io_error: ')))}")
    if not st.button("원래 자리에 넣고 연결", key="restore", type="primary"):
        return
    with st.spinner("원래 자리에 넣고 연결하는 중"):
        r = gate(state, "restore", restore_in_place(state))
        if r["ok"] and all(map(_linked, r["items"].values())):
            snap = read_via_ptsl(state.config["session_path"])
            if "error" in snap:
                state.trace.log("error", event="relink_read", error=snap["error"], detail=snap.get("detail"))
                ss["relink_error"] = f"{snap.get('detail') or ''} ({snap['error']})"
            else:
                ss["relink_error"] = None
                resume(state, {"type": "relinked", "kept_default": None, "snapshot": snap})
    st.rerun()


def _linked(r: dict) -> bool:
    return r["result"] == "restored" or r["reason"] == "already_online"


def undo_button(state, row) -> None:
    """row에 [복사본 되돌리기]를 놓는다. 세션을 되돌리는 법은 되돌린 뒤에 보인다 (그 전에는 리포트에 있다)."""
    if not state.execution["copied"]:
        return
    if kept := (ss.get("undone") or {}).get("skipped"):
        left = ", ".join(str(names(state).get(i)) for i in kept)
        st.markdown(f":yellow[옮기지 못함 (없거나 내용이 바뀜): {md(left)}]")
    if trashed():
        st.text("세션도 되돌리려면 백업한 .ptx를 Pro Tools에서 여세요.")
        plain(str(backup_path(state)))
        return
    if row.button("복사본 되돌리기", key="undo"):
        ss["undone"] = gate(state, "undo", undo_copies(state))
        st.rerun()
    st.caption("되돌리면 복사본만 휴지통으로 갑니다. Pro Tools가 쓰고 있으면 파일이 다시 빠진다는 점에 주의하세요."
               + (" 새 실행을 시작한 뒤에는 되돌릴 수 없습니다." if state.status in ENDED else ""))


def backup_path(state) -> Path:
    return backup_dir(state.wctx) / Path(state.plan["session"]["path"]).name


# ---------------------------------------------------------------- 6. 리포트

def report(state, end: str) -> None:
    """종이 트랙 시트. 누르면 펼쳐지고 다시 누르면 접힌다. report.md는 render_report가 쓴다."""
    render_report(state)
    snap, used, limits = state.snapshot, state.counters, state.config["limits"]
    found = state.report
    links = {i["item_id"]: i for i in (state.links or {}).get("items", [])}
    ran = (state.execution or {}).get("items") or {}
    rows = []
    for m in (snap or {}).get("missing", []):
        i = m["item_id"]
        shape, now = clip(state, i)
        ok = next((c for c in state.registry.all(i) if c["verdict"] and c["verdict"]["state"] in CONFIRMED), None)
        basis = (ok or {}).get("verdict", {}).get("basis")
        sure = "파일 ID 일치" if ok else CLIPS[state.items[i]["state"]][1]
        if basis:
            sure = BASIS.get(basis["type"], basis["type"]) + (f" (메모: {basis['note']})" if basis["note"] else "")
        warned = ", ".join(WARNINGS.get(w, w) for w in state.items[i]["warnings"])
        seen = f"후보 {state.items[i]['candidate_count']}개" + (f" 중 {ok['folder_id']}/{ok['rel']}" if ok else "")
        copied = "안 함" if i not in ran else "<span class='bad'>실패</span>" if ran[i]["result"] != "copied" else "복사함"
        tone = {"on": "good", "warn": "warn", "bad": "bad"}.get(shape, "") if i in links else ""
        rows.append("<tr>" + "".join(f'<td data-label="{k}"><div>{v}</div></td>' for k, v in (
            ("트랙", html(m["track"] or "모름")),
            ("파일", f"<b>{html(m['name'])}</b>{small(seen)}"),
            ("확인", html(sure) + (small(f"주의: {warned}") if warned else "")),
            ("복사", "되돌림" if i in trashed() else copied),
            ("연결", f'<span class="{tone}">{html(now if i in links or i in trashed() else "확인 전")}</span>'
                   + (small(links[i]["reason"]) if i in links and i not in trashed() else "")))) + "</tr>")
    table = "<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in ("트랙", "파일", "확인", "복사", "연결")) \
        + f"</tr></thead><tbody>{''.join(rows)}</tbody></table>" if rows else ""

    def checks(ids) -> str:
        return ", ".join(f"{CHECKS[c]} ({c})" if c in CHECKS else c for c in ids) or "없음"

    color = {"green": "good", "yellow": "warn", "red": "bad"}.get(COLORS.get(end), "")
    title = "복사본을 되돌림" if trashed() else _STATUS.get(end, end)
    result = f'<span class="{"" if trashed() else color}">{html(title)}</span>'
    top = (f"<div class='head'><b>실행 리포트</b><span>{html(Path(state.config['session_path']).stem)}</span>"
           f"<span>{state.wctx.run_id}</span>{result}</div>{table}")
    said = {"확인한 사실": checks(found["facts"]), "의심 원인": checks(found["suspects"]),
            "미확인": ", ".join(str(names(state).get(x, x)) for x in found["unknown"]) or "없음",
            "범위 밖": "예" if found["out_of_scope"] else "아니오"} if found else {}
    say = html(found["summary"]) if found else "에이전트가 결론을 내기 전입니다."
    middle = f"<p class='say'>{say}</p>" + pairs({
        **said,
        "꺼진 검사": (", ".join(_checks_off(snap)) or "없음") if snap else "모름",
        "얻지 못한 정보": (", ".join(LACKING.get(x, x) for x in snap["unavailable"]) or "없음") if snap else "모름",
        "입력 방식": MODES.get(state.config["input_mode"], state.config["input_mode"]),
        "한도에서 쓴 횟수": f"도구 {used['tool_calls']} / {limits['tool_calls']}, "
                     f"질문 {used['questions']} / {limits['questions']}"})
    paths = {"세션": state.config["session_path"]}
    if (state.execution or {}).get("copied"):
        paths |= {"복사한 곳 (재연결할 때 검색 위치)": recovery_dir(state.wctx), "백업한 세션": backup_path(state)}
    paths["전체 기록"] = run_dir(state.wctx).absolute() / "trace.jsonl"
    foot = "표와 횟수는 앱이 기록에서 센 값입니다."
    if found:
        foot += " 설명과 사실·의심·미확인·범위 밖은 에이전트가 내린 결론입니다."
    if links:
        foot += " \"계획대로 연결\"은 계획한 복사본에 연결됐다는 뜻이고, 원본이라는 증명은 아닙니다."
        foot += " Pro Tools ID 조건으로 연결됐습니다." if state.links["pro_tools_id_condition"] else ""
    bottom = pairs(paths, "paths") + f"<p class='foot'>{foot}</p>"
    faces = "".join(f"<div class='face'>{x}</div>" for x in (top, middle, bottom))
    st.markdown(f"<div class='report'><details><summary>리포트</summary>{faces}</details></div>", unsafe_allow_html=True)


def html(text) -> str:
    """리포트에 넣는 글: 태그로 해석되지 않게 막고, HTML 덩어리가 끊기지 않게 한 줄로 만든다."""
    return escape(" ".join(str(text).split()))


def small(text: str) -> str:
    return f"<small>{html(text)}</small>"


def pairs(items: dict, kind: str = "") -> str:
    cells = "".join(f"<div><dt>{k}</dt><dd>{html(v)}</dd></div>" for k, v in items.items())
    return f'<dl class="{kind}">{cells}</dl>'


# ---------------------------------------------------------------- 화면 순서

def run_screen(state) -> None:
    end = final_status(state)
    name = TITLES.get(end) or _STATUS.get(end, end)
    st.title("복사본을 되돌림" if trashed() else f":{COLORS[end]}[{name}]" if end in COLORS else name, anchor=False)
    st.caption(md(f"{Path(state.config['session_path']).stem} · {state.config['symptom']} · 실행 {state.wctx.run_id}"))
    clips = st.empty()
    over = state.status in ENDED or bool(trashed())
    if not over:  # 왼쪽은 사람이 할 일, 오른쪽은 에이전트가 한 일. 끝난 화면에는 기록을 두지 않는다 (12/13 학생 결정)
        todo, done = st.columns([3, 2], gap="large")
    if state.status == "running":
        deck = todo.empty()
        todo.caption("사람이 확인할 일이 생기면 이 자리에 나옵니다.")
        drawn = {c["candidate_id"] for i in state.items for c in state.registry.all(i)}
        with done.container(key="log"):
            log = progress(state)

            def draw() -> None:
                with deck:
                    stage(state, drawn)
                log.markdown(numbered(history(state)))
            with st.spinner("다음 할 일을 정하는 중"):
                step_until_pause(state, Live(ss["llm"], draw))
        st.rerun()  # 도는 동안 한 번 더 누른 버튼이 다음 질문이나 계획에 쓰이지 않게 새로 그린다
    if state.items:
        with clips:
            tracks(state)
    # 리포트 앞을 한 묶음으로 둔다: 앞에 칸이 생겨 순서가 밀리면 열어 둔 리포트가 닫힌다
    if over:
        with st.container():
            ending(state, end)
        report(state, end)
        return
    with todo:
        with st.container():
            if notice := ss.get("notice"):
                st.error(md(notice))
            if card := {"waiting_human": question_card, "waiting_approval": plan_card}.get(state.status):
                card(state)
            if state.execution is not None:
                result_card(state)
        report(state, end)
    with done.container(key="log"):
        progress(state)


def ending(state, end: str) -> None:
    if notice := ss.get("notice"):
        st.error(md(notice))
    if trashed():
        text = "이 실행이 만든 복사본을 휴지통으로 옮겼습니다. 원본은 그대로입니다."
    elif end == "done":
        text = "빠진 파일이 계획한 복사본에 모두 연결됐습니다." if state.links else "검사 결과는 리포트에 있습니다."
        text = text if state.items else f"빠진 파일이 없습니다. {text}"
    else:
        text = ENDINGS.get(end, "")
    st.text(text)
    if state.trace.error:
        st.markdown(f":red[실행 기록을 쓰지 못했습니다: {md(state.trace.error)}]")
    elif state.status in ("limit", "error"):  # 왜 멈췄는지. 되돌린 뒤에는 마지막 줄이 아니다
        why = [r for r in history(state) if r.startswith(("**한도 도달**", "**오류**", ":red"))]
        st.markdown("이유: " + "".join(why[-1:]).split("  \n")[-1])
    if state.execution is not None:
        failures(state)
    row = st.container(horizontal=True)
    if row.button("새 실행", key="new_run"):
        ss.pop("run", None)
        ss.update(ss.get("form", {}))  # 시작 화면을 앞에 넣은 값으로 채운다
        last_run().clear()
        st.rerun()
    if state.execution is not None:
        undo_button(state, row)


st.set_page_config(page_title="Pro Tools 누락 미디어", layout="wide")
st.html(STYLE)
# Streamlit은 실행 중에 또 누르면 앞 스크립트가 끝나기 전에 새 스크립트를 함께 돌린다.
# 한 번에 하나만 돌게 해서 승인·실행·루프가 겹치지 않게 한다. 기다린 쪽은 바뀐 상태를 보고 그린다
with ss.setdefault("lock", threading.RLock()):
    if "run" in ss:
        last_run()["now"] = {k: ss[k] for k in KEPT if k in ss}
        arrive(ss["run"].wctx.run_id, ss["run"].status, (ss["run"].pending or {}).get("question_id"), bool(trashed()))
        with st.container(width=1240):
            run_screen(ss["run"])
    else:
        arrive("start")
        with st.container(width=1240, key="home"):
            start_screen()
