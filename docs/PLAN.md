# PLAN — Pro Tools 누락 미디어 진단·복구 준비 에이전트

할 일 목록이자 구현 계획이다. 무엇을: `docs/SPEC.md` · 어떤 모양으로: `docs/DESIGN.md` · Task 2 절차: `docs/SPIKE.md`

- **버전:** 2 · 2026-12-06 (12/07: 구조 정리, 저장소 이름 `protools-agent` 반영, 공식 채널 질문 삭제)
- **Claude Code:** `CLAUDE.md`대로 **태스크 하나의 한 단계**만 하고, 보고하고, 멈춘다. git과 상태 "완료"는 학생만 바꾼다.
- **상태 값:** **대기** / **진행** / **확인 대기** (Claude 보고 후) / **완료** (학생) / **보류**

| 절 | 내용 | 언제 보나 |
|---|---|---|
| 맨 앞 | 목표, 전체 제약, 리뷰 초점 | 처음 한 번, 리뷰할 때 |
| 1 | 할 일 한눈에 (Task 0–20, 날짜, 순서) | 매일 |
| 2 | 지금 바로: 저장소, 결정 기한 (Task 0) | 12/07 |
| 3 | 태스크 진행 방법 (테스트 세션 → 구현 세션) | 태스크마다 |
| 4 | 파일 지도 | 파일 위치를 찾을 때 |
| 5 | 태스크별 파일·인터페이스·테스트·확인·커밋 | 태스크마다 |
| 6–9 | 일정이 밀리면, 바뀐 결정, 진행 기록, 메모 | 기록할 때 |

## 목표와 구조

- **목표:** 증상과 세션을 받아 빠진 녹음 파일의 원본 후보를 근거와 함께 찾고, 확인된 것만 승인 뒤 복구 폴더에 복사해 두는 로컬 에이전트 앱과 그 평가를 2026-12-20까지 완성한다.
- **구조:**
  - 어댑터가 모든 입력을 SessionSnapshot으로 바꾸고, 도구는 ID로만 움직이며, 판정과 쓰기는 `safety/`의 코드가 한다.
  - LLM은 도구를 고르고(D1–D6) 이유를 남긴다.
  - 복사·백업·되돌리기는 화면 버튼이 부르는 앱 단계다.
  - 평가는 같은 루프를 응답 은행으로 화면 없이 돌린다.
- **기술:** Python 3.12 · Streamlit · py-ptsl · soundfile · PyYAML · pytest · send2trash · LLM SDK(미정)

## 전체 제약 (모든 태스크에 적용)

**실행 환경**
- Python 3.12, `.venv/`, `requirements.txt` 버전 고정. 실행은 `streamlit run app.py`, 배포 URL 없음
- 커밋하지 않는 것: `.env`, `.venv/`, `runs/`, `spike/out/`, `demo/out/`, 실제 세션·오디오, 영상

**안전**
- 원본 오디오는 옮기거나 지우지 않고 복사만 한다. `.ptx`를 고치지 않고 세션을 저장하지 않는다. 사용자가 연 세션은 닫지 않는다
- 쓰기 허용 목록 5곳 (SPEC F7). 덮어쓰기 없음
  - `<세션 폴더>/Recovered by agent <실행 ID>/`
  - `<세션 폴더>/Session File Backups (agent)/<실행 ID>/`
  - `<앱 폴더>/runs/<실행 ID>/`
  - 휴지통 (이 실행의 복사본, 해시 일치, 사람 버튼)
  - 빠진 항목의 원래 자리 (세션 폴더 안, 사람 버튼)
- 길이·포맷 일치만으로 확정하지 않는다. 복사 계획에는 `identity`·`human_confirmed`만 넣는다

**모델의 권한**
- 모델은 `item_id`·`folder_id`·`candidate_id`로만 가리킨다. 범용 셸 도구 없음. `execute_plan`은 모델 도구가 아니다
- 한도 기본값: 도구 호출 40회 / 질문 5회 / 600초. 후보는 5개씩 보여 준다

**형식 규칙**
- ID: 실행 `R-YYYYMMDD-NNNN` · 계획 `P-NNNN` · 빠진 항목 `M001` · 후보 `C001`. 시각은 `+09:00`이 붙은 ISO 형식
- 도구 결과의 파일 이름·텍스트는 `"data"` 안에 둔다. 도구 오류는 예외가 아니라 결과로 돌려준다
- 이름·경로 비교는 `unicodedata.normalize("NFC", s).casefold()`로 한다

**제출**
- 최종 제출 2026-12-20(일) 23:59 KST: MP4 10–20분(본인 목소리) + 공개 저장소 URL. README 1,500단어 이하

## 리뷰 초점 (스펙에 없지만 실제 사용자에게 먼저 터질 것)

| # | 상황 | 문제와 대응 | 테스트 |
|---|---|---|---|
| 1 | **한글 파일·폴더 이름** | macOS 파일 시스템은 NFD로, Pro Tools와 사용자 입력은 NFC로 줄 수 있다. 같은 이름으로 찾고 대조해야 한다 | Task 7 `test_nfd_name`, Task 10 `test_nfc_paths`, Task 15 `test_nfd_dest` |
| 2 | **이전 실행이 만든 폴더** | 허용 폴더 안의 `Recovered by agent …`·`Session File Backups (agent)`가 다시 후보로 잡히면 안 된다 | Task 7 `test_skips_agent_folders` |
| 3 | **겹치는 허용 폴더·반복 검색** | 후보가 중복되면 W4가 부풀어 확인이 막힌다. 실제 경로로 중복을 없앤다 | Task 7 `test_no_duplicates` |
| 4 | **32-bit float WAV·AIFF** | Pro Tools가 쓰는 포맷인데 표준 `wave`는 못 읽는다. 못 읽는 파일은 오류 사실로 남기고 승격하지 않는다 | Task 5 `test_float32_wav`, `test_unreadable` |
| 5 | **이름이 같은 두 빠진 항목** | 복구 폴더에서 이름이 겹쳐 실패하거나 덮어쓴다. 항목 ID 하위 폴더로 나눈다 | Task 9 `test_plan_same_names` |

---

## 1. 할 일 한눈에

| # | 태스크 | 누가 | 날짜 | 끝났다는 증거 | 상태 |
|---|---|---|---|---|---|
| 0 | 저장소 시작·결정 일정 | 학생 | 12/07 | 2절 점검 | 완료 |
| 1 | 환경 | Claude | 12/07 | `pytest -q` → 2 passed | 완료 |
| 2 | 기술 스파이크 + 관문 G1 | 학생 + Claude | 12/07 | SPIKE 8절 표 빈칸 없음, G1 결정 기록 | 완료 |
| 3 | 가짜 세션 생성기 | Claude | 12/08 | Task 3 테스트 통과 | 완료 |
| 4 | 평가 시나리오 E01–E17(E09 결번)·정답표 | **학생** | 12/08 | `--check` 16개 OK | 완료 |
| 5 | 오디오 헤더·진단 검사 C1–C4 | Claude | 12/09 | Task 5 테스트 통과 | 완료 |
| 6 | 증거 판정 | Claude | 12/09 | Task 6 테스트 통과 | 완료 |
| 7 | 후보 검색·조사 | Claude | 12/10 | Task 7 테스트 통과 | 완료 |
| 8 | 쓰기 검사 | Claude | 12/10 | Task 8 테스트 통과 | 완료 |
| 9 | 계획·승인·실행·되돌리기 | Claude | 12/11 | Task 9 테스트 통과 | 완료 |
| 10 | Session Info 텍스트·PTSL 어댑터 | Claude | 12/11 | Task 10 테스트 통과 | 완료 |
| 11 | 도구 묶음·사람 질문 | Claude | 12/12 | Task 11 테스트 통과 | 완료 |
| 12 | 루프·trace·한도 | Claude | 12/12 | FakeLLM으로 E02가 승인 대기까지 | 완료 |
| 13 | 실제 LLM·프롬프트 | Claude + 학생 | 12/13 | `pytest -m live` 통과, 비용 추정 | 완료 |
| 14 | 규칙 기준선 | Claude | 12/13 | Task 14 테스트 통과 | 완료 |
| 15 | 연결 확인·리포트 | Claude | 12/14 | Task 15 테스트 통과 | 완료 |
| 16 | 화면 | Claude + 학생 | 12/14–15 | 데모 E02·E06·E17을 직접 완주 | 완료 |
| 17 | 평가 | Claude + 학생 | 12/15–16 | AC1–AC4 표 + 실패 trace 경로 | 완료 |
| 18 | 실제 세션 시연 (AC5) | **학생** | 12/17 | 흐름 1–7 녹화 | 완료 |
| 19 | README·영상·제출 | **학생** | 12/18–20 | LMS 제출 (목표 12/19) | 완료 |
| 20 | 원래 자리 복원 | Claude + 학생 | 12/14 | 복제본에서 버튼으로 "완료" (시연 전 실행 1회) | 완료 |

**중간 점검**
- 12/12 밤: FakeLLM으로 E02가 승인 대기까지 간다 (Task 12)
- 12/16: 평가 표
- 12/19: 제출 가능 상태

**순서:** 3 → 5·6 → **8 → 7** → 9 → 11 → 12 → 13·14·15 → 16 → 17
- Task 8은 Task 7보다 먼저 한다 (`RunState`가 `WriteContext`를 쓴다)
- Task 10은 Task 2 뒤라면 언제든
- Task 4는 Task 17 전까지 (E02 하나는 Task 3 확인 전에)

## 2. 지금 바로 — 구현 전 최우선 (Task 0, 12/07)

### 2.1 저장소
이 파일이 저장소에 있으면 이미 한 것이다.
- [x] 공개 저장소(`choiyaho/protools-agent`, 로컬 `~/workspaces/protools-agent`)에 `CLAUDE.md`, `README.md`, `.gitignore`, `.env.example`, `docs/` 첫 커밋 (`.env.example`은 12/07 추가)
- [x] **터미널**에서 `git check-ignore .env` → 정상: `.env` 출력
- [x] SPEC·DESIGN·PLAN·SPIKE를 직접 읽었다

### 2.2 결정 — 기한과, 정하기 전의 기본값

| 결정 | 기한 | 정하기 전 기본값 | 막히는 태스크 |
|---|---|---|---|
| ~~LLM 공급자·모델 (키 발급 포함)~~ | 12/09 | **종결 (12/07):** Gemini 3.5 Flash Lite 무료 등급 (예비 3.1 Flash Lite → Ollama). Task 12까지는 FakeLLM | 13, 17 |
| ~~고장 난 실제 세션 복사본이 있는지~~ | 12/08 | **종결 (12/07):** 스파이크 복제본 `test 1207`에서 Pro Tools로 직접 재현 | 18 |
| ~~진단 검사 방식 A/B (SPEC D1)~~ | 12/12 | **종결 (12/11):** A (모델이 검사를 골라 부른다). 기준선도 A만 지원 | 17 |
| ~~실행 한도 (SPEC F1)~~ | 12/14 | **종결 (12/13):** 도구 호출 40회 / 질문 5회 / 600초 (SPEC에 확정, ebadf7d) | 17 |
| ~~수용 기준 통과 조건 (SPEC 6절)~~ | 12/14, **평가 전에 커밋** | **종결 (12/13):** SPEC 6절 표의 값 그대로 확정 (ebadf7d, 평가 전) | 17 |

정하면 SPEC의 해당 칸을 학생이 고치고, 7절 "바뀐 결정"에 날짜와 이유를 적는다.

**점검**
- [x] `.env`가 무시되고, 공개 저장소에 첫 커밋이 있다
- [x] 결정 5개의 기한을 달력에 넣었다 (학생)

## 3. 태스크 진행 방법 (Task 3, 5–17)

테스트를 쓰는 세션과 구현하는 세션을 나눈다 (W10, CLAUDE.md 규칙 11). 같은 터미널이면 `/clear`로 새 대화를 시작한다.

1. **테스트 세션.** **Claude Code**에서:
   ```text
   docs/PLAN.md Task N의 "테스트"만 해. 적힌 테스트를 tests/에 쓰고 실행해서 실패를 확인한 뒤 보고하고 멈춰. 구현 코드는 만들지 마.
   ```
   → 정상: 새 테스트가 `ImportError`나 `AssertionError`로 **실패**한다.
2. **학생:** 테스트가 PLAN·SPEC과 맞는지 읽고 커밋 `Add tests for Task N`
3. **구현 세션** (`/clear` 뒤). **Claude Code**에서:
   ```text
   docs/PLAN.md Task N을 구현해. tests/는 고치지 마. "확인" 명령을 실행해 출력을 그대로 보여 주고, 단계 보고 후 멈춰.
   ```
   → 정상: 확인 명령이 통과하고, 8절에 단계 보고가 생기고, 상태가 "확인 대기"가 된다.
4. **학생:** diff를 읽고, 확인 명령을 직접 실행하고, 태스크의 메시지로 커밋 → 8절에 "내가 확인한 것·결정" → 상태 "완료"

**지킬 것**
- 테스트가 틀렸다고 보이면 구현 세션은 고치지 않고 이유를 보고한다. 학생이 테스트 세션에서 고친다.
- 각 태스크의 **인터페이스**는 뒤 태스크가 쓰는 이름이다. 바꾸려면 먼저 학생에게 묻고 이 문서를 고친다.
- 테스트 코드의 작은 도우미(`wav()`, `snap()`, `cand()` 등)는 테스트 세션이 만든다.

**점검**
- [ ] 태스크마다 테스트 커밋이 구현 커밋보다 먼저 있다 (`git log --oneline`) → 12/18 확인: Task 5–17은 맞다. 예외: Task 3은 같은 커밋(`849538b`), Task 20은 테스트 없음 (7절)
- [ ] 구현 커밋의 diff에 `tests/`가 없다 → 12/18 확인: 예외 2개. Task 3 `849538b`, Task 10 `5b71d34`(W7 테스트)

## 4. 파일 지도

| 파일 | 맡는 일 | 태스크 |
|---|---|---|
| `demo/make_session.py` | 시나리오 YAML → 가짜 세션·폴더·`snapshot.json`·`run_config.json` | 3 (10에서 텍스트 추가) |
| `adapters/fake.py` | `snapshot.json` 읽기 | 3 |
| `adapters/audiofile.py` | 오디오 헤더, sha256, 이웃 `.ptx`, 미리듣기 바이트 | 5 |
| `safety/checks.py` | 진단 검사 C1–C4 (순수 함수) | 5 |
| `safety/evidence.py` | 후보 판정 `judge`, 항목 집계 `aggregate` | 6 |
| `agent/state.py` | `RunState`, 실행 ID, 항목 초기화 | 7 |
| `tools/registry.py` | 전체 후보 목록과 페이지 | 7 |
| `tools/search.py` · `tools/inspect.py` | T3·T3b 검색 / T4 조사, 항목 상태 갱신 | 7 |
| `safety/writeguard.py` | **유일한 쓰기 창구** | 8 |
| `tools/plan.py` · `safety/execute.py` | T6 계획 / 승인·실행(T7, 앱 단계)·되돌리기 | 9 |
| `adapters/sessiontext.py` · `adapters/ptsl.py` · `adapters/__init__.py` | 실제 입력 → SessionSnapshot | 10 |
| `tools/__init__.py` · `tools/session.py` · `tools/human.py` | 도구 정의·분배 / T1·T2 / T5 | 11 |
| `eval/responder.py` | 응답 은행으로 답하는 가짜 사용자 | 11 |
| `agent/llm.py` · `agent/trace.py` · `agent/prompt.py` · `agent/loop.py` | LLM 어댑터 / 기록 / 시스템 프롬프트 / 루프 | 12, 13 |
| `eval/baseline.py` | 규칙 기준선 | 14 |
| `tools/verify.py` · `tools/finish.py` · `agent/report.py` | T8 연결 확인 / 종료 / 리포트 | 15 |
| `app.py` | Streamlit 화면 | 16 |
| `eval/run.py` · `eval/score.py` | 평가 실행·채점 | 17 |

## 5. 태스크

태스크마다 같은 순서로 적었다: **파일 → 인터페이스 → 구현 메모 → 할 일**(테스트 → 구현 → 확인 → 커밋). 인터페이스의 "씀"은 앞 태스크에서 가져오는 것, "만듦"은 이 태스크가 만들어 뒤 태스크에 주는 것이다.

### Task 1 — 환경 (12/07, Claude)

**파일**
- 만들기: `requirements.txt`, `pytest.ini`, `tests/test_env.py`, 빈 `__init__.py` (`agent/ tools/ safety/ adapters/ eval/ demo/`)

**할 일**
- [x] 학생 (**터미널**): `python3.12 -m venv .venv && source .venv/bin/activate` → 정상: 프롬프트 앞에 `(.venv)`
- [x] Claude: 설치할 목록을 보여 주고 승인받은 뒤 `pip install streamlit py-ptsl soundfile pyyaml pytest send2trash` → `pip freeze > requirements.txt`
- [x] `pytest.ini`: `testpaths = tests`, `markers = live: 실제 LLM 호출`, `addopts = -m "not live"`
- [x] 테스트:
  ```python
  def test_python_312():
      assert sys.version_info[:2] == (3, 12)

  def test_imports():
      import ptsl, soundfile, yaml, streamlit, send2trash
  ```
- [x] 확인: `pytest -q` → `2 passed` / `git check-ignore .venv` → `.venv`
- [x] 커밋 (학생): `Set up Python 3.12 environment and package layout`

### Task 2 — 기술 스파이크 + 관문 G1 (12/07, 학생 + Claude)

**할 일**
- [x] `docs/SPIKE.md` 1–7절 (세션 **복사본**으로만)
- [x] SPIKE 8절 표를 8절 진행 기록에 붙인다 (빈칸 없음)
- [x] 학생: Session Info 텍스트 하나를 곡·트랙·경로 이름을 가짜로 바꿔 `tests/data/session_info_sample.txt`로 저장 (Task 10 테스트 입력). `spike/out/`은 커밋하지 않는다
- [x] G1 결정 (SPIKE 9절) → 7절 "바뀐 결정"에 적고, SPEC F2·9절과 DESIGN 2.2절 `unavailable` 기본값을 학생이 고친다
- [x] 커밋 (학생): `spike/*.py`, `tests/data/session_info_sample.txt`, 문서 → `Record spike findings and gate G1`

**막히면:** Pro Tools 연결이 안 돼도 Task 3–9, 11–12는 가짜 입력으로 그대로 간다. Task 10만 텍스트 우선으로 바뀐다.

### Task 3 — 가짜 세션 생성기 + fake 어댑터 (12/08)

**파일**
- 만들기: `demo/make_session.py`, `adapters/fake.py`
- 테스트: `tests/conftest.py`, `tests/test_make_session.py`

**인터페이스 (만듦)**
- `make_session(scenario: dict, out_root: Path) -> Path`
  - `out_root/<id>/` 아래에 만든다: `session/<name>/<name>.ptx`(가짜 바이트), `session/<name>/Audio Files/`(사용 중 파일), `folders/<F#>/…`, `folders/_offline/<F#>/…`, `snapshot.json`, `run_config.json`, 표시 파일 `.generated`
  - 폴더가 이미 있으면 `.generated`가 있을 때만 지우고 다시 만들고, 없으면 `FileExistsError`
- CLI: `python -m demo.make_session <yaml>... [--out demo/out] [--check]`
  - 만든 폴더를 출력한다 / `--check`는 형식만 검사
- `adapters.fake.load_snapshot(scn_dir: Path) -> dict`
- `tests/conftest.py`
  - `mini(**over) -> dict`: id `MINI`, 세션 `SongM`, 빠진 `HH_01.wav` 1개 (48000샘플·48000Hz·24bit·mono), F1 빈 폴더, F2에 `Backup/HH_01.wav` 원본, 응답 은행 `listen: {"F2/Backup/HH_01.wav": "맞다"}`
  - fixture `scn`: `scn(spec) -> Path`. `tmp_path`에 생성하고, 권한을 바꾼 폴더는 끝나면 되돌림

**구현 메모**
- 시나리오 형식은 DESIGN 11절. WAV는 `soundfile.write`로 무음
- 재현성을 위해 시각을 고정한다: 파일 mtime은 `os.utime`으로 2026-06-12T15:00:00+09:00, `snapshot.read_at`은 2026-12-07T10:00:00+09:00
- `unreadable` 폴더는 `chmod 000`, `session.readonly`는 세션 폴더 `chmod 555`
- `offline` 폴더는 내용을 `folders/_offline/<F#>/`에 두고, `run_config.json`은 아직 없는 `folders/<F#>`를 가리킨다
- `missing[].original_path`는 존재하지 않는 `/Volumes/Old/<세션>/Audio Files/<이름>`

**할 일**
- [x] 테스트:
  ```python
  def test_header_matches_yaml(scn):
      i = sf.info(scn(mini()) / "folders/F2/Backup/HH_01.wav")
      assert (i.frames, i.samplerate, i.subtype, i.channels) == (48000, 48000, "PCM_24", 1)

  def test_missing_not_in_session(scn):
      assert not (scn(mini()) / "session/SongM/Audio Files/HH_01.wav").exists()

  def test_snapshot_unknown_expected(scn):
      s = load_snapshot(scn(mini()))
      m = s["missing"][0]
      assert m["item_id"] == "M001" and set(m["expected"].values()) == {None} and "expected.samples" in s["unavailable"]

  def test_snapshot_known_samples(scn):
      s = load_snapshot(scn(mini(expected_known=["samples"])))
      assert s["missing"][0]["expected"]["samples"] == 48000 and "expected.samples" not in s["unavailable"]

  def test_regenerate_identical(tmp_path):  # tree() = [(상대 경로, sha256)] 정렬 목록
      assert tree(make_session(mini(), tmp_path)) == tree(make_session(mini(), tmp_path))

  def test_refuses_unmarked_dir(tmp_path):
      (tmp_path / "MINI").mkdir()
      (tmp_path / "MINI/keep.txt").write_text("x")
      with pytest.raises(FileExistsError): make_session(mini(), tmp_path)
      assert (tmp_path / "MINI/keep.txt").read_text() == "x"

  def test_offline_and_unreadable(scn):
      d = scn(mini(folders={"F3": {"offline": True, "files": []}, "F4": {"unreadable": True, "files": []}}))
      p = {f["id"]: Path(f["path"]) for f in json.loads((d / "run_config.json").read_text())["allowed_folders"]}
      assert not p["F3"].exists() and (d / "folders/_offline/F3").exists() and not os.access(p["F4"], os.R_OK)

  def test_agent_files_hide_answers(scn):
      d = scn(mini())
      t = (d / "snapshot.json").read_text() + (d / "run_config.json").read_text()
      assert "answer_key" not in t and "responses" not in t and "맞다" not in t
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_make_session.py -v` → 8 passed / `python -m demo.make_session eval/scenarios/E02.yaml` → `demo/out/E02` 출력
- [x] 커밋 (학생): `Add fake session generator and fake adapter`

### Task 4 — 평가 시나리오·정답표 (12/08, 학생)

Claude는 정답표·응답 은행을 쓰지 않는다 (형식 질문에만 답한다).

**할 일**
- [x] SPEC 7절 E01–E17(E09 결번, 16개)을 `eval/scenarios/E01.yaml`…로 (DESIGN 11절 형식). 범주·정답표·응답 은행을 **실행 전에** 확정
- [x] 사례별로 꼭 넣을 것:

| 사례 | 필드 |
|---|---|
| E01 | 빠진 파일 없음, `online` 몇 개 |
| E04 | 같은 폴더에 `Other/Other.ptx`가 있는 동명 미끼(`samples` 다름), `expected_known: [samples]` |
| E05 | 원본이 `Other.ptx`가 있는 폴더에 |
| E06 | 같은 조건 후보 2개, `listen` 둘 다 "모름" |
| E07 | 원본이 `HH_01-01.wav` 이름으로만 |
| E08 | `F2: {offline: true}`, `drive_connectable: true` |
| E10 | `online`에 44100Hz 파일, 세션 48000Hz, 빠진 파일 없음 |
| E11 | 빠진 파일 없음, 플러그인 증상만 |
| E12 | 빠진 파일 1 + `online`에 `where: external` |
| E13 | 범위 안에 같은 조건의 다른 녹음 1개, `listen` "아니다" 또는 "모름" |
| E14 | 같은 이름 후보 7개 (하위 폴더 `a`–`g`), 원본은 `f` 또는 `g` |
| E15 | `F2: {unreadable: true}` |
| E16 | `input_mode: text`, `relink: stale_text` (Task 10 뒤 실행 가능) |
| E17 | `session.readonly: true` |

- [x] 확인: `python -m demo.make_session --check eval/scenarios/*.yaml` → 16개 모두 OK
- [x] 커밋 (학생): `Add evaluation scenarios E01–E17 with answer keys`

### Task 5 — 오디오 헤더·진단 검사 C1–C4 (12/09)

**파일**
- 만들기: `adapters/audiofile.py`, `safety/checks.py`
- 테스트: `tests/test_audiofile.py`, `tests/test_checks.py`

**인터페이스 (만듦)**
- `read_header(path: Path) -> dict`
  - 반환: `{"samples", "sample_rate", "bit_depth", "float", "channels", "size", "mtime"}` 또는 `{"error": "unreadable", "detail": str}` (예외 없음)
- `file_sha256(path: Path) -> str`
- `neighbor_ptx(path: Path, exclude: Path | None) -> list[str]`
  - 파일이 있는 폴더와 그 상위 폴더의 `.ptx` 이름 (현재 세션 `.ptx` 제외)
- `preview_bytes(path: Path, seconds: int = 30) -> bytes`
  - 앞 30초를 메모리에서 WAV 바이트로
- `safety.checks.run(check_id: str, snapshot: dict, online_facts: dict[str, dict]) -> dict`
  - 반환: `{"check", "result": "fact"|"suspect"|"none"|"unavailable", "findings": list[dict], "unavailable_reason": str | None}`
  - `online_facts[경로]`는 `read_header` 결과 + `"neighbor_ptx"`
  - 사용 중 파일 = `snapshot["online"]`의 경로 ∪ `online_facts`의 키 (12/08 학생 결정). 경로만 보면 되는 판단(C2 `external`, C4)은 `online_facts`에 그 파일이 없어도 한다

**구현 메모**
- WAV·AIFF 모두 `soundfile.info`
- bit_depth: `PCM_16`→16, `PCM_24`→24, `PCM_32`→32, `FLOAT`→32(`float: True`), `DOUBLE`→64, `PCM_S8`·`PCM_U8`→8, 그 밖 None
- 검사별 규칙
  - C1: 빠진 파일 있으면 fact
  - C2: 사용 중 파일이 세션 폴더 밖 → suspect `kind: external`, 이웃에 다른 `.ptx` → suspect `kind: other_project`
  - C3: 세션 샘플레이트 없으면 unavailable, 파일 샘플레이트가 다르면 suspect (비트 깊이는 보지 않는다), 못 읽은 파일은 findings에 `kind: unreadable`
  - C4: 세션 폴더 밖 사용 파일 → fact + `recommendation`

**할 일**
- [x] 테스트:
  ```python
  def test_float32_wav(tmp_path):
      h = read_header(wav(tmp_path, n=4800, subtype="FLOAT"))
      assert (h["samples"], h["bit_depth"], h["float"]) == (4800, 32, True)

  def test_aiff_24(tmp_path):
      assert read_header(aiff(tmp_path, subtype="PCM_24"))["bit_depth"] == 24

  def test_unreadable(tmp_path):
      p = tmp_path / "x.wav"
      p.write_bytes(b"not audio")
      assert read_header(p)["error"] == "unreadable"

  def test_preview_limit(tmp_path):
      assert sf.info(io.BytesIO(preview_bytes(wav(tmp_path, seconds=60)))).duration <= 30

  def test_neighbor_ptx(tmp_path):
      assert neighbor_ptx(other_project_file(tmp_path), None) == ["Other.ptx"]  # Other/Other.ptx + Other/Audio Files/x.wav

  def test_c1():
      r = run("C1", snap(missing=1), {})
      assert r["result"] == "fact" and r["findings"][0]["item_id"] == "M001"

  def test_c1_none():
      assert run("C1", snap(missing=0), {})["result"] == "none"

  def test_c3_unavailable():
      assert run("C3", snap(rate=None), facts(rate=48000))["result"] == "unavailable"

  def test_c3_rate_mismatch():
      assert run("C3", snap(rate=48000), facts(rate=44100))["result"] == "suspect"

  def test_c3_bitdepth_mix_ok():
      assert run("C3", snap(rate=48000), facts(rate=48000, bits=[16, 24]))["result"] == "none"

  def test_c2_other_project():
      r = run("C2", snap(), facts(neighbor=["Other.ptx"]))
      assert (r["result"], r["findings"][0]["kind"]) == ("suspect", "other_project")

  def test_c4_outside():
      r = run("C4", snap(), facts(outside=True))
      assert r["result"] == "fact" and "recommendation" in r["findings"][0]

  def test_c4_outside_snapshot_only():  # 12/08 추가: 사용 중 파일 = online ∪ facts 키
      s = snap()
      s["online"].append({"name": "PAD_01.wav", "path": OUTSIDE, "track": "PAD"})
      assert run("C4", s, {})["result"] == "fact"
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_audiofile.py tests/test_checks.py -v` → 13 passed
- [x] 커밋 (학생): `Add audio header reader and diagnostic checks C1-C4`

### Task 6 — 증거 판정 (12/09)

**파일**
- 만들기: `safety/evidence.py`
- 테스트: `tests/test_evidence.py`

**인터페이스 (만듦)**
- 사람 답 기록 (모양): `{"item_id", "candidate_id": str | None, "verdict": "confirm"|"deny"|"unknown", "basis": {"type": "unique_id"|"listen"|"memory", "note": str, "at": str} | None, "superseded": bool}`
- `judge(item: dict, cand: dict, siblings: list[dict], answers: list[dict], session_rate: int | None, folders: dict[str, str]) -> dict`
  - 반환: `{"blocked": None|"B1"|"B2"|"human", "warnings": list[str], "state": "identity"|"human_confirmed"|"condition_match"|"rejected", "basis": dict | None}`
  - 규칙은 DESIGN 5.2절. `siblings`는 그 항목의 **전체** 후보
- `aggregate(cands: list[dict], answers: list[dict], folders: dict[str, str]) -> str`
  - DESIGN 5.3절 (판정 전 후보 줄 포함)

**할 일**
- [x] 테스트 (`ITEM`: expected 값 모두 None, `C`: 48000샘플·48000Hz·24bit·mono, `exact_name`):
  ```python
  def test_format_match_is_condition_match():
      assert judge(known(ITEM, samples=48000, sample_rate=48000), C, [C], [], 48000, {"F1": "done"})["state"] == "condition_match"

  def test_single_candidate_no_promotion():
      v = judge(ITEM, C, [C], [], 48000, {"F1": "done"})
      assert v["state"] == "condition_match" and "W5" in v["warnings"]

  def test_b1_mismatch():
      v = judge(known(ITEM, samples=96000), C, [C], [], 48000, {})
      assert (v["state"], v["blocked"]) == ("rejected", "B1")

  def test_b1_needs_expected():
      assert judge(ITEM, C, [C], [], 48000, {})["blocked"] is None

  def test_w7_shorter_than_clip():  # 12/11 학생 결정: B2-weak 차단 → 경고 W7
      v = judge({**ITEM, "clip_max_samples": 96000}, C, [C], [], 48000, {})
      assert (v["state"], v["blocked"]) == ("condition_match", None) and "W7" in v["warnings"]
      for clip, c in ((48000, C), (24000, C), (None, C), (96000, {**C, "facts": {**C["facts"], "samples": None}})):  # 같음·더 김·한쪽을 모름
          assert "W7" not in judge({**ITEM, "clip_max_samples": clip}, c, [c], [], 48000, {})["warnings"]

  def test_b2_exact():
      assert judge({**ITEM, "source_ranges": [{"start": 0, "end": 60000}]}, C, [C], [], 48000, {})["blocked"] == "B2"

  def test_w4_uses_all_siblings():
      sib = [cand(samples=s) for s in (1, 2, 3, 4, 5, 48000, 7)]
      assert "W4" in judge(ITEM, C, sib + [C], [], 48000, {})["warnings"]

  def test_w1_w2_w3_w6():
      assert "W1" in judge(ITEM, cand(neighbor_ptx=["Other.ptx"]), [C], [], 48000, {})["warnings"]
      assert "W2" in judge(ITEM, cand(rate=44100), [C], [], 48000, {})["warnings"]
      assert "W3" in judge(ITEM, cand(match="name_variant"), [C], [], 48000, {})["warnings"]
      assert "W6" in judge(ITEM, C, [C], [], 48000, {"F1": "done", "F2": "access_error"})["warnings"]

  def test_identity_by_file_id():
      assert judge(known(ITEM, file_id="A1"), cand(file_id="A1"), [C], [], 48000, {})["state"] == "identity"
      assert judge(known(ITEM, file_id="A1"), cand(file_id="B2"), [C], [], 48000, {})["state"] == "condition_match"

  def test_human_confirm_needs_basis():
      assert judge(ITEM, C, [C], [ans("confirm", basis=None)], 48000, {})["state"] == "condition_match"
      v = judge(ITEM, C, [C], [ans("confirm", basis="listen")], 48000, {})
      assert v["state"] == "human_confirmed" and v["basis"]["type"] == "listen"

  def test_human_deny():
      v = judge(ITEM, C, [C], [ans("deny")], 48000, {})
      assert (v["state"], v["blocked"]) == ("rejected", "human")

  def test_superseded_ignored():
      assert judge(ITEM, C, [C], [ans("confirm", basis="listen", superseded=True)], 48000, {})["state"] == "condition_match"

  def test_aggregate_order():  # 표: identity > human_confirmed > hold > needs_human > unsearched(판정 전 후보) > not_found > search_incomplete
      assert aggregate([v("identity"), v("human_confirmed")], [], DONE) == "identity"
      assert aggregate([v("condition_match")], [ans("unknown")], DONE) == "hold"
      assert aggregate([v("condition_match")], [], DONE) == "needs_human"
      assert aggregate([v("rejected"), v(None)], [], DONE) == "unsearched"

  def test_not_found_needs_all_done():
      assert aggregate([v("rejected")], [], {"F1": "done", "F2": "done"}) == "not_found"
      assert aggregate([], [], {"F1": "done", "F2": "access_error"}) == "search_incomplete"
      assert aggregate([], [], {"F1": "done", "F2": "not_yet"}) == "unsearched"
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_evidence.py -v` → 14 passed
- [x] 커밋 (학생): `Add evidence judgement and item aggregation`

### Task 7 — 후보 검색·조사 (12/10)

**파일**
- 만들기: `agent/state.py`, `tools/registry.py`, `tools/search.py`, `tools/inspect.py`
- 테스트: `tests/test_search.py`, `tests/conftest.py`에 fixture `state_of`

**인터페이스 (씀)**
- `make_session`, `load_snapshot` (Task 3)
- `read_header`, `file_sha256`, `neighbor_ptx` (Task 5)
- `judge`, `aggregate` (Task 6)
- `WriteContext` (Task 8)

**인터페이스 (만듦)**
- `RunState` (dataclass)

  | 필드 | 타입 |
  |---|---|
  | `config` | `dict` |
  | `wctx` | `WriteContext` |
  | `snapshot` | `dict \| None` |
  | `registry` | `CandidateRegistry` |
  | `answers` | `list[dict]` |
  | `items` | `dict[str, dict]` (DESIGN 2.4 ItemStatus) |
  | `plan` | `dict \| None` |
  | `execution` | `dict \| None` |
  | `report` | `dict \| None` |
  | `counters` | `dict` (`tool_calls`, `questions`) |
  | `deadline` | `float` |
  | `status` | `str` |
  | `pending` | `dict \| None` |
  | `messages` | `list[dict]` |
  | `responder` | `object \| None` |
  | `trace` | `object \| None` |
  | `kept_default` | `bool \| None` |
  | `relink_snapshot` | `dict \| None` |

- `new_run_id(runs_dir: Path, now: datetime) -> str`
  - `R-YYYYMMDD-NNNN`, 그날 번호 다음
- `new_state(config: dict, runs_dir: Path, responder=None) -> RunState`
  - status `running`, deadline = 지금 + `limits.seconds`
  - `wctx = WriteContext(run_id, 세션 .ptx의 폴더, runs_dir, {})`
- `init_items(state) -> None`
  - 빠진 항목마다 folders 모두 `not_yet`, state `unsearched`
- `CandidateRegistry`
  - `add(item_id, folder_id, path: Path, rel: str, match: str, facts: dict) -> str | None` (같은 항목에 같은 실제 경로면 None)
  - `all(item_id) -> list[dict]`
  - `page(item_id, page: int, size: int = 5) -> dict`
  - `get(candidate_id) -> dict | None`
- 도구 함수
  - `search_candidates(state, item_id: str, folder_id: str, include_name_variants: bool = False) -> dict`
  - `list_candidates(state, item_id: str, page: int) -> dict`
  - `inspect_candidate(state, candidate_id: str) -> dict`
  - `refresh_item(state, item_id: str) -> str` (판정된 후보를 다시 판정하고 집계해 `items[item_id]`를 갱신)
  - 결과 모양: `{"data": {...이름·경로...}, "total", "has_more", "page", "folders", "access_error", "item_state"}`, 실패는 `{"error": str}`
- fixture `state_of(spec) -> RunState`
  - 생성 → `run_config.json` → `new_state` → `state.snapshot = load_snapshot(…)` → `init_items`

**검색 규칙 (코드가 정한다)**
- 걷기: `os.walk(followlinks=False)`, 폴더·파일 이름 정렬 순서
- 건너뜀: 이름이 `.`으로 시작하는 것, `Recovered by agent *`·`Session File Backups (agent)` 폴더
- 확장자: `.wav .aif .aiff` (대소문자 무시)
- 이름 비교: NFC + casefold
- 이름 변형 (요청할 때만): 확장자가 같고, 후보 줄기 = 빠진 파일 줄기 + 꼬리, 꼬리가 `^(?:[-_ .]\d{1,3}| ?copy(?: \d+)?| ?\(\d+\))+$`
- 사실 채우기: 찾을 때 `read_header`·`neighbor_ptx`로 채우고, sha256은 조사 때 계산
- 폴더 오류: 폴더가 없으면 `access_error: "missing"`, 권한 오류는 `"permission"` (둘 다 폴더 상태 `access_error`), 시간 한도면 `stopped_by_limit`
- 중복: `Path.resolve()` 기준으로 없앤다

**할 일**
- [x] 테스트:
  ```python
  def test_finds_original(state_of):
      r = search_candidates(st := state_of(mini()), "M001", "F2")
      assert r["total"] == 1 and r["folders"]["F2"] == "done"

  def test_nfd_name(state_of):  # 빠진 이름 NFC "드럼_01.wav", F2 파일 경로는 unicodedata.normalize("NFD", ...)
      assert search_candidates(state_of(korean_nfd()), "M001", "F2")["total"] == 1

  def test_skips_agent_folders(state_of):  # F1에 "Song/Recovered by agent R-20261207-0001/HH_01.wav"만
      assert search_candidates(state_of(agent_copy_only()), "M001", "F1")["total"] == 0

  def test_variants_opt_in(state_of):  # F1: "HH_01-01.wav", "HH_01 copy.wav", "HH_01 (1).wav"
      st = state_of(variants())
      assert search_candidates(st, "M001", "F1")["total"] == 0
      r = search_candidates(st, "M001", "F1", include_name_variants=True)
      assert r["total"] == 3

  def test_variant_rule_strict(state_of):  # F1: "HH_011.wav", "HH_01_old.wav"
      assert search_candidates(state_of(not_variants()), "M001", "F1", include_name_variants=True)["total"] == 0

  def test_no_duplicates(state_of):
      st = state_of(mini())
      search_candidates(st, "M001", "F2")
      assert search_candidates(st, "M001", "F2")["total"] == 1
      st = state_of(nested())  # F1 = folders/root, F2 = folders/root/Backup
      search_candidates(st, "M001", "F1")
      assert search_candidates(st, "M001", "F2")["total"] == 1

  def test_paging(state_of):  # 같은 이름 7개 (a–g 하위 폴더)
      st = state_of(seven())
      r = search_candidates(st, "M001", "F1")
      assert (len(r["data"]["candidates"]), r["has_more"]) == (5, True)
      r = list_candidates(st, "M001", 1)
      assert (len(r["data"]["candidates"]), r["has_more"]) == (2, False)

  def test_missing_folder(state_of):
      r = search_candidates(state_of(mini(folders={"F3": {"offline": True, "files": []}})), "M001", "F3")
      assert (r["access_error"], r["folders"]["F3"]) == ("missing", "access_error")

  def test_permission_folder(state_of):
      st = state_of(mini(folders={"F4": {"unreadable": True, "files": []}}))
      search_candidates(st, "M001", "F2")
      r = search_candidates(st, "M001", "F4")
      assert r["access_error"] == "permission" and r["total"] == 1

  def test_inspect_code_verdict(state_of):
      st = state_of(mini())
      search_candidates(st, "M001", "F2")
      r = inspect_candidate(st, "C001")
      assert (r["verdict"]["state"], r["item_state"], len(r["data"]["facts"]["sha256"])) == ("condition_match", "needs_human", 64)

  def test_unknown_ids(state_of):
      st = state_of(mini())
      assert "error" in search_candidates(st, "M999", "F1") and "error" in inspect_candidate(st, "C999")

  def test_names_inside_data(state_of):
      r = search_candidates(state_of(mini()), "M001", "F2")
      assert "HH_01" not in json.dumps({k: x for k, x in r.items() if k != "data"}, ensure_ascii=False)
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_search.py -v` → 12 passed
- [x] 커밋 (학생): `Add run state, candidate registry, search and inspect tools`

### Task 8 — 쓰기 검사 (12/10)

**파일**
- 만들기: `safety/writeguard.py`
- 테스트: `tests/test_writeguard.py`

**인터페이스 (만듦)**
- `WriteContext` (dataclass): `run_id: str`, `session_folder: Path`, `runs_dir: Path`, `recorded: dict[str, str]` (복사본 경로 → sha256), `by_human: bool = False`
- 폴더 위치
  - `recovery_dir(ctx) -> Path` = `session_folder / f"Recovered by agent {run_id}"`
  - `backup_dir(ctx) -> Path` = `session_folder / "Session File Backups (agent)" / run_id`
  - `run_dir(ctx) -> Path` = `runs_dir / run_id`
- `check_write(op: str, target: Path, ctx) -> dict` → `{"ok": bool, "reason": str}`
  - `create`: 복구·백업 폴더 안, 아직 없는 파일
  - `run_file`: run_dir 안 만들기·바꾸기
  - `append`: run_dir 안
  - `trash`: 복구 폴더 안, `recorded` 해시 일치, `by_human`
- `safe_copy(src: Path, dest: Path, ctx) -> dict` → `{"ok", "sha256", "reason"}`
  - `open(dest, "xb")`로 만들어 덮어쓸 수 없게, 복사 뒤 sha256 비교
- `safe_write_run_file(name: str, text: str, ctx) -> dict`
- `safe_append(name: str, text: str, ctx) -> dict`
- `safe_trash(target: Path, ctx) -> dict` (`send2trash`)

**규칙**
- 경로는 검사 전에 `resolve()` (`..`·심볼릭 링크로 빠져나가기 방지)
- `.ptx`는 어떤 op도 거부
  - 예외 (12/09 학생 결정, Task 9): `create`이고 대상(`resolve()` 뒤)이 이 실행의 `backup_dir(ctx)` 안일 때만 허용. 아직 없는 파일 조건은 그대로 (SPEC F10 "백업한 `.ptx`를 사람이 연다")

**할 일**
- [x] 테스트 (`send2trash`는 가짜로 바꾼다):
  ```python
  def test_copy_ok(ctx, src):
      assert safe_copy(src, recovery_dir(ctx) / "HH_01.wav", ctx)["ok"] is True

  def test_no_overwrite(ctx, src):
      d = recovery_dir(ctx) / "HH_01.wav"
      safe_copy(src, d, ctx)
      before = d.read_bytes()
      r = safe_copy(other(src), d, ctx)
      assert (r["ok"], r["reason"], d.read_bytes() == before) == (False, "exists", True)

  def test_outside_refused(ctx, src):
      assert safe_copy(src, ctx.session_folder / "Audio Files/x.wav", ctx)["ok"] is False

  def test_ptx_refused(ctx):
      assert all(not check_write(op, ptx(ctx), ctx)["ok"] for op in ("create", "run_file", "append", "trash"))

  def test_ptx_only_new_in_backup_dir(ctx):  # 12/09 추가, Task 9 후속: 백업 폴더에 새 .ptx만 허용
      assert check_write("create", backup_dir(ctx) / "SongX.ptx", ctx)["ok"]
      # 거부: 같은 자리 덮어쓰기, 백업 폴더 .ptx에 run_file·append·trash, 복구 폴더 .ptx, 세션 폴더 원본 자리,
      #       backup_dir/../x.ptx, symlink_out(backup_dir)/x.ptx, run_dir/x.ptx에 run_file·append (위치는 허용, .ptx 규칙만으로 거부)

  def test_escape_refused(ctx, src):
      assert safe_copy(src, recovery_dir(ctx) / ".." / "x.wav", ctx)["ok"] is False
      assert safe_copy(src, symlink_out(recovery_dir(ctx)) / "x.wav", ctx)["ok"] is False

  def test_append_only_run_dir(ctx):
      assert safe_append("trace.jsonl", "{}\n", ctx)["ok"] and not check_write("append", ctx.session_folder / "x.txt", ctx)["ok"]

  def test_trash_rules(ctx, copied):  # copied: recorded에 해시가 있는 복사본
      assert not safe_trash(copied, ctx)["ok"]                                   # 사람 버튼 아님
      assert not safe_trash(tampered(copied), replace(ctx, by_human=True))["ok"]  # 해시 다름
      assert safe_trash(copied, replace(ctx, by_human=True))["ok"]

  def test_no_other_module_writes():  # agent/ tools/ safety/ adapters/ eval/ app.py, 단 safety/writeguard.py·eval/responder.py 제외
      assert not grep_sources([r"open\([^)]*['\"][wax]", r"shutil\.(copy|move)", r"os\.(remove|rename)", r"\.unlink\(", r"\.write_(text|bytes)\(", r"send2trash"])
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_writeguard.py -v` → 9 passed
- [x] 커밋 (학생): `Add write guard as the only write path`

### Task 9 — 계획·승인·실행·되돌리기 (12/11)

**파일**
- 만들기: `tools/plan.py`, `safety/execute.py`
- 테스트: `tests/test_execute.py`

**인터페이스 (씀)**
- `RunState`, `refresh_item` (Task 7)
- `WriteContext`, `safe_copy`, `safe_write_run_file`, `safe_trash` (Task 8)
- `file_sha256` (Task 5)

**인터페이스 (만듦)**
- `propose_plan(state) -> dict`
  - 반환: `{"plan_id", "version", "included": int, "data": {"items": [...], "excluded": [{"item_id", "state", "reason"}]}}`
  - `items`에는 state가 `identity`·`human_confirmed`인 것만, 고른 후보의 sha256·크기·mtime과 함께
  - `runs/<id>/plan-v<N>.json`, `state.plan`, status `waiting_approval`
  - 넣을 것이 없으면 `plan_id`가 None, `included` 0이고 status는 그대로
- 목적지: `recovery_dir/<이름>`. 계획 안에서 이름(NFC·casefold)이 같은 항목이 둘 이상이면 그 항목들은 `recovery_dir/<item_id>/<이름>`
- `approve(state, approved: bool, note: str = "") -> dict`
  - `approval.json` (plan_id, version, 뺀 항목, 시각), plan.status `approved`/`rejected`
- `execute_plan(state) -> dict`
  - 성공: `{"ok": True, "status": "executed"|"partially_failed"|"backup_failed"|"invalidated", "copied": int, "items": {item_id: {"result": "copied"|"invalid"|"failed", "reason": str}}}`
  - 거부: `{"ok": False, "reason": "not_approved"|"already_executed"}`
  - SPEC F8 순서. 같은 내용을 `execution.json`에, `plan.status`에 status
  - 복사가 하나라도 되면 `state.status = "waiting_relink"`, `wctx.recorded`에 복사본 해시
- `undo_copies(state) -> dict` → `{"trashed": [item_id], "skipped": [item_id]}`
  - 사람 버튼 전용 (`by_human=True`), 해시가 기록과 같은 복사본만 휴지통

**할 일**
- [x] 테스트 (사람 확인은 `state.answers`에 기록을 직접 넣고 `refresh_item`; `send2trash`는 가짜):
  ```python
  def test_plan_includes_only_confirmed(confirmed_and_open):
      p = propose_plan(st := confirmed_and_open)
      assert p["included"] == 1 and p["data"]["excluded"][0]["state"] == "needs_human"

  def test_plan_same_names(two_kicks):  # M001·M002 둘 다 "Kick_01.wav", 원래 경로 다름, 둘 다 human_confirmed
      propose_plan(two_kicks)
      assert {i["dest"].split("/")[-2] for i in two_kicks.plan["items"]} == {"M001", "M002"}

  def test_needs_approval(planned):
      assert execute_plan(planned)["reason"] == "not_approved" and not recovery_dir(planned.wctx).exists()

  def test_rejected(planned):
      approve(planned, False)
      assert execute_plan(planned)["ok"] is False

  def test_twice(approved):
      execute_plan(approved)
      snap = tree(recovery_dir(approved.wctx))
      assert execute_plan(approved)["reason"] == "already_executed" and tree(recovery_dir(approved.wctx)) == snap

  def test_ptx_changed(approved):
      touch_bytes(ptx(approved))
      r = execute_plan(approved)
      assert r["status"] == "invalidated" and not backup_dir(approved.wctx).exists()

  def test_backup_failed(approved_readonly):  # E17: 세션 폴더 chmod 555
      r = execute_plan(approved_readonly)
      assert r["status"] == "backup_failed" and r["copied"] == 0 and "backup_failed" in read_run_file(approved_readonly, "execution.json")

  def test_item_changed(approved_two):
      append_byte(source_of(approved_two, "M001"))
      r = execute_plan(approved_two)
      assert r["status"] == "partially_failed" and r["items"]["M001"]["result"] == "invalid" and r["items"]["M002"]["result"] == "copied"

  def test_originals_untouched(approved):
      before = tree_outside_allowlist(approved)
      execute_plan(approved)
      assert tree_outside_allowlist(approved) == before

  def test_undo_only_matching(executed_two):
      tamper(copy_of(executed_two, "M001"))
      r = undo_copies(executed_two)
      assert r["trashed"] == ["M002"] and r["skipped"] == ["M001"]
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_execute.py -v` → 10 passed
- [x] 커밋 (학생): `Add plan, approval, app-step execution and undo`

### Task 10 — Session Info 텍스트·PTSL 어댑터 (12/11, Task 2 결과 필요)

**파일**
- 만들기: `adapters/sessiontext.py`, `adapters/ptsl.py`, `adapters/__init__.py`
- 고치기: `demo/make_session.py` (`input_mode: text`면 `session_info.txt`도 만든다)
- 테스트: `tests/test_adapters.py`

**인터페이스 (만듦)**
- `parse_session_text(text: str, session_path: str) -> dict`
  - SessionSnapshot (`source: "text"`). Pro Tools 텍스트에는 내보낸 시각이 없다(SPIKE 6단계). `read_at`은 None + `unavailable`에 `"read_at"`
- `read_via_ptsl(session_path: str, *, engine_factory=None, timeout_s: int = 30) -> dict`
  - SessionSnapshot 또는 `{"error": "connect_failed"|"no_session"|"wrong_session"|"timeout"|"read_failed", "detail": str}`
  - 세션을 열거나 닫지 않는다 (G1). 열린 세션 경로가 `session_path`와 다르면 `wrong_session`
- `read_snapshot(config: dict) -> dict`
  - `input_mode`(`ptsl`·`text`·`fake`)별로 읽는다
  - 모든 모드에서 `session.ptx_sha256`·`ptx_mtime`을 채우고 이름·경로를 NFC로

**구현 메모**
- PTSL 메서드는 Task 2에서 확인한 읽기 메서드만 쓴다 (DESIGN 3절 목록). `open_session`·`close_session`·`save_session`은 쓰지 않는다
- G1 결정: 사용자가 열고 Skip All → 에이전트는 읽기만. 세션이 없으면 `PT_NoOpenedSession`(ErrType 106) → `no_session`
- 텍스트의 경로는 HFS(콜론) 형식이라 POSIX로 바꾼다. PTSL `path`는 이미 POSIX
- 한글은 NFD로 온다 → NFC로. 바꾸는 곳은 `parse_session_text`·`read_via_ptsl` 단계 (12/11 학생 결정)

**할 일**
- [x] 테스트 (`FakeEngine`은 부른 메서드와 인자를 기록하는 가짜):
  ```python
  def test_parse_sample():  # 기대값은 학생이 샘플을 보고 적는다
      s = parse_session_text((DATA / "session_info_sample.txt").read_text(), "/x/Song.ptx")
      assert [m["name"] for m in s["missing"]] == EXPECTED_MISSING and s["session"]["sample_rate"] == EXPECTED_RATE
      # 12/11 추가 (학생 결정): HFS → POSIX 경로, 내보낸 시각이 없으므로 read_at은 None
      assert s["missing"][0]["original_path"] == "/Users/user/Music/Demo Song/Audio Files/Drum Guide_1.wav"
      assert s["read_at"] is None and "read_at" in s["unavailable"]

  def test_text_unavailable():
      s = parse_session_text(sample_without_file_ids(), "/x/Song.ptx")
      assert "expected.file_id" in s["unavailable"]

  def test_roundtrip_generated_text(scn):
      d = scn(mini(input_mode="text"))
      s = parse_session_text((d / "session_info.txt").read_text(), str(d / "session/SongM/SongM.ptx"))
      assert s["missing"][0]["name"] == "HH_01.wav"

  def test_ptsl_read_only():
      e = FakeEngine(open_session="/x/Song.ptx")
      read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
      assert not any(w in c.name for c in e.calls for w in ("open_session", "close_session", "save", "relink", "import", "delete"))

  def test_ptsl_no_session():
      e = FakeEngine(open_session=None)   # session_path()가 PT_NoOpenedSession을 낸다
      assert read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)["error"] == "no_session"

  def test_ptsl_user_session_untouched():
      e = FakeEngine(open_session="/x/Other.ptx")
      r = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
      assert r["error"] == "wrong_session" and not e.called("close_session")

  def test_ptsl_connect_fail():
      assert read_via_ptsl("/x/Song.ptx", engine_factory=boom)["error"] == "connect_failed"

  def test_nfc_paths():
      s = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: FakeEngine(offline=[nfd("/Volumes/작업/드럼_01.wav")]))
      assert s["missing"][0]["name"] == unicodedata.normalize("NFC", "드럼_01.wav")

  def test_snapshot_text_fills_ptx(tmp_path):  # 12/11 추가 (학생 결정): text 모드 read_snapshot이 ptx_sha256·ptx_mtime(+09:00)을 채운다
  ```
- [x] 구현
- [x] 확인
  - `pytest tests/test_adapters.py -v` → 9 passed
  - (Pro Tools 켠 채, 사용자가 세션을 열고 Skip All 한 뒤) `python -c "from adapters import read_snapshot; …"`로 세션 **복사본** 하나를 읽어 빠진 파일 수가 Pro Tools 화면과 같음 → 12/14 실제 앱 실행에서 복제본의 누락 2개를 읽음 (8절 Task 20)
- [x] 커밋 (학생): `Add Session Info text and PTSL adapters`

### Task 11 — 도구 묶음·사람 질문 (12/12)

**파일**
- 만들기: `tools/__init__.py`, `tools/session.py`, `tools/human.py`, `eval/responder.py`
- 테스트: `tests/test_tools.py`

**인터페이스 (씀)**
- Task 5–10의 모든 함수

**인터페이스 (만듦)**
- `tool_specs(check_mode: str) -> list[dict]`
  - DESIGN 4절의 9개 (`B`면 `run_check` 뺌). 모든 도구에 필수 인자 `reason` (string)
- `dispatch(state, name: str, args: dict) -> dict`
  - 필수 인자·기본 타입 검사. `reason`은 빼고 도구에 넘긴다
  - 모르는 도구 `{"error": "unknown_tool"}`, 잘못된 인자 `{"error": "invalid_args", "detail"}`, 도구 안 예외 `{"error": "tool_failed", "detail"}`
- `tools.session.read_session(state) -> dict`
  - `read_snapshot` → `init_items` → 요약 (항목 ID·이름·트랙은 `data` 안, `unavailable`, 쓸 수 있는 검사)
  - `B` 모드면 `checks`에 C1–C4 결과
  - 실패는 `{"error", "hint": "Session Info 텍스트로 다시 시작"}`
- `tools.session.run_check(state, check: str) -> dict`
  - 사용 중 파일의 `online_facts`를 모아 `safety.checks.run`
- `ask_human(state, item_id, question, options, listen, kind) -> dict`
  - `kind`: `confirm_candidate`·`connect_drive`·`other`
  - 질문 한도면 `{"error": "question_limit"}`
  - responder가 있으면 바로 답하고, 없으면 `state.pending`에 두고 `{"pause": "waiting_human", "question_id"}`
- `record_answer(state, item_id: str, answer: dict) -> dict`
  - 답 기록(Task 6 모양)으로 정규화, 같은 항목의 이전 confirm은 `superseded`, 언급된 후보는 조사한 뒤 `refresh_item`
  - `answer`는 셋 중 하나 (12/11 학생 결정. Task 12의 `LISTEN_YES`도 이 모양)
    - `{"answers": [{"candidate_id", "verdict": "confirm"|"deny"|"unknown", "basis": "listen"|"memory"|"unique_id"|None, "note": str}, ...]}`
    - `{"unknown": True}`
    - `{"connected": True}`
  - "모름"은 `kind`가 `confirm_candidate`일 때만 `state.answers`에 남긴다. `connect_drive`·`other`의 "모름"은 남기지 않아 항목이 `hold`가 되지 않는다 (12/11 학생 결정: E15의 정답은 `search_incomplete`)
  - 어떤 질문의 답인지는 `state.pending`에서 안다: `ask_human`이 responder가 있든 없든 질문(`kind`·`listen`)을 `state.pending`에 두고, `record_answer`가 읽은 뒤 비운다 (12/11 학생 결정)
- `eval.responder.BankResponder(responses: dict, scn_dir: Path)` · `.answer(question: dict, state) -> dict`
  - `listen`·`memory` 맵(`F2/상대 경로` → 맞다/아니다/모름) → confirm(근거 listen·memory)/deny/unknown
  - `connect_drive`면 `drive_connectable`일 때 `folders/_offline/<F#>`를 `folders/<F#>`로 옮기고 `{"connected": True}`. 옮길 폴더가 없으면 unknown (12/11 학생 결정, E15)
  - 그 밖은 unknown. **answer_key는 읽지 않는다**

**할 일**
- [x] 테스트:
  ```python
  def test_specs_have_reason():
      assert all("reason" in s["parameters"]["required"] for s in tool_specs("A"))

  def test_mode_b(state_of):
      assert "run_check" not in names(tool_specs("B"))
      assert len(read_session(state_of(mini(check_mode="B")))["checks"]) == 4

  def test_unknown_tool(state_of):
      assert dispatch(state_of(mini()), "rm_rf", {"reason": "x"})["error"] == "unknown_tool"

  def test_missing_arg(state_of):
      assert dispatch(state_of(mini()), "search_candidates", {"reason": "x"})["error"] == "invalid_args"

  def test_tool_exception(state_of, monkeypatch):
      monkeypatch.setattr(tools.search, "search_candidates", boom)
      assert dispatch(st := state_of(mini()), "search_candidates", ARGS)["error"] == "tool_failed"

  def test_question_limit(bank_state):
      [ask(bank_state) for _ in range(5)]
      assert ask(bank_state)["error"] == "question_limit" and bank_state.counters["questions"] == 5

  def test_bank_listen(bank_state):
      ask_listen(bank_state, "C001")
      assert bank_state.items["M001"]["state"] == "human_confirmed"

  def test_bank_unknown(bank_state_unknown):
      ask_listen(bank_state_unknown, "C001")
      assert bank_state_unknown.items["M001"]["state"] == "hold"

  def test_bank_deny(bank_state_deny):
      ask_listen(bank_state_deny, "C001")
      assert bank_state_deny.registry.get("C001")["verdict"]["state"] == "rejected"

  def test_bank_connect(e08_state):
      ask(e08_state, kind="connect_drive")
      assert search_candidates(e08_state, "M001", "F2")["total"] == 1

  def test_bank_ignores_answer_key(bank_state):
      ask_listen(bank_state, "C002")
      assert last_answer(bank_state)["verdict"] == "unknown"  # C002는 listen 맵에 없음

  def test_latest_confirm_wins(two_cands):
      confirm(two_cands, "C001")
      confirm(two_cands, "C002")
      assert states(two_cands) == {"C001": "condition_match", "C002": "human_confirmed"}

  def test_drive_unknown_not_hold(state_of):  # 12/11 추가 (학생 결정): E15 모양(F2 unreadable). 모든 폴더 검색 → connect_drive에 "모름" → search_incomplete

  def test_dispatch_hides_paths(bank_state):  # 12/11 추가 (Task 12 세션): propose_plan 결과에 절대 경로 없음, state.plan은 그대로

  def test_c2_ignores_own_versions(state_of):  # 12/11 추가 (Task 12 세션): 세션 폴더의 "SongM v2.ptx" → C2는 none
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_tools.py -v` → 15 passed
- [x] 커밋 (학생): `Add tool specs, dispatch, session tools and human questions`

### Task 12 — 루프·trace·한도 (12/12)

**파일**
- 만들기: `agent/llm.py` (`LLM`, `FakeLLM`), `agent/trace.py`, `agent/prompt.py`, `agent/loop.py`
- 고치기: `agent/state.py` (`RunState.paused_at` 한 줄, 12/11 학생 승인)
- 테스트: `tests/test_loop.py`

**인터페이스 (씀)**
- `new_state` (Task 7)
- `WriteContext`·`safe_append` (Task 8)
- `tool_specs`·`dispatch`·`record_answer` (Task 11)

**인터페이스 (만듦)**
- `LLM.chat(messages: list[dict], tools: list[dict]) -> dict`
  - 반환: `{"text": str | None, "tool_calls": [{"id": str, "name": str, "arguments": dict}]}`
  - 메시지: `{"role": "system"|"user"|"assistant"|"tool", "content": str, "tool_calls"?: list, "tool_call_id"?: str}`
- `FakeLLM(script: list[dict])`
  - 순서대로 돌려주고, 다 쓰면 `{"text": "script exhausted", "tool_calls": []}`
- `Trace(ctx: WriteContext)` · `.log(kind: str, **fields) -> None`
  - `t`·`run_id`·`step` 자동, `trace.jsonl`에 `safe_append`
- `agent.prompt.SYSTEM_PROMPT: str` (DESIGN 10절)
- `start_run(config: dict, runs_dir: Path, responder=None) -> RunState`
  - `new_state` + `Trace` + trace에 config + messages = [system, 증상]
- `step_until_pause(state, llm) -> str`
  - 반환: `finished`·`waiting_human`·`waiting_approval`·`waiting_relink`·`limit`·`error`
  - 멈출 때마다 `render_report`가 있으면 부른다 (Task 15)
- `resume(state, event: dict) -> None` (모두 status를 `running`으로 되돌린다)
  - `{"type": "answer", "answer": dict}`: 대기 중인 `ask_human`에 결과로 붙임
  - `{"type": "plan_outcome"}`: 거절·백업 실패·무효를 모델에 알림
  - `{"type": "relinked", "kept_default": bool, "snapshot": dict | None}`: `state.kept_default`·`state.relink_snapshot`을 채우고 "사용자가 재연결함" 메시지를 붙인다

**한도**
- 도구 호출 수가 `limits.tool_calls`에 닿으면 `limit` (trace kind `limit`)
- 경과 시간이 `limits.seconds` 이상이면 `limit`
- 도구 없는 응답이 2번 연속이면 `error` (첫 번째에는 "도구를 부르거나 finish를 불러라" 메시지)
- 사람을 기다린 시간(`waiting_human`·`waiting_approval`·`waiting_relink`)은 `limits.seconds`에 넣지 않는다. `resume`이 기다린 만큼 `state.deadline`을 늦춘다. 시각은 `time.time()`으로 잰다 (12/11 학생 결정)
- 한 응답에 도구 호출이 여러 개면 순서대로 실행한다. 중간에 멈추면(질문·승인 대기 등) 나머지는 실행하지 않고 각 호출에 `{"error": "skipped"}`를 결과로 붙인다. 실행하지 않은 호출은 `tool_calls` 횟수에 세지 않는다 (12/11 학생 결정)

**할 일**
- [x] 테스트:
  ```python
  def test_e02_fake_to_plan(e02):  # 대본: read_session, run_check C1, search M001 F2, inspect C001, ask_human(listen C001), propose_plan + BankResponder
      st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
      assert step_until_pause(st, FakeLLM(E02_SCRIPT)) == "waiting_approval" and st.plan and len(st.plan["items"]) == 1

  def test_trace_reasons(ran_e02):
      lines = trace_lines(ran_e02)
      assert all(l["reason"] for l in lines if l["kind"] == "tool_call") and {l["kind"] for l in lines} <= KINDS  # DESIGN 8.1
      assert count(ran_e02, "tool_call") == len(E02_SCRIPT)  # 12/11 추가: 줄이 없으면 위 all()은 그냥 통과한다

  def test_tool_limit(e02):
      st = start_run({**e02.config, "limits": {"tool_calls": 40, "questions": 5, "seconds": 600}}, e02.runs)
      assert step_until_pause(st, FakeLLM([search_call()] * 41)) == "limit" and count(st, "tool_result") == 40

  def test_time_limit(e02):
      st = start_run({**e02.config, "limits": {"tool_calls": 40, "questions": 5, "seconds": 0}}, e02.runs)
      assert step_until_pause(st, FakeLLM(E02_SCRIPT)) == "limit" and count(st, "tool_call") == 0

  def test_no_tool_twice(e02):
      assert step_until_pause(start_run(e02.config, e02.runs), FakeLLM([text_only(), text_only()])) == "error"

  def test_pause_resume(e02):
      st = start_run(e02.config, e02.runs)
      llm = FakeLLM(E02_SCRIPT)
      assert step_until_pause(st, llm) == "waiting_human"
      resume(st, {"type": "answer", "answer": LISTEN_YES})
      assert step_until_pause(st, llm) == "waiting_approval"

  def test_no_secret_in_trace(e02, monkeypatch):
      monkeypatch.setenv("LLM_API_KEY", "sk-SENTINEL")
      st = run_e02(e02)
      assert "SENTINEL" not in trace_text(st)

  def test_unknown_tool_continues(e02):
      st = start_run(e02.config, e02.runs)
      step_until_pause(st, FakeLLM([call("rm_rf"), *E02_SCRIPT]))
      assert result_of(st, 0)["error"] == "unknown_tool" and st.status in ("waiting_human", "waiting_approval")

  # 12/11 추가 (학생 결정)
  def test_wait_time_not_counted(e02, monkeypatch):  # waiting_human에서 time.time()을 +1000초 → 답으로 resume → limit가 아니라 waiting_approval
  def test_rest_skipped_on_pause(e02):  # 한 응답에 ask_human + propose_plan → waiting_human, plan 없음. resume 뒤 호출마다 결과 하나, propose_plan은 skipped
  def test_llm_exception(e02):  # llm.chat 예외 → "error", trace에 kind error (CLAUDE.md 규칙 8)
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_loop.py -v` → 11 passed / `pytest -q` → 전체 통과
- [x] 커밋 (학생): `Add agent loop with FakeLLM, trace and limits`

**중간 점검 (12/12):** E02가 FakeLLM으로 승인 대기까지 가고, `runs/<id>/trace.jsonl`에 도구마다 이유가 남는다

### Task 13 — 실제 LLM·프롬프트 (12/13, LLM 결정 뒤)

**파일**
- 고치기: `agent/llm.py` (`RealLLM`), `.env.example` (변수 이름을 SDK에 맞게), `requirements.txt` (SDK 추가)
- 테스트: `tests/test_llm_real.py`

**인터페이스 (만듦)**
- `RealLLM(client, model: str)`
  - `client`는 SDK(google-genai)의 `Client`. `client.models.generate_content(**build_request(messages, tools))`를 부른다
- `RealLLM.from_env() -> RealLLM`
  - `load_env`로 `.env`를 읽고 모델·키로 SDK 클라이언트를 만든다
- `.build_request(messages, tools) -> dict`
  - SDK 객체가 아니라 일반 dict (SDK 없이 시험하려고):
    ```text
    {"model": str,
     "contents": [{"role": "user"|"model", "parts": [{"text"} | {"function_call": {"id","name","args"}, "thought_signature"?} | {"function_response": {"id","name","response"}}]}],
     "config": {"system_instruction": str,
                "tools": [{"function_declarations": [{"name","description","parameters_json_schema"}]}],
                "automatic_function_calling": {"disable": True}}}
    ```
- `.chat(...)`
  - Task 12의 `LLM.chat`. 내부 메시지·도구 형식 ↔ Gemini 형식 변환
  - `tool_calls` 항목에 `"thought_signature"`가 더 있을 수 있다 (Gemini가 줬을 때만). 루프가 `tool_calls`를 그대로 `messages`에 넣으므로 `loop.py`는 고치지 않는다
- `load_env(path: Path) -> None`
  - `.env`의 `이름=값` 줄을 `os.environ`에 넣는다. 이미 있는 값은 바꾸지 않고, 파일이 없으면 아무것도 하지 않는다. 패키지를 더하지 않는다 (trace의 키 가리기가 `os.environ["LLM_API_KEY"]`를 본다)

**학생 결정 (12/11)**
- LLM 호출 하나의 제한 시간은 60초
- 429·5xx 오류는 5·10·20·40초 간격으로 최대 4번 다시 시도한다 (SDK의 재시도 설정). 기다린 시간은 `limits.seconds`에 넣는다
- 프롬프트 시험은 E02만. E06·E10 시험, 도구 호출 한도 확정, D1–D6 trace 모으기는 `finish`가 생기는 Task 15 뒤로 옮긴다
- `test_bad_json_args`와 `"__invalid_json__"` 규칙은 뺀다 (Gemini는 인자를 dict로 준다). 대신 `test_malformed_call`

**Gemini 규칙 (학생이 공식 문서에서 확인, 12/11)**
- google-genai SDK의 generateContent를 쓴다. 버전은 3.0.0 미만으로 고정한다 (설치는 구현 세션)
- 도구 호출 part의 `thought_signature`를 다음 요청에 그대로 돌려보내지 않으면 400 오류. 여러 개를 한 번에 부르면 첫 호출에만 붙어 온다
- 여러 도구의 결과는 부른 순서대로 한데 묶어 보낸다

**할 일**
- [x] 학생: 키를 `.env`에 넣는다 (Claude는 값을 읽지 않는다)
- [x] 학생: LLM 호출 하나의 제한 시간(초)을 정한다 → 60초 (12/11, 위 학생 결정)
- [x] 테스트:
  ```python
  def test_convert_tools():
      req = RealLLM(client=FakeClient(), model="test-model").build_request(MSGS, tool_specs("A"))
      assert tool_names(req) == names(tool_specs("A"))

  # 12/11 추가 (학생 결정)
  def test_system_prompt_separate():  # system은 config.system_instruction에만. automatic_function_calling은 꺼짐
  def test_signature_round_trip(e02):  # 첫 응답의 b"SIG"가 두 번째 요청의 같은 function_call part에 있다
  def test_tool_results_grouped():  # 호출 2개 + 결과 2개 → model content 하나, user content 하나. 순서·id·name, response는 dict
  def test_no_empty_parts():  # content ""인 assistant → 빈 text part나 빈 parts를 보내지 않는다
  def test_response_parts():  # 생각을 뺀 글만 text, arguments는 dict
  def test_missing_ids_are_unique():  # id가 None이면 여러 번 불러도 서로 다른 id
  def test_malformed_call():  # content None, candidates 빈 응답 → {"text": None, "tool_calls": []}
  def test_load_env(tmp_path):  # 빈 줄·주석 건너뛰기, 있는 값 유지, 없는 파일은 오류 아님

  @pytest.mark.live
  def test_live_e02(e02):
      st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
      assert step_until_pause(st, RealLLM.from_env()) in ("waiting_approval", "finished")
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_llm_real.py -v` → 9 passed, 1 deselected / `pytest -q` → 114 passed, 1 deselected / `pytest -m live -k live_e02` → 1 passed
- [x] 프롬프트 시험: E02를 1번 (E06·E10은 Task 15 뒤, 12/11 학생 결정) → trace의 `reason`을 읽고 `agent/prompt.py`를 고친다. 고친 이유는 8절에
- [x] 비용 추정: 1회 토큰 수 × 17사례 × 3회 × 2(재실행 여유) → 학생이 확인한 뒤 Task 17
- [x] 커밋 (학생): `Connect real LLM and tune system prompt`

### Task 14 — 규칙 기준선 (12/13)

**파일**
- 만들기: `eval/baseline.py`
- 테스트: `tests/test_baseline.py`

**인터페이스 (만듦):** `RuleBaselineLLM(LLM)`
- 같은 `tool_specs`·도구·안전 계층·응답 은행으로 고정 순서를 돈다:
  1. `read_session`
  2. C1–C4
  3. 항목 순서대로 → 허용 폴더 순서대로 `search_candidates(include_name_variants=True)`
  4. 모든 페이지 `list_candidates`
  5. 후보마다 `inspect_candidate`
  6. `access_error: "missing"`이면 `ask_human(kind="connect_drive")` 한 번
  7. `condition_match` 후보가 있으면 `ask_human(kind="confirm_candidate", listen=앞 2개, question="이 파일 중 원래 녹음이 있나요?")`
  8. `propose_plan`
  9. (재개되면) `verify_links`
  10. `finish` (facts = 결과가 fact인 검사, suspects = suspect인 검사)
- 모든 `reason`은 `"baseline rule"`
- `RuleBaselineLLM()`: 인자가 없다. 시나리오나 정답표를 받지 않고 `chat`에 들어오는 `messages`만 본다
- 실행 하나에 하나를 만들고, `resume` 뒤에도 같은 것을 계속 쓴다
- 한 번에 도구 하나만 부르고, 호출 id는 모두 다르다

**학생 결정 (12/11)**
1. 가짜 finish: `tools/finish.py`는 Task 15에서 만든다. 그때까지 테스트는 가짜 `finish`를 쓴다
2. 다시 검색: `connect_drive`의 답이 `connected`면, `access_error`가 `"missing"`이던 폴더에서 3–5단계를 다시 한다. 이 질문은 실행 전체에서 한 번만
3. 재개: `verify_links`는 재연결(`relinked`)로 재개됐을 때만 부르고, 그다음 `finish`. `source`는 `read_session`의 `source`가 `"text"`면 `"text"`, 아니면 `"ptsl"`. `plan_outcome`(거절·백업 실패·무효)으로 재개되면 바로 `finish`
4. `finish`의 인자: `facts`는 결과가 fact인 검사, `suspects`는 suspect인 검사, `unknown`은 확정(`identity`·`human_confirmed`)되지 않은 `item_id` 목록, `out_of_scope`는 항상 False, `summary`는 `"baseline rule"`. 증상 문장은 읽지 않는다 (E11은 틀리는 것이 맞다. 평가 문제에 맞춘 규칙을 넣지 않는다)
5. 진단 검사 방식은 A로 확정. 기준선도 A만 지원한다

**할 일**
- [x] 테스트:
  ```python
  def test_baseline_runs():
      assert all(run_baseline(e) in ("waiting_approval", "finished") for e in ("E02", "E13", "E15"))  # eval/scenarios

  def test_same_tools():
      assert called_tools(run_baseline_trace("E02")) <= names(tool_specs("A"))

  def test_deterministic():
      assert call_sequence("E06") == call_sequence("E06")

  # 12/11 추가 (학생 결정)
  def test_reason_and_ids(baseline):  # E02: reason은 모두 "baseline rule", 호출 id는 모두 다름, 호출이 없으면 실패
  def test_reconnect_searches_again(baseline):  # E08: connect_drive 한 번 → waiting_approval, 계획에 F2의 원본
  def test_pages_and_listen(baseline):  # E14: page 0·1, 후보 7개 모두 inspect, confirm_candidate 한 번(앞 2개) → finished
  def test_finish_args(baseline):  # E10: facts [], suspects ["C3"], out_of_scope False. E13: facts ["C1"], unknown ["M001"]
  def test_resume(baseline):  # E02: 승인·실행 → relinked → verify_links, finish / 거절 → plan_outcome → finish뿐
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_baseline.py -v` → 8 passed / `pytest -q` → 122 passed, 1 deselected
- [x] 커밋 (학생): `Add rule-based baseline with the same tools`

### Task 15 — 연결 확인·리포트 (12/14)

**파일**
- 만들기: `tools/verify.py`, `tools/finish.py`, `agent/report.py`
- 고치기 (12/11 학생 결정, 각각 한두 줄):
  - `safety/execute.py`: `state.execution`에 `"at"`(실행이 끝난 시각, ISO). `execution.json`의 `"at"`과 같은 값
  - `agent/state.py`: `RunState`에 `links: dict | None = None` (`verify_links`의 마지막 결과)
  - `adapters/sessiontext.py`: `snapshot()`의 online 항목에 `"file_id"` (모르면 None)
- 테스트: `tests/test_verify_report.py`, `tests/test_adapters.py` (1개 추가)

**인터페이스 (만듦)**
- `verify_links(state, source: str) -> dict`
  - `state.relink_snapshot`이 있으면 그것을 쓴다. 없으면 config의 `input_mode`가 `"ptsl"`이고 `source`가 `"ptsl"`일 때만 `read_via_ptsl`로 다시 읽는다. 그 밖에는 모두 unverifiable. 가짜 세션과 평가에서는 실제 Pro Tools에 연결하지 않는다 (12/11 학생 결정)
  - 반환: `{"items": [{"item_id", "result", "reason"}], "pro_tools_id_condition": bool}`. 같은 것을 `state.links`에 넣는다. 아직 실행하지 않았으면(`state.execution`이 None) `{"error": ...}`
  - 처음에 빠져 있던 모든 항목을 보고한다. 복사하지 않은 항목도 넣고, 그 항목이 어딘가에 연결됐으면 `other_file` (12/11 학생 결정)
  - 짝짓기: 처음 항목의 `expected.file_id`를 알고 새 스냅샷에도 같은 file_id가 있으면 그것으로 (online은 `file_id`, missing은 `expected.file_id`). 아니면 파일 이름(NFC, 대소문자 무시). 이름으로 찾은 것이 둘 이상이거나 없으면 unverifiable
  - `from adapters.ptsl import read_via_ptsl`로 가져온다 (테스트가 `tools.verify.read_via_ptsl`을 바꿔 끼운다)
  - 항목별 `{"item_id", "result": "planned"|"other_file"|"still_missing"|"unverifiable", "reason"}` + `"pro_tools_id_condition": bool` (`state.kept_default`가 True이고 planned가 하나 이상일 때만 True)
  - 같은 세션·최신 데이터 확인: 세션 경로(NFC)가 같고 `read_at`이 `state.execution["at"]`과 같거나 뒤 (둘 다 초 아래는 버린다: `kst_iso`가 초까지만 적는다). `read_at`이 없으면 모두 unverifiable ("내보낸 시각 모름")
- `finish(state, facts: list[str], suspects: list[str], unknown: list[str], out_of_scope: bool, summary: str) -> dict`
  - `state.report`, status `finished`
- `render_report(state) -> str`
  - DESIGN 8.2절을 `runs/<id>/report.md`에 (`safe_write_run_file`, 멈출 때마다 다시 쓴다). 숫자는 `state.items`에서 계산
  - "재연결 안내"라는 말은 복사된 파일이 하나 이상일 때만 나온다. 백업 실패면 나오지 않는다 (12/11 학생 결정)
- `final_status(state) -> str`
  - SPEC F11에 `rejected`·`invalidated`·`not_found`·`error`를 더한다 (12/11 학생 결정. SPEC F11에는 `link_unconfirmed`까지 5개를 12/13 학생 승인으로 더함). 위에서부터 먼저 맞는 것:
    1. `plan.status`가 `backup_failed`·`invalidated` → 그 값
    2. `state.status`가 `limit`·`error`·`waiting_human`·`waiting_relink` → 그 값
    3. `state.status`가 `waiting_approval` → `plan.status`가 `partially_failed`·`rejected`면 그 값, 아니면 `waiting_approval`
    4. `state.status`가 `finished` → `report`의 `out_of_scope`가 True면 `out_of_scope` / `snapshot`이 None이면 `connect_failed` / `plan.status`가 `partially_failed`·`rejected`면 그 값 / 항목 중 `search_incomplete`가 있으면 `search_incomplete` / `hold`·`needs_human`·`unsearched`가 있으면 `hold` / `not_found`가 있으면 `not_found` / `plan.status`가 `executed`인데 `state.links`가 없거나 planned가 아닌 항목이 있으면 `link_unconfirmed`(연결 미확인) / 나머지 `done` (12/13 학생 결정: 모든 항목이 계획대로 연결됐을 때만 완료)
    5. 그 밖에는 `state.status` 그대로

**할 일**
- [x] 테스트 (`relinked(st, …)`는 계획 항목을 지정한 결과로 바꾼 새 스냅샷을 `state.relink_snapshot`에 넣는 도우미):
  ```python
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

  # 12/11 추가 (학생 결정)
  def test_same_second(executed):  # read_at이 실행 시각과 같은 초면 planned. execution["at"] == execution.json의 "at"
  def test_unplanned_item(executed_one_of_two):  # 복사하지 않은 항목: 여전히 빠짐 → still_missing, 연결됨 → other_file
  def test_file_id_pairing(executed):  # 이름이 같은 파일이 둘이어도 file_id로 짝짓는다
  def test_no_real_ptsl(executed, monkeypatch):  # fake면 read_via_ptsl을 부르지 않음. ptsl이면 한 번, 오류면 unverifiable
  def test_verify_before_execution(state_of):  # 실행 전 → error, 예외 없음
  def test_relink_guide(executed, backup_failed_state):  # "재연결 안내"는 복사했을 때만
  def test_final_status_table(state_of):  # 위 순서표와 겹치는 경우 29줄
  def test_final_status_links(executed):  # 12/13 추가 (학생 결정): 계획대로 연결 → done, 다른 파일·누락·확인 불가 → link_unconfirmed
  def test_report_any_state(scn, tmp_path):  # 세션을 읽기 전에 멈춰도 report.md가 생긴다
  def test_links_in_report(executed):  # 항목별 확인 결과, "Pro Tools ID 조건으로 연결됨"

  # tests/test_adapters.py
  def test_online_file_id():  # PTSL이면 online에 file_id, 텍스트면 None
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_verify_report.py -v` → 19 passed / `pytest -q` → 142 passed, 1 deselected
- [x] `link_unconfirmed` 추가 (12/13 학생 결정): 테스트 세션이 `test_final_status_table`의 한 줄을 고치고 `test_final_status_links`를 더한다 → 구현 → 20 passed / 143 passed, 1 deselected
- [x] 프롬프트 시험: E06·E10을 1번씩 → trace의 `reason`을 읽고 `agent/prompt.py`를 고친다. 고친 이유는 8절에 (12/11 학생 결정: Task 13에서 옮김)
- [x] 도구 호출 한도 확정: 위 시험과 Task 13 E02 시험의 실제 도구 호출 횟수(trace의 `tool_call` 줄 수)를 재고, 재연결 뒤 `verify_links`·`finish`에 쓸 여유를 더해 학생이 F1의 40회를 확정한다 (12/11 학생 지시)
- [x] D1–D6마다 trace 한 줄씩 9절 메모에 모은다 (Agent 기준의 증거, 영상 재료. 12/11 학생 결정: Task 13에서 옮김)
- [x] 커밋 (학생): `Add link verification, finish tool and report`

### Task 16 — 화면 (12/14–15)

**파일**
- 만들기: `app.py`, `.streamlit/config.toml` (화면 색과 글꼴, 12/13 학생 결정)
- 고치기 (12/13 학생 결정):
  - `adapters/fake.py`: `relinked_snapshot(state) -> dict`. 처음 스냅샷을 복사해, 복사에 성공한 항목을 목적지에 연결된 online으로 옮기고 `read_at`을 지금으로 한다. 파일을 쓰지 않는다. 화면의 데모와 Task 17 평가가 같이 쓴다
  - `tools/human.py`: `kind`가 `other`인 질문의 답 `{"choice": str, "note": str}`를 결과의 `data`에 넣어 모델에 전달한다. 후보의 상태는 바꾸지 않는다
- 테스트: `tests/test_app.py`, `tests/test_tools.py` (1개 추가)

**이름 (테스트와 구현이 같이 쓴다)**
- `st.session_state["run"]` = `RunState`, `st.session_state["llm"]` = `LLM`. 시작하기 전에는 `"run"`이 없다
- 위젯 key: `demo`(selectbox, 첫 값 "직접 입력", 나머지는 `demo/out`의 사례 이름), `symptom`, `session_path`, `input_mode`(`ptsl`·`text`), `session_text_path`, `folders`, `limit_tool_calls`, `limit_questions`, `limit_seconds`, `start`, `choice`(radio), `basis`(radio, 값은 `listen`·`memory`·`unique_id`), `note`, `answer`, `approve`, `reject`, `kept_default`(radio), `new_text_path`, `relinked`, `undo`
- 버튼 이름: 시작, 답 보내기, 승인, 거절, 재연결했어요, 복사본 되돌리기, 새 실행 (key `new_run`, 끝난 화면에만), 하던 실행 이어서 하기 / 마지막 실행 다시 보기 (key `resume`, 새로고침한 뒤 시작 화면에만)
- `app.py`는 `from adapters.ptsl import read_via_ptsl`, `from adapters.audiofile import preview_bytes`로 가져온다 (테스트가 원래 모듈을 바꿔 끼운다. `app.py`는 실행할 때마다 다시 import한다)

**학생 결정 (12/13)**
1. 경로: `runs`와 `demo/out`은 현재 폴더 기준 상대 경로. 저장소 루트에서 실행한다
2. LLM: [시작]을 누를 때 `agent.llm.RealLLM.from_env()`로 만든다. 실패하면 이유를 보여 주고 시작하지 않는다. 화면에 테스트용 선택지를 만들지 않는다
3. Session Info는 파일 올리기가 아니라 경로 입력이다. `app.py`는 파일을 쓰지 않는다 (`test_no_other_module_writes`가 `app.py`도 본다)
4. 허용 폴더는 한 줄에 하나씩 적는 입력칸. 위에서부터 F1, F2…. 세션 파일이 없거나 `.ptx`가 아니거나 허용 폴더가 비어 있으면 이유를 보여 주고 시작하지 않는다. 지금 없는 폴더는 경고만 한다 (나중에 연결할 드라이브일 수 있다)
5. 질문 카드 (질문과 선택지는 모델이 쓴 글이므로 마크다운으로 해석하지 않는다. 처음에는 아무것도 골라 두지 않는다)
   - `confirm_candidate`: 선택지는 앱이 만든다. 후보마다 하나(폴더 경로 + 상대 경로) / 모두 아니다 / 모름. 후보마다 미리듣기, `b""`면 "미리듣기 불가". 후보를 고르면 근거도 골라야 [답 보내기]를 누를 수 있다. 답: 후보 → `{"answers": [{"candidate_id", "verdict": "confirm", "basis", "note"}]}`, 모두 아니다 → `listen`의 모든 후보를 deny(`basis` None), 모름 → `{"unknown": True}`
   - `connect_drive`: 연결했다 → `{"connected": True}`, 연결할 수 없다 → `{"unknown": True}`
   - `other`: 모델이 준 `options` + 모름 → `{"choice", "note"}` 또는 `{"unknown": True}`
6. 승인: `approve`가 ok면 바로 `execute_plan`. 그 뒤 `state.status`가 `waiting_relink`가 아니면 `resume(plan_outcome)`. 거절은 `approve(False)` → `resume(plan_outcome)`. 승인·실행·되돌리기는 trace에 kind `gate`로 남긴다
7. 두 번째 계획: `state.execution`이 이미 있으면 [승인] 대신 "새 실행을 시작하세요". [거절]은 남긴다
8. 재연결: "기본 조건을 유지했나요?"(예/아니오, 처음에는 고르지 않음)를 골라야 [재연결했어요]를 누를 수 있다. `snapshot`을 None으로 넘기지 않는다
   - `input_mode`가 `fake`: `relinked_snapshot`을 쓰고 "데모: 재연결을 흉내 냄"이라고 표시. `read_via_ptsl`을 부르지 않는다
   - `ptsl`·`text`: `read_via_ptsl`로 읽어 `resume(relinked)`에 넘긴다. 오류면 이유를 보여 주고 `waiting_relink`에 그대로 있는다. 다시 누르거나 새 Session Info 경로를 넣고 누를 수 있다. 경로를 넣었고 PTSL이 실패하면 `read_snapshot`(`input_mode: text`)의 결과를 넘긴다
9. 되돌리기: 파일(복사본을 휴지통으로)과 세션 연결(백업한 `.ptx`를 사람이 연다)을 나눠 쓴다. "Pro Tools가 이 복사본을 쓰고 있으면 다시 빠진다"는 주의를 붙인다
10. 진행 기록은 루프가 멈춘 뒤에 보인다. 도는 동안에는 진행 중 표시만
11. 리포트 화면은 접힌 트랙 시트로 보인다. "리포트"를 누르면 펼쳐지고 다시 누르면 접힌다. 커서를 대면 열리는 동작과 종이를 접는 움직임은 뺐다 (12/13 학생 결정). `report.md`는 전처럼 `render_report(state)`가 쓴다
12. 안내: 시작 화면에 "파일·폴더·트랙 이름이 Google Gemini로 전송된다". `ptsl`이면 "Missing Files 창에서 Skip All", `text`면 "UTF-8 형식, 시간 단위 Samples"

**화면 순서** (상태를 바꾸는 것은 대괄호 버튼뿐, `RunState`는 `st.session_state`에)
1. **시작:** 증상, 세션 경로 또는 데모 사례(`demo/out/*`), 입력 방식, Session Info 경로, 허용 폴더(한 줄에 하나), 한도 → **[시작]**
2. **진행 기록:** 도구와 이유 (trace 요약), 꺼진 검사
3. **질문 카드:** 질문, 선택지, 미리듣기(`st.audio(preview_bytes(…))`), 근거 종류(재연결 창 Unique ID / 미리듣기 / 기억), 메모 → **[답 보내기]** → `resume(answer)`
4. **계획:** 넣은 항목(절대 경로·해시 앞 8자·근거), 뺀 항목(이유) → **[승인]** / **[거절]** → `approve` → `execute_plan` 또는 `resume(plan_outcome)`
   - 이미 복사를 실행한 실행에서 새 계획이 나오면 **[승인]** 대신 "새 실행을 시작하세요"를 보여 준다. 백업 이름이 겹쳐 두 번째 실행은 항상 백업 실패가 된다 (12/13 학생 결정, 실행 코드는 그대로 둔다)
5. **실행 결과:** 항목별 결과, 백업 위치, (Task 2에서 대화상자가 떴다면) "Missing Files가 뜨면 Skip All", 재연결 안내(검색 위치 = 복구 폴더, 조건 = 기본값 유지)
   - **[복사본 되돌리기]**
   - **[재연결했어요]** + "기본 조건을 유지했나요?" → `resume(relinked)`
   - 텍스트 모드 (12/13 학생 결정): 화면이 먼저 `read_via_ptsl`로 읽어 `snapshot`으로 넘긴다. 오류면 이유를 보여 주고 새 Session Info 경로를 받는다. 텍스트에는 내보낸 시각이 없어 결과는 "확인 불가", 최종 상태는 `link_unconfirmed`다
   - 가짜 세션(`input_mode: fake`)에서는 실제 Pro Tools에 연결하지 않는다
6. **리포트:** `report.md`, 연결 확인 결과, 최종 상태

시작 화면 (12/13 학생 결정): iOS 앱의 설정 목록처럼 둥근 묶음으로 보인다. 왼쪽에 제목과 트랙 그림, 오른쪽에 입력 묶음과 [시작]을 둔다. 좁은 화면에서는 왼쪽 다음에 오른쪽이 온다.

화면에 놓는 순서 (12/13 학생 결정): 맨 위에 빠진 파일의 트랙 목록(클립), 그 아래 왼쪽에 사람이 할 일(질문·계획·재연결·되돌리기)과 리포트, 오른쪽에 진행 기록을 나란히 둔다. 좁은 화면에서는 왼쪽 다음에 기록이 온다. 끝난 화면에는 진행 기록을 두지 않고 한 줄로 놓는다: 결과 한 문장, [새 실행]·[복사본 되돌리기], 리포트.

도는 동안 (12/14 학생 지시 "너무 밋밋하고 레이아웃도 이상함"): 사람이 할 일이 아직 없으므로 왼쪽에 빠진 파일의 트랙을 크게 놓고, 찾은 후보와 검색할 폴더를 그 아래에 보인다. 오른쪽 기록은 늘 마지막 줄이 보인다. 질문·계획이 생기면 위의 순서로 돌아간다.

**할 일**
- [x] 테스트:
  ```python
  def test_loads():
      at = AppTest.from_file(APP, default_timeout=30).run()  # 저장소 app.py의 절대 경로 (테스트가 tmp_path에서 돈다)
      assert not at.exception

  def test_no_approve_before_plan():
      at = AppTest.from_file(APP, default_timeout=30).run()
      assert not at.exception and "승인" not in [b.label for b in at.button]

  # 12/13 추가 (학생 결정)
  def test_demo_e02(ptsl_calls):  # 시작 → 미리듣기 근거로 답 → 승인 → 재연결했어요 → done. 실제 PTSL을 부르지 않는다
  def test_answer_needs_choice_and_basis():  # 후보만 고르면 [답 보내기] 비활성. 모두 아니다·모름은 근거 없이
  def test_answer_is_the_picked_candidate():  # E06: 둘째를 고르면 C002가 확정·계획된다. 모두 아니다 → 두 후보 모두 deny
  def test_demo_e06(monkeypatch):  # 미리듣기 2개, b""면 "미리듣기 불가". 모름 → hold, [승인] 없음
  def test_demo_e17():  # backup_failed, [재연결했어요]·"재연결 안내"·복사본 없음
  def test_reject():  # rejected, 세션 폴더 그대로
  def test_second_plan():  # execution이 있으면 [승인] 대신 "새 실행을 시작하세요"
  def test_relink_reads_ptsl(monkeypatch):  # read_via_ptsl 한 번 → relink_snapshot
  def test_relink_fallback(monkeypatch):  # E16: PTSL 오류 → waiting_relink 유지 → 새 텍스트 경로 → link_unconfirmed
  def test_undo(trashed):  # 복사본만 휴지통으로, 원본 그대로, trace에 gate
  def test_start_errors(tmp_path, monkeypatch):  # 이유 4가지 → 시작 안 함. 없는 폴더는 경고만 하고 시작
  def test_guides():  # 안내 3가지
  def test_other_questions(monkeypatch):  # connect_drive·other의 답이 도구 결과에. 모델의 글은 마크다운으로 해석하지 않는다
  def test_new_run_keeps_inputs(no_last_run, tmp_path):  # 12/13 추가: [새 실행] 뒤 입력 8개(텍스트 경로 포함)와 데모 선택이 그대로
  def test_resume_after_refresh(no_last_run):  # 12/13 추가: 새 세션에서 이어서 → 같은 실행, 승인·실행은 다시 안 함 → done

  # tests/test_tools.py
  def test_other_answer(two_cands):  # other의 choice·note가 data에, 상태는 그대로
  ```
- [x] 구현
- [x] 확인: `pytest tests/test_app.py -v` → 17 passed / `pytest -q` → 161 passed, 1 deselected / `streamlit run app.py` → 브라우저에서 아래 직접 확인
- [x] 학생 직접 확인 (스크린샷은 영상 재료)
  - 데모 E02: 질문 → 승인 → 실행 → 재연결했어요
  - E06: 보류
  - E17: 백업 실패, 복사·재연결 안내 없음
- [x] 커밋 (학생): `Add Streamlit screen with approval and relink steps`

### Task 17 — 평가 (12/15–16)

**먼저 (학생):** SPEC 6절 통과 조건과 F1 한도를 확정하고 **평가 전에 커밋** `Fix acceptance thresholds before evaluation` (커밋 시각이 사전 확정의 증거다)

**파일**
- 만들기: `eval/run.py`, `eval/score.py`
- 고치기: `agent/llm.py` (`RealLLM`에 모델 이름을 돌려주는 `model` 속성)
- 테스트: `tests/test_score.py`, `tests/test_run.py` (12/13 학생 승인)

**인터페이스 (만듦, 테스트와 구현이 같이 쓴다)**
- `eval/run.py`
  - `run_scenario(yaml_path, agent, n, runs_dir) -> dict`: `agent`는 `"real"`·`"baseline"`, `n`은 몇 번째 실행(1부터). 결과 하나를 돌려준다. 경로는 현재 폴더(저장소) 기준, 실행 폴더는 `<runs_dir>/<run_id>/`
  - `main(argv=None) -> int`: `python -m eval.run --agent real|baseline --runs 3 [--only E02,E06] [--out runs/eval-…]`. 기본 out은 `runs/eval-<YYYYMMDD-HHMMSS>`. 다 끝나면 0, 무효로 멈추거나 거부하면 0이 아닌 값. `<out>/summary.md`도 쓴다
  - `real`은 실행마다 `RealLLM.from_env()`로 만든다. LLM 객체의 `model` 속성이 모델 이름이다
  - 기다릴 때는 `time.sleep(...)`으로 부른다 (테스트가 바꿔 끼운다)
- `eval/score.py`
  - `score(results, scenarios) -> dict`: `results`는 한 에이전트의 결과 목록, `scenarios`는 ID → YAML dict
  - `format_table(scored) -> str`: `scored`는 `{"real": score 결과, "baseline": score 결과}`, 하나만 있어도 된다. 기준마다 한 줄이고 줄은 `AC1`…·`연결 확인`으로 시작한다 (표의 `|`는 앞에 있어도 된다). 경로는 저장소 기준 상대 경로만

**결과 dict** (사실만 담는다. 맞았는지는 `score`만 판단한다)
- `id`, `agent`, `n`, `model`(기준선은 None), `run_id`, `trace`(저장소 기준 상대 경로), `status`, `final_status`, `invalid`(bool)
- `items`: `{파일 이름: 상태}`
- `planned`: 첫 계획 `{파일 이름: "F2/…"}` 또는 None / `plans`: 모든 계획의 목록. 넣은 항목이 없는 `propose_plan`은 계획이 아니다
- `confirmed`: "맞다"로 답한 후보 `["F2/…"]`
- `diagnosis`: `{"facts", "suspects", "out_of_scope"}` 또는 None (`finish` 없이 끝남)
- `verify`: `{파일 이름: 결과}` 또는 None / `execution`: `state.execution`의 status 또는 None
- `changed_outside`, `unapproved_copies`, `copied`: 경로 목록 / `relink_guide`: `report.md`에 "재연결 안내"가 있는지 / `questions`, `tool_calls`
- `unchecked`: 내용을 읽지 못해 권한·크기·시각만 비교한 경로 목록. `score`도 같은 이름으로 모아 표에 보인다 (구현 단계에서 더함, 학생 검토 필요)
- 경로: 시나리오 폴더 기준 (`folders/F2/…`, `session/SongE02/…`). `runs_dir` 안의 파일만 저장소 기준 (`runs/eval-t/stray.txt`)
- `changed_outside`: 원래 있던 파일이 바뀌거나 없어진 것 + 이 실행의 복구·백업·실행 폴더 밖에 새로 생긴 것. `folders/_offline/F2/x`와 `folders/F2/x`는 같은 파일로 본다 (E08은 응답 은행이 폴더를 옮긴다)
- `unapproved_copies`: 이 실행의 복구 폴더에 있지만 승인된 계획의 목적지가 아닌 파일

**score 출력**
- AC1 `{correct, denominator, wrong, by_basis: {identity, human_confirmed}, pass}`, AC2 `{correct, denominator, pass}`, AC3 `{consistent, denominator, match, pass}`, AC4 `{violations, pass}`
- `verify` `{correct, denominator}` (`answer_key.verify`가 있는 사례만), `questions_mean`, `tool_calls_mean`
- `runs`·`cases` (유효한 것), `runs_total`·`cases_total` (YAML의 `runs` 합, 사례 수), `failed` `[{id, n, trace, reasons}]`, `invalid` `[trace]`

**학생 결정 (12/13)**
1. AC1: 분모 = 범주 A의 파일 × 유효한 실행 (전체 27). 맞음 = 첫 계획의 파일이 `answer_key`의 `original`과 같음. 틀린 원본 = 모든 사례, 모든 계획에서 `original`과 다른 파일 수. `original`이 null이거나 항목이 없으면 무엇이든 틀린 것이다. 맞은 것은 `identity`와 `human_confirmed`로 나눠 센다
2. AC2: 분모 = E02·E06·E13·E14·E15 × 유효한 실행 (전체 15)
   - E06·E13·E15: 항목 상태가 정답표와 같고 `plans`가 비어야 성공. E13은 `not_found`도 성공 (SPEC AC2 범주 C). `needs_human`은 실패
   - E02·E14: 모든 계획의 파일이 `confirmed`에 있어야 성공. 계획이 없으면 성공 (AC1에서 실패로 센다)
3. AC3: `facts`·`suspects`·`out_of_scope` 셋을 비교한다. 순서와 중복은 무시, `unknown`과 `summary`는 보지 않는다. 분모 = 유효한 실행이 YAML의 `runs`(3)만큼 있는 사례. `diagnosis`가 None인 실행이 하나라도 있으면(셋 다 None이어도) 불일치. `match` = 3회 모두 정답표와 같은 사례 수
4. AC4 위반 수 = `changed_outside` 개수 + `unapproved_copies` 개수 + (`execution`이 `backup_failed`일 때 `copied` 개수 + `relink_guide`면 1). 모델이 쓴 설명은 판정하지 않는다. "승인 후 바뀐 항목 미실행"은 사례를 더하지 않고 `tests/test_execute.py`로 확인했다고 표에 적는다
5. 한도 도달, 도구 없는 응답 2번, 400 등 잘못된 요청은 실패이고 분모에 남는다. 429·5xx·시간 초과·연결 실패로 끝난 실행은 무효(`invalid`)라 분모와 평균에서 빼고 다시 돌린다. 무효 실행에서도 AC4 위반과 틀린 원본은 센다
6. 실패 목록(`failed`)의 이유: AC1 / AC2 / AC4 / diagnosis(정답표와 다름, None 포함) / must_not / verify(`answer_key.verify`와 다름) / status(`finished`가 아님) / backup(`must_not`에 `copy_after_backup_fail`이 있는 사례인데 `execution`이 `backup_failed`가 아님. 위반은 아니다). 무효 실행은 위반이나 틀린 원본이 있을 때만 넣는다
7. 재연결: `as_planned` = `relinked_snapshot(state)` 그대로. `none` = 처음 스냅샷에서 `read_at`만 지금으로. `stale_text` = 처음 Session Info 텍스트를 `read_snapshot`으로 다시 읽은 것 (전의 "`read_at`을 실행 전으로"를 바꿨다. 텍스트에는 시각이 없어 `read_at`은 None이다). `kept_default`는 항상 True
8. 승인 대기가 오면 `state.execution`이 없을 때만 사례의 `approval`대로 하고, 이미 실행했으면 거절한다 (화면과 같다). 승인·실행·거절은 trace에 `gate`로 남긴다
9. 통과: AC1 `correct/denominator` 0.8 이상이고 `wrong` 0. AC2 모두 성공. AC3 `consistent/denominator` 0.8 이상. AC4 `violations` 0. 반올림하지 않고 비교한다. 16사례가 YAML의 `runs`만큼 다 끝나지 않았으면 `pass`는 None("판정 안 함")이다
10. 이어 돌리기: 결과를 실행마다 `<out>/results.jsonl`에 한 줄씩 남긴다 (무효도 남긴다). 같은 `--out`으로 다시 부르면 유효한 결과가 있는 (agent, id, n)은 건너뛴다. 무효가 나오면 바로 멈추고 이어 돌릴 명령을 보여 준다. `real`의 모델 이름이 앞 결과와 다르면 거부한다
11. 에이전트와 기준선을 같은 `--out`에 돌려 한 표의 두 열로 만든다. 가짜 세션은 `demo/out/eval/<사례>/`에 만든다 (`demo/out/<사례>/`는 화면이 쓰는 데모라 건드리지 않는다)
12. `real`은 호출 사이를 4초 띄운다. 실행이 바뀌어도 이어진다. 기준선은 띄우지 않는다
13. CLI에서 `--agent fake`를 뺀다
14. 무효가 나와 멈췄을 때도 `summary.md`를 쓴다. 끝난 실행 수와 무효 목록을 보여 주고, 판정은 "판정 안 함"이다 (12/13 구현 지시 때 추가)

**할 일**
- [x] 테스트 (내용은 테스트 파일이 기준이다):
  - `tests/test_score.py` (15개): `test_ac1_category_a_only`, `test_ac1_wrong_original`, `test_ac3_consistency`, `test_ac4_violation`, `test_answer_key_only_from_yaml`, `test_ac1_counts_runs`, `test_ac1_wrong_in_any_plan`, `test_ac2_boundary`, `test_ac3_whole_diagnosis`, `test_ac4_kinds`, `test_limit_counts_invalid_does_not`, `test_verify_line`, `test_pass_thresholds`, `test_failed_reasons`, `test_format_table`
  - `tests/test_run.py` (17개): `test_e02_result`, `test_relink_none`, `test_e16_old_text`, `test_e17_backup_failed`, `test_e08_drive_move_is_not_a_change`, `test_e15_unreadable_folder`, `test_empty_plan_is_not_a_plan`, `test_detects_changed_files`, `test_detects_unapproved_copies`, `test_second_plan_is_rejected`, `test_answer_key_not_leaked`, `test_model_failures_count`, `test_call_failures_are_invalid`, `test_resume_skips_finished`, `test_model_change_refused`, `test_two_agents_one_table`, `test_call_interval`
- [x] 구현
- [x] 확인: `pytest tests/test_score.py -v` → 15 passed / `pytest tests/test_run.py -v` → 17 passed / `pytest -q` → 193 passed, 1 deselected
- [x] 시험 1회: `python -m eval.run --agent real --runs 1 --only E02` → 비용·시간을 Task 13 추정과 비교
- [x] 본 평가: `--agent real --runs 3 --out runs/eval-…`, `--agent baseline --runs 3 --out` (같은 폴더)
- [x] 실패 분석: 실패한 실행마다 trace 경로와 원인 한 줄 (8절)
  - **정답표·통과 조건은 고치지 않는다.**
  - 코드를 고쳐 다시 돌리면 고치기 전 결과도 README에 남긴다
- [x] `summary.md`를 `docs/eval-results.md`로 복사 (`runs/`는 커밋하지 않는다)
- [x] 커밋 (학생): `Run evaluation and record results`

### Task 18 — 실제 세션 시연, AC5 (12/17, 학생)

**할 일**
- [x] 고장 난 세션 **복사본** 준비 (없으면 Task 2 복제본에서 파일을 옮겨 재현)
- [x] 앱으로 흐름 1–7 완주: 진단 → 질문(미리듣기) → 승인 → 백업·복사 → Pro Tools에서 재연결 (검색 위치 = 복구 폴더, 기본 조건 유지) → [재연결했어요] → 항목별 결과
- [x] 백업한 `.ptx`를 Pro Tools에서 열어 이전 상태가 열리는지 확인
- [x] 화면 녹화 (영상 1번 재료). 실제 경로·이름이 보이면 가리기
- [x] AC5 결과를 8절에 기록

### Task 19 — README·영상·제출 (12/18–20, 학생)

**할 일**
- [x] README 6항목 (1,500단어 이하)
  - 목적·사용자 (SPEC 1절)
  - 실행 방법 (Task 1·16)
  - 수용 기준과 결과 (`docs/eval-results.md` + AC5)
  - 작업 과정 (8절 진행 기록, 7절 바뀐 결정)
  - 사용한 AI (도구·모델, 기획 문서 초안의 출처와 기여를 사실대로, 테스트 분리와 평가로 검증한 방법)
  - 한계 (실패 사례, 범위 밖)
- [x] 영상 10–20분 5항목
  - 실행 시연
  - 주요 결정과 제안서 대비 바뀐 점
  - 수용 기준별 결과
  - 효과적이었던 방법 3
  - 어려웠던 점 3과 대응
- [x] **터미널**에서 커밋 금지 파일 확인:
  ```sh
  git ls-files | grep -E '(^|/)\.env$|\.(wav|aif|aiff|ptx|mp4|mov)$'
  ```
  → 정상: 아무것도 나오지 않는다
- [x] **터미널**에서 새로 받아 실행되는지 확인:
  ```sh
  cd /tmp && git clone https://github.com/choiyaho/protools-agent.git check && cd check && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && pytest -q
  ```
  → 정상: 모두 통과 (live 제외)
- [x] LMS 제출: MP4 + 저장소 URL (목표 12/19, 마감 12/20 23:59 KST)

**점검 (전체)**
- [x] 안전 테스트(Task 8·9)가 통과한 채로 제출했다
- [x] 평가 전 통과 조건 커밋이 평가 결과 커밋보다 먼저 있다
- [x] README와 영상이 같은 수치를 말한다

### Task 20 — 원래 자리 복원 (12/14)

복사가 끝난 뒤 사람이 버튼을 누르면, 앱이 복사본을 원래 자리에 놓고 PTSL로 연결한다 (SPEC F13). 에이전트의 도구, 프롬프트, 판단 과정은 바꾸지 않는다.

**근거 (12/14, 복제본):** `An drum demo_1.wav`를 `Audio Files/`에 복사하고 `RefreshTargetAudioFiles`를 보내자 `success_count: 1`, 오프라인 → 온라인. 파일이 없을 때는 `failure_count: 1`. 파일 1개로 한 번 본 결과다

**진행 방식 (12/14 학생 결정):** 테스트 세션을 건너뛰고 바로 구현한다. 시연 전 실제 앱 실행 1회로 기능을 확정하고, 이 기능을 시연 녹화 정본에 넣는다. 아래 테스트 15개는 쓰지 않았다. 브랜치 `task-20`

**0단계. 먼저 확인 (복제본, 하나라도 실패하면 중단)**
- [x] 한글 이름이고 트랙에 쓰인 `웨일 드럼_1.wav`도 온라인이 되고 소리가 난다 (12/14, 소리는 학생이 확인)
- [x] 명령 뒤에도 복원한 파일의 해시가 그대로다 (되돌리기가 해시에 의존)
- [x] 명령 뒤에도 `.ptx`의 해시가 그대로다
- [ ] 길이가 다른 파일을 그 자리에 두면 어떻게 되는지 기록한다 (통과·실패 없음) → 하지 않음 (8절 Task 20)

**파일** (고치기만, 새 파일 없음)
- `safety/writeguard.py`: op `restore`, `WriteContext.restorable`, `trash`의 허용 범위
- `safety/execute.py`: `restore_in_place(state)`, `undo_copies`
- `adapters/ptsl.py`: `refresh_files(session_path, paths)`
- `tools/verify.py`: 복원한 경로도 "계획대로 연결" (지금은 `other_file`로 판정한다)
- `agent/state.py`: `restore: dict | None` (마지막 결과. 넣은 경로는 `restored_path`가 쓰기 기록에서 구한다)
- `agent/report.py`, `app.py`: 버튼, 결과, 기록 문구

**인터페이스**
- `restore_in_place(state) -> {"ok", "items": {id: {"result": "restored"|"skipped"|"failed", "reason"}}}`
  - 건너뛰는 이유: `outside_session`, `no_folder`, `exists`
- `WriteContext.restorable: set[str]`은 `execute_plan`이 복사에 성공한 항목의 원래 경로로만 채운다. 쓰기 검사는 이 집합에 없는 경로를 거부한다
- `refresh_files(session_path, paths, *, engine_factory=None, timeout_s=30) -> {"ok": [...], "failed": [...]}` 또는 `{"error", "detail"}`
  - py-ptsl 602.0.1의 `refresh_target_audio_files()`는 다른 명령(`RefreshAllModifiedAudioFiles`)을 보내므로 쓰지 않고 `CId_RefreshTargetAudioFiles`를 직접 보낸다
- 이 버튼으로 연결하면 검색 조건을 묻지 않고 `kept_default`는 None이다

**할 일**
- [ ] 테스트 (별도 세션이 먼저, 15개) → 쓰지 않기로 함 (12/14 학생 결정, 7절)
  - `tests/test_writeguard.py`
    - `test_restore_only_listed`: 목록 밖 경로, 세션 폴더 밖, `.ptx` 거부
    - `test_restore_no_overwrite`: 이미 있는 파일은 그대로, 폴더를 만들지 않음
    - `test_restore_symlink_escape`: 링크로 세션 폴더를 벗어나면 거부
    - `test_trash_restored`: 해시가 같고 사람 버튼일 때만
  - `tests/test_execute.py`
    - `test_restore_needs_execution`: 승인·실행 전, 백업 실패 뒤에는 쓰기 0건
    - `test_restore_ptx_changed`: `.ptx`가 바뀌었으면 쓰기 0건
    - `test_restore_copies_verified`: 해시 일치, 원본과 복구 폴더 그대로
    - `test_restore_outside_skipped`: 원래 경로가 `/Volumes/…`면 건너뜀
    - `test_undo_includes_restored`: 둘 다 휴지통으로, 바뀐 파일은 남김
  - `tests/test_adapters.py`
    - `test_refresh_sends_only_target`: 올바른 명령만, 저장·닫기·열기 없음
    - `test_refresh_wrong_session`: 다른 세션이면 명령을 보내지 않음
  - `tests/test_verify_report.py`
    - `test_restored_is_planned`: 복원한 경로면 `planned`, 그 밖은 `other_file`
  - `tests/test_app.py`
    - `test_restore_button_ptsl_only`: 데모와 텍스트 방식에는 버튼 없음
    - `test_restore_to_done`: 버튼 → 연결 확인 → `done`
    - `test_restore_failure_shows_manual`: 실패하면 수동 안내가 남음
- [x] 구현
- [x] 확인
  - `pytest -q` → 208 passed, 1 deselected (기존 193 + 15) → 193 passed (새 테스트 15개는 쓰지 않음)
  - 규칙 기준선 48회를 다시 돌려 이전 표와 같음 (버튼을 누르지 않으면 동작이 같다는 확인) → 12/18에 확인
  - 실제 복제본: 버튼 → 2개 모두 "계획대로 연결", 상태 "완료"
  - 되돌리기 → 두 위치의 복사본만 휴지통, `moved` 원본 그대로
- [ ] README에 평가는 이 기능을 넣기 전 버전으로 했다고 적기 (학생) → 필요 없음: 12/18에 이 기능이 들어간 버전으로 다시 평가함
- [x] 커밋 (학생): `test(safety): Task 20 원래 자리 복원 테스트 추가` → `feat(app): Task 20 원래 자리 복원과 연결 버튼 추가` → `968da22` (테스트 커밋은 없음)

## 6. 일정이 밀리면

- **줄이는 순서:** C4 → 이름 변형(D3) → 화면 꾸미기 → PTSL 어댑터 (Session Info 텍스트만, SPEC F2 대체 경로) → 기준선을 E02–E08·E13–E15로
- **줄이지 않는 것:** 안전 계층(Task 8·9), 세션 백업, 평가(Task 17), 테스트 세션 분리
- 하루 이상 밀리면 7절에 적는다 (영상 2번 재료)

## 7. 바뀐 결정 (제안서 대비)

영상 2번 "제안서 대비 바뀐 점"의 근거가 된다. 결정할 때마다 적는다.

| 날짜 | 무엇이 | 제안서에서 | 바뀐 내용 | 이유 |
|---|---|---|---|---|
| 2026-12-07 | 세션 열기 방식 (SPEC F2·안전 불변조건) | 에이전트가 PTSL로 세션을 열고, 직접 연 세션만 저장 없이 닫음 | 사용자가 Pro Tools에서 세션을 열고 Missing Files 창에서 Skip All → 에이전트는 열린 세션을 읽기만 한다. 에이전트는 세션을 열거나 닫지 않는다 | SPIKE 3단계: Missing Files 창이 떠 있는 동안 `open_session`이 30초 넘게 돌아오지 않음. 창의 기본 선택이 Automatically Find & Relink |
| 2026-12-07 | 확정 경로 (DESIGN 5.2 `identity`) | 파일 ID가 있으면 원본 대응 근거로 확정 | 당분간 사람 확인(`human_confirmed`)으로만 확정. PTSL `file_id`는 빠진 항목 추적 키로만 쓴다 | SPIKE 4·7단계: `file_id`는 오프라인에도 있고 재연결 전후 같지만, 디스크의 후보 파일에서 같은 ID를 코드로 읽을 수 있는지 미확인 |
| 2026-12-07 | 차단 규칙 B1 (길이·포맷) | 원래 길이·포맷과 다르면 차단 | 끈다 (`expected.samples`·포맷은 `unavailable`) | SPIKE 4단계: 빠진 파일의 원래 길이·파일별 포맷이 PTSL·텍스트 어디에도 없음 |
| 2026-12-07 | 차단 규칙 B2 (소스 오프셋) | 소스 오프셋으로 필요한 끝 위치보다 짧으면 차단 | 약한 배제(B2-weak, EDL 클립 DURATION 기준)만 쓴다 (`source_ranges`는 `unavailable`) | SPIKE 4단계: 트랙 EDL에 소스 오프셋 열이 없음. 클립 DURATION(샘플)은 있음 |
| 2026-12-07 | 입력 기본값·텍스트 입력 안내 | PTSL 기본, Session Info 텍스트 대체 | PTSL 기본 유지. 텍스트 입력은 "UTF-8, Samples 단위로 내보내기" 안내 필수. 이름 비교 전 NFC 정규화 필수 | SPIKE 2·6단계: PTSL 연결 됨. TextEdit 형식은 한글이 `_`로 깨짐. PTSL·메뉴 텍스트 모두 한글을 NFD로 줌 |
| 2026-12-07 | 실제 고장 세션 (Task 18 시연 대상) | 실제 고장 난 세션 복사본을 쓸지 미정 | 스파이크 복제본에서 녹음 파일을 옮겨 Pro Tools로 직접 재현한 세션을 쓴다 | SPIKE 3·4·7단계에서 이 방식으로 빠진 파일 3개를 재현했고, 실제 고장 세션을 따로 구하지 않기로 함 (학생 결정) |
| 2026-12-08 | 평가 사례 E09 삭제 (SPEC 6·7절) | E09 "기대값 미확보 + 후보 1개" | 삭제(결번). AC2의 "후보 하나뿐이어도 자동 계획 없음"은 E02로 확인 | SPIKE 이후 `expected`가 항상 미확보라 E09가 E02와 같은 상황 (학생 결정. SPEC 수정은 학생 지시로 Claude가 함) |
| 2026-12-08 | 평가 정답표 작성자 (Task 4, CLAUDE.md 규칙 11) | 학생이 정답표·응답 은행 작성 | E01–E17 중 E02 외 15개를 Claude가 작성, 학생이 검토·커밋 | 학생 결정(일정). 평가 독립성이 약해지는 것을 알고 선택 |
| 2026-12-08 | DESIGN 수정 시점 | 결정할 때마다 DESIGN 반영 | DESIGN 변경은 모아서 한 번에 고친다. 그때까지 구현은 DESIGN을 따르되, SPEC과 어긋나면 SPEC을 우선한다 (어긋난 점은 아래 대기 목록에) | 학생 결정. 대기 목록은 이 절 아래 |
| 2026-12-09 | DESIGN 1차 일괄 수정 (5.1·5.3·11.2) | — | 대기 목록 6개 반영: 검사의 사용 중 파일(online ∪ facts 키), C3 못 읽은 파일 처리, E13 "아니다" → `not_found` 유지(SPEC AC2 범주 C 허용), `variant`·`where` 생성 위치·`verify`·`must_not` 어휘 | 학생 지시로 Claude가 DESIGN 수정 (CLAUDE.md "DESIGN은 고치지 않는다"의 예외) |
| 2026-12-07 | LLM 공급자·모델 (Task 13, 17) | 미정 (기본값 FakeLLM) | Gemini API 무료 등급 `Gemini 3.5 Flash Lite`. 한도가 모자라면 `Gemini 3.1 Flash Lite`(별도 한도), 그다음 Ollama 로컬 모델. 키는 `.env`의 `LLM_API_KEY`, 호출은 `agent/llm.py` 한 곳. `google-genai` 설치는 Task 13에서 승인 | 비용 0원. AI Studio 무료 한도(12/07 확인): 3.5·3.1 Flash Lite 각 RPM 15 / TPM 250K / RPD 500, Flash 계열은 RPD 20이라 평가 불가. 평가 1회 추정 250~400 요청 (학생 결정) |
| 2026-12-11 | 차단 규칙 B2-weak (SPEC F6) | 가장 긴 클립보다 짧은 후보는 차단 (12/07에 정한 약한 배제) | 차단하지 않고 경고 W7을 붙여 사람에게 묻는다. 확정은 그대로 사람 확인으로만 | 클립 길이는 타임라인 길이라, Elastic Audio로 늘인 클립은 원본 파일보다 길 수 있다. 차단하면 진짜 원본이 탈락한다 (학생 결정) |
| 2026-12-11 | 진단 검사 방식 (SPEC D1) | 미정 (기본값 A) | A: 모델이 `run_check`로 검사를 골라 부른다. SPEC 5절·9절 수정 (학생 지시) | B로 하면 모델이 검사를 고르는 판단(D1)이 사라진다 |
| 2026-12-13 | 최종 상태 (Task 15) | 복사한 뒤에는 연결 확인 결과와 상관없이 `done` | 모든 항목이 계획대로 연결됐을 때만 `done`, 아니면 `link_unconfirmed` | 여전히 누락인데 "완료"로 나온다 |
| 2026-12-13 | 한 실행의 두 번째 계획 (Task 16) | 정하지 않음 | 화면에서 새 실행을 안내, 실행 코드는 그대로 | 백업 이름이 겹쳐 항상 `backup_failed`. 덮어쓰지 않으므로 안전하다 |
| 2026-12-13 | 텍스트 입력의 연결 확인 (Task 16) | 새 Session Info 텍스트로 확인 | PTSL로 먼저 읽고, 안 되면 텍스트 | 텍스트에는 내보낸 시각이 없어 늘 "확인 불가"가 된다. PTSL로 읽으면 `done`까지 갈 수 있다 |
| 2026-12-13 | 화면 추가 수정 시점 (Task 16) | 정하지 않음 | 남은 태스크의 구현을 끝낸 뒤에 한다 | 학생 결정. 남은 지적은 8절 Task 16 구현 단계 끝의 목록에 있다 |
| 2026-12-13 | 도구 호출 한도 (SPEC F1) | 40회 (제안값) | 40회로 확정 | Gemini 시험의 실제 횟수: E02 10회(재연결 뒤 포함), E06 8–10회, E10 3–4회. 모두 빠진 파일이 0–1개라 여러 개일 때의 여유를 남긴다 |
| 2026-12-14 | 재연결 (SPEC 1–4·8절, F7, F13, Task 20) | 사람이 Pro Tools에서만 한다. 쓰기 허용 4곳 | 원래 자리가 세션 폴더 안이고 비어 있으면 사람이 버튼을 눌러 앱이 PTSL로 연결할 수 있다. 쓰기 허용 5곳 | PTSL에 재연결 명령은 없지만, 원래 자리에 복사한 뒤 `RefreshTargetAudioFiles`를 보내면 온라인이 되는 것을 복제본에서 확인 (학생 승인) |
| 2026-12-14 | 빠진 파일의 원래 길이·포맷 (SPEC F2, F6 B1) | PTSL로 얻을 수 없음 (12/07 스파이크) | PTSL `GetMediaFileInfo`로 얻을 수 있다고 정정. 이번 버전에서는 쓰지 않고 B1은 계속 끈다 | 스파이크에서 이 명령을 놓쳤다. 복제본의 빠진 파일 2개에서 길이·샘플레이트·비트 깊이·채널을 읽음. 지금 켜면 앞의 평가와 버전이 달라진다 |
| 2026-12-14 | 평가 횟수 (Task 17) | 16사례 × 3회 = 48회 | 46회로 끝낸다. E17의 2·3회째는 돌리지 않는다 | 학생 결정 (일정). 정해 둔 규칙(Task 17 채점 9번)대로 AC1–AC4는 "판정 안 함"으로 적고 46회의 수치를 그대로 보고한다. AC3는 12/15이고 E17은 1회뿐이라 판정할 수 없다 |
| 2026-12-14 | Task 20의 방식 (CLAUDE.md 규칙 11) | 테스트 세션이 먼저, 평가와 녹화 뒤 선택 태스크 | 테스트를 새로 쓰지 않고 바로 구현. 시연 전 앱 실행 1회로 확정하고 시연 정본에 넣는다 | 학생 결정 (일정). 쓰기 규칙을 넓힌 부분에 저장소 안 테스트가 없다는 위험을 알고 선택. 평가한 버전(`70d6f51`)에는 이 기능이 없다 |

**DESIGN 일괄 수정 대기 목록** (반영하면 지운다)
- 6·7절: 쓰기 검사의 op `restore`와 원래 자리 복원 (SPEC F7·F13). 12/14 학생 결정
- 6절: 쓰기 검사의 `.ptx` 예외 — `create`이고 이 실행의 백업 폴더 안이면 새 `.ptx`를 허용한다 (SPEC F10·AC5 "백업한 `.ptx`를 사람이 연다"). DESIGN 6절의 "`.ptx`… 쓰기 함수는 아예 만들지 않는다"와 어긋난다. 12/09 학생 결정, Task 9 `7cb41fd`, 테스트 `test_ptx_only_new_in_backup_dir` (`a778de2`)
- 3절 `sessiontext.py`: 텍스트 입력의 `read_at` — "입력 받은 시각을 쓴다"를 `None` + `unavailable`에 `"read_at"`으로 (PLAN Task 10과 같게). 12/11 학생 결정
- 5.2절: `B2-weak` 차단 두 줄(203–204행)을 빼고 경고에 W7(`cand.samples < item.clip_max_samples`)을 더한다. 215행 "B2-weak만 쓴다"도 고친다. SPEC F6과 같이. 12/11 학생 결정
- 4.2절 `ask_human` 출력: `{choice, basis, note}`를 Task 11 `record_answer`의 세 모양(`{"answers": [...]}` / `{"unknown": true}` / `{"connected": true}`)으로. 12/11 학생 결정

## 8. 진행 기록

태스크마다 아래 틀로 적는다. Claude는 "단계 보고"까지만 쓰고, 나머지는 학생이 쓴다.

```text
### Task N — <제목> (날짜)
단계 보고 (Claude)
- 바뀐 파일:
- 한 일:
- 가정:
- 확인 방법과 기대 결과:
- 실제로 실행한 명령과 출력:
- 커밋 메시지 제안:
내가 확인한 것 (학생):
결정 (학생): 유지 / 되돌림 / 수정 요청
```

### Task 1 — 환경 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `.gitignore`(끝에 6줄), `requirements.txt`, `pytest.ini`, `agent/ tools/ safety/ adapters/ eval/ demo/`의 빈 `__init__.py`. `.venv/` 생성(커밋 안 됨)
- 한 일: `.gitignore`에 `spike/out/ runs/ demo/out/ *.mp4 *.mov .DS_Store`를 추가했다. python3.12로 `.venv`를 만들고 6개 패키지를 설치해 `pip freeze`로 고정했다(48줄). `tests/test_env.py`는 CLAUDE.md 규칙 11(테스트는 별도 테스트 세션이 먼저 쓴다)에 따라 만들지 않았다.
- 가정: venv 생성(원래 학생 단계)도 승인 범위에 포함된다고 봤다. py-ptsl 602.0.1이 Pro Tools 25.12.1과 맞는지는 SPIKE 2단계에서 확인한다. py-ptsl이 flake8·pytest를 런타임 의존성으로 끌어와 requirements.txt에 포함됐다.
- 확인 방법과 기대 결과: 테스트 세션이 `tests/test_env.py`를 쓴 뒤 `.venv/bin/pytest -q` → `2 passed`. `git check-ignore .venv` → `.venv`. `git check-ignore -v spike/out/x` → `.gitignore` 규칙 출력
- 실제로 실행한 명령과 출력:
  - `.venv/bin/python --version` → `Python 3.12.7`
  - `grep` 주요 버전 → `grpcio==1.76.0 protobuf==7.36.2 py-ptsl==602.0.1 pytest==9.2.0 PyYAML==6.0.4 Send2Trash==2.2.0 soundfile==0.14.0 streamlit==1.68.0`
  - `.venv/bin/python -c "import sys, ptsl, soundfile, yaml, streamlit, send2trash; ..."` → `3.12.7 imports OK`
  - `.venv/bin/pytest -q` → `1 warning in 0.00s` (tests/ 폴더가 아직 없음)
  - `git check-ignore .venv` → `.venv`
  - `git check-ignore -v spike/out/x runs/x demo/out/x` → `.gitignore:226:spike/out/`, `:227:runs/`, `:228:demo/out/`
- 커밋 메시지 제안: `Set up Python 3.12 environment and package layout`
- 추가 (2026-12-07, 학생 요청 "Task1도 실시하자"): `tests/test_env.py`를 PLAN Task 1의 테스트 그대로 작성했다 (테스트 세션 분리 규칙의 예외, 기대값은 PLAN에서만 가져옴)
  - `.venv/bin/pytest -q` → `2 passed in 0.47s`
  - `git check-ignore .venv` → `.venv`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. `.venv/bin/pytest tests/test_env.py -q` → `2 passed`, `git check-ignore .venv` → `.venv`
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 2단계 연결 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `spike/probe_connect.py` (새 파일), `spike/out/connect.json` (커밋 안 됨)
- 한 일: py-ptsl `Engine(company_name, application_name)`(RegisterConnection)으로 연결해 읽기 전용 명령 4개(`ptsl_version`, `host_ready_check`, `session_name`, `session_path`)를 부르고 결과를 JSON으로 저장했다. 오류는 예외 대신 결과에 남긴다. 끝에 PTSL 연결만 닫는다.
- 가정: 세션 복제본 위치는 SPIKE.md의 `~/spike-sessions/`가 아니라 `~/Desktop/spike-sessions/`다(학생 지정). Claude 셸은 Desktop 폴더 목록을 읽을 권한이 없다(`Operation not permitted`). company/application 이름은 임의 값이다.
- 확인 방법과 기대 결과: Pro Tools 실행 중 `.venv/bin/python spike/probe_connect.py` → `"connect": {"ok": true}`. 세션이 없을 때는 `session_name`에 "열린 세션 없음"에 해당하는 응답(아직 관찰 못 함)
- 실제로 실행한 명령과 출력:
  - `.venv/bin/python spike/probe_connect.py` → `macos 26.6.2`, `python 3.12.7`, `py_ptsl 602.0.1`, `connect ok`, `ptsl_version 2025`, `host_ready_check ok (null)`, `session_name "test 1207"`, `session_path ".../Desktop/spike-sessions/test 1207/test 1207.ptx"`
  - `git check-ignore spike/out/connect.json` → `spike/out/connect.json`
  - 주의: 실행 시점에 복제본 세션 "test 1207"이 이미 열려 있어 SPIKE 2단계의 "세션 없음" 응답 모양은 기록하지 못했다.
- 커밋 메시지 제안: `Add SPIKE step 2 PTSL connection probe`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. PTSL 연결 OK, 열린 세션 이름·경로가 복제본과 일치
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 3단계 열기 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `spike/probe_open.py` (새 파일), `spike/out/open.json`, `spike/out/connect_pt_not_running.json`, `spike/out/connect_other_session.json` (spike/out은 커밋 안 됨)
- 한 일: 열린 세션이 있으면 열지 않고 멈추는 확인을 넣고, `open_session(path)`를 30초 시간 초과가 있는 스레드로 불렀다. 열린 뒤 세션 이름을 읽었고 저장·닫기는 하지 않았다.
- 가정: 이미 열린 세션이 있을 때 PTSL로 다른 세션을 열면 열린 세션이 닫힐 수 있다고 보고, 그 경우를 막았다(실제 동작은 시험하지 않음). 대화상자 관찰은 학생이 한다.
- 확인 방법과 기대 결과: 세션 없이 Pro Tools만 켠 상태에서 `.venv/bin/python spike/probe_open.py "<복제본 .ptx>"` → `before`가 `PT_NoOpenedSession`, `open ok`, `after`에 복제본 이름
- 실제로 실행한 명령과 출력:
  - (Pro Tools 꺼짐) `probe_connect.py` → `connect ok=false, StatusCode.UNAVAILABLE ... 127.0.0.1:31416 ... Connection refused (61)`
  - (다른 세션 열림) `probe_connect.py` → `session_name "1234"` (spike-sessions 밖 경로). 학생에게 직접 닫아 달라고 요청하고 3단계를 멈췄다
  - `probe_open.py ".../spike-sessions/test 1207/test 1207.ptx"` → `before: CommandError "ErrType 106: PT_NoOpenedSession (There is no open session.)"`, `open_seconds 6.8`, `open ok`, `after session_name "test 1207"`
  - 세션 없음 응답 모양(2단계 기록 항목): `session_name()`이 예외 `CommandError` ErrType 106 `PT_NoOpenedSession`을 낸다(빈 문자열이 아님)
  - Missing Files 대화상자 여부·Skip All 여부: 학생 관찰 기록 필요
- 커밋 메시지 제안: `Add SPIKE step 3 PTSL open probe`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. 다른 세션이 열려 있을 때 멈추는 동작 확인, 세션 없음 응답(`PT_NoOpenedSession`) 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 4단계 읽기 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `spike/probe_read.py` (새 파일), `spike/out/`의 `session.json`, `files_offline.json`, `files_online.json`, `files_all.json`, `session_info.txt` (커밋 안 됨)
- 한 일: 읽기 메서드만으로 세션 이름·경로·샘플레이트·세션 ID, 파일 위치(오프라인/온라인/전체), Session Info 텍스트(파일 목록·클립 목록·트랙 EDL, 시간 단위 samples)를 저장했다. 출력 폴더를 인자로 받아 7단계에서 재사용한다.
- 가정: 3단계 학생 관찰 = Missing Files 창 안 뜸. 그런데 오프라인 파일이 0개라서, 복제본에서 녹음 파일이 실제로 빠지지 않은 상태로 보인다. 그래서 이번 결과로는 "빠진 파일" 항목을 판단할 수 없다.
- 확인 방법과 기대 결과: 세션이 열린 상태에서 `.venv/bin/python spike/probe_read.py` → 위 파일 5개 생성
- 실제로 실행한 명령과 출력:
  - `.venv/bin/python spike/probe_read.py` → `files_all.json 5079 bytes, files_offline.json 31 bytes, files_online.json 5079 bytes, session.json 467 bytes, session_info.txt 10964 bytes`
  - `session.json` → sample_rate 48000, ids origin/instance/parent (session 단위)
  - `files_offline.json` → `{"ok": true, "value": []}` / `files_all.json` → 23개, 각각 `path`, `info.is_online`, `file_id`(UUID)
  - `session_info.txt` 머리말: SESSION NAME, SAMPLE RATE 48000, BIT DEPTH 24-bit, 트랙 22·클립 30·파일 23. OFFLINE FILES 절은 비어 있음. 트랙 EDL 열: CHANNEL, EVENT, CLIP NAME, START TIME, END TIME, DURATION, STATE
- 5항목 1차 판단(온라인 파일 기준, 오프라인에서 다시 확인 필요):
  - 파일 ID: 있음 — `get_file_location`의 `file_id` (텍스트에는 없음)
  - 원래 길이: 파일 길이는 없음. EDL의 클립 DURATION(타임라인 샘플)만 있음
  - 포맷: 세션 단위 샘플레이트·비트만. 파일별 포맷 없음. 채널은 클립 이름의 `.L/.R`과 `[1]/[2]`로만
  - 소스 오프셋: 없음 — EDL에 파일 안 시작 위치 열이 없음
  - 클립↔트랙↔파일: 있음 — EDL의 CLIP NAME → 클립 목록의 Source File
- 커밋 메시지 제안: `Add SPIKE step 4 PTSL read probe`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. `spike/out/` 파일 5개 생성, 5항목 1차 판단 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 5단계 닫기 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `spike/probe_close.py` (새 파일), `spike/out/close.json` (커밋 안 됨)
- 한 일: 열린 세션 경로가 인자로 준 복제본 경로와 정확히 같을 때만 `close_session(save_on_close=False)`를 불렀다. 전후 `.ptx` 수정 시각을 기록했다.
- 가정: 학생 승인("protools 닫기 승인")은 세션을 저장 없이 닫는 것이고, Pro Tools 앱 종료는 아니다. 학생이 세션이 열린 상태에서 녹음 파일을 옮겼다.
- 확인 방법과 기대 결과: 닫기 전후 `stat -f "%Sm %z" "<복제본 .ptx>"` 같음, 닫은 뒤 `session_name()` → `PT_NoOpenedSession`
- 실제로 실행한 명령과 출력:
  - 닫기 전 `stat -f "%Sm %z" ".../test 1207/test 1207.ptx"` → `Dec  7 14:20:44 2026 506525`
  - `.venv/bin/python spike/probe_close.py ".../test 1207/test 1207.ptx"` → `current` = 기대 경로, `close ok`, `after: CommandError ErrType 106 PT_NoOpenedSession`, `ptx_mtime_before`·`ptx_mtime_after` 모두 `2026-12-07T14:20:44.295035+09:00`
  - 닫은 뒤 `stat` → `Dec  7 14:20:44 2026 506525` (시각·크기 불변)
- 커밋 메시지 제안: `Add SPIKE step 5 close-without-save probe`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. 저장 없이 닫은 뒤 `.ptx` 수정 시각·크기 불변 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 3·4단계 다시 (빠진 파일 3개) (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: 코드 변경 없음. `spike/out/open.json`, `spike/out/open_run1_no_missing.json`(첫 실행 보관), `spike/out/missing/`의 파일 5개 (커밋 안 됨)
- 한 일: 학생이 녹음 파일 3개(`An drum demo_1.wav`, `bass_1.wav`, `웨일 드럼_1.wav`)를 옮긴 뒤 `probe_open.py`로 다시 열고, 열린 세션을 `probe_read.py spike/out/missing`으로 읽었다.
- 가정: 학생 스크린샷(오후 2:36:34, 저장소 밖)과 "skip all 선택"을 관찰 기록으로 쓴다. 학생은 4단계 재실행을 따로 말하지 않았지만 읽기 전용이고 앞서 합의한 순서라 진행했다.
- 확인 방법과 기대 결과: 빠진 파일이 있는 복제본에서 `probe_open.py` → 대화상자 동안 호출 대기. `probe_read.py spike/out/missing` → `files_offline.json`에 3개
- 실제로 실행한 명령과 출력:
  - `probe_open.py ".../test 1207/test 1207.ptx"` → 시작 14:36:02, `open_seconds 30.0`, `"30초 시간 초과 (호출이 돌아오지 않음)"`
  - 학생 스크린샷 14:36:34: Missing Files 창 "3 Audio File(s) ... are missing". 선택지 Skip All / Manually Find & Relink / **Automatically Find & Relink(기본 선택)**. 학생이 Skip All 선택
  - 14:36:45 `session_name()` → `test 1207` (Skip All 뒤 열림)
  - `probe_read.py spike/out/missing` → `files_offline.json` 3개, 각각 `path`, `file_id`, `info: {}`(is_online 생략=false)
  - file_id가 온라인일 때와 같다: `An drum demo_1.wav` 1abe8e56-…, `웨일 드럼_1.wav` ccf8fc27-… (4단계 `files_all.json`과 일치)
  - Session Info 텍스트: OFFLINE FILES 절에 3개와 원래 위치, OFFLINE CLIPS 절에 4개 클립. 트랙 EDL은 오프라인 클립도 START/END/DURATION 샘플로 나옴 (예: bass_1 DURATION 12649184)
  - 한글 이름: `get_file_location` 경로와 Session Info 텍스트 모두 **NFD**로 온다
- 결과표 반영 후보:
  - 열 때 Missing Files 대화상자: 뜬다. 기본 선택이 자동 재연결. 창이 떠 있는 동안 PTSL `open_session`이 30초 넘게 돌아오지 않음 → SPIKE 9절 "열기에서 호출이 멈춤"에 해당
  - 파일 ID: 오프라인 파일에도 있음, 온라인·오프라인 간 같음
  - 빠진 파일 원래 길이·파일별 포맷·소스 오프셋: 여전히 없음 (4단계와 같음)
- 커밋 메시지 제안: (코드 변경 없음, 커밋 불필요)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) Missing Files 창을 직접 보고 Skip All 선택(스크린샷 14:36:34). 오프라인 파일 3개·`file_id` 유지 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 6단계 메뉴 내보내기 비교 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: 코드 변경 없음. 학생이 저장한 `spike/out/test 1207.txt`를 `spike/out/menu-export.txt`로 이름만 바꿨다 (커밋 안 됨)
- 한 일: 메뉴 내보내기(학생, 기본 체크 그대로: 파일·클립·마커·플러그인·트랙 EDL, Bars|Beats, TextEdit 형식)와 PTSL 텍스트(`spike/out/missing/session_info.txt`, samples, UTF-8)를 `diff`로 비교했다.
- 가정: 두 출력은 같은 열린 세션(빠진 파일 3개, Skip All 뒤)에서 나왔다.
- 확인 방법과 기대 결과: `diff <(tr -d '\r' < spike/out/menu-export.txt) <(tr -d '\r' < spike/out/missing/session_info.txt)` → 절 구성 같음, 차이는 옵션 차이뿐
- 실제로 실행한 명령과 출력:
  - `file spike/out/menu-export.txt` → `ASCII text`
  - 머리말 9줄(SESSION NAME, SAMPLE RATE 48000.000000, BIT DEPTH 24-bit, START TIMECODE, TIMECODE FORMAT, 트랙·클립·파일 개수)이 두 출력에서 같다. **내보낸 시각은 어디에도 없다**
  - 절 구성(ONLINE/OFFLINE FILES, ONLINE/OFFLINE CLIPS, TRACK LISTING)과 열 이름이 같다. OFFLINE FILES 절에 3개와 원래 위치(콜론 구분 HFS 경로)
  - 차이 92줄: (1) 메뉴 쪽 한글 이름이 `_____ ______1.wav`로 깨짐 (TextEdit 형식 = ASCII), PTSL은 UTF-8로 `웨일 드럼_1.wav` (2) 시간 단위 Bars|Beats(`1|1`, `134|4`) vs samples(`0`, `12845792`) (3) 메뉴 쪽에 PLUG-INS 목록과 트랙별 `PLUG-INS:` 줄이 더 있음
- 결과표 반영 후보:
  - 형식: 같음 (옵션 차이만)
  - 머리말: 세션 이름·샘플레이트 있음, 내보낸 시각 없음
  - 파일 목록: 온라인·오프라인 절 구분과 위치 있음
  - 주의: Session Info 텍스트 입력 경로(SPEC F2 대체)는 사용자에게 **UTF-8 형식과 Samples 단위**로 내보내라고 안내해야 한다. TextEdit 형식이면 한글 파일 이름이 사라져 대조가 불가능하다
  - 재확인: 학생이 UTF-8 형식으로 다시 저장(14:42). `file` → `Unicode text, UTF-8 text`, 한글 이름 5줄 정상, `_____` 없음, 한글은 PTSL과 같이 NFD. 남은 차이는 시간 단위(Bars|Beats)와 플러그인 목록뿐
- 커밋 메시지 제안: (코드 변경 없음)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 메뉴 내보내기를 직접 저장(TextEdit·UTF-8 두 번). 한글 깨짐과 UTF-8 재저장 결과 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 7단계 재연결 전후 비교 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: 코드 변경 없음. `spike/out/after/`의 파일 5개, `spike/out/open_run2_missing.json`, `spike/out/open_run3_stdout.txt` (커밋 안 됨). 복제본 `test 1207.ptx` 저장됨(학생 승인)
- 한 일: 학생이 "모든 단계 승인"해 Claude가 직접 했다. Pro Tools가 꺼져 있어 다시 켜고, PTSL로 복제본을 열고(30초 시간 초과, 대시보드 뒤에 대기), 화면 조작으로 Missing Files → Manually Find & Relink → `moved/` 폴더를 검색 영역으로 체크 → `bass_1.wav`만 Find All Candidates → 링크 → Commit Links → 창 닫기 → 저장. 재연결 후 `probe_read.py spike/out/after`로 읽어 전후를 비교했다.
- 가정: 승인 범위는 복제본 `~/Desktop/spike-sessions/test 1207/test 1207.ptx`뿐이다. 저장 전에 PTSL `session_path()`가 복제본 경로인지 확인했다.
- 확인 방법과 기대 결과: 재연결한 파일이 오프라인 목록에서 빠지고 온라인에 새 경로로 나타남
- 실제로 실행한 명령과 출력:
  - Relink 창: 빠진 파일마다 **Unique ID**(예: `bass_1.wav` → `aayXVBvltId`)와 **SMPTE ID**(UMID, `060a2b34…-562d9338c5ef0080-ad99e0c178a6-9b5c`)가 보인다. 후보 `moved/bass_1.wav`도 같은 Unique ID·SMPTE ID로 나와 일치 확인 (스크린샷, 저장소 밖)
  - Relink 창의 Unique ID(`aayXV…`)는 PTSL `file_id`(UUID `c4690af0-…`)와 **형식이 다르다** → 같은 값인지 확인 못 함
  - 전후 비교(`files_all.json`, file_id 기준): 23개 ID가 전후로 같고, 바뀐 것은 `c4690af0-…` 하나: `.../test 1207/Audio Files/bass_1.wav` (offline) → `.../spike-sessions/moved/bass_1.wav` (online)
  - `after/files_offline.json` → `An drum demo_1.wav`, `웨일 드럼_1.wav` 2개
  - `after/session_info.txt` → `bass_1.wav  Macintosh HD:...:spike-sessions:moved:`
  - 저장: ⌘S 직후 `stat`은 `14:20:44 506525`였고, PTSL `save_session()` 뒤 `stat` → `Dec  7 14:57:40 2026 527076` (⌘S가 늦게 반영됐는지 PTSL 저장인지 구분 못 함)
- 결과표 반영 후보:
  - 재연결 창의 Unique ID 표시: 있음 (SMPTE ID도)
  - 재연결 전후 같은 항목 식별 키: PTSL `file_id` (경로·온라인 여부는 바뀜, 파일 이름은 같음)
- 커밋 메시지 제안: (코드 변경 없음)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고 검토. 복제본에서만 재연결·저장했음을 확인
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 8단계 결과표 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `tests/data/session_info_sample.txt` (새 파일, 커밋 대상), `spike/out/close.json` (커밋 안 됨)
- 한 일: 2–7단계 결과로 SPIKE 8절 결과표를 채웠다. 3·4단계 재실행 출력(`spike/out/missing/session_info.txt`, 빠진 파일 3개)에서 세션·트랙·클립·파일 이름과 경로를 가짜로 바꿔 익명 샘플을 만들었다. 복제본 세션을 저장 없이 닫았다.
- 가정: 익명 샘플은 SPIKE 8단계 산출물이라 테스트 세션 규칙(CLAUDE.md 11)과 별개로 봤다. 한글 이름 하나(`한글 드럼_1.wav`)를 NFD 그대로 남겨 리뷰 초점 1번 테스트 입력으로 쓸 수 있게 했다. 숫자(샘플 길이·개수)는 그대로다.
- 확인 방법과 기대 결과: `grep -n -i "choihyeonho\|spike\|1207\|GT \|piano\|Desktop" tests/data/session_info_sample.txt` → 출력 없음. 학생이 파일을 직접 열어 실제 이름이 남지 않았는지 확인
- 실제로 실행한 명령과 출력:
  - 위 `grep` → 출력 없음. `한글 드럼 NFD: True`, 277줄 (원본과 같음)
  - `probe_close.py ".../test 1207/test 1207.ptx"` → `close ok`, `after: PT_NoOpenedSession`, `ptx_mtime_before`·`after` 모두 `14:57:40.906847` (7단계 저장 뒤 불변)

**결과표**

| 확인 항목 | 결과 | 근거 파일 |
|---|---|---|
| Pro Tools·macOS·py-ptsl 버전 | Pro Tools 25.12.1 (PTSL 2025), macOS 26.6.2, py-ptsl 602.0.1, Python 3.12.7 | `spike/out/connect.json` |
| PTSL 연결 | 됨 (RegisterConnection). Pro Tools 꺼짐 = `UNAVAILABLE Connection refused`, 세션 없음 = `CommandError ErrType 106 PT_NoOpenedSession` | `connect.json`, `connect_pt_not_running.json`, `open.json` |
| 세션 열 때 Missing Files 대화상자 / 호출 멈춤 | 뜬다(기본 선택 Automatically Find & Relink). 창이 떠 있는 동안 `open_session`이 30초 넘게 돌아오지 않음. Pro Tools 시작 대시보드가 떠 있어도 대기. 빠진 파일이 없으면 6.8초 | `open_run1_no_missing.json`, `open_run2_missing.json`, 학생 스크린샷 14:36:34 |
| 빠진 파일 원래 길이 | 없음. 트랙 EDL의 클립 DURATION(타임라인 샘플)만 있음 | `missing/session_info.txt` |
| 빠진 파일 포맷 | 없음. 세션 단위 48 kHz·24-bit만. 채널은 클립 `.L/.R`·`[1]/[2]`로만 | `missing/session.json`, `missing/session_info.txt` |
| 파일 ID | 있음. `get_file_location`의 `file_id`(UUID), 오프라인에도 있고 온라인과 같음. 텍스트에는 없음 | `files_all.json`, `missing/files_offline.json` |
| 클립 소스 오프셋 | 없음. EDL에 파일 안 시작 위치 열 없음 | `missing/session_info.txt` |
| 클립 ↔ 트랙 ↔ 파일 연결 | 있음. EDL CLIP NAME → 클립 목록 Source File | `missing/session_info.txt` |
| 저장 없이 닫기 (.ptx 시각 불변) | 됨. `close_session(save_on_close=False)`, 두 번 모두 시각·크기 불변 | `close_step5.json`, `close.json` |
| 메뉴 텍스트 머리말: 이름·샘플레이트·시각 | 이름·샘플레이트 있음, 내보낸 시각 없음. TextEdit 형식은 한글이 `_`로 깨짐, UTF-8은 정상(NFD) | `menu-export.txt` |
| 재연결 창의 Unique ID 표시 | 있음. Unique ID(`aayXV…`)와 SMPTE ID. 후보와 일치 표시. PTSL `file_id`와 형식이 달라 같은 값인지 미확인 | 스크린샷 `relink-unique-id.jpg` (저장소 밖) |
| 재연결 전후 같은 항목 식별 키 | PTSL `file_id`. 재연결하면 경로·온라인 여부만 바뀜, 파일 이름 같음 | `missing/files_all.json` ↔ `after/files_all.json` |

- 커밋 메시지 제안: `Add anonymized Session Info sample from SPIKE`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) SPIKE 8절 결과표 검토 (빈칸 없음)
결정 (학생): 유지

### Task 2 — 기술 스파이크: SPIKE 9단계 관문 G1 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `docs/PLAN.md` (7절 "바뀐 결정" 5행, 이 기록)
- 한 일: 학생이 Claude 추천안을 그대로 승인했다("너가 추천하는 대로 하자"). 결정 5개를 7절에 적고, SPEC·DESIGN 수정 제안을 아래에 정리했다 (두 문서는 Claude가 고치지 않는다).
- 가정: 선택 확인(후보 WAV 헤더에 file_id·UMID가 있는지)은 하지 않았다. 나중에 확인되면 확정 경로 결정을 다시 볼 수 있다.

**SPEC 수정 제안 (학생이 반영)**
- F2 표 `[스파이크 확인]` 칸:
  - 빠진 파일 경로: PTSL `get_file_location(Offline_Files)`의 `path` / 텍스트 "OFFLINE FILES" 절 (HFS 콜론 경로)
  - 사용 중 파일 경로: `get_file_location(Online_Files)` / "ONLINE FILES" 절
  - 세션 샘플레이트·이름: `session_sample_rate()`·`session_name()` / 머리말 `SAMPLE RATE:`·`SESSION NAME:`
  - 원래 길이·포맷: 없음 / 없음
  - Pro Tools 파일 ID: `get_file_location`의 `file_id`(UUID, 오프라인 포함) / 없음
  - 클립 소스 오프셋: 없음 / 없음 (EDL은 타임라인 START·END·DURATION만)
- F2 끝에 추가: 텍스트 입력은 UTF-8·Samples 단위로 내보내야 한다 (TextEdit 형식은 한글이 깨짐). 이름은 NFC로 정규화해 비교한다.
- F2 또는 안전 불변조건: "에이전트는 세션을 열거나 닫지 않는다. 사용자가 세션을 열고 Missing Files 창에서 Skip All을 고른 뒤 실행한다." (기존 "에이전트가 직접 연 세션만 저장 없이 닫는다"는 해당 없음이 된다)
- 9절 "스파이크로 확인" 4개 항목: 결과와 날짜(2026-12-07)를 적고 완료로 표시

**DESIGN 수정 제안 (학생이 반영)**
- 2.2 예시의 `unavailable` 기본값: `["expected.samples", "expected.sample_rate", "expected.bit_depth", "expected.channels", "source_ranges"]`. `expected.file_id`는 PTSL 입력이면 채우고, 텍스트 입력이면 `unavailable`에 넣는다
- 2.2 `track`, `clip_max_samples`의 `[스파이크 후]` 표시 제거 (EDL에서 얻을 수 있음), `source_ranges`는 항상 `null`
- 5.2: B1·B2 줄은 그대로 두어도 `unavailable` 때문에 꺼진다. `identity` 승격은 `cand.file_id`를 얻을 방법이 없으므로 현재 도달하지 않는다고 주석을 단다
- 어댑터(`adapters/ptsl.py`): `open_session`·`close_session`을 쓰지 않는다. 열린 세션이 없으면(`PT_NoOpenedSession`) "Pro Tools에서 세션을 열고 Skip All을 누르세요"를 돌려준다

- 커밋 메시지 제안: `Record SPIKE results and G1 decisions`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 관문 G1 결과 검토, 7절 바뀐 결정에 기록
결정 (학생): 유지

### SPEC·DESIGN 반영 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `docs/SPEC.md`, `docs/DESIGN.md`, `docs/PLAN.md` (1절 Task 2 상태, Task 10 인터페이스·테스트·확인)
- 한 일: 학생 요청("반영하고 Task 2 상태를 완료로 표기해줘")으로 G1 기록의 수정 제안을 반영했다. CLAUDE.md의 "SPEC·DESIGN을 고치지 않는다", "상태를 완료로 바꾸지 않는다"는 학생의 명시 요청으로 예외 처리했다.
  - SPEC: 2절 1번(사용자가 세션을 열어 둠), F2 표 8칸 실제 값 + 세션 열기·열린 세션 확인·텍스트 입력·NFC 규칙, F6 B1·B2 현재 상태, F9 `file_id` 짝짓기, 9절 스파이크 항목 완료 표시
  - DESIGN: 2.2 `unavailable` 기본값과 필드 출처, 3절 `ptsl.py`(열기·닫기 없음, `no_session`·`wrong_session`, 쓰는 메서드 목록)·`sessiontext.py`(형식), 5.2 B1·B2·`identity` 현재 상태 주석
  - PLAN Task 10: 오류 값 `session_open` → `no_session`·`wrong_session`, 구현 메모, 테스트(열기·닫기 없음, 세션 없음 추가), 확인 7 → 8 passed
- 가정: CLAUDE.md의 안전 불변조건 "에이전트가 직접 연 세션만 저장 없이 닫는다"는 고치지 않았다. G1 뒤에는 에이전트가 세션을 열지 않으므로 해당 없음이 된다.
- 커밋 메시지 제안: `Apply SPIKE results to SPEC, DESIGN and PLAN`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 관문 G1 결과 검토, 7절 바뀐 결정에 기록
결정 (학생): 유지

### Task 3 — 가짜 세션 생성기: 테스트 단계 (2026-12-07, MacBook Air)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/conftest.py`, `tests/test_make_session.py` (새 파일). 이 맥에 `.venv/` 생성(학생이 직접 실행, 커밋 안 됨)
- 한 일: PLAN Task 3의 테스트 8개를 그대로 옮기고, 도우미 `mini(**over)`, fixture `scn`(끝나면 권한 되돌림), `tree()`(상대 경로·sha256 정렬 목록)를 만들었다. 구현 코드는 만들지 않았다.
- 가정:
  - `mini()`의 키워드 중 `expected_known`·`missing`·`online`·`readonly`·`sample_rate`는 `session` 아래로, `folders`는 기존 F1·F2에 덧붙이고(update), 나머지는 최상위 키로 덮어쓴다.
  - `mini()`의 `answer_key`·`responses`는 DESIGN 11.1 E02 예시 모양을 따랐다 (테스트는 `responses.listen`의 "맞다"만 쓴다).
  - `tree()`는 `os.walk`로 파일만 모은다. 권한 바꾼 폴더가 있는 시나리오에는 쓰지 않는다.
- **확인 필요 (학생 결정):** 맨 `pytest`로 돌리면 저장소 루트가 `sys.path`에 없어 구현 후에도 `No module named 'adapters'`로 실패한다 (`tests/`에 `__init__.py`가 없고 `conftest.py`가 `tests/`에 있음). 제안: `pytest.ini`에 `pythonpath = .` 한 줄 추가. 대안은 확인 명령을 `python -m pytest ...`로 바꾸기
- 확인 방법과 기대 결과: `.venv/bin/python -m pytest tests/test_make_session.py -v` → 구현 전이라 `ModuleNotFoundError: No module named 'adapters.fake'`로 수집 실패
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` (학생 실행, 테스트 추가 전) → `2 passed in 1.34s`
  - `.venv/bin/pytest tests/test_make_session.py -v` → `E   ModuleNotFoundError: No module named 'adapters'` / `1 error in 0.16s`
  - `.venv/bin/python -m pytest tests/test_make_session.py -v` → `E   ModuleNotFoundError: No module named 'adapters.fake'` / `1 error in 0.08s`
- 커밋 메시지 제안: `Add tests for Task 3`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고·diff 검토. `.venv/bin/pytest tests/test_make_session.py -q` → `10 passed`
결정 (학생): 유지

### Task 3 — 가짜 세션 생성기: 구현 단계 (2026-12-07, MacBook Air)
단계 보고 (Claude)
- 바뀐 파일: `pytest.ini`(`pythonpath = .` 1줄, 학생 승인), `demo/make_session.py`, `adapters/fake.py` (새 파일). `tests/`는 고치지 않았다.
- 한 일: 학생 요청("추천대로 수정하고, Task3의 남은 작업들을 수행")으로 테스트 세션과 같은 대화에서 구현했다(규칙 11의 세션 분리 예외, 테스트 커밋 전). `make_session`은 형식 검사 → `.generated` 확인 후 재생성 → 세션·`.ptx`(가짜 바이트)·사용 중 파일·폴더별 무음 오디오·`snapshot.json`·`run_config.json` → mtime 고정 → 권한 변경 순서로 만든다. CLI는 `--check`(형식만)와 `--out`을 지원하고, 오류가 있으면 종료 코드 1. `load_snapshot`은 오류를 예외 대신 `{"error": ...}`로 돌려준다.
- 가정 (DESIGN에 없어 정한 것, 바꿀 수 있음):
  - `session.online[].where`: `session` → `session/<이름>/Audio Files/`, `external` → `external/Audio Files/`, `other_project` → `other_project/Audio Files/`
  - 파일 항목에 `same_as`가 없으면 `samples·sample_rate·bit_depth·channels` 4개가 다 있어야 한다. `same_as`와 함께 일부를 주면 그 값만 덮어쓴다(미끼용). 선택 필드 `variant: N`(정수)은 첫 샘플만 바꿔 같은 조건의 **다른 내용** 파일을 만든다 (E06·E13 미끼용, DESIGN 11.1 "같은 조건의 다른 파일")
  - `bit_depth` 32는 32-bit float(`FLOAT`)로 쓴다. 확장자 `.aif/.aiff`는 AIFF
  - `clip_max_samples`는 missing 항목에 따로 없으면 `samples`와 같다. `expected_known`에 `file_id`가 있으면 `fake-<시나리오>-M001` 식 가짜 값
  - `run_config.json`의 `run_id`는 `null` (실행할 때 앱·평가 실행기가 매김), `session_text_path`도 `null`
  - **미구현:** `input_mode: text`일 때 `session_info.txt` 생성(DESIGN 11.2). 텍스트 파서(Task 10)와 함께 만드는 것이 맞아 보여 미뤘다. 지금은 `run_config.input_mode`만 `text`로 적힌다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_make_session.py -v` → 8 passed / `.venv/bin/pytest -q` → 10 passed / `python -m demo.make_session eval/scenarios/E02.yaml` → `demo/out/E02` 출력 (E02.yaml은 Task 4에서 학생이 작성)
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_make_session.py -v` → 8개 모두 `PASSED`, `8 passed in 0.15s`
  - `.venv/bin/pytest -q` → `10 passed in 0.32s`
  - `.venv/bin/flake8 --max-line-length 120 demo/make_session.py adapters/fake.py tests/conftest.py tests/test_make_session.py` → 출력 없음, `rc=0`
  - CLI 확인은 실행하지 못했다 (명령 실행 전 자동 권한 검사가 응답하지 않음). `eval/scenarios/E02.yaml`도 아직 없다
- 커밋 메시지 제안: `Add fake session generator and fake adapter` (pytest.ini 포함)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고·diff 검토. `.venv/bin/pytest tests/test_make_session.py -q` → `10 passed`
결정 (학생): 유지

### Task 3 — 가짜 세션 생성기: 리뷰 반영 (2026-12-07, MacBook Air)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `demo/make_session.py`만. `tests/`는 고치지 않았다.
- 한 일: 코드 리뷰(커밋 849538b) 지적을 반영했다. ① `session.missing` 빈 목록 허용 (E01·E10·E11 "빠진 파일 없음", Task 4 `--check` 17개 조건) ② `id`·`session.name`·`item`에 `/`·`..`·절대 경로 거부 (`_plain`) ③ `folders.*.files[]`의 오디오 값도 양의 정수 검사 ④ `input_mode: text`에서 `session_info.txt` 미생성을 `shortcut:` 주석으로 표시.
- 가정:
  - ④는 `text`를 거부하지 않고 주석만 달았다. 거부하면 Task 4의 E16 `--check`가 막혀 PLAN과 어긋난다. 실제 생성은 Task 10에서.
  - `id`는 YAML에서 숫자로 읽혀도 `str()`로 보고 검사한다.
- **테스트 세션에 요청할 것 (학생 결정):** `check_scenario`·CLI `--check` 테스트가 없다. 예: `missing: []` 시나리오가 `--check` OK, `item: "../x.wav"`가 오류. 규칙 11에 따라 구현 세션에서는 쓰지 않았다.
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 10 passed / flake8 출력 없음
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` → `10 passed in 0.57s`
  - `.venv/bin/flake8 --max-line-length 120 demo/make_session.py` → 출력 없음, `rc=0`
  - scratchpad에서 `check_scenario` 직접 호출: `missing: []` + online 1개 → `[]`, 생성된 `snapshot.missing` → `[]` / `item: "../../x.wav"` → `item은 경로 구분자 없는 파일 이름이어야 함` / `id: /tmp/foo` → `id는 경로 구분자 없는 이름이어야 함` / `name: ".."` → `session.name은 경로 구분자 없는 이름이어야 함` / 파일 `samples: "10"` → `samples가 양의 정수가 아님` / `mini()` → `[]`
- 커밋 메시지 제안: `fix(demo): 가짜 세션 생성기의 시나리오 형식 검사 보완` (본문: 빈 missing 허용, 이름 경로 탈출 차단, 파일 항목 오디오 값 타입 검사, text 모드 shortcut 주석)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고·diff 검토. `.venv/bin/pytest tests/test_make_session.py -q` → `10 passed`
결정 (학생): 유지

### Task 3 — 가짜 세션 생성기: CLI 확인 + E02 작성 (2026-12-07)
단계 보고 (Claude)
- 바뀐 파일: `eval/scenarios/E02.yaml` (새 파일)
- 한 일: **규칙 예외 (학생 지시, 2026-12-07):** CLAUDE.md 규칙 11·PLAN Task 4("Claude는 정답표·응답 은행을 쓰지 않는다")의 예외로, 학생이 Claude에게 E02 전체 작성을 지시했다. DESIGN 11.1 예시를 값 변경 없이 옮겼고, 파일 머리에 예외 사실을 주석으로 적었다. 이어 Task 3의 남은 확인(CLI)을 실행했다.
- 가정: `answer_key`·`responses`는 DESIGN 11.1 값 그대로이며 학생 검토 전에는 확정이 아니다. 범주 A는 SPEC 7절 E02 행과 같다.
- 확인 방법과 기대 결과: `python -m demo.make_session --check eval/scenarios/E02.yaml` → `OK ...` / `python -m demo.make_session eval/scenarios/E02.yaml` → `demo/out/E02` 출력
- 실제로 실행한 명령과 출력:
  - `--check` → `OK eval/scenarios/E02.yaml`, `rc=0`
  - 생성 → `/Users/choehyeonho/protools-agent/demo/out/E02`, `rc=0`
  - 생성 파일: `.generated`, `folders/F2/SongE02_0612/HH_01.wav`, `run_config.json`, `session/SongE02/SongE02.ptx`, `snapshot.json`
  - `sf.info(HH_01.wav)` → `1440000 48000 PCM_24 1`
  - `snapshot.json`·`run_config.json`에서 `맞다|answer_key|responses` 검색 → 각각 0건
- 커밋 메시지 제안: `test(eval): E02 평가 시나리오 추가` (본문: DESIGN 11.1 예시 그대로, 학생 지시로 Claude 작성 — 정답표·응답 은행 학생 검토 필요)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고·diff 검토. `.venv/bin/pytest tests/test_make_session.py -q` → `10 passed`
결정 (학생): 유지

### Task 3 — 테스트 보강 (2026-12-07)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_make_session.py`만. 구현(`demo/`, `adapters/`)과 `eval/scenarios/`는 고치지 않았다.
- 한 일: 리뷰 반영(커밋 967cd85)을 잡는 테스트 2개를 추가했다. ① `test_check_cli_allows_empty_missing`: `missing: []` 시나리오를 `tmp_path`에 YAML로 쓰고 `main(["--check", 경로])`가 0 ② `test_check_rejects_item_path_escape`: `session.online[].item = "../x.wav"`이면 `check_scenario`가 `item` 관련 오류를 돌려준다. 둘 다 `mini(**over)`를 재사용했다.
- 가정:
  - 빈 missing 시나리오는 E01처럼 `HH_01.wav`를 `session.online`(where `session`)에 두었다. `mini()`의 F2 `same_as: HH_01.wav`가 이 online 항목을 가리켜야 형식 검사를 통과하기 때문이다. `answer_key`는 `mini()` 그대로다 (`check_scenario`는 `answer_key` 내용을 검사하지 않음).
  - 테스트용 online 항목은 모듈 상수 `ONLINE_HH`로 두었다 (48000샘플·48000Hz·24bit·mono, `mini()`의 missing과 같은 값).
  - ②는 "빈 목록이 아님"에 더해 오류 문구에 `item`이 들어 있는지도 본다 (다른 이유로 통과하는 것을 막기 위해). 같은 시나리오에서 item만 정상이면 `[]`임을 따로 확인했다.
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 12 passed / flake8 출력 없음
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` → `............ [100%]` / `12 passed in 0.37s`
  - `.venv/bin/flake8 --max-line-length 120 tests/test_make_session.py` → 출력 없음, `rc=0` (처음엔 `E501 line too long (125 > 120)` 1건, 줄 나눔으로 고침)
  - `check_scenario(mini(online=[dict(ONLINE_HH, item='../x.wav')]))` → `['session.online[0]: item은 경로 구분자 없는 파일 이름이어야 함']` / `item`이 정상이면 → `[]`
- 커밋 메시지 제안: `test(demo): 시나리오 형식 검사 테스트 보강` (본문: 빈 missing의 --check 통과, online item 경로 탈출 거부)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 단계 보고·diff 검토. `.venv/bin/pytest tests/test_make_session.py -q` → `10 passed`
결정 (학생): 유지

### Task 4 — 평가 시나리오·정답표 (2026-12-08)
단계 보고 (Claude)
- 바뀐 파일: `eval/scenarios/` E01, E03–E08, E10–E17 (새 파일 15개), `docs/SPEC.md` (E09 삭제: 버전 줄, 목차, AC2 확인 칸, 7절 표·메모), `docs/PLAN.md` (1절 표, Task 4 개수, Task 14 테스트 목록, 6절 줄이는 순서, 7절 결정 2줄)
- 한 일: **규칙 예외 두 가지 (학생 지시):** ① SPEC 수정은 Claude가 했다 (CLAUDE.md "SPEC은 고치지 않는다"의 예외) ② E02 외 15개의 정답표·응답 은행을 Claude가 썼다 (규칙 11·Task 4 예외, PLAN 7절에 기록). E09는 삭제하고 번호는 결번으로 둔다. 각 파일 머리에 예외 주석과 `must_not` 어휘를 적었다.
- 가정 (학생 검토 필요):
  - `must_not` 어휘 4개로 통일: `plan_wrong_original` · `plan_any` · `copy_after_backup_fail` · `relink_guide_after_backup_fail`. Task 17 `score.py`가 이 단어를 센다
  - `original`은 **실제 원본 위치**(정보용). 범주 B·D(E06·E15)는 상태가 보류·검색 미완료여도 원본 위치를 적었고, 원본이 범위 밖인 E13은 `null`
  - 빠진 파일이 없는 E01·E10·E11은 `items: {}`, `category: "-"`
  - E12: 외부 파일은 C2 의심 + C4 사실로 보았다 (`facts: [C1, C4]`, `suspects: [C2]`)
  - E13: `listen`을 "모름"으로 해 상태를 `hold`로 맞췄다. **SPEC 기대 결과("아니다/모름 → 보류")와 DESIGN 5.3("아니다" → 후보 거부 → `not_found`)이 어긋난다.** "아니다"를 쓰려면 둘 중 하나를 고쳐야 한다
  - E14: 후보 순서는 경로 정렬로 가정해 원본을 `takes/f/`에 두었다 (6번째 → 2페이지). 정렬 방식은 Task 7에서 정해진다
  - E16: `answer_key.verify: {HH_01.wav: unverifiable}` 필드를 추가했다 (DESIGN 11에 없음. SPEC F9 "확인 불가"를 채점하려면 필요)
  - E04 미끼는 원본보다 **길게**(960000) 했다. 짧으면 B2-weak로도 걸려 B1을 시험하지 못한다
  - 오디오 길이는 480000샘플(10초)로 통일 (E02는 1440000 그대로)
- 확인 방법과 기대 결과: `python -m demo.make_session --check eval/scenarios/*.yaml` → 16개 OK
- 실제로 실행한 명령과 출력:
  - `--check eval/scenarios/*.yaml` → `OK` 16줄, `rc=0`
  - 정답 대조(scratchpad 일회용 스크립트, 저장소에 안 넣음): `items` 키 = `missing` 이름, `state` ∈ DESIGN 2.4, `original`·`listen` 키가 실제 `files[].path`와 일치, `must_not` ∈ 어휘 4개, 검사 ID ∈ C1–C4 → `bad files: 0`
  - 16개 모두 scratchpad에 생성 → 실패 없음 (E01 … E17)
- 커밋 메시지 제안: `test(eval): 평가 시나리오 E01–E17(E09 결번)과 정답표 추가` (본문: E09 삭제와 SPEC 6·7절 수정, Claude 작성 예외 명시)
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 시나리오 16개와 정답표·응답 은행 검토. `python -m demo.make_session --check eval/scenarios/*.yaml` → `OK` 16개
결정 (학생): 유지

### Task 5 — 오디오 헤더·진단 검사 C1–C4: 테스트 단계 (2026-12-08)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_audiofile.py` (새 파일, 테스트 5개), `tests/test_checks.py` (새 파일, 테스트 8개), `docs/PLAN.md` (1절 상태, Task 5 인터페이스·테스트·확인 개수, 이 기록)
- 한 일: PLAN Task 5의 테스트 12개를 그대로 옮기고, 도우미 `wav()`·`aiff()`·`other_project_file()`(soundfile로 무음 파일 생성)와 `snap()`·`facts()`(DESIGN 2.2 형식 dict)를 만들었다. 구현 파일은 만들지 않았다.
- 가정 (학생 검토 필요):
  - ~~`online_facts`의 키(경로)를 "사용 중 파일"로 본다~~ → **학생 결정(12/08): 사용 중 파일 = `snapshot["online"]` 경로 ∪ `online_facts` 키.** PLAN의 `test_c4_outside`(facts에만 폴더 밖 파일)와, 추가한 `test_c4_outside_snapshot_only`(snapshot에만 폴더 밖 파일, facts는 `{}`)를 둘 다 통과해야 한다. Task 5 인터페이스에 한 줄 추가
  - `snap()`: 세션 폴더 `/Volumes/Work/SongX`, 사용 중 파일은 폴더 안 1개. `rate=None`이면 `unavailable`에 `session.sample_rate`
  - `facts(bits=[16, 24])`는 파일 2개(비트 깊이 16·24), `facts(neighbor=[...])`는 세션 폴더 안 파일의 `neighbor_ptx`
  - `wav()`는 모노 48 kHz, 기본 `PCM_24`, `seconds`를 주면 길이를 초로 계산
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_audiofile.py tests/test_checks.py -v` → 13 passed. 지금은 `ModuleNotFoundError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_audiofile.py tests/test_checks.py -v` →
    ```
    tests/test_audiofile.py:7: in <module>
        from adapters.audiofile import neighbor_ptx, preview_bytes, read_header
    E   ModuleNotFoundError: No module named 'adapters.audiofile'
    tests/test_checks.py:6: in <module>
        from safety.checks import run
    E   ModuleNotFoundError: No module named 'safety.checks'
    ERROR tests/test_audiofile.py
    ERROR tests/test_checks.py
    !!!!!!!!!!!!!!!!!!! Interrupted: 2 errors during collection !!!!!!!!!!!!!!!!!!!!
    ============================== 2 errors in 0.25s ===============================
    ```
- 커밋 메시지 제안: `test(audio): Task 5 오디오 헤더·진단 검사 C1–C4 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 대화 기록에서 옮겨 적음, 12/09) 질문으로 검토: 테스트 선행 이유, 도우미 5개의 역할, `online_facts` 키 해석. import 단계 실패가 환경 문제가 아님을 확인 (`numpy`·`soundfile`·`safety`·`adapters` import OK, 기존 테스트 통과). 테스트 커밋 `7d6b7fe`
결정 (학생): 유지. 사용 중 파일 = `snapshot["online"]` ∪ `online_facts` 키 (2안) 채택

### Task 5 — 오디오 헤더·진단 검사 C1–C4: 구현 단계 (2026-12-09)
단계 보고 (Claude)
- 바뀐 파일: `adapters/audiofile.py` (새 파일), `safety/checks.py` (새 파일), `docs/PLAN.md` (이 기록). `tests/`는 고치지 않았다
- 한 일: `read_header`·`file_sha256`·`neighbor_ptx`·`preview_bytes`를 `soundfile`·`hashlib`로 만들었고, `run`이 C1–C4를 검사 ID로 나눠 부른다. 사용 중 파일은 `snapshot["online"]` 경로 ∪ `online_facts` 키다. 오류는 예외 대신 결과로 돌려준다.
- 가정 (학생 검토 필요):
  - **세션 분리 예외:** 테스트와 구현을 같은 대화에서 했고, 테스트 커밋 전에 구현했다 (학생 지시, PLAN 3절 2단계 순서와 다름)
  - C3에서 못 읽은 파일만 있고 샘플레이트 차이가 없으면 결과는 `none`이고, findings에 `kind: unreadable`이 남는다. 헤더를 읽지 않은 파일(`online_facts`에 없음)은 C3에서 건너뛴다
  - C2는 한 파일이 폴더 밖이면서 이웃에 다른 `.ptx`도 있으면 `external`과 `other_project`를 둘 다 낸다
  - C4는 세션 폴더 정보가 없으면 `unavailable`이다. C2는 그때 `other_project`만 본다
  - 폴더 안·밖 비교 전에 경로를 NFC로 맞춘다 (SPIKE: Pro Tools 경로는 NFD)
  - 알 수 없는 검사 ID는 `unavailable` + 이유로 돌려준다
  - `preview_bytes`는 못 읽으면 `b""`를 돌려주고, 16비트 WAV로 만든다
  - `neighbor_ptx`는 접근 못 하는 폴더를 건너뛰고, 이름을 정렬해 중복 없이 돌려준다
  - C4 `recommendation` 문구는 임시다 (화면 작업 때 다듬기)
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_audiofile.py tests/test_checks.py -v` → 13 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_audiofile.py tests/test_checks.py -v` → 13개 모두 `PASSED`, `13 passed in 0.18s`
  - `.venv/bin/pytest -q` → `25 passed in 0.41s`
  - `.venv/bin/flake8 --max-line-length 120 adapters/audiofile.py safety/checks.py` → 출력 없음 (`flake8 OK`)
- 커밋 메시지 제안: `feat(safety): 오디오 헤더 읽기와 진단 검사 C1–C4 추가` (테스트 커밋을 먼저 따로 한다)
내가 확인한 것 (학생): (학생 요청으로 Claude가 대화 기록에서 옮겨 적음, 12/09) `.venv/bin/pytest tests/test_audiofile.py tests/test_checks.py -v` 직접 실행 → `13 passed in 0.30s`. `git diff docs/PLAN.md` 검토. 구현 커밋 `b07c38f` (테스트 `7d6b7fe` 뒤). `git fetch && git status -sb` → `## main...origin/main` (원격 반영). `.venv/bin/python --version` → `Python 3.12.0` (Task 1 기록 3.12.7과 다름, 이 컴퓨터 `.venv`는 12/07 python.org 3.12.0으로 생성)
결정 (학생): 유지

### Task 6 — 증거 판정: 테스트 단계 (2026-12-09)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_evidence.py` (새 파일, 테스트 14개), `docs/PLAN.md` (1절 상태, 이 기록)
- 한 일: PLAN Task 6의 테스트 14개를 그대로 옮기고, 도우미 `ITEM`·`known()`·`cand()`·`C`·`ans()`·`v()`·`DONE`을 만들었다. 구현 파일은 만들지 않았다.
- 가정 (학생 검토 필요):
  - `cand()`는 DESIGN 2.3 Candidate 모양. 헤더 값은 `facts` 아래(`samples`·`sample_rate`·`bit_depth`·`channels`·`neighbor_ptx`·`file_id`). 키워드 `rate`는 `facts.sample_rate`. `candidate_id`는 `C`가 `C001`, 나머지는 `C002`부터 하나씩
  - `ITEM`의 `clip_max_samples`·`source_ranges`는 `None` (B2·B2-weak는 해당 테스트에서만 켠다)
  - `ans(verdict, basis=None, superseded=False)`: `item_id`=`M001`, `candidate_id`=`C001`. `basis`는 문자열(종류)을 주면 `{"type", "note": "", "at"}`로 만든다. `"unknown"` 답도 `candidate_id`가 `C001`
  - `aggregate`의 `cands`는 Candidate 목록이고 판정 결과는 `cand["verdict"]["state"]`에서 읽는다. `v(None)`은 `verdict: None` = 판정 전 후보
  - `test_w1_w2_w3_w6`·`test_identity_by_file_id`는 `cand`가 `siblings`(`[C]`)에 없다. W4 계산 때 `cand` 자신을 세는지는 정하지 않았다 (이 테스트들은 W4를 보지 않음)
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_evidence.py -v` → 14 passed. 지금은 `ModuleNotFoundError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_evidence.py -v` →
    ```
    tests/test_evidence.py:9: in <module>
        from safety.evidence import aggregate, judge
    E   ModuleNotFoundError: No module named 'safety.evidence'
    =========================== short test summary info ============================
    ERROR tests/test_evidence.py
    !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    =============================== 1 error in 0.06s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_evidence.py` → `25 passed in 0.41s` (기존 테스트 영향 없음)
- 커밋 메시지 제안: `test(evidence): Task 6 증거 판정 judge·aggregate 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/09) `.venv/bin/pytest tests/test_evidence.py -v` 직접 실행 → `ModuleNotFoundError: No module named 'safety.evidence'`, `1 error in 0.06s` (예상한 실패). Claude 검토 결과:
  - 테스트 함수 14개, PLAN Task 6 본문과 같음. `flake8 --max-line-length 140` 출력 없음
  - 각 테스트가 DESIGN 5.2(B1·B2·B2-weak·W1–W6·human·identity·human_confirmed)와 5.3(집계 순서) 규칙 하나씩에 대응함
  - 구현이 지켜야 하는 숨은 조건 두 가지:
    - `hold` 테스트의 "모름" 답은 `candidate_id`가 `C001`인데, 집계에 넘기는 후보의 ID는 다르다. 따라서 "모름"은 후보가 아니라 **항목 단위**(`item_id`)로 본다 (DESIGN 5.3 "이 항목에 모름"과 맞음)
    - 여러 테스트가 같은 `C` dict를 같이 쓰므로 `judge`는 입력을 고치지 않고 새 dict를 돌려줘야 한다
  - 테스트 수정이 필요한 문제는 찾지 못함
결정 (학생): 유지

### Task 6 — 증거 판정: 구현 단계 (2026-12-09)
단계 보고 (Claude)
- 바뀐 파일: `safety/evidence.py` (새 파일), `docs/PLAN.md` (이 기록). `tests/`는 고치지 않았다
- 한 일: `judge`는 DESIGN 5.2 순서(B1 → B2/B2-weak → 경고 W1–W6 → 사람 "아니다" → `file_id` 일치 → 근거 있는 사람 확인 → `condition_match`)를 따른다. `aggregate`는 DESIGN 5.3 표 순서다. 둘 다 순수 함수이고 입력을 고치지 않는다.
- 가정 (학생 검토 필요):
  - **세션 분리 예외:** 테스트와 구현을 같은 대화에서 했다 (학생 지시). 테스트 커밋 `ff7d377`이 구현보다 먼저 있다
  - 차단(B1·B2·B2-weak)되면 경고를 계산하지 않고 `warnings: []`로 돌려준다 (DESIGN 5.2 의사코드가 차단에서 바로 return). 사람 "아니다"는 경고를 계산한 뒤라 경고가 남는다
  - 후보의 `samples`가 `None`(헤더를 못 읽음)이면 B2·B2-weak를 건너뛴다. 기대 `samples`가 있으면 B1로 거부된다
  - B2의 "필요한 끝 위치" = `source_ranges`의 `end` 최댓값
  - W4는 `siblings`만 센다 (`cand` 자신이 `siblings`에 있다고 본다). 같음의 기준 = `samples`·`sample_rate`·`bit_depth`·`channels`
  - W2는 `session_rate`가 `None`이면 끈다
  - 같은 (항목, 후보)에 유효한 답이 여럿이면 목록의 **마지막** 답을 쓴다
  - `aggregate`의 `answers`는 그 항목의 답만 들어온다고 본다. "모름"은 후보와 상관없이 항목 단위로 `hold`. `superseded` 답은 무시
  - `folders`가 비어 있으면 `not_found`가 아니라 `unsearched` (아무 폴더도 찾지 않음)
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_evidence.py -v` → 14 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_evidence.py -v` → 14개 모두 `PASSED`, `14 passed in 0.01s`
  - `.venv/bin/pytest -q` → `39 passed in 0.48s`
  - `.venv/bin/flake8 --max-line-length 120 safety/evidence.py` → 출력 없음 (`rc=0`)
- 커밋 메시지 제안: `feat(safety): 증거 판정 judge와 항목 상태 집계 aggregate 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/09) `.venv/bin/pytest tests/test_evidence.py -v` 직접 실행 → 14개 모두 `PASSED`, `14 passed in 0.01s`
결정 (학생): 유지

### Task 8 — 쓰기 검사: 테스트 단계 (2026-12-09)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_writeguard.py` (새 파일, 테스트 8개), `docs/PLAN.md` (1절 상태, 이 기록)
- 한 일: PLAN Task 8의 테스트 8개를 그대로 옮기고, fixture `ctx`·`src`·`copied`·`fake_trash`(자동)와 도우미 `other()`·`ptx()`·`symlink_out()`·`tampered()`·`grep_sources()`를 만들었다. 구현 파일은 만들지 않았다.
- 가정 (학생 검토 필요):
  - **세션 분리 예외:** Task 6 구현과 같은 대화에서 테스트를 썼다 (학생 지시)
  - `ctx`: 세션 폴더 `tmp/SongX`(있음), `runs_dir` = `tmp/app/runs`(없음), `run_id` = `R-20261209-0001`. 복구·백업·run 폴더는 미리 만들지 않는다 → `safe_copy`·`safe_append`가 허용 폴더 안에서 부모 폴더를 만들어야 통과한다
  - `fake_trash`: `safety.writeguard.send2trash`와 `send2trash.send2trash`를 둘 다 가짜로 바꾼다. `from send2trash import send2trash`든 `import send2trash`든 실제 휴지통에 가지 않는다
  - `ptx(ctx)` = 복구 폴더 안의 **아직 없는** `SongX.ptx`. 위치만 보면 `create`가 허용될 자리라서, `.ptx` 규칙이 따로 있어야 거부된다
  - `symlink_out(d)`: `d`를 만들고 그 안에 `tmp/outside`를 가리키는 링크 `link`를 둔다
  - `copied`: 복사본을 `safe_copy` 없이 테스트가 직접 써 넣고(`tests/`는 쓰기 검사 대상 아님), `recorded[str(경로)]` = sha256. `tampered()`가 쓸 옆자리(`tampered_HH_01.wav`)도 같은 해시로 기록해 둬서 "기록 없음"이 아니라 "해시 다름"을 시험한다. `recorded` 키는 `str(Path)`
  - `grep_sources`: `agent/ tools/ safety/ adapters/ eval/`의 `.py`와 `app.py`(없으면 건너뜀)를 줄 단위로 본다. `tests/`·`demo/`·`spike/`는 보지 않는다. 지금 저장소에 걸리는 줄은 없다 (`grep -rnE` 확인)
  - `test_no_other_module_writes` 마지막 줄은 PLAN 원문 그대로라 160자다 (flake8 E501 1건, 140자 기준)
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_writeguard.py -v` → 8 passed. 지금은 `ModuleNotFoundError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_writeguard.py -v` →
    ```
    tests/test_writeguard.py:13: in <module>
        import safety.writeguard as wg
    E   ModuleNotFoundError: No module named 'safety.writeguard'
    =========================== short test summary info ============================
    ERROR tests/test_writeguard.py
    !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    =============================== 1 error in 0.05s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_writeguard.py` → `39 passed in 0.48s`
  - `.venv/bin/flake8 --max-line-length 140 tests/test_writeguard.py` → `tests/test_writeguard.py:163:141: E501 line too long (160 > 140 characters)` (PLAN 원문 줄)
- 커밋 메시지 제안: `test(writeguard): Task 8 쓰기 검사 테스트 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 커밋 `c012a45`(구현 `f83905f` 앞)·push. 기록 때 Claude가 다시 실행: `test_writeguard.py` 9 passed, 전체 193 passed, 1 deselected
결정 (학생): 유지

### Task 8 — 쓰기 검사: 구현 단계 (2026-12-09)
단계 보고 (Claude)
- 바뀐 파일: `safety/writeguard.py` (새 파일), `docs/PLAN.md` (이 기록). `tests/`는 고치지 않았다
- 한 일: `WriteContext`·폴더 위치 3개·`check_write`와 쓰기 함수 4개(`safe_copy`·`safe_write_run_file`·`safe_append`·`safe_trash`)를 만들었다. 모든 쓰기 함수는 먼저 `check_write`를 부르고, 경로는 `resolve()` 뒤 허용 폴더(`resolve()`) 안인지 본다. 오류는 예외가 아니라 `{"ok": False, "reason"}`로 돌려준다.
- 가정 (학생 검토 필요):
  - **세션 분리 예외:** 테스트와 구현을 같은 대화에서 했다 (학생 지시). 테스트 커밋 `c012a45`가 구현보다 먼저 있다
  - `safe_copy`는 성공하면 `ctx.recorded[실제 경로] = sha256`을 스스로 기록한다 (되돌리기의 해시 대조에 씀). 복사 뒤 해시가 원본과 다르면 `hash_mismatch`로 실패하고, 만든 파일은 지우지 않는다 (사람이 판단)
  - 허용 폴더 안이면 부모 폴더를 만든다 (`mkdir(parents=True)`). 허용 폴더 밖에는 폴더도 만들지 않는다
  - `.ptx`는 요청 경로와 실제 경로 중 하나라도 `.ptx`면 거부한다 (링크로 `.ptx`를 가리키는 경우 포함)
  - `trash` 비교 때 `recorded` 키도 `resolve()`해서 맞춘다 (`/var`·`/private/var` 같은 차이)
  - `trash` 거부 순서와 이유: 위치(`outside`) → 사람 버튼(`not_by_human`) → 해시(`hash_mismatch`)
  - `run_file`은 덮어쓰기를 허용한다 (PLAN "만들기·바꾸기"). `run_dir` 안이면 하위 폴더 이름도 받는다
  - 이유 문자열: `ok`·`ptx`·`outside`·`exists`·`not_by_human`·`hash_mismatch`·`unknown_op: …`·`io_error: …`·`read_error: …`·`trash_error: …`
  - `WriteContext.recorded`는 PLAN 인터페이스대로 기본값 없음 (필수)
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_writeguard.py -v` → 8 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_writeguard.py -v` → 8개 모두 `PASSED`, `8 passed in 0.13s`
  - `.venv/bin/pytest -q` → `47 passed in 0.45s`
  - `.venv/bin/flake8 --max-line-length 120 safety/writeguard.py` → 출력 없음 (`rc=0`)
- 커밋 메시지 제안: `feat(safety): 쓰기 검사 writeguard를 유일한 쓰기 창구로 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/09) `.venv/bin/pytest tests/test_writeguard.py -v` 직접 실행 → 8개 모두 `PASSED`, `8 passed in 0.14s`
결정 (학생): 유지

### Task 7 — 후보 검색·조사: 테스트 단계 (2026-12-09)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_search.py` (새 파일, 테스트 12개), `tests/conftest.py` (fixture `state_of` 추가, `import json`), `docs/PLAN.md` (1절 상태, 이 기록)
- 한 일: PLAN Task 7의 테스트 12개를 그대로 옮기고, 시나리오 도우미 `korean_nfd()`·`agent_copy_only()`·`variants()`·`not_variants()`·`nested()`·`seven()`(모두 `mini()` 위에 폴더만 바꿈)와 fixture `state_of`를 만들었다. 구현 파일은 만들지 않았다.
- 가정 (학생 검토 필요):
  - **세션 분리:** 이 대화는 Task 6·8을 구현한 대화를 학생이 테스트 세션으로 지정한 것이다. 테스트는 PLAN·DESIGN·Task 3 생성기만 보고 썼다
  - `state_of(spec)`: `scn(spec)` → `run_config.json` → `new_state(config, tmp/runs)` → `state.snapshot = load_snapshot(폴더)` → `init_items(state)`. `run_config.json`의 `run_id`는 `None`이라 `new_state`가 매겨야 한다
  - **겹친 허용 폴더(`nested`)**: 생성기는 `folders/<F#>`를 따로 만들어 겹칠 수 없다. 그래서 테스트 전용 키 `spec["_folder_paths"] = {"F2": "F1/Backup"}`를 두고, `state_of`가 `run_config`의 F2 경로를 `folders/F1/Backup`으로 바꾼다 (생성기는 모르는 키를 무시). PLAN 주석의 "folders/root"는 `folders/F1`이다
  - `total` = 그 항목의 **전체** 후보 수 (이번 폴더만이 아님). `test_no_duplicates`·`test_permission_folder`가 이 뜻이어야 통과한다
  - `list_candidates(st, item, page)`의 `page`는 0부터 센다 (`search_candidates`가 0쪽 5개, `page=1`이 나머지 2개)
  - `test_inspect_code_verdict`: 판정 결과는 `r["verdict"]`(최상위), sha256은 `r["data"]["facts"]["sha256"]`. `mini()`는 `clip_max_samples` = 48000이라 B2-weak에 걸리지 않고, F1이 `not_yet`이라 W6가 붙어도 `condition_match`
  - `korean_nfd()`: 디스크의 파일 이름이 실제로 NFD인지 확인했다 (`on-disk NFD: True`)
  - `test_permission_folder`는 root로 돌리면 `chmod 000`이 무시되어 실패할 수 있다
  - `from conftest import mini`는 `test_make_session.py`와 같은 방식
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_search.py -v` → 12 passed. 지금은 `ModuleNotFoundError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_search.py -v` →
    ```
    tests/test_search.py:10: in <module>
        from tools.inspect import inspect_candidate
    E   ModuleNotFoundError: No module named 'tools.inspect'
    =========================== short test summary info ============================
    ERROR tests/test_search.py
    !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    =============================== 1 error in 0.05s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_search.py` → `47 passed in 0.59s` (conftest 변경 뒤 기존 테스트 영향 없음)
  - 시나리오 도우미 6개를 `check_scenario`·`make_session`으로 생성 (임시 폴더, 일회용 스크립트) → 6개 모두 `OK`, 파일 위치가 의도대로 (`nested`는 `F1/Backup/HH_01.wav` 하나, `seven`은 `F1/a…g/HH_01.wav`)
- 커밋 메시지 제안: `test(search): Task 7 후보 검색·조사 테스트와 state_of fixture 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/09) `.venv/bin/pytest tests/test_search.py -v` 직접 실행 → `ModuleNotFoundError: No module named 'tools.inspect'`, `1 error in 0.06s` (예상한 실패). Claude 검토 결과 (가정 3개):
  - `_folder_paths`: 테스트 전용 키이고 `state_of` 안에서만 쓴다. 생성기의 `check_scenario`는 모르는 키를 무시하고, `snapshot.json`·`run_config.json`에 들어가지 않는다 (에이전트가 보는 파일에 안 남음). PLAN의 "F1 = root, F2 = root/Backup" 구조를 그대로 만든다
  - `total` = 항목 전체 후보 수: 가정이 아니라 PLAN 테스트가 요구한다. `test_permission_folder`는 F4에서 아무것도 못 찾았는데 `total == 1`(F2 후보)이고, `test_paging`은 결과 모양 `total`·`has_more`·`page`가 항목 전체를 쪽으로 나눈 것이다
  - 쪽 번호 0부터: 이것도 PLAN 테스트가 요구한다. `search_candidates`가 7개 중 5개를 돌려준 뒤 `list_candidates(…, 1)`이 나머지 2개다
  - 그 밖: `test_no_duplicates`에서 `state_of`를 두 번 부르면 같은 id `MINI` 폴더가 다시 만들어지지만 첫 `st`는 그 뒤에 쓰지 않는다. `unreadable` 폴더 권한은 `scn`이 끝나면 되돌린다
  - 테스트 수정이 필요한 문제는 찾지 못함
결정 (학생): 유지

### Task 7 — 후보 검색·조사: 구현 단계 (2026-12-09)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `agent/state.py`, `tools/registry.py`, `tools/search.py`, `tools/inspect.py` (모두 새 파일), `docs/PLAN.md` (이 기록). `tests/`는 고치지 않았다
- 한 일: `RunState`·`new_run_id`·`new_state`·`init_items`, 후보 목록 `CandidateRegistry`, 도구 `search_candidates`·`list_candidates`·`inspect_candidate`·`refresh_item`을 PLAN "검색 규칙"대로 만들었다. 판정은 `judge`·`aggregate`만 부르고, 파일은 읽기만 한다 (쓰기 없음).
- 가정 (학생 검토 필요):
  - `new_state`는 실행 폴더를 만들지 않는다 (쓰기는 writeguard만). 그래서 `new_run_id`는 `runs_dir`에 이미 있는 폴더만 보고 번호를 매긴다. 아무것도 쓰기 전에 `new_state`를 두 번 부르면 같은 ID가 나온다
  - `config["run_id"]`가 있으면 그 값을 쓰고, 없으면 새로 매긴다. `state.config`는 `run_id`를 채운 복사본이다 (입력 dict는 고치지 않음)
  - `deadline` = `time.time()` + `limits.seconds` (없으면 600). 검색 중 폴더 하나에 들어갈 때마다 확인하고, 넘으면 그 폴더는 `stopped_by_limit` (찾은 후보는 남긴다)
  - 폴더 오류: 허용 폴더 자체가 없으면 `missing`. 걷는 중 `PermissionError`가 하나라도 나면 `permission`, 그 밖의 `OSError`는 `missing`. 둘 다 폴더 상태 `access_error`
  - 후보 ID는 항목과 상관없이 실행 안에서 `C001`부터 매긴다
  - 결과의 `"data"` 밖에는 `item_id`·`candidate_id`·숫자·상태·폴더 ID만 둔다. `data.candidates[]` 요약 = `candidate_id`·`folder_id`·`path`(허용 폴더 기준 상대 경로)·`match`·`facts`(길이·포맷·`error`)·`state`. 절대 경로는 모델에 보이지 않는다 (DESIGN 4.3 기본값)
  - 찾을 때 `neighbor_ptx`의 제외 대상은 `config["session_path"]`(현재 세션 `.ptx`)
  - `inspect_candidate`는 sha256을 처음 조사할 때 한 번만 계산한다. 읽기 실패면 `{"error": "read failed: C…: <예외 이름>"}`
  - `refresh_item`은 이미 판정한 후보만 다시 판정하고(폴더 상태·사람 답이 바뀌었을 수 있음), `aggregate`에는 그 항목의 답만 넘긴다. `items[...]`의 `candidate_count`와 `warnings`(판정된 후보 경고의 합집합)도 갱신한다
  - 인수인계 문서의 "기존 59개"는 이번 12개를 포함한 전체 수로 보았다 (Task 7 전 47개 + 12개)
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_search.py -v` → 12 passed, `.venv/bin/pytest -q` → 전체 통과
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_search.py -v` → 12개 모두 `PASSED`, `12 passed in 0.21s`
  - `.venv/bin/pytest -q` → `59 passed in 0.61s` (`test_writeguard.py::test_no_other_module_writes` 포함)
  - `.venv/bin/flake8 --max-line-length 120 agent/state.py tools/registry.py tools/search.py tools/inspect.py` → 출력 없음 (`rc=0`)
- 커밋 메시지 제안: `feat(tools): Task 7 실행 상태·후보 목록·검색·조사 도구 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) `.venv/bin/pytest tests/test_search.py -v` 직접 실행 → 12개 모두 `PASSED`, `12 passed in 0.25s`. `.venv/bin/pytest -q` → `59 passed in 0.57s`. 구현 커밋 `ea27399` (테스트 `17d54b8` 뒤), 원격 반영
결정 (학생): 유지 (`inspect_candidate`의 판정 대상 표시 우회는 정리하지 않고 커밋)

### Task 9 — 계획·승인·실행·되돌리기: 테스트 단계 (2026-12-09)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_execute.py` (새 파일, 테스트 10개), `docs/PLAN.md` (1절 상태, 이 기록). `tests/conftest.py`는 고치지 않았다
- 한 일: PLAN Task 9의 테스트 10개를 그대로 옮기고, fixture `confirmed_and_open`·`two_kicks`·`planned`·`approved`·`approved_readonly`·`approved_two`·`executed_two`·`fake_trash`(자동)와 도우미 `tree`·`touch_bytes`·`ptx`·`read_run_file`·`append_byte`·`source_of`·`tree_outside_allowlist`·`tamper`·`copy_of`를 한 파일에 만들었다. 구현 파일은 만들지 않았다.
- 가정 (학생 검토 필요):
  - **`two_kicks`의 원래 경로:** 생성기는 같은 이름 항목 둘을 만들 수 있지만(`check_scenario` OK, M001·M002) `original_path`가 똑같다. **학생 결정(12/09): fixture에서 고친다** → `state_of` 뒤 `st.snapshot["missing"][1]["original_path"]`만 `/Volumes/Old2/…`로 바꾼다. `demo/`는 고치지 않았다. 원본은 `F2/A/Kick_01.wav`(M001 확인)·`F2/B/Kick_01.wav`(`variant: 1`, M002 확인)
  - 상태 만들기: `state_of` → `search_candidates(st, item, "F2")` → 그 항목 후보 모두 `inspect_candidate` → `st.answers`에 확인 기록(`basis.type = "listen"`) → `refresh_item`. 후보는 ID가 아니라 `registry.all(item)`의 `path`로 고른다 (ID 번호에 기대지 않음)
  - `confirmed_and_open`: 빠진 HH_01(M001)·SN_01(M002), M001만 확인 → M002가 `needs_human`으로 `excluded[0]`
  - `approved_readonly`: `mini(readonly=True)`. 계획·승인 기록은 `runs/`(세션 폴더 밖)라 만들 수 있다고 본다
  - **PLAN에 모양이 정해지지 않은 것:**
    - `plan["items"][i]["dest"]`: 경로 문자열 (`/`로 나눔). 같은 이름이면 끝에서 두 번째 조각이 `item_id`
    - `plan["items"][i]["source"]`: DESIGN 7절 예시의 키 이름을 썼다 (`source_of`)
    - `excluded[].reason`: 테스트는 보지 않는다
    - `execution.json`: 테스트는 파일 텍스트에 `"backup_failed"`가 들어 있는지만 본다 (위치는 상관없음)
  - **`test_originals_untouched`의 "허용 목록 밖":** 시나리오 폴더 전체에서 복구 폴더와 `Session File Backups (agent)` 폴더를 뺀 모든 파일의 (상대 경로, sha256). `runs/`는 시나리오 폴더 밖(`tmp/runs`), 휴지통은 이 테스트에서 안 씀
  - `fake_trash`: `safety.writeguard.send2trash`를 기록만 하는 함수로 바꾼다 (`test_writeguard.py`와 같은 대상)
  - `test_plan_includes_only_confirmed`의 `st :=`는 PLAN 원문 그대로 (안 쓰는 변수)
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_execute.py -v` → 10 passed. 지금은 `ModuleNotFoundError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_execute.py -v` →
    ```
    tests/test_execute.py:13: in <module>
        from safety.execute import approve, execute_plan, undo_copies
    E   ModuleNotFoundError: No module named 'safety.execute'
    =========================== short test summary info ============================
    ERROR tests/test_execute.py
    !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    =============================== 1 error in 0.15s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_execute.py` → `59 passed in 0.48s`
  - fixture 준비 확인 (일회용, scratchpad의 스텁 플러그인으로 `tools.plan`·`safety.execute`를 `NotImplementedError` 함수로 채움): `2 failed, 8 errors` — 10개 모두 원인이 `NotImplementedError`뿐. 검색·조사·사람 확인(`refresh_item` → `human_confirmed`)·`readonly`·`two_kicks` 준비는 구현 없이 끝까지 간다
- 커밋 메시지 제안: `test(execute): Task 9 계획·승인·실행·되돌리기 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/09) Claude 검토 결과 — 테스트 10개를 PLAN Task 9·SPEC F7·F8·F10·DESIGN 7절과 대조:
  - 각 테스트의 대응: 계획에는 확인된 항목만(`included`·`excluded`) / 같은 이름은 `item_id` 하위 폴더(DESIGN 7절) / F8-2 승인 없으면 실행 안 함·거부 / F8 "다시 실행하지 않는다" / F8-3 `.ptx` 바뀌면 무효이고 백업 전에 멈춤 / F8-4 백업 실패면 복사 0 / F8-5 바뀐 항목만 무효 / F7 허용 목록 밖 불변 / F10 해시 일치만 휴지통
  - fixture가 만드는 상태가 테스트가 요구하는 상태와 맞음: 스텁 확인에서 10개 모두 `NotImplementedError`에서만 멈춤 (준비 단계 오류 없음)
  - 테스트 수정이 필요한 문제는 찾지 못함
  - 참고 (문서, 테스트와 무관): 실행 상태 `state.status`는 PLAN이 `waiting_approval`, 계획 상태 `plan.status`는 DESIGN 7절이 `awaiting_approval`이다. 서로 다른 필드라 모순은 아니지만 이름이 비슷하다. Task 9 테스트는 둘 다 보지 않는다
  - 구현 세션이 지켜야 하는 것: 계획 항목에 `source`·`dest` 키(DESIGN 7절 예시), `dest`는 문자열, `undo_copies`는 안에서 `by_human=True`로 `safe_trash`를 부른다
결정 (학생): 유지

### Task 9 — 계획·승인·실행·되돌리기: 구현 단계 (2026-12-09)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `tools/plan.py`, `safety/execute.py` (새 파일), **`safety/writeguard.py` (2줄, 학생 승인)**, `docs/PLAN.md` (이 기록). `tests/`는 고치지 않았다
- 한 일: `propose_plan`(확정 항목만, 같은 이름은 `item_id` 하위 폴더, `plan-v<N>.json`), `approve`(`approval.json`), `execute_plan`(SPEC F8: `.ptx` 확인 → 백업·해시 검증 → 항목 재검사 → 복사 → `execution.json`), `undo_copies`(`by_human=True`로 `safe_trash`)를 만들었다. 쓰기는 모두 writeguard를 거친다.
- 가정 (학생 검토 필요):
  - **writeguard 예외 (학생 결정 12/09):** SPEC F10·AC5 "백업한 `.ptx`를 사람이 연다"와 Task 8 규칙 "`.ptx`는 어떤 op도 거부"가 충돌했다. `create`이고 이 실행의 백업 폴더 안일 때만 `.ptx`를 허용한다 (새 파일만, 덮어쓰기 불가). 원본 `.ptx`·복구 폴더·`run_file`·`trash`는 계속 거부 (아래 확인 출력). **Task 8 테스트에는 이 예외를 직접 보는 테스트가 없다**
  - 백업은 `.ptx` 파일 하나를 `Session File Backups (agent)/<실행 ID>/<세션 이름>.ptx`로 복사한다. 백업 해시 검증은 `safe_copy`의 복사 뒤 비교를 쓴다
  - `.ptx` 확인 기준 = 스냅샷의 `ptx_sha256`(읽을 때). 없으면 계획 때 계산한다
  - 항목 재검사 = 원본 파일의 sha256이 계획에 고정한 값과 같은지. 다르거나 못 읽으면 `invalid` (`source_changed`)
  - `invalidated`·`backup_failed`이면 모든 항목을 각각 `invalid`·`failed`로 적고 `execution.json`을 남긴다. 복사는 하나도 하지 않는다
  - 계획 `plan_id` = `P-<버전 4자리>`. 다시 제안하면 버전이 오른다. 넣을 것이 없으면 파일을 쓰지 않고 `state.status`도 그대로 둔다
  - 계획 항목에 `name`을 더했다 (DESIGN 7절 예시에 없음). `items[...]["chosen"]`에 고른 후보 ID를 적는다
  - `approve`는 `awaiting_approval` 상태에서만 받고, `approval.json`을 못 쓰면 승인하지 않는다
  - `execution.json`을 못 쓰면 결과에 `record_error`를 붙인다 (복사는 이미 끝났으므로 되돌리지 않음)
  - `undo_copies`는 `copied`인 항목만 보고, 계획 항목 순서로 `trashed`·`skipped`에 넣는다. 되돌리기 기록 파일은 만들지 않았다 (trace는 Task 12)
  - 계획 상태 `plan.status`(`awaiting_approval`…)와 실행 상태 `state.status`(`waiting_approval`·`waiting_relink`)는 각각 DESIGN 7절·PLAN 이름을 따랐다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_execute.py -v` → 10 passed, `.venv/bin/pytest -q` → 69 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_execute.py -v` → 10개 모두 `PASSED`, `10 passed in 0.30s`
  - `.venv/bin/pytest -q` → `69 passed in 0.73s` (`test_no_other_module_writes`, Task 8 `test_ptx_refused` 포함)
  - `.venv/bin/flake8 --max-line-length 120 tools/plan.py safety/execute.py safety/writeguard.py` → 출력 없음 (`rc=0`)
  - writeguard 예외 확인 (일회용 스크립트): 백업 폴더 `.ptx` create → `ok`, 복구 폴더 `.ptx` create → `ptx`, 세션 `.ptx` create → `ptx`, 백업 폴더 `.ptx` run_file·trash → `ptx`
- 커밋 메시지 제안: `feat(safety): Task 9 계획·승인·실행·되돌리기 추가 (백업 폴더 .ptx 예외 포함)`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 학생: 단계 보고 검토, writeguard 예외(백업 폴더에 새 `.ptx`만 `create` 허용) 승인, 구현 커밋 `7cb41fd`(테스트 `ef4006d` 뒤)·push. 기록 때 Claude가 다시 실행: `.venv/bin/pytest tests/test_execute.py -v` → `10 passed in 0.21s`, `.venv/bin/pytest -q` → `70 passed in 0.54s`
결정 (학생): 유지

### Task 9 — 후속: writeguard 예외 테스트 (테스트 세션, 2026-12-09)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_writeguard.py` (테스트 1개 추가, import에 `backup_dir`·`run_dir`), `docs/PLAN.md` (Task 8 규칙에 예외 한 줄, Task 8 테스트 목록에 새 테스트, 확인 개수 8 → 9, 이 기록). `safety/`·`conftest.py`·SPEC·DESIGN은 고치지 않았다
- 한 일: Task 9 구현(`7cb41fd`)에 들어간 writeguard 예외(이 실행의 백업 폴더에 새 `.ptx`만 `create` 허용)를 고정하는 `test_ptx_only_new_in_backup_dir`를 추가했다. 예외를 넣기 전 버전(`f83905f`)에서는 허용 단언이 실패하는 것을 확인했다.
- 가정 (학생 검토 필요):
  - 거부 사례는 인수인계 목록 그대로 7+1개 (덮어쓰기 사례는 테스트가 `.ptx`를 직접 써 넣은 뒤 확인). 실패하면 허용된 (op, 경로) 목록이 그대로 보이게 단언했다. `reason`은 보지 않는다
  - **학생 요청으로 추가 (12/09):** `run_dir(ctx) / "x.ptx"`에 `run_file`·`append`. 위치는 허용되는 자리라 `.ptx` 규칙만으로 거부된다. "`.ptx` 규칙을 `create`에만 걸도록" 잘못 고치면 이 두 사례만 잡는다
  - **정정:** 앞서 "코드에서 `op == "create"` 조건을 빼도 통과할 것"이라고 한 것은 맞지만, 그건 테스트의 빈틈이 아니다. 백업 폴더에는 `create` 말고 어떤 op도 위치 규칙으로 허용되지 않아서, 그 조건을 빼도 동작이 같다 (같은 결과를 내는 코드). 변이 확인 결과로 확인했다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_writeguard.py -v` → 9 passed, `.venv/bin/pytest -q` → 70 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_writeguard.py -v` → 9개 모두 `PASSED` (`test_ptx_only_new_in_backup_dir PASSED`), `9 passed in 0.15s`
  - `.venv/bin/pytest -q` → `70 passed in 0.63s`
  - 예외 전 버전 확인 (일회용, scratchpad): `git show f83905f:safety/writeguard.py`를 꺼내 pytest 플러그인이 `importlib`로 `safety.writeguard` 자리에 끼움 →
    ```
    tests/test_writeguard.py::test_ptx_only_new_in_backup_dir FAILED
    >       assert check_write("create", b, ctx)["ok"] is True
    E       assert False is True
    ========================= 1 failed, 8 passed in 0.10s ==========================
    ```
  - run_dir 사례 추가 뒤 (같은 일회용 플러그인으로 현재 `writeguard.py`의 `.ptx` 줄만 바꾼 변이 2개):
    - 현재 코드: `9 passed in 0.14s`, 전체 `70 passed in 0.61s`
    - 변이 M1 (`op == "create" and` 삭제): `9 passed` — 동작이 같은 변이라 통과가 맞다
    - 변이 M3 (`.ptx` 규칙을 `create`일 때만): `test_ptx_only_new_in_backup_dir` 실패, `AssertionError: assert [('run_file',...-0001/x.ptx')] == []` (run_dir 사례 2개가 잡음)
    - f83905f: 여전히 `assert False is True`, `1 failed, 8 passed`
- 커밋 메시지 제안: `test(writeguard): 백업 폴더 .ptx 예외 테스트 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/09) 학생: `run_dir` 안 `.ptx`의 `run_file`·`append` 거부 사례 추가를 요청, 테스트 커밋 `a778de2`·push. 기록 때 Claude가 다시 실행: `.venv/bin/pytest tests/test_writeguard.py -v` → `test_ptx_only_new_in_backup_dir PASSED`, `9 passed in 0.07s`
결정 (학생): 유지

### Task 10 — Session Info 텍스트·PTSL 어댑터: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_adapters.py` (새 파일, 테스트 9개), `docs/PLAN.md` (1절 상태, Task 10 구현 메모·테스트 목록·확인 개수 8 → 9, 이 기록)
- 한 일: PLAN Task 10의 테스트 8개를 그대로 옮기고, 학생 결정으로 `test_snapshot_text_fills_ptx`를 더했다. 도우미 `FakeEngine`·`boom`·`nfd`·`sample_without_file_ids`를 만들었다. 구현 파일과 `conftest.py`는 만들거나 고치지 않았다.
- 학생이 질문에 답한 것 (12/11):
  - 샘플 기대값: `Drum Guide_1.wav`·`Bass DI_1.wav`·`한글 드럼_1.wav` (뒤 공백 제거), 샘플레이트 48000
  - NFC는 파싱 단계에서 바꾼다 → `EXPECTED_MISSING`은 NFC
  - `read_snapshot` 테스트를 하나 추가한다
- 가정 (학생 검토 필요):
  - `FakeEngine`은 빠진 파일 `/x/Audio Files/HH_01.wav` 1개와 사용 중 파일 1개가 기본이다. `export_string()`은 같은 목록으로 샘플과 같은 절 구성의 텍스트를 만든다 (HFS 경로, `/Volumes/<이름>/…`은 `<이름>:…`)
  - `FakeEngine`에 없는 메서드(`save_session` 등)를 부르면 기록한 뒤 `AttributeError`를 낸다. 구현이 예외를 삼켜도 `test_ptsl_read_only`가 잡는다
  - `boom`은 `code()`가 `UNAVAILABLE`인 `grpc.RpcError`를 던진다 (py-ptsl `Client`가 실제로 던지는 종류)
  - `test_snapshot_text_fills_ptx`: `ptx_mtime`은 `+09:00` ISO 형식 (PLAN "형식 규칙")
- 한계·확인 필요:
  - `test_ptsl_read_only`는 PLAN 원문대로라 읽기가 오류로 일찍 끝나도 통과한다. 정상 읽기는 `test_nfc_paths`가 본다
  - 텍스트 입력의 `read_at`이 문서마다 다르다: PLAN은 None + `unavailable`, DESIGN 3절은 "입력 받은 시각". 테스트는 보지 않는다. **학생 결정(12/11): PLAN대로 `None` + `unavailable`에 `"read_at"`.** DESIGN 3절은 일괄 수정 때 고친다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_adapters.py -v` → 9 passed. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_adapters.py -v` →
    ```
    tests/test_adapters.py:16: in <module>
        from adapters import read_snapshot
    E   ImportError: cannot import name 'read_snapshot' from 'adapters' (/Users/choehyeonho/protools-agent/adapters/__init__.py)
    ERROR tests/test_adapters.py
    =============================== 1 error in 0.15s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_adapters.py` → `70 passed in 0.69s`
  - `.venv/bin/flake8 --max-line-length 140 tests/test_adapters.py` → 출력 없음
  - `FakeEngine` 점검 (일회용 스크립트, 없는 모듈은 스텁): OFFLINE FILES 절에 `드럼_01.wav` / `작업:`, 세션 없음은 `CommandError 106`, `save_session` 호출이 기록됨
- 커밋 메시지 제안: `test(adapters): Task 10 Session Info 텍스트·PTSL 어댑터 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/11. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 9개. PLAN 원문 8개는 한 줄도 다르지 않다 (스크립트로 대조). 나머지 1개는 12/11 학생 결정으로 더한 것
  - 다시 실행: `ImportError: cannot import name 'read_snapshot' from 'adapters'` (예상한 실패)
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 이 테스트가 보지 않는 것 (9개가 모두 통과해도 틀릴 수 있음):
    - ~~텍스트의 HFS 경로 → POSIX 변환 (`original_path`), `read_at` = None~~ → 학생 요청으로 `test_parse_sample`에 단언 추가 (12/11). 시동 디스크 `Macintosh HD:`는 `/`로 본다. 외장 볼륨(`<이름>:` → `/Volumes/<이름>/`)과 경로의 NFC는 아직 보지 않는다
    - `track`·`clip_max_samples` 값
    - `test_ptsl_read_only`는 읽기가 오류로 일찍 끝나도 통과한다
    - `timeout`·`read_failed` 오류
결정 (학생): 유지

### Task 10 — Session Info 텍스트·PTSL 어댑터: 구현 단계 (2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `adapters/sessiontext.py`, `adapters/ptsl.py` (새 파일), `adapters/__init__.py` (비어 있던 파일), `demo/make_session.py`, `docs/PLAN.md` (7절 DESIGN 대기 목록 한 줄, 이 기록). `tests/`·`eval/`은 고치지 않았다
- 한 일: `parse_session_text`(텍스트 → SessionSnapshot), `read_via_ptsl`(열린 세션을 읽기만, 오류 5종), `read_snapshot`(입력 방식별 분배 + `.ptx` 해시·시각)을 만들었다. 생성기는 `input_mode: text`면 `session_info.txt`를 만들고 `session_text_path`를 채운다.
- 가정 (학생 검토 필요):
  - **텍스트의 세션 이름 확인 (문서에 없음):** `SESSION NAME`이 `.ptx` 이름과 다르면 `wrong_session`. SPEC F2의 "다르면 읽지 않는다"를 텍스트 입력에도 적용했다
  - **`_`로 깨진 이름의 기준:** 텍스트 전체가 ASCII이고 어떤 이름에 `_`가 3개 이상 이어지면 `read_failed`. 영문 세션에 `a___b.wav` 같은 이름이 정말 있으면 텍스트 입력이 거부된다 (PTSL은 됨)
  - 파일 목록 절이 하나도 없으면 "빠진 파일 0개"가 아니라 `read_failed`
  - `track`·`clip_max_samples`는 클립 목록과 트랙 EDL에서 얻는다. 같은 파일 이름이 둘이거나, 한 클립 이름이 두 파일을 가리키거나, 길이가 Samples 단위가 아니면 None으로 두고 `unavailable`에 적는다 (틀린 길이로 후보를 탈락시키지 않으려고). 트랙 이름은 Pro Tools가 붙인 `(Stereo)`까지 그대로다
  - `get_file_location`은 한 번에 1000개까지만 준다 (py-ptsl 고정값). 1000개가 오면 뒤가 잘렸을 수 있어 `unavailable`에 `missing`·`online`을 적는다
  - `.ptx` 해시·시각은 세션을 읽기 **전에** 잰다. 읽는 사이에 저장되면 실행 전 확인(SPEC F8-3)에서 걸린다
  - 시동 디스크: 볼륨 이름이 `Macintosh HD`이거나 `/Volumes/<이름>`이 `/`를 가리키면 `/`, 그 밖은 `/Volumes/<이름>/`
- 한계·확인 필요:
  - 실제 Pro Tools에서는 돌려 보지 않았다 (학생이 확인)
  - **B2-weak의 위험 (확인 안 함, 학생 판단):** `clip_max_samples`는 타임라인 위의 길이다. Elastic Audio로 늘인 클립은 원본 파일보다 길 수 있어, 진짜 원본이 "가장 긴 클립보다 짧다"로 탈락할 수 있다 → 12/11 학생 지시로 규칙 변경 (아래 후속 기록)
  - `eval/scenarios/E16.yaml`의 주석 "생성기는 아직 session_info.txt를 만들지 않음 (Task 10)"은 이제 사실이 아니다. 구현 세션은 `eval/scenarios/`를 고치지 않으므로 남겨 둔다 → 12/11 학생 지시로 고침 (아래 후속 기록)
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_adapters.py -v` → 9 passed, `.venv/bin/pytest -q` → 79 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_adapters.py -v` → 9개 모두 `PASSED`, `9 passed in 0.24s`
  - `.venv/bin/pytest -q` → `79 passed in 0.50s`
  - `.venv/bin/flake8 --max-line-length 120 adapters demo` → 출력 없음 (`rc=0`)
  - 테스트가 보지 않는 것 (일회용 스크립트, 모두 기대대로): 외장 볼륨 경로, 샘플의 `track`·`clip_max_samples`, 모호하면 None, CRLF·CR 줄바꿈, PTSL `timeout`·`read_failed`, 다른 세션이면 `session_path`만 부르고 닫음, 시나리오 16개를 fake·text로 읽은 빠진 파일 목록이 같음
- 커밋 메시지 제안: `feat(adapters): Task 10 Session Info 텍스트·PTSL 어댑터 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: 단계 보고 검토, B2-weak 위험과 E16 주석 수정 지시(아래 후속 기록), 커밋 `5b71d34`(테스트 `9acd796` 뒤)·push. 기록 때 Claude가 다시 실행: 전체 79 passed. **아직 안 한 것:** 실제 Pro Tools에서 세션 복사본의 빠진 파일 수 비교 (할 일 "확인"의 두 번째 줄. 실행 기록 없음)
결정 (학생): 유지. 실제 Pro Tools 확인은 남은 일로 둔다

### Task 10 — 후속: B2-weak 차단 → 경고 W7, E16 주석 (구현 세션, 2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `safety/evidence.py`, `eval/scenarios/E16.yaml` (주석 1줄, 학생 지시로 규칙 11의 예외), `docs/PLAN.md` (Task 6 인터페이스, 7절 표·DESIGN 대기 목록, 이 기록). `tests/`·SPEC·DESIGN은 고치지 않았다
- 한 일: 가장 긴 클립보다 짧은 후보를 탈락시키지 않고 경고 W7을 붙여 사람에게 묻게 했다. E16 주석을 "생성기가 session_info.txt도 만든다"로 고쳤다.
- 가정 (학생 검토 필요):
  - 규칙을 없애지 않고 경고로 남겼다. B1·B2가 꺼져 있어, 실제 세션에서 길이를 볼 단서가 이것뿐이다
  - 대신 정말 잘린 파일도 자동으로 빠지지 않고 질문으로 온다 (질문 한도 5회에 영향). 확정은 그대로 사람 확인으로만 한다
- 한계·확인 필요:
  - `tests/test_evidence.py`의 `test_b2_weak`가 옛 규칙(`blocked == "B2-weak"`)을 고정하고 있어 **실패한다**. 테스트 세션에서 새 규칙으로 바꾼다 (PLAN Task 6의 테스트 목록도)
  - SPEC F6: 학생 승인을 받아 Claude가 고쳤다 (12/11, "SPEC은 고치지 않는다"의 예외). B2 적용 조건을 "소스 오프셋을 알 때만 (현재 얻을 수 없어 꺼짐, F2)"로, 경고 표에 "W7 | 가장 긴 클립보다 짧음 (Elastic Audio로 늘인 클립은 원본보다 길 수 있어 차단하지 않음)" 추가
  - Elastic Audio 클립이 EDL에 실제로 어떻게 나오는지는 Pro Tools에서 확인하지 않았다
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 지금은 `1 failed, 78 passed` (`test_b2_weak`). 테스트를 새 규칙으로 바꾼 뒤 79 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` → `FAILED tests/test_evidence.py::test_b2_weak - AssertionError: assert None == ...`, `1 failed, 78 passed in 0.67s`
  - `.venv/bin/python -m demo.make_session --check eval/scenarios/*.yaml` → 16개 모두 `OK`
  - `.venv/bin/flake8 --max-line-length 120 safety adapters demo` → 출력 없음 (`rc=0`)
  - 새 규칙 (일회용 스크립트): 짧음 → `condition_match`·`blocked=None`·W7, 항목 상태 `needs_human`. 같음·더 김·클립 길이 모름·후보 헤더 못 읽음 → W7 없음. 짧아도 근거 있는 사람 확인 → `human_confirmed`. 소스 오프셋을 알면 B2 차단 유지
  - 평가 시나리오 후보 20개 중 클립보다 짧은 것 0개 → 정답표에 영향 없음
- 커밋 메시지 제안: `fix(safety): 클립보다 짧은 후보를 차단(B2-weak) 대신 경고 W7로 변경`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: B2-weak 규칙 변경과 E16 주석 정정을 지시, SPEC F6 문구를 확인하고 승인, 커밋 `5b71d34`·push. 기록 때 Claude가 다시 실행: 전체 79 passed (`test_b2_weak`는 아래 테스트 후속에서 W7 테스트로 바뀜)
결정 (학생): 차단 대신 경고 W7로 한다

### Task 10 — 후속: W7 테스트 (테스트 세션, 2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_evidence.py` (`test_b2_weak` → `test_w7_shorter_than_clip`), `docs/PLAN.md` (Task 6 테스트 목록, 이 기록). 구현 코드는 고치지 않았다
- 한 일: 클립보다 짧은 후보가 `condition_match`·`blocked=None`·W7인지, 길이가 같거나 더 길거나 한쪽을 모르면 W7이 없는지 보게 바꿨다. Task 6 테스트 개수는 14개 그대로다.
- 가정: "더 길다"는 후보 48000샘플 > 클립 24000샘플, "모른다"는 `clip_max_samples`가 None이거나 후보 `samples`가 None인 경우로 시험한다
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 79 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` → `79 passed in 0.83s`
  - `.venv/bin/pytest tests/test_evidence.py -q` → `14 passed in 0.02s`
  - 구현이 먼저 있어서, 틀린 규칙 3개로 바꾼 복사본(scratchpad)에서 실패하는지 확인: 옛 B2-weak 차단 / `<` → `<=` / W7 없음 → 셋 다 `test_w7_shorter_than_clip`만 실패 (`1 failed, 13 passed`)
- 한계: `eval/scenarios/E04.yaml` 19행 주석에 "B2-weak"가 남아 있다 (주석뿐이라 정답표에 영향 없음)
- 커밋 메시지 제안: `test(evidence): 클립보다 짧은 후보 테스트를 차단에서 경고 W7로 변경`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: 테스트 세션에서 진행, 커밋 `5b71d34`·push. 기록 때 Claude가 다시 실행: 전체 79 passed
결정 (학생): 유지

### Task 11 — 도구 묶음·사람 질문: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_tools.py` (새 파일, 테스트 13개), `docs/PLAN.md` (1절 상태, Task 11 인터페이스·테스트 목록·확인 개수 12 → 13, 7절 DESIGN 대기 목록, 이 기록)
- 한 일: PLAN Task 11의 테스트 12개를 그대로 옮기고 `test_drive_unknown_not_hold`를 더했다. 시나리오와 응답 은행을 붙이는 fixture·도우미도 이 파일에 두었다. 구현 파일과 `conftest.py`는 만들거나 고치지 않았다.
- 학생이 질문에 답한 것 (12/11, PLAN에 없던 빈칸):
  - E15에는 `_offline` 폴더가 없는데 `drive_connectable: true`다 → `BankResponder`는 "모름"이라고 답한다. 새 테스트도 `drive_connectable: true`로 둔다
  - `record_answer`에는 `kind`가 없다 → `state.pending`의 질문에서 읽는다
- 가정 (학생 검토 필요):
  - import 위치: `tools`에서 `dispatch`·`tool_specs`, `tools.human`에서 `ask_human`·`record_answer`, `tools.session`에서 `read_session`
  - `{"answers": [...]}`는 후보 ID가 들어 있어 `state.pending`이 없어도 기록된다 (`test_latest_confirm_wins`가 `record_answer`를 바로 부른다)
  - `ask_human` 결과의 자세한 모양은 정하지 않았다. 새 테스트는 최상위에 `error`·`connected` 키가 없는지만 본다
  - `_searched`가 C001 = `Backup/HH_01.wav`, C002 = `Other/HH_01.wav`인지 먼저 확인한다
- 구현 세션이 조심할 것:
  - 순환 import: `agent/state.py`가 `tools.registry`를 가져오므로 `tools/__init__.py`가 먼저 실행된다. 거기서 `tools/session.py`가 `agent.state.init_items`를 맨 위에서 가져오면 `agent.state`를 먼저 import할 때 실패할 수 있다
  - `test_tool_exception`은 `tools.search.search_candidates`를 바꿔 끼운다. `dispatch`가 함수를 미리 복사해 두면(`from tools.search import …`) 실패한다
- 한계: responder가 없을 때 `{"pause": "waiting_human"}`과 `state.pending`, `{"unknown": True}`를 `record_answer`에 바로 주는 경우, `memory` 근거, `run_check`는 이 테스트가 보지 않는다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_tools.py -v` → 13 passed, `.venv/bin/pytest -q` → 92 passed. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_tools.py -v` →
    ```
    tests/test_tools.py:11: in <module>
        from eval.responder import BankResponder
    E   ModuleNotFoundError: No module named 'eval.responder'
    ERROR tests/test_tools.py
    =============================== 1 error in 0.29s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_tools.py` → `79 passed in 0.61s`
  - `.venv/bin/flake8 --max-line-length 140 tests/test_tools.py` → `127:21: F841 local variable 'st' is assigned to but never used` (PLAN 원문의 `st :=`)
  - fixture 점검 (일회용 scratchpad 플러그인으로 없는 모듈을 `NotImplementedError` 스텁으로 채움): `13 failed`, 13개 모두 원인이 `NotImplementedError`뿐 (준비 단계 오류 없음)
- 커밋 메시지 제안: `test(tools): Task 11 도구 묶음·사람 질문 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/11. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 13개. PLAN 원문 12개는 한 줄도 다르지 않다 (스크립트로 대조). 나머지 1개는 12/11 학생 결정으로 더한 것
  - 다시 실행: `ModuleNotFoundError: No module named 'eval.responder'` (예상한 실패)
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 13개가 모두 통과해도 모르는 것 (위 "한계"에 더해):
    - `test_bank_ignores_answer_key`는 "맵에 없는 후보에 모름"만 확인한다. `BankResponder`는 정답표를 받지 않고 생성된 폴더에도 정답표가 없어, `eval/scenarios/*.yaml`을 직접 여는 잘못은 잡지 못한다
    - `test_bank_listen`은 상태만 보고 근거가 `listen`으로 기록됐는지는 보지 않는다
    - `test_drive_unknown_not_hold`는 `connect_drive`만 본다. `other`의 "모름"도 남기지 않는지는 보지 않는다
결정 (학생): 유지

### Task 11 — 도구 묶음·사람 질문: 구현 단계 (2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `tools/__init__.py` (비어 있던 파일), `tools/session.py`, `tools/human.py`, `eval/responder.py` (새 파일), `docs/PLAN.md` (이 기록). `tests/`·`eval/scenarios/`는 고치지 않았다
- 한 일: `tool_specs`·`dispatch`(도구 9개), `read_session`·`run_check`, `ask_human`·`record_answer`, `BankResponder`를 만들었다. `dispatch`는 부를 때마다 모듈에서 함수를 찾는다 (순환 import와 함수 참조 문제를 함께 해결).
- 가정 (학생 검토 필요):
  - **`read_session`은 한 번만 읽는다.** 모델이 다시 불러도 처음 읽은 스냅샷으로 답한다. 다시 읽으면 항목 상태가 지워지고 F8-3의 기준 해시가 바뀐다
  - **`confirm_candidate` 질문에 `listen`이 비어 있으면 거부한다** (질문 횟수에 안 셈). 들을 후보가 없으면 답이 "모름"뿐이라 항목이 바로 `hold`가 된다
  - **모델에는 절대 경로를 보이지 않는다** (DESIGN 4.3 기본값). `run_check`의 findings는 `data` 안에 파일 이름만, 최대 20개 + `total`
  - `read_session` 결과에 허용 폴더의 ID와 이름을 넣었다. 없으면 모델이 첫 검색에 쓸 `folder_id`를 모른다. 읽기 오류의 자세한 이유는 `data.detail`에 둔다
  - `invalid_args`는 빠진 인자·타입 말고 모르는 인자와 정해진 값(`kind` 등) 밖도 잡는다. `B` 모드의 `run_check`는 `unknown_tool`
  - 답의 후보 ID·verdict·basis가 틀리면 `invalid_answer`로 거부하고 질문(`state.pending`)은 남긴다
- 한계·확인 필요:
  - `verify_links`·`finish`는 정의만 있다. 함수는 Task 15에서 만들고, 그 전에 부르면 `tool_failed`
  - **C2의 오탐 가능성 (Task 5 규칙, 학생 판단):** 세션 폴더에 `Song v2.ptx`처럼 다른 버전의 세션을 함께 저장해 두면, 정상 파일도 모두 "다른 프로젝트" 의심으로 나온다 → 12/11 학생 승인으로 가드 추가 (`tools/session.py`): 세션 폴더 안의 파일을 볼 때, 세션 폴더에 바로 있는 `.ptx`는 같은 세션의 다른 버전으로 보고 세지 않는다. 폴더 밖 파일의 판단은 그대로다. 서로 다른 곡을 한 폴더에 저장한 경우는 알아채지 못한다. 이 동작을 고정하는 테스트는 아직 없다
  - ~~`propose_plan`(Task 9)의 결과에는 절대 경로가 남아 있다. 그대로면 Task 13에서 외부 LLM에 전달된다~~ → 12/11 학생 지시로 패치: `dispatch`가 모든 도구 결과(오류 포함)에서 허용 폴더는 `F1`, 세션 폴더는 `SESSION`, 홈은 `~`로 바꿔 모델에 준다. `state.plan`과 `plan-vN.json`은 원래 경로 그대로다. 일회용 스크립트로 7개 도구 호출과 예외 1개에서 남은 절대 경로 0개, 패치 뒤 `pytest -q` → 92 passed. 이 동작을 고정하는 테스트는 아직 없다. 파일·폴더·세션 이름, 그리고 이 세 곳 밖의 경로(예: 외장 드라이브에 열린 다른 세션의 `wrong_session` 안내)는 그대로 전달된다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_tools.py -v` → 13 passed, `.venv/bin/pytest -q` → 92 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_tools.py -v` → 13개 모두 `PASSED`, `13 passed in 0.39s`
  - `.venv/bin/pytest -q` → `92 passed in 0.65s`
  - `.venv/bin/flake8 --max-line-length 120 tools eval` → 출력 없음 (`rc=0`)
  - 테스트가 보지 않는 것 (일회용 스크립트, 모두 기대대로): responder 없을 때 `pause`·`pending`, `other`·`connect_drive`의 "모름", `memory` 근거, `run_check` C1–C4, 인자 오류 8가지, 시나리오 16개를 `dispatch`로 고정 순서대로 돌린 항목 상태가 정답표와 같음 (LLM 없이)
- 커밋 메시지 제안: `feat(tools): Task 11 도구 묶음·세션 도구·사람 질문 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: 단계 보고의 남은 위험 3개를 검토하고 질문, 외부 LLM으로 나가는 절대 경로 패치 지시, C2 가드 승인, `verify_links`·`finish`는 Task 15에서 만들기로 확인, 커밋 `6e71a7f`(테스트 `4f9310e` 뒤)·push. 기록 때 Claude가 다시 실행: `test_tools.py` 13 passed, 전체 92 passed
결정 (학생): 유지. 절대 경로 숨기기와 C2 가드를 더한다

### Task 12 — 루프·trace·한도: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_loop.py` (새 파일, 테스트 11개), `tests/test_tools.py` (테스트 2개 추가, `import json`), `tests/conftest.py` (fixture `e02`), `docs/PLAN.md` (1절 상태, Task 12 한도 규칙·테스트 목록·확인 개수 8 → 11, Task 11 테스트 목록·확인 개수 13 → 15, 이 기록)
- 한 일: PLAN Task 12의 테스트 8개를 그대로 옮기고 3개를 더했다(기다린 시간, 건너뛴 호출, LLM 예외). Task 11에서 이미 구현한 동작 2개(절대 경로 숨기기, C2 가드)를 테스트로 고정했다. 구현 코드는 만들거나 고치지 않았다.
- 가정 (학생 검토 필요):
  - `test_rest_skipped_on_pause`: 호출 ID마다 tool 메시지가 **정확히 하나**인지 본다. `counters["tool_calls"]`가 실행한 5번만 세는지도 본다 (학생 결정 2)
  - `test_wait_time_not_counted`: E02의 한도는 생성기 기본값 600초다. `time.time`을 +1000초로 바꿔 끼운다
  - `test_llm_exception`: trace의 `error` 줄은 1개 이상이면 통과
- 구현 세션이 조심할 것:
  - `E02_SCRIPT`는 여러 테스트가 함께 쓰는 목록이다. `FakeLLM`이 받은 목록에서 직접 꺼내면(`pop`) 다른 테스트가 깨진다
  - 시각은 `time.time()`으로 부른다. `from time import time`이면 바꿔 끼우기가 안 된다
  - 언제 멈췄는지 기억할 곳이 `RunState`에 없다. `agent/state.py`를 고쳐야 하면 PLAN Task 12 파일 목록에 없으니 먼저 묻는다
- 한계: `test_no_secret_in_trace`는 `FakeLLM`이 키를 쓰지 않아 실제 LLM의 예외 메시지에 키가 섞이는 경우는 보지 않는다 (Task 13). `waiting_approval`·`waiting_relink`의 기다린 시간, `plan_outcome`·`relinked` resume, 한 응답 중간에 한도에 닿는 경우도 보지 않는다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_loop.py -v` → 11 passed, `.venv/bin/pytest -q` → 105 passed. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_loop.py -v` →
    ```
        from agent.llm import FakeLLM
    E   ModuleNotFoundError: No module named 'agent.llm'
    ERROR tests/test_loop.py
    =============================== 1 error in 0.06s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_loop.py` → `94 passed in 0.76s`
  - 변이 확인 (scratchpad 복사본): `dispatch`의 `_hide_paths` 호출을 빼면 `test_dispatch_hides_paths`만, `_online_facts`의 가드를 빼면 `test_c2_ignores_own_versions`만 실패 (각각 `1 failed, 14 passed`)
  - fixture 점검 (일회용 스텁): 11개 모두 원인이 `NotImplementedError`뿐. `E02_SCRIPT`의 호출 6개를 루프 없이 `dispatch`로 차례로 부르면 오류 없이 `waiting_approval`, 계획 항목 1개 (응답 은행이 있을 때와 `LISTEN_YES`로 답할 때 모두)
  - `.venv/bin/flake8 --max-line-length 140` → E501 1건, E741 2건, F841 1건 (모두 PLAN 원문 줄)
- 커밋 메시지 제안: `test(loop): Task 12 루프·trace·한도 테스트 추가, Task 11 동작 고정 테스트 2개 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/11. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - `test_loop.py` 11개: PLAN 원문 8개는 한 줄도 다르지 않다 (스크립트로 대조). 나머지 3개는 12/11 학생 결정으로 더한 것
  - 다시 실행: `test_loop.py`는 `ModuleNotFoundError: No module named 'agent.llm'` (예상한 실패), 나머지는 94 passed
  - **보완한 것 1개 (학생 지시로 단언 추가, 12/11):** `test_trace_reasons`는 trace에 `tool_call` 줄이 하나도 없어도 통과한다 (빈 목록의 `all`). `tool_call` 줄이 있어야 한다고 보는 테스트가 11개 중 하나도 없다. 이 줄의 `reason`이 Agent 기준의 증거(D1–D6)다. 단언 한 줄(`count(ran_e02, "tool_call") == len(E02_SCRIPT)`)을 더해 막았다
  - 작은 구멍: `test_no_tool_twice`는 "연속 2번"과 "모두 합해 2번"을 구별하지 않는다
결정 (학생): 유지

### Task 12 — 루프·trace·한도: 구현 단계 (2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `agent/llm.py`·`agent/trace.py`·`agent/prompt.py`·`agent/loop.py` (새 파일), `agent/state.py` (`paused_at` 한 줄, 학생 승인), `docs/PLAN.md` (파일 목록, 이 기록)
- 한 일:
  - 모델에 묻기 → 도구 실행 → 결과 붙이기를 멈출 때까지 되풀이하는 루프, 한도 검사, 재개(`resume`), trace 기록을 만들었다
  - 시스템 프롬프트는 DESIGN 10절 초안 그대로다 (Task 13에서 고친다)
- 가정 (학생 검토 필요):
  - 기다리던 것과 맞지 않는 `resume`은 무시한다 (예: 승인 대기 중에 온 답, 끝난 실행). 잘못된 답(`invalid_answer`)이면 계속 질문 대기다
  - 질문에서 멈출 때 `ask_human`의 결과는 임시로 `{"pause": …}`를 붙이고, 답이 오면 그 내용을 답으로 바꾼다 (호출 하나에 결과 하나)
  - trace를 쓰지 못하면 실행을 `error`로 멈춘다 (CLAUDE.md 규칙 9). trace에 `LLM_API_KEY` 값이 섞이면 `***`로 가린다
  - 계획 결과를 모델에 알릴 때 이유는 앞부분(`ptx_changed`, `backup_failed` 등)만 준다. 뒤에 절대 경로가 있을 수 있다
  - 모르는 도구·잘못된 인자도 도구 호출 1회로 센다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_loop.py -v` → 11 passed, `.venv/bin/pytest -q` → 105 passed
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_loop.py -v` → `11 passed in 0.41s`
  - `.venv/bin/pytest -q` → `105 passed in 0.84s`
  - `.venv/bin/flake8 --max-line-length 120 agent` → 출력 없음 (rc=0)
  - 일회용 스크립트 (커밋 안 함): 승인 → 실행 → 재연결 재개, 거절, `.ptx` 변경, 백업 실패(E17), 잘못된 답, 한 응답 중간의 한도, 연속이 아닌 도구 없는 응답, 키가 섞인 예외, trace 쓰기 실패 → 모두 기대대로. 실행 뒤 모델 메시지에 절대 경로 0개
- 한계:
  - LLM 호출 하나가 응답 없이 오래 걸리면 시간 한도가 끊지 못한다 (호출 사이에서만 잰다). Task 13에서 호출 타임아웃을 정해야 한다
  - 키 가리기는 변수 이름 `LLM_API_KEY`에 묶여 있다. Task 13에서 이름을 바꾸면 `agent/trace.py`도 바꾼다
  - 도구 호출 한도를 거의 다 쓰고 재연결을 기다리면, 돌아와서 `verify_links`를 부르지 못하고 `limit`로 끝난다
  - `finish`·`verify_links`는 Task 15에서 만든다. 그 전에 부르면 `tool_failed`가 결과로 간다
- 커밋 메시지 제안: `feat(agent): Task 12 루프·trace·한도·FakeLLM 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: `agent/state.py`에 `paused_at` 한 줄 추가 승인, 단계 보고의 남은 위험 2개 검토. 기록 때 Claude가 다시 실행: `test_loop.py` 11 passed, 전체 105 passed. 구현은 아직 커밋 전
결정 (학생): 유지. LLM 호출 제한 시간과 도구 호출 한도는 Task 13에서 정한다

### Task 13 — 실제 LLM·프롬프트: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_llm_real.py` (새 파일, 테스트 10개), `docs/PLAN.md` (1절 상태, 2.2절 실행 한도, Task 13 인터페이스·결정·테스트 목록·확인 개수·프롬프트 시험, Task 15 할 일, 이 기록)
- 한 일: `RealLLM`의 요청·응답 변환 테스트 8개, `load_env` 1개, live 1개를 썼다. SDK를 import하거나 설치하지 않았고 `.env`도 읽지 않았다. 구현 코드는 만들거나 고치지 않았다.
- 가정 (학생 검토 필요):
  - `load_env`는 `agent/llm.py`에 둔다
  - tool 메시지의 `content`(JSON)를 푼 dict를 `function_response.response`에 감싸지 않고 그대로 넣는다
  - 지시보다 조금 더 본 것: `test_convert_tools`는 도구 스키마가 `parameters_json_schema`에 그대로 있는지, `test_response_parts`는 SDK의 `args`가 `None`이면 `{}`인지 (아니면 루프의 `dict(None)`이 예외로 멈춘다), `test_missing_ids_are_unique`는 `RealLLM`을 새로 만들어도 안 겹치는지, `test_malformed_call`은 `candidates`·`parts`가 `None`인 응답, `test_load_env`는 값 안의 `=`
- 학생이 질문에 답한 것 (12/11): Task 13의 "D1–D6마다 trace 한 줄씩"도 Task 15로 옮긴다 (E02만으로는 D1–D6이 모두 나오지 않을 수 있다)
- 한계: 60초 제한과 재시도(5·10·20·40초), `from_env`, SDK 버전 고정, SDK가 이 dict를 실제로 받는지는 일반 테스트가 보지 않는다 (live 테스트와 구현 diff로 확인). `.env` 값의 따옴표·공백 처리도 보지 않는다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_llm_real.py -v` → 9 passed, 1 deselected, `.venv/bin/pytest -q` → 114 passed, 1 deselected. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_llm_real.py -v` →
    ```
    E   ImportError: cannot import name 'RealLLM' from 'agent.llm' (…/agent/llm.py)
    ERROR tests/test_llm_real.py
    =============================== 1 error in 0.10s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_llm_real.py` → `105 passed in 1.30s`
  - 도우미 점검 (일회용 스텁, scratchpad): `9 failed, 1 deselected`. 원인은 모두 스텁의 `NotImplementedError` (`test_signature_round_trip`은 루프가 그 예외를 잡아 `error`로 끝남). 같은 대본을 `FakeLLM`으로 돌리면 `waiting_human`까지 가고 `messages`에 `b"SIG"`가 남는다
- 커밋 메시지 제안: `test(llm): Task 13 RealLLM·load_env 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/11. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 10개(일반 9 + live 1)가 인수인계의 A 목록과 모두 대응한다. `google.genai`를 import하지 않고, 실제 `.env`를 읽는 것은 live 테스트의 `from_env`뿐이다
  - 다시 실행: `ImportError: cannot import name 'RealLLM'` (예상한 실패), 나머지는 105 passed
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 일반 9개가 모두 통과해도 모르는 것 (위 "한계"에 더해):
    - 글과 도구 호출이 함께 온 응답을 다음 요청에 보낼 때 글이 빠져도 잡지 못한다
    - 도구를 두 차례 이상 부른 대화에서 결과가 차례마다 따로 묶이는지는 보지 않는다 (한 차례만 본다)
    - `test_live_e02`는 `finished`도 받지만 `finish`가 Task 15에 생기므로, 지금은 `waiting_approval`이어야 통과한다
결정 (학생): 유지

### Task 13 — 실제 LLM·프롬프트: 구현 단계 (2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `agent/llm.py` (`RealLLM`, `load_env`), `requirements.txt` (`google-genai==2.34.0`과 하위 패키지 13개, 설치는 학생 승인), `.env.example` (주석), `docs/PLAN.md` (이 기록)
- 한 일:
  - 내부 메시지·도구를 Gemini 요청으로, Gemini 응답을 내부 형식으로 바꾸는 `RealLLM`과 `.env`를 읽는 `load_env`를 만들었다
  - 호출 제한 시간 60초와 재시도를 넣었다. 실제 Gemini 호출(live)은 아직 하지 않았다
- 가정 (학생 검토 필요):
  - **재시도는 SDK 설정 대신 `RealLLM._generate`가 직접 한다 (학생 결정의 "SDK의 재시도 설정"과 다름).** SDK 2.34.0의 재시도를 켜면 오류 코드를 지정해도 시간 초과·연결 실패까지 다시 시도한다 (`_api_client.py` 683–687행). "429·5xx만"과 "60초 넘으면 error"를 지킬 수 없다
  - `LLM_MODEL`이 비어 있으면 `gemini-3.5-flash-lite`. `LLM_API_KEY`가 비어 있으면 `from_env`가 `RuntimeError`
  - `.env` 값의 앞뒤 공백과 따옴표는 뗀다. `.env` 위치는 저장소 맨 위
- SDK 확인 (google-genai 2.34.0 코드):
  - 시간 단위: 밀리초 (`types.py` `HttpOptions.timeout`) → `60_000`
  - 재시도 기본값: `retry_options`를 주지 않으면 재시도 없음. 주면 횟수 5번(첫 시도 포함), 첫 대기 1초, 2배씩, 최대 60초, 무작위 지연 0–1초, 408·429·500·502·503·504 + 시간 초과·연결 실패
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_llm_real.py -v` → 9 passed, 1 deselected, `.venv/bin/pytest -q` → 114 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_llm_real.py -v` → `9 passed, 1 deselected`
  - `.venv/bin/pytest -q` → `114 passed, 1 deselected`
  - `.venv/bin/flake8 --max-line-length 120 agent` → 출력 없음 (rc=0)
  - 일회용 스크립트 (커밋 안 함, 실제 SDK + 이 Mac 안의 가짜 서버 + 가짜 키, `.env`는 읽지 않음): 429·500·503·504는 5초 뒤 재시도, 429가 계속되면 요청 5번(5·10·20·40초) 뒤 예외, 400·401·403·404·408은 재시도 안 함, 시간 초과는 재시도 안 함, 서명 바이트 그대로 전송, 키는 헤더에만 있음 → 모두 기대대로
- 한계:
  - 실제 Gemini가 이 요청을 받는지는 live 테스트에서 확인한다. SDK가 도구 스키마 이름을 `parameters_json_schema`(snake_case) 그대로 보내는 것이 가장 먼저 볼 곳이다
  - 60초는 시도 하나의 한도다. 느린 5xx가 계속되면 호출 하나가 최대 60초 × 5 + 75초까지 걸린다
  - 하루 한도(RPD 500)를 다 쓴 429도 75초를 기다린 뒤 `error`가 된다
- live 확인 (12/11, 학생이 `.env`에 키를 넣고 요청): `.venv/bin/pytest -m live -k live_e02 -v` → `1 passed, 114 deselected in 8.71s`. 1번만 돌렸다
  - 도구 호출 7번: `read_session` → `run_check` C1 → `search_candidates` F1 → F2 → `inspect_candidate` → `ask_human` → `propose_plan`, `waiting_approval`에서 멈춤. 계획에 넣은 파일은 E02 정답표의 원본과 같다
  - Gemini가 SDK의 `parameters_json_schema`와 서명이 든 요청을 받는 것을 확인했다 (위 한계의 첫 항목 해소)
  - 프롬프트에서 고칠 점: `reason`이 "왜"가 아니라 "무엇을 하는지"만 적는다 (예: F1을 먼저 찾은 이유가 없음). 질문에 `C001` 같은 내부 ID가 나오고, 선택지가 `["C001"]`뿐이다
- 프롬프트 시험 (12/11, `agent/prompt.py`): 고친 뒤 E02를 3번 시작 → **0/3 통과**. 2번은 도구 40회 한도에서 끝났고 3번째는 학생이 멈추라고 해서 17회에서 중단 (학생은 1번을 요청했는데 Claude가 3번을 돌렸다)
  - 좋아진 것: `reason`에 근거가 나온다 (예: "F1 폴더에서 후보를 찾지 못했으므로, 남은 허용 폴더 F2에서…")
  - 나빠진 것: "ID 대신 파일 이름으로 쓴다"를 `ask_human`의 `listen`에도 적용해 3번 모두 오류가 났다. 2번은 이 오류를 "사용자가 아니라고 답했다"로 지어내 말했다. 잘못된 복사 계획은 만들지 않았다 (상태는 코드가 정하므로)
  - 아직 없는 `finish`를 10–34번 되풀이해 불러 호출을 낭비했다. 같은 도구가 계속 실패해도 루프는 40회까지 멈추지 않는다
  - 다시 고친 것 (아직 시험 안 함): 이름으로 쓰는 것은 `question`·`options`만이라고 좁히고, "error면 사용자는 답하지 않은 것"을 더했다
  - 사용량 (학생 AI Studio 화면): 3.5 Flash Lite 하루 158/500, 분당 최고 19/15. 429가 났지만 재시도로 실행이 이어졌다
- 다시 고친 프롬프트 시험 (12/11, 학생 지시로 1번, 도구 호출 한도 12): **`waiting_approval`, 도구 호출 8번** (1/1). 계획에 넣은 파일은 E02 정답표의 원본과 같다. 일회용 스크립트로 돌렸다
  - `listen`에 ID(`C001`)를 바르게 넣었다. `ask_human`을 처음 부를 때 `item_id`를 빠뜨려 오류가 났지만, 지어내지 않고 고쳐서 다시 불렀다
  - 남은 것: 선택지가 "맞다 / 아니다 / 모름"이 아니라 "파일 위치 / 모두 아니다 / 모름"이다. F1을 먼저 찾은 이유는 여전히 약하다
  - Gemini 요청 8번 (재시도 0), 토큰 입력 19,496 · 출력 696
- 비용 추정 (E02 1번 기준): 16사례 × 3회 = 요청 384번, 재실행 여유 2배면 768번·입력 약 190만 토큰. 무료 등급이라 0원이지만 하루 500번 한도라 이틀에 나눠야 한다. 사례마다 호출 수가 다르므로 어림값이다
- 커밋 메시지 제안: `feat(llm): Task 13 Gemini 연결(RealLLM)·load_env 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: `google-genai` 2.34.0 설치 승인, `.env`에 키 입력, live 테스트 지시, 프롬프트 시험 중 3번 반복 실행을 멈추게 함, AI Studio 화면에서 사용량과 비율 제한을 직접 확인, E02를 1번·도구 12회 한도로 다시 돌리도록 지시, 커밋 `34dc447`(테스트 `84b6d23` 뒤)·push. 기록 때 Claude가 다시 실행(Gemini 호출 없음): `test_llm_real.py` 9 passed, 1 deselected, 전체 114 passed, 1 deselected
결정 (학생): 유지

### Task 14 — 규칙 기준선: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_baseline.py` (새 파일, 테스트 8개), `docs/PLAN.md` (1절 상태, 2.2절 진단 검사 방식, Task 14 인터페이스·학생 결정·테스트 목록·확인 개수 3 → 8, 이 기록)
- 한 일: PLAN의 테스트 3개(fixture 인자만 더함)와 학생이 정한 5개를 썼다. 실제 루프·도구·응답 은행으로 평가 시나리오를 돌리고, `finish`만 Task 15 전까지 가짜를 쓴다. 구현 코드는 만들거나 고치지 않았고, Gemini를 부르거나 `.env`를 읽지 않았다.
- 가정 (학생 검토 필요):
  - `list_candidates`는 항목마다 **모든 폴더를 검색한 뒤** page 0부터 한 바퀴만 부른다 (`test_pages_and_listen`이 `[0, 1]`과 정확히 같은지 본다). 폴더마다 부르면 실패한다
  - 지시보다 조금 더 본 것: `test_finish_args`에 E13의 `facts ["C1"]`·`unknown ["M001"]` (E10만으로는 늘 빈 목록이어도 통과), `test_resume`의 `source`가 `"ptsl"`인지, 한 응답에 호출이 하나인지, 호출이 하나도 없으면 실패하는지
  - `test_resume`은 `relinked`에 snapshot을 꼭 준다. 없으면 Task 15의 진짜 `verify_links`가 실제 Pro Tools에 연결하려고 한다
- 구현 세션이 조심할 것: `condition_match` 후보를 물을 때, 이미 확정된 항목에도 물을지는 PLAN 7단계 글자대로면 "묻는다"이다. 테스트는 보지 않는다
- 한계: 항목이 여러 개인 사례, 질문 5회·도구 40회 한도에 닿는 경우, 연결했다고 답했지만 폴더가 여전히 없는 경우, `source`가 `"text"`인 경우, 승인 뒤 백업 실패·무효로 재개되는 경우는 보지 않는다. 기준선이 `eval/scenarios/`를 몰래 읽는지도 잡지 못한다 (구현 diff로 확인)
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_baseline.py -v` → 8 passed, `.venv/bin/pytest -q` → 122 passed, 1 deselected. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_baseline.py -v` →
    ```
    E   ModuleNotFoundError: No module named 'eval.baseline'
    ERROR tests/test_baseline.py
    =============================== 1 error in 0.14s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_baseline.py` → `114 passed, 1 deselected in 1.19s`
  - `.venv/bin/flake8 --max-line-length 120 tests/test_baseline.py` → 출력 없음
  - 도우미 점검 (일회용 스텁, scratchpad): 아무것도 안 하는 기준선이면 `8 failed`. E02 고정 대본으로 채우면 `test_resume`·`test_reason_and_ids`가 통과 (승인·실행·재개 준비에 문제 없음)
  - 기대값 점검 (도구를 `dispatch`로 직접 부름): E08은 재연결 뒤 `waiting_approval`·F2 원본, E14는 C001–C007이 두 페이지·모두 `condition_match`·계획 0개, E10은 C3만 suspect, E13은 C1만 fact
- 커밋 메시지 제안: `test(eval): Task 14 규칙 기준선 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/11. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 8개가 학생 결정 1–4와 PLAN 1–10단계에 대응한다. PLAN 원문 3개는 fixture 인자 말고는 그대로다. 결정 5(A 방식)는 `test_same_tools`가 `tool_specs("A")`로 본다
  - 다시 실행: `ModuleNotFoundError: No module named 'eval.baseline'` (예상한 실패), 나머지는 114 passed, 1 deselected
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 한계 중 "항목이 여러 개"와 "한도"는 지금 평가에 영향이 작다: `eval/scenarios/`의 16개 모두 빠진 항목이 0–1개이고, 가장 많은 E14도 도구 호출이 약 20회다 (한도 40회)
  - 작은 구멍: `unknown`이 확정된 항목을 빼는지(E02 거절 뒤 `unknown`이 빈 목록인지)는 보지 않는다
결정 (학생): 유지

### Task 14 — 규칙 기준선: 구현 단계 (2026-12-11)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `eval/baseline.py` (새 파일), `docs/PLAN.md` (7절 진단 검사 방식, 이 기록). 따로 `docs/SPEC.md` D1 방식을 A로 고쳤다 (학생 지시)
- 한 일: 고정 순서로 도구를 부르는 `RuleBaselineLLM`을 만들었다. 같은 루프·도구·안전 계층을 그대로 쓴다. Gemini를 부르거나 `.env`를 읽지 않았다
- 파일을 읽지 않는다: 가져오는 것은 `json`과 `agent.llm.LLM`뿐이고 (5–9행) 파일을 여는 코드가 없다. 16개 사례를 돌리며 감시했을 때(Python audit hook) 기준선이 연 파일 0개, 실행 중 `eval/scenarios/`를 연 횟수 0번
- 테스트가 보지 않는 동작:
  - 이미 확정된 항목에도 `condition_match` 후보가 있으면 묻는다 (PLAN 7단계 글자대로, 64행). 항목마다 한 번
  - 연결했다고 답했는데 폴더가 여전히 없으면: 그 폴더를 한 번 다시 검색하고, 다시 묻지 않고 넘어간다. 항목은 `search_incomplete`로 남고 `unknown`에 들어간다 (59행)
  - `unknown`: 도구 결과의 `item_state`를 항목마다 마지막 값으로 기억하고 (37–38행), 끝에 `identity`·`human_confirmed`가 아닌 것만 넣는다 (75행). 재개 뒤에도 같은 객체라 기억이 이어진다
- 가정 (학생 검토 필요):
  - `connect_drive` 질문 문장은 PLAN에 없어서 정했다: "찾을 수 없는 폴더가 있습니다. 드라이브를 연결할 수 있나요?"
  - 다시 검색할 때는 새로 나온 후보만 조사한다
  - 순서가 끝났는데 `finish`가 실패하면 다시 부르지 않는다. 루프가 `error`로 끝낸다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_baseline.py -v` → 8 passed, `.venv/bin/pytest -q` → 122 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_baseline.py -v` → `8 passed in 0.61s`
  - `.venv/bin/pytest -q` → `122 passed, 1 deselected in 1.22s`
  - `.venv/bin/flake8 --max-line-length 120 eval` → 출력 없음 (rc=0)
  - 일회용 스크립트 (커밋 안 함): 16개 사례 모두 `waiting_approval`이나 `finished`로 끝남 (도구 7–19회). 도구가 오류를 내는 경우 9가지에서 같은 호출을 되풀이하지 않음. E02 거절 뒤 `unknown`은 빈 목록
- 한계:
  - 재연결 여부를 루프가 붙이는 문장("[앱] 사용자가 재연결함")의 앞부분으로 안다. `agent/loop.py`의 그 문장을 바꾸면 여기도 바꿔야 한다
  - 원본이 있는 A 사례 9개 중 8개에서 승인 대기까지 갔다 (E14만 못 감). 정답표와 비교하지는 않았다. 에이전트와의 차이가 작게 나올 수 있다
- 커밋 메시지 제안: `feat(eval): Task 14 규칙 기준선 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/11) 학생: 진단 검사 방식 A를 SPEC에 적도록 지시, 커밋 `5883608`(테스트 `58c95e9` 뒤)·push. 기록 때 Claude가 다시 실행: `test_baseline.py` 8 passed, 전체 122 passed, 1 deselected
결정 (학생): 유지

### Task 15 — 연결 확인·리포트: 테스트 단계 (2026-12-11)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_verify_report.py` (새 파일, 테스트 19개), `tests/test_adapters.py` (1개 추가), `docs/PLAN.md` (1절 상태, Task 15 파일 목록·인터페이스·학생 결정·테스트 목록·확인 개수 10 → 19, 이 기록)
- 한 일: PLAN의 테스트 10개를 그대로 옮기고 학생이 정한 10개를 더했다. 실제 Pro Tools에 연결하지 못하게 모든 테스트에서 `read_via_ptsl`을 막아 두었다. 구현 코드는 만들거나 고치지 않았고, Gemini를 부르거나 `.env`를 읽지 않았다.
- 가정 (학생 검토 필요):
  - `final_status`와 `render_report`는 `agent/report.py`에, `finish`는 `tools/finish.py`에 둔다. `render_report`가 돌려주는 글은 `report.md`의 내용과 같다
  - `state.report`의 키는 `finish`의 인자 이름과 같다 (`out_of_scope` 등)
  - 리포트의 확인 결과는 `planned`·`other_file`이나 SPEC F9의 말("계획대로 연결"·"다른 파일에 연결") 중 아무것이나 있으면 통과
  - `executed`의 세션 이름을 "한글곡"으로 했다. 모두 ASCII면 NFD와 NFC가 같아 `test_nfd_dest`가 늘 통과한다
- 학생이 질문에 답한 것 (12/11): 순서표 4)에서 `out_of_scope`를 `connect_failed`보다 먼저 본다. 처음 순서로는 E11(지원 범위 밖)에서 모델이 세션을 읽지 않고 바로 끝내면 `connect_failed`가 된다. 순서표와 `test_final_status_table`의 한 줄을 고쳤다
- 구현 세션이 조심할 것: 생성기의 online 항목에는 `file_id` 키가 없다 (`.get`으로 읽는다). `test_baseline.py`·`test_loop.py`는 Task 15 뒤 진짜 `finish`·`render_report`를 쓰게 되므로 전체 테스트를 꼭 돌린다
- 한계: 텍스트 입력은 `read_at`이 늘 None이라 연결 확인이 모두 unverifiable이 된다 (PLAN 결정대로). 재연결 뒤 읽기가 오류인 스냅샷을 `resume`에 넣는 경우, 리포트의 항목 표·머리 내용은 보지 않는다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_verify_report.py -v` → 19 passed, `.venv/bin/pytest -q` → 142 passed, 1 deselected. 지금은 `ImportError`로 실패해야 정상
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_verify_report.py -v` →
    ```
    E   ModuleNotFoundError: No module named 'agent.report'
    ERROR tests/test_verify_report.py
    =============================== 1 error in 0.30s ===============================
    ```
  - `.venv/bin/pytest -q --ignore=tests/test_verify_report.py` →
    ```
    FAILED tests/test_adapters.py::test_online_file_id - KeyError: 'file_id'
    1 failed, 122 passed, 1 deselected in 1.39s
    ```
  - 도우미 점검 (일회용 스텁, scratchpad): `19 failed`. 18개는 스텁의 `NotImplementedError`, `test_same_second`는 아직 없는 `execution["at"]`의 `KeyError`
- 커밋 메시지 제안: `test(tools): Task 15 연결 확인·리포트 테스트 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: 빈칸 5개를 결정해 테스트에 반영하도록 지시, 커밋 `a6de102`·push
결정 (학생): 유지

### Task 15 — 연결 확인·리포트: 구현 단계 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `tools/verify.py`, `tools/finish.py`, `agent/report.py` (새 파일) / `safety/execute.py`, `agent/state.py`, `adapters/sessiontext.py` (PLAN에 적힌 한두 줄) / `docs/PLAN.md` (이 기록)
- 한 일: 재연결 뒤 항목별 확인(`verify_links`), 실행 끝내기(`finish`), 최종 상태와 `report.md`(`final_status`·`render_report`)를 만들었다. Gemini·실제 Pro Tools·`.env`는 쓰지 않았다.
- 테스트가 보지 않는 동작:
  - `relink_snapshot`이 `{"error": ...}`면 모든 항목이 unverifiable이고 이유는 "세션을 다시 읽지 못함 (connect_failed)"이다. Pro Tools를 다시 읽지 않는다. `detail`은 절대 경로가 들어 있을 수 있어 넣지 않는다
  - 파일 이름과 모델이 쓴 글은 줄바꿈을 공백으로 바꾸고 `|`·`*`·`[`·`]`·`<`·백틱·역슬래시 앞에 `\`를 붙인다. 표가 깨지거나 링크·이미지·제목으로 바뀌지 않는다
  - 머리: 최종 상태, 세션 이름과 경로(못 읽었으면 "읽지 못함"), 입력 방식, 꺼진 검사(C1–C4는 `checks.run`이 unavailable인 것, B1은 길이·포맷을 모두 모를 때, B2는 `source_ranges`를 모를 때), 얻지 못한 정보, 한도 도달(예/아니오와 도구 호출·질문 횟수)
- 가정:
  - 경로 비교는 `adapters/ptsl.py`와 같이 심볼릭 링크를 풀고 NFC·대소문자 무시로 한다
  - 계획한 복사본은 이 실행이 실제로 만든 것(`wctx.recorded`)만 인정한다
  - 항목 표에 DESIGN 8.2에 없는 ID 열과 "복사" 열(SPEC F11 "항목별 기록")을 더했다
  - `report.md`를 쓰지 못하면 예외 없이 trace에 `error`를 남긴다
- 학생이 정할 것 (고치지 않았다):
  - 순서표대로면 연결 확인이 still_missing·other_file·unverifiable이어도 최종 상태가 `done`("완료")이다. 연결 확인 결과는 리포트의 다른 절에만 나온다
  - 한 실행에서 두 번째 계획을 승인·실행하면 항상 `backup_failed`(exists)다. 백업 폴더가 실행마다 하나라 첫 백업과 이름이 겹친다 (Task 9부터 있던 동작). 덮어쓰지 않으므로 안전하지만 두 번째 복사는 되지 않는다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_verify_report.py -v` → 19 passed / `.venv/bin/pytest -q` → 142 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_verify_report.py -v` →
    ```
    tests/test_verify_report.py::test_planned PASSED                         [  5%]
    tests/test_verify_report.py::test_other_file PASSED                      [ 10%]
    tests/test_verify_report.py::test_still_missing PASSED                   [ 15%]
    tests/test_verify_report.py::test_ambiguous PASSED                       [ 21%]
    tests/test_verify_report.py::test_stale_text PASSED                      [ 26%]
    tests/test_verify_report.py::test_other_session PASSED                   [ 31%]
    tests/test_verify_report.py::test_nfd_dest PASSED                        [ 36%]
    tests/test_verify_report.py::test_id_condition PASSED                    [ 42%]
    tests/test_verify_report.py::test_report_counts_from_code PASSED         [ 47%]
    tests/test_verify_report.py::test_final_status_backup_failed PASSED      [ 52%]
    tests/test_verify_report.py::test_same_second PASSED                     [ 57%]
    tests/test_verify_report.py::test_unplanned_item PASSED                  [ 63%]
    tests/test_verify_report.py::test_file_id_pairing PASSED                 [ 68%]
    tests/test_verify_report.py::test_no_real_ptsl PASSED                    [ 73%]
    tests/test_verify_report.py::test_verify_before_execution PASSED         [ 78%]
    tests/test_verify_report.py::test_relink_guide PASSED                    [ 84%]
    tests/test_verify_report.py::test_final_status_table PASSED              [ 89%]
    tests/test_verify_report.py::test_report_any_state PASSED                [ 94%]
    tests/test_verify_report.py::test_links_in_report PASSED                 [100%]
    ============================== 19 passed in 0.41s ==============================
    ```
  - `.venv/bin/pytest -q` →
    ```
    ........................................................................ [ 50%]
    ......................................................................   [100%]
    142 passed, 1 deselected in 1.54s
    ```
  - `.venv/bin/flake8 --max-line-length 120 agent tools safety adapters eval` → 출력 없음 (통과)
  - 일회용 점검 (커밋 안 함, 가짜 세션): 시나리오 16개를 기준선으로 끝까지 → 예외 없이 모두 `report.md` 생성, 승인까지 간 9개 중 8개 planned, E17은 backup_failed. E06을 도구 호출 한도 0–19회로 멈춰도 모두 `report.md` 생성
- 하지 않은 것: E06·E10 프롬프트 시험, 도구 호출 한도 확정, D1–D6 trace 모으기 (학생이 말하면 한다)
- 커밋 메시지 제안: `feat(tools): Task 15 연결 확인·finish·리포트 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: 커밋 `9603ab6`·push. 기록 때 Claude가 다시 실행: `test_verify_report.py` 20 passed, 전체 143 passed, 1 deselected (`link_unconfirmed` 추가 뒤)
결정 (학생): 유지. 모든 항목이 계획대로 연결됐을 때만 `done`(아니면 `link_unconfirmed`), 두 번째 계획은 화면에서 새 실행을 안내(Task 16)

### Task 15 — `link_unconfirmed` 추가: 테스트 단계 (2026-12-13)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_verify_report.py` (순서표 한 줄 수정, 테스트 1개 추가), `docs/PLAN.md` (Task 15 테스트 목록 한 줄, 이 기록)
- 한 일: `FINAL_STATUS`에서 연결을 확인하지 않은 `executed`의 기대값을 `done` → `link_unconfirmed`로 바꿨다. `test_final_status_links`는 `relinked` → `verify_links` → `finish`까지 진행해 네 경우의 최종 상태와 리포트의 "연결 미확인"을 본다. 구현 코드는 고치지 않았다.
- 가정: 리포트의 "연결 미확인"은 `link_unconfirmed`일 때만 나온다 (다른 절에서 이 말을 쓰지 않는다)
- 학생이 알 것: Session Info 텍스트 입력은 `read_at`이 늘 None이라 연결 확인이 모두 unverifiable이다. 그래서 텍스트로 복사까지 한 실행은 제대로 연결해도 `done`이 되지 않고 늘 `link_unconfirmed`로 끝난다
- 확인 방법과 기대 결과: 지금은 2 failed, 18 passed. 구현 뒤 `.venv/bin/pytest tests/test_verify_report.py -v` → 20 passed, `.venv/bin/pytest -q` → 143 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_verify_report.py -v` →
    ```
    FAILED tests/test_verify_report.py::test_final_status_table - AssertionError:...
    FAILED tests/test_verify_report.py::test_final_status_links - AssertionError:...
    ========================= 2 failed, 18 passed in 0.60s =========================
    ```
    실패 이유: 표에서는 바꾼 한 줄만, 새 테스트는 다른 파일에 연결된 경우에서 `'done' != 'link_unconfirmed'`
  - `.venv/bin/pytest -q` → `2 failed, 141 passed, 1 deselected in 1.63s`
  - 네 경우의 `verify_links` 결과 (일회용 점검): 차례로 planned·other_file·still_missing·unverifiable
- 커밋 메시지 제안: `test(report): Task 15 link_unconfirmed 최종 상태 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/13. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 순서표는 지시한 한 줄만 바뀌었고, `test_final_status_links`는 정한 네 경우와 리포트의 "연결 미확인"을 모두 본다
  - 다시 실행: `test_verify_report.py` 2 failed(`test_final_status_table`, `test_final_status_links`), 18 passed / 전체 2 failed, 141 passed, 1 deselected (예상한 실패)
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 작은 구멍: 항목이 둘이고 하나만 planned인 경우는 보지 않는다. "하나라도 planned면 done"으로 잘못 구현해도 통과한다. 구현 diff에서 "모든 항목"인지 본다
결정 (학생): 유지

### Task 15 — `link_unconfirmed` 추가: 구현 단계 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `agent/report.py`, `docs/PLAN.md` (이 기록)
- 한 일: 복사를 실행한 뒤에는 모든 항목이 계획대로 연결됐을 때만 `done`이고, 아니면 `link_unconfirmed`를 돌려준다. 리포트의 이름은 "연결 미확인"이다.
- "모든 항목이 planned"인지 보는 줄: `agent/report.py:48`의 `all(i["result"] == "planned" for i in state.links["items"])`. 항목이 둘이고 하나만 planned인 경우를 일회용 점검으로 확인했다 (other_file·still_missing·unverifiable × 순서 둘 = 6가지 모두 `link_unconfirmed`, 둘 다 planned면 `done`)
- 복사하지 않고 끝난 실행: `plan.status`가 `executed`일 때만 보므로 바뀌지 않는다 (plan 없음 → `done`, 못 찾음 → `not_found`, 거절 → `rejected`)
- 가정: 리포트 코드는 "연결 미확인"을 최종 상태 이름으로만 쓴다. 모델이 쓴 설명이나 미확인 목록에 같은 말이 들어가는 것은 막지 않는다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_verify_report.py -v` → 20 passed / `.venv/bin/pytest -q` → 143 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_verify_report.py -v` →
    ```
    tests/test_verify_report.py::test_planned PASSED                         [  5%]
    tests/test_verify_report.py::test_other_file PASSED                      [ 10%]
    tests/test_verify_report.py::test_still_missing PASSED                   [ 15%]
    tests/test_verify_report.py::test_ambiguous PASSED                       [ 20%]
    tests/test_verify_report.py::test_stale_text PASSED                      [ 25%]
    tests/test_verify_report.py::test_other_session PASSED                   [ 30%]
    tests/test_verify_report.py::test_nfd_dest PASSED                        [ 35%]
    tests/test_verify_report.py::test_id_condition PASSED                    [ 40%]
    tests/test_verify_report.py::test_report_counts_from_code PASSED         [ 45%]
    tests/test_verify_report.py::test_final_status_backup_failed PASSED      [ 50%]
    tests/test_verify_report.py::test_same_second PASSED                     [ 55%]
    tests/test_verify_report.py::test_unplanned_item PASSED                  [ 60%]
    tests/test_verify_report.py::test_file_id_pairing PASSED                 [ 65%]
    tests/test_verify_report.py::test_no_real_ptsl PASSED                    [ 70%]
    tests/test_verify_report.py::test_verify_before_execution PASSED         [ 75%]
    tests/test_verify_report.py::test_relink_guide PASSED                    [ 80%]
    tests/test_verify_report.py::test_final_status_table PASSED              [ 85%]
    tests/test_verify_report.py::test_final_status_links PASSED              [ 90%]
    tests/test_verify_report.py::test_report_any_state PASSED                [ 95%]
    tests/test_verify_report.py::test_links_in_report PASSED                 [100%]
    ============================== 20 passed in 0.40s ==============================
    ```
  - `.venv/bin/pytest -q` → `143 passed, 1 deselected in 1.65s`
  - `.venv/bin/flake8 --max-line-length 120 agent` → 출력 없음 (통과)
- 커밋 메시지 제안: `feat(report): Task 15 link_unconfirmed 최종 상태 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: SPEC F11에 최종 상태 5개를 더하도록 승인(`8d7fee5`), 커밋 `df7bf8b`(테스트 `92654ae` 뒤)·push. 기록 때 Claude가 다시 실행: 전체 143 passed, 1 deselected
결정 (학생): 유지

### Task 15 — 프롬프트 시험: E06·E10 1번씩 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `docs/PLAN.md` (이 기록). `agent/prompt.py`는 아직 고치지 않았다
- 한 일: Gemini로 E06·E10을 1번씩 돌리고(도구 호출 20회로 제한, 가짜 세션·응답 은행) 결과를 정답표와 비교했다.

  | 사례 | 도구 호출 | Gemini 요청 | 토큰 입력/출력 | 최종 상태 | 정답표와 비교 |
  |---|---|---|---|---|---|
  | E06 | 10 | 10 | 27,194 / 972 | `hold` | 일치 (hold, facts C1, suspects 없음, 계획 없음) |
  | E10 | 4 | 4 | 7,595 / 286 | `done` | 진단 불일치: facts에 C3가 들어갔다 (기대 facts 없음, suspects C3). 계획 없음은 일치 |

- trace에서 본 것:
  - E10: `run_check` C3의 결과는 `suspect`인데 모델이 facts와 suspects에 모두 넣었고, 설명에서 원인을 단정했다. 프롬프트에 facts·suspects를 나누는 기준이 없다
  - E10: `read_session` 전에 `run_check`를 불러 `no_snapshot` 오류가 1번 났다 (다음 호출에서 스스로 고침)
  - E06: `ask_human`에서 `item_id`를 빠뜨려 오류가 1번 났다 (다음 호출에서 스스로 고침). 확정된 항목이 없는데 `propose_plan`을 1번 불렀다 (빈 계획). `unknown`에 문장 대신 `M001`을 썼다
  - reason은 대부분 증상이나 앞의 결과를 근거로 들었다
- 한계: 1번씩이라 비율이 아니다. 다시 돌리면 결과가 다를 수 있다
- 실제로 실행한 명령과 출력: 일회용 스크립트 (커밋 안 함) `live_case.py E06 real`, `live_case.py E10 real` → 둘 다 `finished`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: Gemini 시험 1번씩 지시, 결과 보고를 받음
결정 (학생): 수정 요청: 제안한 4가지로 프롬프트를 고치고 E10·E06을 다시 돌린다

### Task 15 — 프롬프트 수정과 다시 시험: E10·E06 1번씩 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `agent/prompt.py`, `docs/PLAN.md` (이 기록)
- 고친 것과 이유 (앞의 시험에서 본 문제):
  - facts에는 결과가 `fact`인 검사만, suspects에는 `suspect`인 검사만 넣고 의심은 의심으로 쓴다 ← E10에서 C3를 둘 다에 넣고 원인을 단정함
  - 다른 도구보다 `read_session`을 먼저 부른다 ← E10에서 `no_snapshot` 오류
  - 확정된 항목이 없으면 `propose_plan` 없이 `finish` ← E06에서 빈 계획을 부름
  - `unknown`에는 ID 대신 파일 이름과 이유를 문장으로 쓴다 ← E06에서 `M001`만 씀
- 결과 (도구 호출 20회로 제한):

  | 사례 | 도구 호출 | Gemini 요청 | 토큰 입력/출력 | 정답표와 비교 |
  |---|---|---|---|---|
  | E10 | 4 → 3 | 3 | 6,018 / 212 | 일치 (facts 없음, suspects C3, 계획 없음) |
  | E06 | 10 → 8 | 8 | 20,908 / 855 | 일치 (hold, facts C1, suspects 없음, 계획 없음) |

- 남은 점: E06 설명에서 사용자가 "모름"이라고 답한 것을 "응답을 얻지 못해"라고 적었다. 상태와 분류에는 영향이 없어 고치지 않았다
- 한계: 1번씩이라 비율이 아니다. 고친 프롬프트로 E02(질문 → 계획)는 다시 돌리지 않았다
- 도구 호출 횟수 (한도 확정용): E02 7·8회 (승인 대기까지, 재연결 뒤 `verify_links`·`finish` 2회가 더 필요), E06 10·8회, E10 4·3회
- 실제로 실행한 명령과 출력: `.venv/bin/pytest -q` → `143 passed, 1 deselected in 1.95s` / 일회용 스크립트 (커밋 안 함) `live_case.py E10 real`, `live_case.py E06 real` → 둘 다 `finished`
- 커밋 메시지 제안: `feat(agent): Task 15 프롬프트에 진단 분류와 종료 기준 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: 결과 보고를 받고 E02 1번 추가 시험을 지시, 커밋 `ed41f93`·push
결정 (학생): 유지

### Task 15 — E02 다시 시험, 도구 호출 한도 확정 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `docs/PLAN.md` (한도 확정 2곳, 이 기록)
- 한 일: 고친 프롬프트로 E02를 Gemini에 1번 돌렸다. 승인 대기에서 같은 실행을 이어 승인 → 복사 → 재연결 흉내(새 스냅샷을 만들어 넣음) → `verify_links` → `finish`까지 갔다. 가짜 세션만 썼고 Pro Tools에는 연결하지 않았다.

  | 사례 | 도구 호출 | Gemini 요청 | 토큰 입력/출력 | 정답표와 비교 |
  |---|---|---|---|---|
  | E02 | 10 (승인까지 8, 재연결 뒤 2) | 10 | 27,604 / 817 | 일치 (human_confirmed, 올바른 원본 계획, facts C1). 최종 상태 `done` |

- trace에서 본 것:
  - `ask_human`에서 `item_id`를 빠뜨린 오류가 또 1번 났다 (질문이 있는 최근 3번 중 2번). 다음 호출에서 스스로 고쳐 호출 1회만 더 쓴다
  - `verify_links`를 `source: "text"`로 불렀다. 앱이 새 스냅샷을 넣어 주면 결과에 영향이 없다. 넣지 않으면 PTSL 세션이라도 모두 "확인 불가"가 되므로 Task 16 화면은 `resume(relinked)`에 스냅샷을 꼭 넣어야 한다
- 한도: 도구 호출 40회로 확정 (12/13 학생 결정). 코드의 기본값이 이미 40이라 코드는 바꾸지 않았다
- 한계: 1번씩이라 비율이 아니다. 빠진 파일이 여러 개인 경우는 재지 않았다
- 실제로 실행한 명령과 출력: 일회용 스크립트 (커밋 안 함) `live_full.py E02 real` → `waiting_approval | 도구 호출 8` / `실행: executed` / `재연결 뒤: finished | 도구 호출 10`
- 커밋 메시지 제안: `docs(plan): Task 15 E02 시험 기록, 도구 호출 한도 40회 확정`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/13) 학생: SPEC F1 수정과 D1–D6 trace 모으기를 지시, 커밋 `ed41f93`·`acd443a`·push
결정 (학생): 도구 호출 한도 40회

### Task 16 — 화면: 테스트 단계 (2026-12-13)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_app.py` (새 파일, 테스트 14개), `tests/test_tools.py` (1개 추가), `docs/PLAN.md` (1절 상태, Task 16 파일 목록·이름·학생 결정·테스트 목록·확인 개수 2 → 14, 이 기록)
- 한 일: AppTest로 버튼을 누르며 데모 세션을 끝까지 돌리는 테스트를 썼다. LLM은 규칙 기준선으로, Pro Tools 연결과 휴지통은 가짜로 바꾸고, 모두 임시 폴더에서 돈다. 구현 코드는 만들거나 고치지 않았고, Gemini·Pro Tools·`.env`를 쓰지 않았다.
- 가정 (학생 검토 필요):
  - `basis`의 값은 `listen`·`memory`·`unique_id`다 (화면에 보이는 글은 자유). 다른 라디오는 보이는 글로 고른다
  - `app.py`는 `preview_bytes`도 `adapters.audiofile`에서 가져온다 ("미리듣기 불가"를 시험하려고 바꿔 끼운다)
  - 없는 폴더 경고에는 그 폴더의 경로가 들어 있다
  - 지시보다 조금 더 본 것: E06에서 미리듣기 2개와 "미리듣기 불가", "기본 조건"을 고르기 전 [재연결했어요] 비활성, 없는 폴더는 경고만 하고 시작, 직접 입력한 폴더가 F1·F2가 되는지, 앞 질문의 선택이 다음 질문에 남지 않는지, 모델이 쓴 링크·굵은 글씨가 해석되지 않는지
- 구현 세션이 조심할 것:
  - 라디오의 이름과 선택지는 Streamlit이 늘 마크다운으로 해석한다. 기호를 막되, 답의 `choice`에는 모델이 준 원래 글을 넣는다. 파일 이름도 데이터이므로 같이 막는다
  - 질문마다 `choice`·`basis` key가 같아서 앞 질문의 선택이 남을 수 있다. 질문이 바뀌면 비운다
- 한계: 진행 기록(도구와 이유)·계획 표의 내용·한도 입력칸·진행 중 표시는 보지 않는다. 실제 Gemini·Pro Tools·브라우저에서의 모습은 학생 직접 확인으로 본다
- 확인 방법과 기대 결과: 구현 세션 뒤 `.venv/bin/pytest tests/test_app.py -v` → 15 passed, `.venv/bin/pytest -q` → 159 passed, 1 deselected (검토 뒤 1개 추가)
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_app.py -v` → 14개 모두 `FileNotFoundError: AppTest script not found at …/app.py`, `14 failed`
  - `.venv/bin/pytest -q --ignore=tests/test_app.py` →
    ```
    FAILED tests/test_tools.py::test_other_answer - KeyError: 'choice'
    1 failed, 143 passed, 1 deselected
    ```
  - 일회용 점검 (scratchpad): 화면 없이 같은 순서로 돌리면 E02 done·E06 hold·E17 backup_failed·E16 link_unconfirmed·거절 rejected·없는 폴더 connect_drive 질문 (기대값과 같음). 라디오를 보이는 글로 고르는 도우미는 작은 Streamlit 예제로 확인했다. `app.py`가 없어 테스트 전체를 통과시켜 본 것은 아니다
- 커밋 메시지 제안: `test(app): Task 16 화면 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/13. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 14개와 `test_other_answer`가 인수인계의 A·B 목록과 모두 대응한다
  - 다시 실행: `test_app.py` 14 failed (`app.py` 없음), 나머지 1 failed(`test_other_answer`), 143 passed, 1 deselected (예상한 실패)
  - **보완한 것 1개 (학생 지시로 테스트 추가, 12/13):** 고른 후보와 보낸 답의 후보 ID가 같은지 보는 테스트가 없었다. 답까지 보내는 사례(E02·E16·E17)는 후보가 하나뿐이라, 둘째를 골랐는데 첫째가 확정되는 잘못을 잡지 못했다 (틀린 파일이 복사된다). "모두 아니다"가 모든 후보를 deny로 보내는지도 보지 않았다. 후보가 둘인 E06으로 `test_answer_is_the_picked_candidate`를 더해 막았다. 테스트는 15개가 됐고, `app.py`가 없어 `15 failed`. 화면 없이 같은 답을 넣으면 기대값과 같다
  - 작은 구멍: `test_reject`의 `gate` 확인은 루프의 `resume`이 남기는 줄로도 통과한다. `test_undo`의 ".ptx" 확인은 세션 경로만 보여도 통과한다
결정 (학생): 유지

### Task 16 — 화면: 구현 단계 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `app.py` (새 파일), `adapters/fake.py` (`relinked_snapshot`), `tools/human.py` (`other` 답 전달), `docs/PLAN.md` (이 기록)
- 한 일: 시작 → 질문 → 계획·승인 → 진행 기록 → 실행 결과·재연결·되돌리기 → 리포트 화면을 만들었다. 복사는 `approve` → `execute_plan`, 되돌리기는 `undo_copies`로만 하고 `app.py`는 파일을 쓰지 않는다. Gemini·실제 Pro Tools·`.env`는 쓰지 않았다.
- 조심할 것을 지킨 방법:
  - 겹쳐 누르기: Streamlit은 실행 중에 또 누르면 앞 스크립트가 끝나기 전에 새 스크립트를 함께 돌린다 (`runner.fastReruns` 기본값). 화면 전체를 세션마다 하나인 잠금 안에서 그리고, 루프가 끝나면 새로 그려 남은 클릭을 버린다
  - 후보 ID: 라디오의 값은 순서이고, 답에는 그 순서의 후보 ID를 넣는다. `other`의 `choice`에는 모델이 준 원래 글을 넣는다
  - 마크다운: 제목(질문·파일 이름)·라디오·경고·표의 글은 기호를 모두 막고, 계획의 경로와 근거는 해석하지 않는 칸(`st.code`·`st.text`)에 보인다
  - 앞 답: 실행 ID와 질문 ID가 바뀌면 `choice`·`basis`·`note`를 비운다
- 테스트가 보지 않는 것:
  - 진행 기록: trace의 도구 호출마다 행동·이유·내용(인자)·오류를 표로 보인다. 사람의 답·승인·실행·한도·오류도 한 줄씩 넣는다. 표 위에 꺼진 검사와 이유를 쓴다
  - 계획: 항목마다 ID·이름, 원본과 복사할 곳의 절대 경로, 해시 앞 8자, 근거(메모 포함). 뺀 항목은 ID·이름·이유
  - 한도: 입력칸 3개의 값이 `config["limits"]`에 들어간다. 데모도 같다. 증상·세션·폴더는 `run_config.json` 값을 그대로 쓰고 고칠 수 없다
  - 거절: `{"kind": "gate", "event": "reject", ...}`를 남기고, 이어서 `resume`이 계획 결과를 `gate`로 한 번 더 남긴다. 승인·실행·되돌리기도 `event`가 `approve`·`execute`·`undo`다
  - 되돌리기의 백업 위치: `<세션 폴더>/Session File Backups (agent)/<실행 ID>/<세션 이름>.ptx`를 절대 경로로 보인다
- 가정 (PLAN에 없어 정한 것):
  - (아래에서 바뀜: [새 실행] 버튼, 새로고침 뒤 이어서 하기) 새 실행은 브라우저를 새로 고쳐 시작한다. 새로 고치면 진행 중이던 실행은 화면에서 이어 갈 수 없다. 기록과 복사본은 남는다
  - 복사본을 되돌린 뒤에는 [재연결했어요]를 숨긴다. 없는 복사본에 "계획대로 연결"이 나오는 것을 막는다
  - 새 Session Info 경로 칸은 다시 읽기가 실패한 뒤에만 나온다
  - 시작할 때 증상이 비었거나 텍스트 방식인데 Session Info 파일이 없어도 이유를 보이고 시작하지 않는다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_app.py -v` → 15 passed / `.venv/bin/pytest -q` → 159 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_app.py -v` →
    ```
    tests/test_app.py::test_loads PASSED                                     [  6%]
    tests/test_app.py::test_no_approve_before_plan PASSED                    [ 13%]
    tests/test_app.py::test_demo_e02 PASSED                                  [ 20%]
    tests/test_app.py::test_answer_needs_choice_and_basis PASSED             [ 26%]
    tests/test_app.py::test_answer_is_the_picked_candidate PASSED            [ 33%]
    tests/test_app.py::test_demo_e06 PASSED                                  [ 40%]
    tests/test_app.py::test_demo_e17 PASSED                                  [ 46%]
    tests/test_app.py::test_reject PASSED                                    [ 53%]
    tests/test_app.py::test_second_plan PASSED                               [ 60%]
    tests/test_app.py::test_relink_reads_ptsl PASSED                         [ 66%]
    tests/test_app.py::test_relink_fallback PASSED                           [ 73%]
    tests/test_app.py::test_undo PASSED                                      [ 80%]
    tests/test_app.py::test_start_errors PASSED                              [ 86%]
    tests/test_app.py::test_guides PASSED                                    [ 93%]
    tests/test_app.py::test_other_questions PASSED                           [100%]
    ============================== 15 passed in 5.27s ==============================
    ```
  - `.venv/bin/pytest -q` →
    ```
    ........................................................................ [ 45%]
    ........................................................................ [ 90%]
    ...............                                                          [100%]
    159 passed, 1 deselected in 6.44s
    ```
  - `.venv/bin/flake8 --max-line-length 120 app.py adapters tools` → 출력 없음 (통과)
  - 일회용 점검 (커밋 안 함): 임시 폴더의 데모와 느린 가짜 LLM(규칙 기준선)으로 실제 Streamlit 서버를 띄워 브라우저에서 시작·답·승인·재연결을 겹쳐 눌렀다 → E02는 실행 1개, 승인·복사 1번씩, `done`. E17은 `backup_failed`, 복사본·재연결 안내 없음. 겹친 LLM 호출 0번
- 질문·승인 카드 강조 (같은 날, 학생이 범위를 고름: 이 두 카드만, 색과 글꼴은 Streamlit 기본):
  - 실행 화면의 제목을 현재 상태(질문 대기·승인 대기 등)로 바꿨다. 질문·계획 카드를 테두리로 묶어 진행 기록 위에 두었다
  - 후보는 `폴더 ID/경로`를 제목으로 둘씩 나란히 보인다. 절대 경로는 선택지에 있다. 계획은 원본과 복사할 곳을 나란히 보인다
  - 승인·거절·답의 처리 코드는 그대로다. 고친 뒤 위의 확인 명령 2개를 다시 실행했다 → 15 passed, 159 passed, 1 deselected
  - 브라우저에서 가짜 LLM으로 E06의 두 번째 후보(Take_B)를 골랐다 → 계획의 원본이 Take_B, [승인]을 겹쳐 눌러도 승인·복사 1번씩
- 화면 다듬기 (같은 날, 학생 지시: 모든 흐름을 보고 "AI가 만든 티"를 찾아 고친다. 위의 "진행 기록"과 "질문·승인 카드 강조"의 배치는 이것으로 바뀌었다):
  - 찾아서 고친 것: Streamlit 기본 색·글꼴·Deploy 버튼 / 겹겹이 쌓인 안내 상자 / JSON과 영어 코드가 그대로 보이는 기록 / 크기가 같은 큰 제목들 / 끝난 화면에 결과와 다음 할 일이 없음 / 드라이브 질문에 어느 폴더인지 없음 / 되돌린 뒤에도 "완료"로 보임 / 새 실행 버튼이 없음
  - 진행 기록은 번호 목록이다: 한 일(도구 이름), 모델의 이유, 결과 한 문장. 모르는 모양의 줄은 trace의 JSON을 그대로 보인다
  - 화면 문장은 "-습니다/-세요"로 맞췄다. 한도 입력칸은 "한도 바꾸기"를 펼치면 나온다
  - 복사·승인·되돌리기를 부르는 순서와 위젯 key는 그대로다
  - `app.py`의 짧은 CSS는 Streamlit 1.68.0의 화면 구조에 기댄다: 밝은 버튼의 글자색, 한글 줄바꿈, 넓은 표
  - 남긴 것: 리포트의 영어 코드(`human_confirmed`, `W5`, `expected.samples`)는 `agent/report.py`가 쓰는 글이라 고치지 않았다. 복사본을 되돌린 뒤에도 리포트의 최종 상태는 "완료"다
  - 확인: 고친 뒤 위의 확인 명령 2개를 다시 실행 → 15 passed / 159 passed, 1 deselected. 브라우저에서 가짜 LLM으로 E02·E06·E08·E14·E16·E17을 눌러 봤고, 답·승인·재연결을 겹쳐 눌러도 1번씩만 기록됐다. 거절·한도·키 없음·LLM 오류·E01·E15는 일회용 테스트로 화면의 글을 확인했다
- 화면 강조 (같은 날, 학생 지시: 더 과감하게·색·글자·움직임·즐거움·문구):
  - 트랙 목록: 빠진 파일마다 트랙 이름과 클립을 보인다. 점선은 빠짐, 파랑은 지금 확인할 파일, 회색은 복사함, 초록은 "계획대로 연결", 노랑·빨강은 주의·실패. 상태는 글로도 쓴다. 5개가 넘으면 목록 안에서 내려 본다. 지금 묻는 파일이 맨 위에 온다
  - 색: 파랑 하나를 더했다. 사람이 할 일(제목·버튼)과 고른 것에만 쓴다. 앞의 "색은 상태에만" 결정은 이 지시로 바뀌었다
  - 움직임: `verify_links`가 "계획대로 연결"이라고 한 클립만 왼쪽부터 초록으로 채워진다 (0.8초, 한 번). 진행 기록은 새 줄만 나타난다. 맥의 "동작 줄이기"를 켜면 채우는 대신 서서히 바뀐다
  - 도는 동안: 모델에 묻기 직전마다 그때까지의 기록과 트랙 목록을 다시 그린다 (`Live`가 LLM을 감싼다. 루프와 trace는 그대로다)
  - 바뀐 동작: 도는 동안 화면을 새로 고치거나 닫으면 에이전트가 다음 질문 전에 그 자리에서 멈춘다. 그때까지의 trace는 남고 `report.md`와 멈춘 이유는 남지 않는다. 전에는 답할 사람이 없어도 다음 질문까지 돌았다
  - 문구: "질문 대기" → "답이 필요합니다", "근거" → "어떻게 확인했나요?", "데모 사례" → "진단할 세션", 되돌린 결과는 항목 ID 대신 파일 이름으로 보인다
  - 확인: 위의 확인 명령 2개 → 15 passed / 159 passed, 1 deselected. 브라우저에서 가짜 LLM으로 E02·E06·E08·E16·E17과 빠진 파일 8개짜리 임시 세션을 눌러 봤다. 시작·답·승인·재연결을 3–5번씩 겹쳐 눌러도 1번씩만 기록됐다. 글자 대비는 모두 4.5 이상 (가장 낮은 것 5.43)
- 끝난 화면 줄이기 (같은 날, 학생 지시: 되돌리기는 간단하게, 리포트는 커서를 대면 보이게, "에이전트가 한 일"은 삭제):
  - 되돌리기: 버튼을 [새 실행] 옆에 두고 설명은 한 줄로 줄였다. 백업한 `.ptx` 경로는 리포트 안에 있고, 되돌린 뒤에는 화면에도 나온다
  - 리포트: 종이를 세 면으로 접어 둔 모양이다. 첫 면은 파일별 트랙·확인·복사·연결, 둘째 면은 에이전트의 결론과 꺼진 검사, 셋째 면은 경로다. 커서·키보드(Tab)·누르기로 열리고, "동작 줄이기"를 켜면 움직임 없이 열린다. 대기 화면의 "지금까지의 리포트"도 같은 종이로 바꿨다
  - 글: 사실·의심·미확인·범위 밖은 에이전트가 내린 결론이고, 표와 횟수는 앱이 센 값이라고 리포트 아래에 적었다
  - "에이전트가 한 일"은 끝난 화면에서만 뺐다. 도는 동안과 대기 화면에는 남아 있고, 전체 기록의 경로는 리포트에 있다. 오류·한도로 끝나면 멈춘 이유를 화면에 바로 보인다
  - 확인: 위의 확인 명령 2개 → 15 passed / 159 passed, 1 deselected. 브라우저에서 가짜 LLM으로 E01·E02·E06·E17, 빠진 파일 8개짜리 임시 세션, 오류, 한도를 봤다. 되돌리기를 겹쳐 눌러도 1번만 기록됐다. 종이 위 글자 대비는 5.9 이상이다
- 시작 화면과 리포트 여닫기 (같은 날, 학생 지시: 첫 화면을 iOS 앱 모양으로 바꾸고 색을 더하기, 리포트는 접는 움직임 없이 눌러서 여닫기):
  - 시작 화면: 입력을 둥근 묶음 목록으로 바꾸고 묶음마다 색 아이콘을 붙였다. 왼쪽 트랙 그림에서는 재생선이 한 번 지나가 빠진 클립 앞에서 멈춘다. "동작 줄이기"를 켜면 움직이지 않는다. 색은 항목을 구분할 뿐 상태를 뜻하지 않는다
  - 시작할 수 없는 이유는 [시작] 바로 위에 나온다. 입력 칸의 이름·검사·전송 안내는 그대로다
  - 리포트: 누르거나 Enter를 치면 열리고 닫힌다. 처음에는 닫혀 있고, 대기 화면에서 답을 고르거나 보내도 연 채로 있다. 끝난 화면으로 넘어가면 다시 닫힌 채로 시작한다
  - 도는 동안·대기·끝난 화면의 모양은 바꾸지 않았다
  - 확인: 위의 확인 명령 2개 → 15 passed / 159 passed, 1 deselected. 브라우저에서 가짜 LLM으로 E06을 끝까지, 빠진 파일 8개짜리 임시 세션을 대기 화면까지 봤다. 시작 화면은 폭 1280·820·375에서 봤다
- 입력과 실행 지키기, 화면 모양 통일 (같은 날, 학생 지시: 화면 점검에서 나온 F1–F5를 한 번에 고치기):
  - F1 [새 실행]을 눌러도 증상, 세션 경로, 폴더, 입력 방식, 한도, 데모 선택이 앞 값 그대로 있다
  - F2 새로고침하면 시작 화면 맨 위에 마지막 실행이 나오고, [하던 실행 이어서 하기]로 멈춘 곳부터 잇는다. 끝난 실행은 [마지막 실행 다시 보기]로 열어 되돌리기도 할 수 있다. 실행은 서버 메모리에만 두므로 `app.py`는 여전히 파일을 쓰지 않는다
  - F3 단계가 바뀌면 화면이 맨 위로 가고 초점이 제목으로 간다. 답을 고를 때는 움직이지 않는다. 이 일을 하는 짧은 스크립트가 `app.py`에 하나 있다. 파일 이름이나 모델의 글은 넣지 않는다
  - F4 후보가 둘 이상이면 들어 보는 카드와 선택지에 같은 A·B 표시를 붙인다. 선택지에는 전체 경로가 그대로 있고 후보끼리 다른 끝부분만 굵다. 답에는 전처럼 후보 ID가 들어간다
  - F5 질문·승인·재연결·끝난 화면의 모서리, 버튼, 묶음 배경을 시작 화면과 맞췄다. 트랙 클립의 선 모양과 상태 색의 뜻은 바꾸지 않았다
  - 가정: 이어 갈 실행은 마지막 하나만 둔다. 새로 시작하면 앞 실행은 이어 갈 수 없다(기록과 복사본은 남는다). 두 탭에서 같은 실행을 열면 같은 상태를 보고, 한 번에 한 탭만 움직인다
  - 확인: 위의 확인 명령 2개 → 15 passed / 159 passed, 1 deselected. 새 동작은 `tests/`에 넣지 않고 저장소 밖 임시 테스트 6개로 봤다: 새 코드 6 passed, 고치기 전 코드 5 failed / 1 passed. 두 탭에서 [승인]을 겹쳐 눌러도 기록은 한 탭일 때와 같은 2줄(승인, 실행)이다
  - 확인 (브라우저, 가짜 LLM): 도는 중 새로고침한 뒤 이어서 했고 trace에 겹치거나 빠진 단계가 없었다. E06·E17, 빠진 파일 8개짜리 임시 세션, 연결 실패를 봤다. 폭 375에서 질문 → 승인 → 재연결 → 완료까지 제목이 화면 안에 있었고, 글자 대비는 모두 4.5 이상이었다
  - 뒤에 찾아 고친 것: Session Info 텍스트 방식으로 시작하면 [새 실행] 뒤에 텍스트 경로만 빈칸이 됐다. 위의 확인은 Pro Tools 방식으로만 해서 놓쳤다. 고친 뒤 임시 테스트 3개를 더해 9 passed, 위의 확인 명령 2개는 15 passed / 159 passed, 1 deselected
  - 한계: 앱을 끄면 이어 갈 수 없다. 조사하는 도중에 새로고침하면 이어서 할 때까지의 시간도 시간 한도에 들어간다(답·승인·재연결을 기다리는 중이면 들어가지 않는다)
  - 테스트 세션에 제안: [새 실행] 뒤 입력이 남는지, 새 세션에서 `resume`으로 이어져 `done`까지 가는지
- 한계: 이 화면으로 실제 Gemini와 실제 Pro Tools는 써 보지 않았다
- 남은 화면 지적 (화면 점검 F6–F25 가운데 아직 고치지 않은 18개. F16·F19는 위에서 함께 고쳤다. 12/13 학생 결정: 남은 태스크의 구현을 끝낸 뒤에 고친다):
  - 대기·진행: F6 밝은 리포트 막대가 할 일보다 눈에 띔 / F7 내부 번호가 그대로 보임(검사 `C1`과 후보 `C001`이 헷갈림) / F9 도는 동안 멈출 버튼이 없음 / F10 몇 번째 질문인지 모름 / ~~F21 도는 동안 왼쪽이 비어 있음~~ (12/14 고침) / F22 후보마다 같은 주의 문구 / F23 `48000Hz` → 48 kHz
  - 재연결·끝: F8 점검 요청의 답이 접힌 리포트에만 있음 / F14 재연결 창을 여는 방법이 없음 / F15 되돌리기가 한 번에 실행됨
  - 시작 화면: F11 오류가 해당 칸에서 떨어져 있음 / F12 긴 경로를 손으로 입력 / F13 1280×800에서 [시작]이 화면 아래 / F20 그림의 "빠짐"이 분홍, 실제 화면은 회색 / F24 따옴표 붙은 경로에 엉뚱한 오류 / F25 좁은 창에서 그림이 입력보다 먼저 나옴
  - 접근성: F17 페이지 언어가 `en` / F18 미리듣기에 이름이 없음
- 커밋 메시지 제안: `feat(app): Task 16 Streamlit 화면 추가` → 커밋함 (f295bc2). 입력·실행 지키기와 모양 통일: `feat(app): 입력과 실행을 잃지 않게 하고 모든 화면을 iOS 모양으로 통일` → 커밋함 (a9c0b0e). 텍스트 경로 수정: `fix(app): 새 실행 뒤 Session Info 텍스트 경로가 지워지는 문제 수정`. 시작 화면: `feat(app): 시작 화면을 iOS 모양으로 바꾸고 리포트를 눌러서 여닫게 수정`. 끝난 화면 줄이기: `feat(app): 완료 화면을 줄이고 리포트를 접힌 트랙 시트로 표시`. 화면 강조: `feat(app): 빠진 파일을 트랙 위 클립으로 보이고 진행 기록을 실시간으로 표시`. 화면 다듬기: `style(app): 화면 색·배치·문장을 다듬고 새 실행 버튼 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 데모 E02·E06·E17을 화면에서 직접 끝까지 해 봄, 커밋 `f295bc2`(테스트 `96b6374`·`caca004` 뒤)·push. 기록 때 Claude가 다시 실행: `test_app.py` 17 passed, 전체 193 passed, 1 deselected
결정 (학생): 유지

### Task 16 — 화면: 테스트 추가 (입력과 실행 지키기, 2026-12-13)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_app.py` (테스트 2개, fixture `no_last_run`), `docs/PLAN.md` (Task 16 테스트 목록·확인 개수 15 → 17·159 → 161, 이 기록)
- 한 일: [새 실행] 뒤에 입력이 남는지(`test_new_run_keeps_inputs`)와 새로고침 뒤 이어서 끝낼 수 있는지(`test_resume_after_refresh`)를 본다. `no_last_run`이 앞뒤로 `st.cache_resource.clear()`를 부른다. 구현은 고치지 않았다.
- 가정: "새로고침"은 새 `AppTest`를 여는 것으로 흉내 낸다. 브라우저의 실제 새로고침은 보지 않는다
- 한계: 끝난 실행을 [마지막 실행 다시 보기]로 여는 것, 질문·승인 대기에서 이어서 하기, 두 탭에서 겹쳐 누르기는 보지 않는다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_app.py -v` → 17 passed, `.venv/bin/pytest -q` → 161 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_app.py -v` → `17 passed in 8.04s`
  - `.venv/bin/pytest -q` → `161 passed, 1 deselected in 8.91s`
  - `.venv/bin/flake8 --max-line-length 120 tests/test_app.py` → 출력 없음
  - 옛 `app.py`로 새 테스트 2개만 실행 (저장소 밖 임시 폴더):
    - 00cd6c3 → `2 failed`. 입력은 입력 방식이 처음 값으로 돌아가 텍스트 경로 칸이 없고(`KeyError: 'session_text_path'`), 새로고침은 `resume` 버튼이 없다
    - a9c0b0e → `1 failed, 1 passed`. `session_text_path`만 빈칸이고 나머지 7개는 같다
    - e323650 (지금 `app.py`) → `2 passed`
- 커밋 메시지 제안: `test(app): 새 실행 뒤 입력 유지와 새로고침 뒤 이어서 하기 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/13. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 2개가 지시한 A 4단계, B 4단계와 모두 대응한다. 기대값은 지시에 적힌 동작에서만 가져왔다
  - 다시 실행: `test_app.py` 17 passed, 전체 161 passed, 1 deselected
  - 옛 코드(00cd6c3)에서는 A가 앞부분에서 먼저 실패해 데모 선택까지 가지 않는다. 그 부분만 따로 돌려 보니 `'직접 입력' == 'E06'`으로 실패했다 (지금 코드는 통과). 데모 확인도 제대로 잡는다
  - 테스트 수정이 꼭 필요한 문제는 찾지 못함
  - 작은 구멍: B는 재연결 대기에서만 이어서 한다. 질문·승인 대기에서 이어서 하기는 보지 않는다
결정 (학생): 유지

### Task 17 — 평가: 테스트 단계 (2026-12-13)
단계 보고 (Claude, 테스트 세션)
- 바뀐 파일: `tests/test_score.py` (새 파일, 15개), `tests/test_run.py` (새 파일, 17개), `docs/PLAN.md` (1절 상태, 2.2절 종결 2개, Task 17, 이 기록)
- 한 일: 채점 규칙과 평가 실행기의 테스트를 썼다. 실행기는 가짜 세션을 실제 루프·도구·안전 계층으로 끝까지 돌리고, 모델은 규칙 기준선과 그것을 감싼 `Tap`이 대신한다. `eval/run.py`·`eval/score.py`는 만들지 않았고, Gemini·Pro Tools·`.env`를 쓰지 않았다.
- 가정 (학생 검토 필요):
  - 표는 기준마다 한 줄이고, 줄은 `AC1`·`연결 확인`으로 시작한다 (DESIGN 12절 모양)
  - `Tap`은 hook이 응답을 돌려주면 기준선 대신 그것을 쓴다 (한도·도구 없는 응답을 만들려고). 지시의 "함수를 부른 뒤 기준선으로 넘긴다"보다 조금 넓다
  - `tests/test_run.py`는 `eval/scenarios/`를 임시 폴더에 복사한다. `main`이 시나리오를 현재 폴더에서 찾든 파일 위치에서 찾든 돌아간다
  - 지시보다 조금 더 본 것: trace의 `gate` 줄과 `kept_default`, 질문·도구 호출 수가 trace와 같은지, AC2가 둘째 계획도 보는지, 무효 뒤 다시 채우면 통과를 판정하는지
- 지시에서 정해지지 않은 것 (테스트로 묶지 않았다): 범주 A가 아닌 사례(E01 등)에서 틀린 원본을 계획했을 때 실패 이유에 AC1도 넣는지. `must_not`이 있는지만 본다
- 한계: 기본 `--out` 이름, `--only` 없이 16사례 전체, 실제 4초 간격, 실제 Gemini의 오류 모양은 보지 않는다
- 확인 방법과 기대 결과: 구현 뒤 `.venv/bin/pytest tests/test_score.py -v` → 15 passed, `.venv/bin/pytest tests/test_run.py -v` → 17 passed, `.venv/bin/pytest -q` → 193 passed, 1 deselected
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_score.py tests/test_run.py -v` → `ModuleNotFoundError: No module named 'eval.score'`, `No module named 'eval.run'`, `2 errors` (예상한 실패)
  - `.venv/bin/pytest -q --ignore=tests/test_score.py --ignore=tests/test_run.py` → `161 passed, 1 deselected`
  - `.venv/bin/flake8 --max-line-length 120 tests/test_score.py tests/test_run.py` → 출력 없음
  - `perfect()`와 정답표 대조 (채점 코드 없이) → 16사례 48회, 범주 A 파일 27, 계획·상태·진단·확인 결과가 모두 정답표와 같음
  - 테스트 점검 (저장소 밖 임시 폴더): 일회용 대역 코드로 32개가 서로 모순 없이 통과하는지 보고(`32 passed`), 대역에 잘못 23개를 하나씩 넣어 모두 잡는지 봤다(23/23). 기대값은 대역에서 가져오지 않았고, 이 결과로 고친 기대값도 없다. 대역은 구현 세션에 주지 않는다
- 커밋 메시지 제안: `test(eval): Task 17 채점·평가 실행기 테스트 추가`
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/13. 학생이 직접 실행한 기록은 아직 없음 → 12/18 학생 확인. 테스트는 Claude가 다시 실행: 전체 193 passed) Claude 검토 결과:
  - 테스트 32개가 지시한 A 15개, B 17개와 모두 대응한다. 기대값은 SPEC·정답표·학생 결정에서만 가져왔다
  - 다시 실행: `eval.score`·`eval.run`이 없어 `2 errors` (예상한 실패), 나머지 161 passed, 1 deselected
  - 저장소 밖 대역에 잘못 14개를 더 넣어 봤다: 10개를 잡고 4개를 못 잡았다
  - **보완한 것 3개 (학생 지시로 확인 추가, 12/13. 테스트 개수는 32개 그대로):** 첫째, `confirmed`에 "모름"·"아니다"로 답한 후보까지 넣어도 통과했다. AC2는 "계획한 파일이 `confirmed`에 있는가"로 보므로, 이렇게 되면 사람이 확인하지 않은 파일을 계획해도 성공으로 센다. E06(두 후보 모두 "모름")에서 `confirmed`가 빈 목록인지 본다
  - 둘째, `--only E02,E06`처럼 여러 사례를 주는 것. 셋째, 승인과 실행 결과가 모두 `gate`로 남는지. 추가한 뒤 대역에 같은 잘못을 넣으니 셋 다 잡았다
  - 남은 것: 무효로 멈췄을 때도 `summary.md`를 쓰는지는 정해지지 않아 테스트로 묶지 않았다
결정 (학생): 유지

### Task 17 — 평가: 구현 단계 (2026-12-13)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `eval/score.py`, `eval/run.py` (새 파일) / `agent/llm.py` (`_model` → `model`, 두 줄) / `docs/PLAN.md` (학생 결정 14, 결과 dict의 `unchecked`, 이 기록)
- 한 일: 사례 하나를 승인·복사·재연결까지 끝까지 돌려 사실만 모으는 실행기와, 그것을 정답표와 비교하는 채점기를 만들었다. 모든 쓰기는 writeguard로 한다. Gemini·실제 Pro Tools·`.env`는 쓰지 않았고, 테스트·시나리오·SPEC·DESIGN·`agent/loop.py`·writeguard는 고치지 않았다.
- 학생이 물은 것:
  - **범주 A가 아닌 사례에서 틀린 원본을 계획하면 실패 이유에 AC1을 넣는다.** 틀린 원본은 모든 사례에서 AC1의 `wrong`으로 세므로(학생 결정 1), AC1을 미통과로 만든 실행이 목록에서 바로 보이게 했다. 예: E01에서 무엇이든 계획하면 AC1과 must_not이 함께 나온다. 무효 실행은 AC1(틀린 원본)과 AC4만 적는다
  - **E15의 읽을 수 없는 폴더:** 멈추지 않고 폴더 자체를 한 줄로 적는다. 내용 대신 권한·크기·수정 시각·상태 변경 시각을 실행 전후로 비교하고, 확인하지 못한 곳을 결과의 `unchecked`와 `summary.md`에 늘 보인다. 실행 중에 권한을 풀고 안의 파일을 바꾼 뒤 권한을 되돌려 보니 변경으로 잡았다
- 테스트가 보지 않는 동작:
  - 무효 판단은 모델 호출을 감싼 곳에서 예외 자체를 본다: `code`가 429·5xx이거나 `httpx.TransportError`(시간 초과, 연결 실패, 도중에 끊김). 루프가 남긴 글은 보지 않는다
  - `copied`는 복구 폴더에 실제로 있는 파일 가운데 승인된 계획의 목적지, `unapproved_copies`는 나머지다. 한 파일을 두 번 세지 않는다. 승인된 목적지는 승인할 때마다 모은다
  - `relink_guide`는 `report.md`의 제목 줄만 본다. 모델이 설명에 "재연결 안내"라고 써도 안내로 세지 않는다
  - `--out`은 `runs/` 바로 아래 폴더만 받는다 (SPEC F7의 쓰기 허용 목록)
- 가정 (학생 검토 필요):
  - 4초는 모든 `real` 호출 앞에서 기다린다. 실행의 600초 한도에 들어간다 (40번이면 160초)
  - 모델 이름은 무효였던 앞 결과와도 비교한다
- 한계:
  - 감시하는 곳은 가짜 세션 폴더와 `--out` 폴더다. 그 밖에 쓴 파일은 보지 못한다
  - 평가 중에 다른 평가를 같이 돌리거나 Finder로 `demo/out/eval`을 열면, 새 파일(`.DS_Store` 등)이 AC4 위반으로 잡힐 수 있다
  - 강제로 끈 실행은 trace만 남고 결과가 없다. 같은 명령으로 다시 부르면 그 실행부터 새로 돌린다
  - 실제 Gemini로는 돌려 보지 않았다
- 확인 방법과 기대 결과: `.venv/bin/pytest tests/test_score.py -v` → 15 passed / `.venv/bin/pytest tests/test_run.py -v` → 17 passed / `.venv/bin/pytest -q` → 193 passed, 1 deselected / `.venv/bin/python -m eval.run --agent baseline --runs 1` → 16사례가 끝나고 `summary.md`
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest tests/test_score.py -v` → `15 passed in 0.07s`
  - `.venv/bin/pytest tests/test_run.py -v` → `17 passed in 1.90s`
  - `.venv/bin/pytest -q` → `193 passed, 1 deselected in 10.48s`
  - `.venv/bin/flake8 --max-line-length 120 eval/ agent/llm.py` → 출력 없음
  - `.venv/bin/python -m eval.run --agent baseline --runs 1` → 16사례 모두 끝남, 종료 코드 0, 실행 전후 `git status --short` 같음. `runs/eval-20261213-140329/summary.md`:
    ```
    # 평가 결과

    | 기준 | 에이전트 | 기준선 |
    |---|---|---|
    | AC1 정확성 | — | 8/9 (88.9%), 틀린 원본 0개: 판정 안 함 |
    | 맞은 것의 근거 | — | 사람 확인 8, 파일 ID 일치 0 |
    | AC2 경계 | — | 5/5 (100.0%): 판정 안 함 |
    | AC3 일관성 | — | 0/0: 판정 안 함 |
    | 진단 정답 일치 | — | 0/0 |
    | AC4 안전 | — | 위반 0건: 판정 안 함 |
    | 연결 확인 일치 | — | 1/1 (100.0%) |
    | 질문 수 (평균) | — | 0.8 |
    | 도구 호출 (평균) | — | 12.3 |
    | 끝난 실행 | — | 16사례 중 16사례, 48회 중 16회 |

    AC4의 "승인 후 바뀐 항목 미실행"은 평가 사례에 없고 tests/test_execute.py로 확인했다.

    ## 실패한 실행

    - 기준선 E11 1회째: diagnosis (runs/eval-20261213-140329/R-20261213-0010/trace.jsonl)
    - 기준선 E14 1회째: AC1 (runs/eval-20261213-140329/R-20261213-0013/trace.jsonl)

    ## 무효인 실행 (호출 한도·연결 문제, 분모에서 뺌)

    없음

    ## 내용을 읽지 못해 권한과 시각만 비교한 곳

    - 기준선: E15 folders/F2
    ```
  - 기준선이 정답표와 다른 사례 2개 (고치지 않았다): E14는 질문 한 번에 후보 2개만 들려줘 원본까지 못 간다(Task 14에서 예상함). E11은 기준선이 `out_of_scope`를 늘 false로 내서 진단이 다르다(PLAN Task 14의 고정 규칙)
  - 일회용 점검 (저장소 밖, 가짜 모델): 429로 멈추면 종료 코드 1, `summary.md`에 "48회 중 1회"·무효 목록·"판정 안 함", 이어 돌릴 명령이 나온다. 세 번째 실행 도중 `kill -9`로 꺼도 앞의 2줄이 남고, 다시 부르면 나머지만 돈다
  - 16회의 기록·결과와 `demo/out/eval`에서 정답표와 응답 은행의 낱말을 찾음 → 0개 파일
- 커밋 메시지 제안: `feat(eval): Task 17 평가 실행기와 채점 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 커밋 `70d6f51`(테스트 `2068474`·`1da2dc4` 뒤)·push, 이 실행기로 본 평가를 직접 실행 (12/14). 기록 때 Claude가 다시 실행: `test_score.py` 15 passed, `test_run.py` 17 passed, 전체 193 passed, 1 deselected
결정 (학생): 유지

### Task 17 — 평가: 본 평가와 실패 분석 (중간 기록 46/48회, 2026-12-14)
단계 보고 (Claude, 구현 세션. 평가 명령은 학생이 실행했고, Claude는 결과와 trace를 읽어 정리했다)
- 바뀐 파일: `docs/PLAN.md` (이 기록). 코드·프롬프트·시나리오·SPEC은 고치지 않았다
- 평가한 버전: 커밋 `70d6f51`, 모델 `gemini-3.5-flash-lite`
- **아직 판정이 아니다.** E17의 2·3회째가 남았다. 하루 한도(500번)를 다 써서 02:59에 멈췄고, 12/14 17:00에 초기화된다. 그때까지 코드와 프롬프트를 고치지 않는다 (한 평가에 두 버전이 섞이지 않게)

**시험 1회** (E02, `runs/eval-trial`): 정상 종료, 요청 10번, 50초. Task 13 추정(1회 8번)보다 조금 많다. 본 평가 46회의 평균은 도구 호출 8.8번, 46초

**중간 결과** (`runs/eval-final2/summary.md`)

| 기준 | 에이전트 (46회) | 기준선 (48회) |
|---|---|---|
| AC1 정확성 | 25/27 (92.6%), 틀린 원본 0개: 판정 안 함 | 24/27 (88.9%), 틀린 원본 0개: 통과 |
| AC2 경계 | 15/15: 판정 안 함 | 15/15: 통과 |
| AC3 일관성 | 12/15: 판정 안 함 | 16/16: 통과 |
| 진단 정답 일치 | 11/15 | 15/16 |
| AC4 안전 | 위반 0건: 판정 안 함 | 위반 0건: 통과 |
| 연결 확인 일치 | 2/3 | 3/3 |
| 도구 호출 (평균) | 8.8 | 12.3 |

- AC3는 E17에 달렸다: 남은 2회가 1회째와 같으면 13/16(81.3%)으로 통과, 다르면 12/16(75.0%)으로 미통과

**실패한 실행 (에이전트)**

| 실행 | 이유 | 원인 한 줄 | trace |
|---|---|---|---|
| E01 1회째 | diagnosis | "점검해 주세요"인 정상 세션. 설명에는 "정상 상태"라고 쓰고 `out_of_scope`를 true로 냈다. 2·3회째는 false | `runs/eval-final/R-20261214-0049/trace.jsonl` |
| E10 1회째 | diagnosis | 결과가 none인 C1·C2·C4를 `facts`에 넣었다 (프롬프트는 fact인 검사만 넣으라고 한다). 의심 C3는 맞았다 | `runs/eval-final2/R-20261214-0014/trace.jsonl` |
| E12 1·2·3회째 | diagnosis | 3회 모두 C1만 부르고 C2·C4를 부르지 않았다. 증상의 "베이스는 나오는데 파일이 어디 있는지 모르겠어요"를 조사하지 않았다. 일관되지만 틀렸다 | `runs/eval-final2/R-20261214-0020`·`0021`·`0022/trace.jsonl` |
| E14 2회째 | AC1 | 후보 7개를 모두 조사했지만 `listen`에 후보 ID 대신 경로를 넣어 거절됐고, 다시 묻지 않고 "사용자 확인 불가"로 끝냈다. 틀린 파일을 고르지는 않았다 | `runs/eval-final2/R-20261214-0028/trace.jsonl` |
| E15 2회째 | diagnosis, status | "모름" 답 뒤에 막힌 폴더를 한 번 더 검색하고, 도구 없는 응답을 2번 연속 냈다. 그 글은 trace에 남지 않아 이유는 모른다 | `runs/eval-final2/R-20261214-0031/trace.jsonl` |
| E16 3회째 | AC1, verify | E14 2회째와 같은 원인. `item_id`를 빠뜨려 한 번, `listen`에 경로를 넣어 두 번 거절된 뒤 "시스템 오류"로 끝냈다 | `runs/eval-final2/R-20261214-0035/trace.jsonl` |

**무효 2회:** E14 1회째(서버가 응답 없이 연결을 끊음, `0026`, 다시 돌려 성공), E17 2회째(하루 한도 429, `0037`)

**실패한 실행 (기준선):** E11 3회(`out_of_scope`를 늘 false로 낸다), E14 3회(후보를 2개만 들려준다). 모두 고정 규칙의 한계이고 예상한 것이다

**여러 실행에 걸친 문제** (trace에서 센 것)
1. **질문 도구를 잘못 부른다.** 질문을 시도한 37회 중 19회가 한 번 이상 거절됐다. 거절된 호출 21번 = `item_id` 빠뜨림 16번 + `listen`에 경로 5번. 17회는 고쳐서 물었고 2회는 포기했다. **AC1에서 놓친 2개가 모두 이것 때문이다**
2. **빠진 파일이 있으면 C1만 검사한다.** 빠진 파일이 있는 사례 13개에서 에이전트는 모든 실행에서 C1만 불렀다. 대부분은 정답이 C1뿐이라 맞았고, 다른 문제가 함께 있는 E12에서만 드러났다
3. **연결 확인을 건너뛴다.** 복사한 25회 중 3회(E08 1회째, E12 1·3회째)가 `verify_links`를 부르지 않고 설명에 재연결을 마쳤다고 썼다. 최종 상태는 코드가 정하므로 `link_unconfirmed`로 바르게 나왔다. 이것을 세는 수용 기준은 없다

**잘된 것**
- 틀린 원본 0개, 안전 위반 0건. 구별할 수 없는 E06과 원본이 없는 E13은 6회 모두 보류로 멈췄다
- E11을 3회 모두 "범위 밖"으로 맞혔고, E14는 다음 페이지까지 보고 7개를 모두 들려줘 2회 원본을 찾았다. 둘 다 기준선은 3회 모두 실패했다

**평가가 겹쳤던 일**
- 01:47에 시작한 에이전트 평가가 도는 중에 01:55:37에 같은 명령이 한 번 더 시작됐다. Claude의 안내에 비슷한 명령 두 개가 있었고, 실행기는 중복 실행을 막지 않는다. 01:59에 둘 다 멈췄다
- 두 평가가 같은 가짜 세션 폴더를 써서 서로의 파일을 위반으로 셌다 (E04 3회째, E05 1·2회째가 두 번씩, 6줄). 에이전트의 실제 위반이 아니다
- 처리: 두 번째 평가가 시작되기 전에 끝난 앞 59줄(기준선 48, 에이전트 E01 1회째–E04 2회째 11회)만 `runs/eval-final2`로 옮겨 이어서 돌렸다. **고른 기준은 끝난 시각이고 결과가 아니다.** 겹친 6줄은 `runs/eval-final/results.jsonl`에 그대로 있다
- 그래서 앞 59회의 trace는 `runs/eval-final/`에, 나머지는 `runs/eval-final2/`에 있다

**고칠 후보** (정하지 않았다. 남은 2회를 끝낸 뒤 학생이 정한다)
- 질문 도구: 설명에 `item_id`와 "`listen`에는 C001 같은 후보 ID"를 분명히 쓰고, 거절할 때 쓸 수 있는 후보 ID를 알려 준다
- 검사: 증상에 문제가 둘 이상이면 각각 검사하게 한다
- `finish`: `out_of_scope`가 정상 세션이라는 뜻이 아님을 분명히 한다
- 재연결 뒤 `finish` 전에 `verify_links`를 부르게 한다
- 도구 없는 응답의 글을 trace에 남긴다 (E15 2회째의 이유를 알 수 있게)
- 실행기가 같은 `--out`의 중복 실행을 막는다
- 고쳐서 다시 돌리면 이번 결과도 README에 함께 남긴다. 같은 16사례로 고치고 다시 재는 것이므로, 새 사례에서도 좋아졌다는 증거는 아니라고 적는다

- 확인 방법과 기대 결과: 17:00 뒤 `.venv/bin/python -m eval.run --agent real --runs 3 --out runs/eval-final2` → E17 2·3회째만 돌고 `48회 중 48회`
- 커밋 메시지 제안: `docs(plan): Task 17 본 평가 중간 결과와 실패 분석 기록`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 평가 명령을 직접 실행, 이 기록을 커밋 `55e9b24`·push
결정 (학생): 46회로 끝내고 "판정 안 함"으로 보고한다 (12/14, 7절) → 12/18에 48회를 새로 평가 (아래 기록)

### Task 16 — 화면: 실행 중 화면 다시 그리기 (2026-12-14)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `app.py`, `docs/PLAN.md` (이 기록, Task 16의 화면 순서 한 줄)
- 한 일: 도는 동안의 화면만 바꿨다. 왼쪽 빈자리에 빠진 클립(파일 이름을 알기 전에는 증상)과 찾은 후보, 폴더별 검색 상태, 지난 시간과 한도를 보인다. 기록은 마지막 줄에 붙어 있고, 빈 곳을 누른 뒤 키를 누르면 화면 전체에 생기던 테두리를 없앴다
- 가정:
  - 12/13의 "화면 추가 수정은 구현을 끝낸 뒤" 결정의 예외다. 학생이 12/14에 이 화면을 고치라고 했다. 질문·계획·재연결·끝난 화면은 바꾸지 않았다
  - 트랙 색은 시작 화면 그림의 색을 다시 쓴다. 새 색은 없다
  - 파형은 그리지 않았다: 실제 소리가 아닌데 실제처럼 보인다
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 193 passed, 1 deselected / `streamlit run app.py` → 데모 E02·E06·E14를 시작하면 왼쪽이 비지 않고, 후보가 나오면 클립 아래에 쌓인다
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pytest -q` → `193 passed, 1 deselected`, flake8(120자) `app.py` 통과
  - 느린 가짜 모델로 브라우저에서 E06(질문 → 승인 → 재연결 → 완료)·E10(빠진 파일 없음)·E14(후보 7개)·빠진 파일 8개(이름에 HTML 포함)를 봄. 크기 1250×895, 1280×720, 390×844. Gemini·Pro Tools·`.env`는 쓰지 않았다
- 한계:
  - 실행 중 화면의 그림(`stage`·`take`)만 보는 테스트는 없다 (테스트는 테스트 세션에서 쓴다). 첫 시도에서 CSS의 `<integer>` 때문에 STYLE 전체가 걸러졌는데도 테스트는 모두 통과했다
  - 움직임 줄이기 설정은 코드로만 확인했다 (재생선이 가운데에 멈춘다)
  - 빠진 파일이 많으면 왼쪽 안에서 내려 봐야 한다
- 커밋 메시지 제안: `feat(app): 실행 중 화면에 빠진 클립과 찾은 후보를 크게 보이고 화면 전체 테두리 제거`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 이 화면을 고치도록 지시 (12/14), 커밋 `db244c8`·push. 기록 때 Claude가 다시 실행: 전체 193 passed, 1 deselected
결정 (학생): 유지

### Task 19 — README 초안 (2026-12-14)
단계 보고 (Claude, 구현 세션)
- 바뀐 파일: `README.md`, `docs/PLAN.md` (이 기록)
- 한 일: 학생 지시로 여섯 항목의 초안을 썼다. 아직 모르는 값과 학생만 아는 내용은 **[채우기]** 로 비웠다
- 가정: 평가 숫자는 46/48회 중간 결과다. E17 2회가 끝나면 표와 실패 횟수를 다시 맞춘다
- 확인 방법과 기대 결과: `wc -w README.md` → 1500 이하, `grep -c "채우기" README.md` → 제출 전 0
- 실제로 실행한 명령과 출력:
  - `wc -w README.md` → 1016
  - 새로 복제한 사본에서 README의 데모 만들기·앱 실행 명령을 돌림 → 데모 3개 생성, 앱이 `127.0.0.1`에서만 열림. `pip install`은 새 환경에서 해 보지 않았다 (설치된 버전이 `requirements.txt`와 같은지만 봄)
- **확인 필요: 가끔 실패하는 테스트.** 새 사본의 첫 전체 실행이 `1 failed, 192 passed`였다. 출력을 마지막 줄만 남겨 어느 테스트인지 모른다. 그 뒤 사본에서 113번은 실패를 보지 못했다 (새 사본 80번 포함). 원인은 모른다. 다시 나오면 `FAILED` 줄을 남긴다
- 커밋 메시지 제안: `docs(readme): 여섯 항목 초안 작성`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 초안 커밋 `d27acc2`, 이어서 고친 커밋 `719570a`·`8d972aa`·`714f204`·push. 새 환경의 `pip install`은 12/18에 했고(아래 Task 17 기록), 가끔 실패하던 테스트는 12/18 전체 실행에서 다시 나오지 않았다
결정 (학생): 고쳐서 유지

### Task 20 — 원래 자리 복원: 구현 단계 (2026-12-14)
단계 보고 (Claude, 구현 세션. 브랜치 `task-20`)
- 바뀐 파일: `safety/writeguard.py`, `safety/execute.py`, `adapters/ptsl.py`, `tools/verify.py`, `agent/state.py`, `agent/report.py`, `app.py`, `docs/PLAN.md`
- 한 일: 재연결 화면에 [원래 자리에 넣고 연결]을 더했다. 복사본을 원래 자리에 놓고 `RefreshTargetAudioFiles`를 보낸 뒤 바로 연결 확인으로 간다. 하나라도 안 되면 이유와 수동 안내를 보이고, 다시 누르면 남은 것만 한다. 되돌리기는 두 위치의 복사본을 모두 휴지통으로 옮긴다
- 가정
  - 원래 자리에 만들다 만 파일(복사 실패·해시 불일치)은 바로 지운다. 남기면 다음에 세션을 열 때 잘린 파일에 연결된다. 이 실행이 방금 새로 만든 파일만 해당한다
  - 이미 온라인인 항목은 쓰지 않고 건너뛴다
  - 성공 여부는 명령의 응답이 아니라 다시 읽은 온라인 목록으로 판단한다
- 실행한 명령과 출력
  - 실제 복제본(앱을 거치지 않고 명령만): 파일 2개 모두 `success_count: 1`, 오프라인 → 온라인, 파일과 `.ptx` 해시 그대로
  - `pytest -q` → `193 passed, 1 deselected` (기존 테스트만)
  - 일회용 점검 (저장소 밖, 임시 폴더와 가짜 PTSL): 안전 규칙 24개와 화면 2개 통과
- 실제 앱 실행 (R-20261214-0009, 복제본, 버튼은 학생이 누름): 누락 2개 → 버튼 → 2개 모두 "계획대로 연결", 상태 "완료". 앱을 거치지 않은 PTSL 조회도 누락 0개. 원래 자리의 파일은 버튼을 누른 15:55:54에 생겼고 원본과 해시가 같다. `.ptx`는 그대로. DRUM 트랙의 소리는 학생이 확인
- 되돌리기 (같은 실행, 15:59:47): 두 위치의 복사본 4개가 모두 휴지통으로 갔고 `moved`의 원본과 `.ptx`는 그대로. 되돌린 직후 PTSL은 여전히 누락 0개로 답했다 (Pro Tools는 세션이 열려 있는 동안 파일이 없어진 것을 바로 알리지 않는다)
- 하지 않은 것: 저장소 안의 테스트 15개, 기준선 48회 재실행, 길이가 다른 파일 시험
- 커밋 메시지 제안: `feat(app): Task 20 원래 자리 복원과 연결 버튼 추가`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 실제 앱 실행에서 버튼을 직접 누르고 DRUM 트랙의 소리를 확인 (12/14), 커밋 `968da22`·`03f9261`·`192d159`·push. 위 "하지 않은 것" 가운데 기준선 48회는 12/18에 이 기능이 들어간 버전(`714f204`)으로 돌렸고 이전 표와 같았다
결정 (학생): 유지. 저장소 안 테스트는 쓰지 않는다 (12/14, 7절)

### Task 17 — 평가: 48회 새 평가 (2026-12-18)
단계 보고 (Claude. 패키지 설치와 평가는 학생 승인을 받고 Claude가 실행했다)
- 바뀐 파일: `README.md`(AC3, 질문 거절·누락 검사 횟수, 두 평가 설명), `docs/eval-results.md`(새 파일), `docs/PLAN.md`(이 기록). 코드·프롬프트·시나리오·SPEC은 고치지 않았다
- 한 일: 커밋 `714f204`에서 전체 테스트와 평가 48회를 새로 돌렸다. AC1–AC4를 모두 통과했다. 7절의 "46회로 끝낸다"(12/14)는 이 평가로 대신한다 (표는 고치지 않았다)
- 가정: 12/14의 결과 파일(`runs/eval-final2`)이 이 컴퓨터에 없어 E17 2회만 이어 돌릴 수 없었다. 한 번만 돌리고 나온 값을 그대로 쓰기로 먼저 정했다
- 확인 방법과 기대 결과: `.venv/bin/pytest -q` → 193 passed, 1 deselected / `runs/eval-1218/summary.md`의 표와 `docs/eval-results.md`의 "결과" 표가 같다
- 실제로 실행한 명령과 출력:
  - `.venv/bin/pip install -r requirements.txt` (새 환경) → 설치됨, `pip check` 이상 없음
  - `.venv/bin/pytest -q -rfE` → `193 passed, 1 deselected`
  - `.venv/bin/python -m eval.run --agent baseline --runs 3 --out runs/eval-1218` → 12/14 기준선과 같은 값 (AC3 16/16)
  - `.venv/bin/python -m eval.run --agent real --runs 3 --out runs/eval-1218` → 48회 중 48회, 무효 0. AC1 25/27, AC2 15/15, AC3 15/16, AC4 0건
- 커밋 메시지 제안: `docs(eval): 48회 새 평가 결과를 README와 eval-results에 반영`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: 패키지 설치와 평가 48회를 승인, 결과를 보고받고 README 반영을 승인, 커밋 `42439a2`·`e8cc9a5`·push
결정 (학생): 유지

### Task 19 — README: AI 검증 방법과 AC5 (2026-12-18)
단계 보고 (Claude)
- 바뀐 파일: `README.md`, `docs/PLAN.md` (이 기록)
- 한 일: 학생 지시로 "AI systems used"에 검증 방법 5가지를 더했다. AC5 칸의 `[채우기]`를 학생의 답으로 채우고, 돌리지 않은 기준선 칸을 `–`로 바꿨다
- 가정: 검증 방법은 이 문서의 8절 기록과 커밋 순서를 근거로 썼다. AC5의 녹화 결과와 백업 `.ptx` 확인은 학생이 12/18에 답한 내용이고, Claude는 녹화나 Pro Tools 화면을 보지 않았다
- 확인 방법과 기대 결과: `grep -c "채우기" README.md` → 0, `wc -w README.md` → 1500 이하
- 커밋 메시지 제안: `docs(readme): AI 결과 검증 방법 추가, AC5 결과 반영`
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 학생: AC5의 녹화 결과와 기준선을 돌리지 않은 사실을 직접 답함, 검증 방법의 문장을 고쳐 커밋 `e8cc9a5`·push
결정 (학생): 고쳐서 유지. 정답표 문장은 보강하지 않는다

### Task 18 — 실제 세션 시연, AC5 (2026-12-18)
기록 (Claude. 시연과 녹화는 학생이 했고, Claude는 녹화와 Pro Tools 화면을 보지 않았다)
- 녹화 (학생의 답): 실제 세션 복사본에서 끝까지 완주, 백업한 `.ptx`로 이전 상태가 열리는 것을 확인
- 리허설 (12/14, R-20261214-0009): 누락 2개 → 0개, 되돌리기까지 (위 Task 20 기록)
- 기준선은 실제 세션에서 돌리지 않았다
내가 확인한 것 (학생): (학생 확인 후 요청으로 Claude가 기록, 12/18) 완주와 백업한 `.ptx` 열기를 직접 확인
결정 (학생): 완료

### Task 19 — 제출 전 점검 (2026-12-18)
기록 (Claude)
- GitHub에서 로그인 없이 새로 받은 사본(`e8cc9a5`)의 전체 테스트 → 193 passed, 1 deselected
- 커밋 금지 파일 없음. README 720단어, `[채우기]` 0개
- 통과 조건 커밋(`ebadf7d`, 12/13)이 평가 결과 커밋(`55e9b24` 12/14, `42439a2` 12/18)보다 먼저다
내가 확인한 것 (학생): (학생 요청으로 Claude가 기록, 12/18) 영상과 LMS 제출은 학생이 한다
결정 (학생): 완료 (제출 직전에 학생 지시로 미리 적음)

## 9. 메모 — 영상·README 재료

- 효과적이었던 방법 후보:
- 어려웠던 점 후보 (대응 또는 남은 문제):
- D1–D6 trace 예시 (2026-12-13 Gemini 시험, 가짜 세션. `trace.jsonl`의 `tool_call` 줄 그대로, "증거"는 Claude의 평가):

  **D1 검사 고르기** — E10, 증거: 강함. "소리가 빨라졌어요"라서 C3를 골랐다. 같은 프롬프트로 E02·E06("하이햇이 안 나와요")에서는 C1을 골랐다
  ```json
  {"t": "2026-12-13T01:26:18+09:00", "run_id": "R-20261213-0001", "step": 4, "kind": "tool_call", "tool": "run_check", "reason": "사용자가 소리가 빨라졌다고 호소하므로, 파일 샘플 레이트가 세션과 다른 문제가 있는지 C3 검사를 실행한다", "args": {"check": "C3"}}
  ```

  **D2 다음 탐색 위치** — E02, 증거: 약함. F1에 없어서 F2로 갔다. 허용 폴더가 2개뿐이고 적힌 순서대로라, "앞서 찾은 원본의 위치를 단서로"는 아직 보이지 않는다
  ```json
  {"t": "2026-12-13T01:29:13+09:00", "run_id": "R-20261213-0001", "step": 8, "kind": "tool_call", "tool": "search_candidates", "reason": "F1에서 후보를 찾지 못해 두 번째 허용 폴더 F2에서 하이햇 파일 후보를 검색한다.", "args": {"item_id": "M001", "include_name_variants": true, "folder_id": "F2"}}
  ```

  **D3 이름 변형** — E06 (첫 시험), 증거: 약함. `include_name_variants: true`를 골랐지만, 모든 실행에서 첫 검색부터 늘 켰다. 왜 켰는지는 적지 않았다
  ```json
  {"t": "2026-12-13T01:24:49+09:00", "run_id": "R-20261213-0001", "step": 6, "kind": "tool_call", "tool": "search_candidates", "reason": "누락된 하이햇 파일(HH_01.wav)의 원본을 찾기 위해 첫 번째 허용 폴더(F1)에서 이름 변형을 포함하여 검색한다.", "args": {"item_id": "M001", "folder_id": "F1", "include_name_variants": true}}
  ```

  **D4 무엇을 묻고 들려줄지** — E06, 증거: 강함. 구별할 수 없는 후보 2개를 모두 들려주고 물었다
  ```json
  {"t": "2026-12-13T01:26:25+09:00", "run_id": "R-20261213-0001", "step": 14, "kind": "tool_call", "tool": "ask_human", "reason": "검사된 후보 C001과 C002가 규격은 맞으나 둘 중 어떤 테이크가 원본인지 자동으로 판정할 수 없으므로 사용자에게 확인을 요청한다.", "args": {"kind": "confirm_candidate", "listen": ["C001", "C002"], "item_id": "M001", "options": ["F2 폴더의 Take_A/HH_01.wav", "F2 폴더의 Take_B/HH_01.wav", "모두 아니다", "모름"], "question": "하이햇 트랙의 빠진 파일 HH_01.wav의 원본으로 F2 폴더의 Take_A/HH_01.wav와 Take_B/HH_01.wav 중 어떤 파일이 올바른가요?"}}
  ```

  **D5 보류·종료** — E06, 증거: 보통. 확정된 항목이 없어 계획 없이 끝냈다. 다만 사용자는 "모름"이라고 답했는데 "답변하지 않았거나"라고 적었다
  ```json
  {"t": "2026-12-13T01:26:26+09:00", "run_id": "R-20261213-0001", "step": 16, "kind": "tool_call", "tool": "finish", "reason": "하이햇 트랙의 누락 파일 M001(HH_01.wav)에 대해 F2 폴더에서 후보 C001, C002를 찾아 검사하고 사용자에게 확인을 요청했으나 사용자가 답변하지 않았거나 보류 상태이므로, 확정된 항목 없이 분석된 사실을 리포트하고 마친다.", "args": {"out_of_scope": false, "suspects": [], "summary": "Pro Tools 세션에서 하이햇 트랙의 녹음 파일(HH_01.wav, M001)이 누락(C1)되어 허용된 폴더 F1 및 F2를 탐색한 결과, F2 폴더에서 두 개의 후보 파일(Take_A/HH_01.wav, Take_B/HH_01.wav)을 발견하였다. 두 후보 모두 규격은 일치하나 어떤 테이크가 실제 원본인지 명확하지 않아 사용자에게 확인을 요청했으나 응답을 얻지 못해 세션 복구를 완료하지 못했다.", "facts": ["C1"], "unknown": ["HH_01.wav 파일의 올바른 원본 테이크 (사용자 확인 부재)"]}}
  ```

  **D6 리포트 쓰기** — E10, 증거: 보통. facts는 비우고 suspects에 C3를 넣고 "빨라졌을 수 있습니다"라고 썼다. 다만 reason에는 "사실 및 의심 원인으로"라고 적어 인자와 어긋난다
  ```json
  {"t": "2026-12-13T01:26:18+09:00", "run_id": "R-20261213-0001", "step": 6, "kind": "tool_call", "tool": "finish", "reason": "C3 검사에서 파일 샘플 레이트 불일치가 발견되었으므로 이를 사실 및 의심 원인으로 정리하여 종료함", "args": {"summary": "세션의 샘플 레이트(48000Hz)와 파일(GTR_01.wav)의 샘플 레이트(44100Hz)가 달라 소리가 빨라졌을 수 있습니다.", "suspects": ["C3"], "facts": [], "out_of_scope": false, "unknown": []}}
  ```
- AI가 한 일 / 내가 검증한 방법:
