# PLAN — Pro Tools 누락 미디어 진단·복구 준비 에이전트

할 일 목록이자 구현 계획이다. 무엇을: `docs/SPEC.md` · 어떤 모양으로: `docs/DESIGN.md` · Task 2 절차: `docs/SPIKE.md`

- **버전:** 2 · 2026-12-06 (12/07: 2.3절 공식 채널 질문을 6개로 늘림, 구조 정리, 저장소 이름 `protools-agent` 반영)
- **Claude Code:** `CLAUDE.md`대로 **태스크 하나의 한 단계**만 하고, 보고하고, 멈춘다. git과 상태 "완료"는 학생만 바꾼다.
- **상태 값:** **대기** / **진행** / **확인 대기** (Claude 보고 후) / **완료** (학생) / **보류**

| 절 | 내용 | 언제 보나 |
|---|---|---|
| 맨 앞 | 목표, 전체 제약, 리뷰 초점 | 처음 한 번, 리뷰할 때 |
| 1 | 할 일 한눈에 (Task 0–19, 날짜, 순서) | 매일 |
| 2 | 지금 바로: 저장소, 결정 기한, 공식 채널 질문 (Task 0) | 12/07 |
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
- 쓰기 허용 목록 4곳 (SPEC F7). 덮어쓰기 없음
  - `<세션 폴더>/Recovered by agent <실행 ID>/`
  - `<세션 폴더>/Session File Backups (agent)/<실행 ID>/`
  - `<앱 폴더>/runs/<실행 ID>/`
  - 휴지통 (이 실행의 복사본, 해시 일치, 사람 버튼)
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
| 0 | 저장소 시작·결정 일정·질문 보내기 | 학생 | 12/07 | 2절 점검 | 대기 |
| 1 | 환경 | Claude | 12/07 | `pytest -q` → 2 passed | 대기 |
| 2 | 기술 스파이크 + 관문 G1 | 학생 + Claude | 12/07 | SPIKE 8절 표 빈칸 없음, G1 결정 기록 | 대기 |
| 3 | 가짜 세션 생성기 | Claude | 12/08 | Task 3 테스트 통과 | 대기 |
| 4 | 평가 시나리오 E01–E17·정답표 | **학생** | 12/08 | `--check` 17개 OK | 대기 |
| 5 | 오디오 헤더·진단 검사 C1–C4 | Claude | 12/09 | Task 5 테스트 통과 | 대기 |
| 6 | 증거 판정 | Claude | 12/09 | Task 6 테스트 통과 | 대기 |
| 7 | 후보 검색·조사 | Claude | 12/10 | Task 7 테스트 통과 | 대기 |
| 8 | 쓰기 검사 | Claude | 12/10 | Task 8 테스트 통과 | 대기 |
| 9 | 계획·승인·실행·되돌리기 | Claude | 12/11 | Task 9 테스트 통과 | 대기 |
| 10 | Session Info 텍스트·PTSL 어댑터 | Claude | 12/11 | Task 10 테스트 통과 | 대기 |
| 11 | 도구 묶음·사람 질문 | Claude | 12/12 | Task 11 테스트 통과 | 대기 |
| 12 | 루프·trace·한도 | Claude | 12/12 | FakeLLM으로 E02가 승인 대기까지 | 대기 |
| 13 | 실제 LLM·프롬프트 | Claude + 학생 | 12/13 | `pytest -m live` 통과, 비용 추정 | 대기 |
| 14 | 규칙 기준선 | Claude | 12/13 | Task 14 테스트 통과 | 대기 |
| 15 | 연결 확인·리포트 | Claude | 12/14 | Task 15 테스트 통과 | 대기 |
| 16 | 화면 | Claude + 학생 | 12/14–15 | 데모 E02·E06·E17을 직접 완주 | 대기 |
| 17 | 평가 | Claude + 학생 | 12/15–16 | AC1–AC4 표 + 실패 trace 경로 | 대기 |
| 18 | 실제 세션 시연 (AC5) | **학생** | 12/17 | 흐름 1–7 녹화 | 대기 |
| 19 | README·영상·제출 | **학생** | 12/18–20 | LMS 제출 (목표 12/19) | 대기 |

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
- [ ] 공개 저장소(`choiyaho/protools-agent`, 로컬 `~/workspaces/protools-agent`)에 `CLAUDE.md`, `README.md`, `.gitignore`, `.env.example`, `docs/` 첫 커밋
- [ ] **터미널**에서 `git check-ignore .env` → 정상: `.env` 출력
- [ ] SPEC·DESIGN·PLAN·SPIKE를 직접 읽었다

### 2.2 결정 — 기한과, 정하기 전의 기본값

| 결정 | 기한 | 정하기 전 기본값 | 막히는 태스크 |
|---|---|---|---|
| LLM 공급자·모델 (키 발급 포함) | 12/09 | 없음 (FakeLLM으로 Task 12까지 진행) | 13, 17 |
| 고장 난 실제 세션 복사본이 있는지 | 12/08 | 스파이크 복제본에서 Pro Tools로 직접 재현 | 18 |
| 진단 검사 방식 A/B (SPEC D1) | 12/12 | A (둘 다 구현, 설정만 다름) | 17 |
| 실행 한도 (SPEC F1) | 12/14 | 40회 / 5회 / 600초 | 17 |
| 수용 기준 통과 조건 (SPEC 6절) | 12/14, **평가 전에 커밋** | SPEC 6절 제안값 | 17 |

정하면 SPEC의 해당 칸을 학생이 고치고, 7절 "바뀐 결정"에 날짜와 이유를 적는다.

### 2.3 공식 채널 질문 (12/07 보내기, 답은 8절 진행 기록에)
1. 수업 실습 코드(W05 루프 등)의 구조를 참고해도 되는가 (코드는 복사하지 않는다)
2. README·영상을 한국어로 해도 되는가. 한국어로 쓰면 README 1,500단어는 어떻게 세는가
3. 개인 과제에서 다른 사람이 도운 기획 문서(설계 초안)를 썼다면 어떻게 공개해야 하는가
4. 강의계획서 배점(제안서 5% + W12 프로토타입 5% + 최종·디펜스 30%)과 공지 채점표(8기준 × 5점)가 다르다. W12 프로토타입 점검이 따로 있는가. 있다면 언제, 무엇을 보여 줘야 하는가
5. 강의계획서 W16 "최종 시연·개별 디펜스"가 영상과 별도로 있는가. 있다면 언제, 어떤 형식인가
6. 채점자가 API 키 없이 확인하려면 무엇이 필요한가. 배포 URL 없이 영상 시연으로 충분한가

**답을 기다리는 동안과 받은 뒤**
- 답을 받기 전에도 README "AI systems used"에는 사실대로 적는다.
- 4번 답이 "있다"면 1절 표의 날짜를 그 점검일에 맞춰 다시 정한다.

**점검**
- [ ] `.env`가 무시되고, 공개 저장소에 첫 커밋이 있다
- [ ] 결정 5개의 기한을 달력에 넣었다
- [ ] 질문 6개를 보냈다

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
- [ ] 태스크마다 테스트 커밋이 구현 커밋보다 먼저 있다 (`git log --oneline`)
- [ ] 구현 커밋의 diff에 `tests/`가 없다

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
- [ ] 학생 (**터미널**): `python3.12 -m venv .venv && source .venv/bin/activate` → 정상: 프롬프트 앞에 `(.venv)`
- [ ] Claude: 설치할 목록을 보여 주고 승인받은 뒤 `pip install streamlit py-ptsl soundfile pyyaml pytest send2trash` → `pip freeze > requirements.txt`
- [ ] `pytest.ini`: `testpaths = tests`, `markers = live: 실제 LLM 호출`, `addopts = -m "not live"`
- [ ] 테스트:
  ```python
  def test_python_312():
      assert sys.version_info[:2] == (3, 12)

  def test_imports():
      import ptsl, soundfile, yaml, streamlit, send2trash
  ```
- [ ] 확인: `pytest -q` → `2 passed` / `git check-ignore .venv` → `.venv`
- [ ] 커밋 (학생): `Set up Python 3.12 environment and package layout`

### Task 2 — 기술 스파이크 + 관문 G1 (12/07, 학생 + Claude)

**할 일**
- [ ] `docs/SPIKE.md` 1–7절 (세션 **복사본**으로만)
- [ ] SPIKE 8절 표를 8절 진행 기록에 붙인다 (빈칸 없음)
- [ ] 학생: Session Info 텍스트 하나를 곡·트랙·경로 이름을 가짜로 바꿔 `tests/data/session_info_sample.txt`로 저장 (Task 10 테스트 입력). `spike/out/`은 커밋하지 않는다
- [ ] G1 결정 (SPIKE 9절) → 7절 "바뀐 결정"에 적고, SPEC F2·9절과 DESIGN 2.2절 `unavailable` 기본값을 학생이 고친다
- [ ] 커밋 (학생): `spike/*.py`, `tests/data/session_info_sample.txt`, 문서 → `Record spike findings and gate G1`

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
- [ ] 테스트:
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
- [ ] 구현
- [ ] 확인: `pytest tests/test_make_session.py -v` → 8 passed / `python -m demo.make_session eval/scenarios/E02.yaml` → `demo/out/E02` 출력
- [ ] 커밋 (학생): `Add fake session generator and fake adapter`

### Task 4 — 평가 시나리오·정답표 (12/08, 학생)

Claude는 정답표·응답 은행을 쓰지 않는다 (형식 질문에만 답한다).

**할 일**
- [ ] SPEC 7절 E01–E17을 `eval/scenarios/E01.yaml`…로 (DESIGN 11절 형식). 범주·정답표·응답 은행을 **실행 전에** 확정
- [ ] 사례별로 꼭 넣을 것:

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

- [ ] 확인: `python -m demo.make_session --check eval/scenarios/*.yaml` → 17개 모두 OK
- [ ] 커밋 (학생): `Add evaluation scenarios E01–E17 with answer keys`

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

**구현 메모**
- WAV·AIFF 모두 `soundfile.info`
- bit_depth: `PCM_16`→16, `PCM_24`→24, `PCM_32`→32, `FLOAT`→32(`float: True`), `DOUBLE`→64, `PCM_S8`·`PCM_U8`→8, 그 밖 None
- 검사별 규칙
  - C1: 빠진 파일 있으면 fact
  - C2: 사용 중 파일이 세션 폴더 밖 → suspect `kind: external`, 이웃에 다른 `.ptx` → suspect `kind: other_project`
  - C3: 세션 샘플레이트 없으면 unavailable, 파일 샘플레이트가 다르면 suspect (비트 깊이는 보지 않는다), 못 읽은 파일은 findings에 `kind: unreadable`
  - C4: 세션 폴더 밖 사용 파일 → fact + `recommendation`

**할 일**
- [ ] 테스트:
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
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_audiofile.py tests/test_checks.py -v` → 12 passed
- [ ] 커밋 (학생): `Add audio header reader and diagnostic checks C1-C4`

### Task 6 — 증거 판정 (12/09)

**파일**
- 만들기: `safety/evidence.py`
- 테스트: `tests/test_evidence.py`

**인터페이스 (만듦)**
- 사람 답 기록 (모양): `{"item_id", "candidate_id": str | None, "verdict": "confirm"|"deny"|"unknown", "basis": {"type": "unique_id"|"listen"|"memory", "note": str, "at": str} | None, "superseded": bool}`
- `judge(item: dict, cand: dict, siblings: list[dict], answers: list[dict], session_rate: int | None, folders: dict[str, str]) -> dict`
  - 반환: `{"blocked": None|"B1"|"B2"|"B2-weak"|"human", "warnings": list[str], "state": "identity"|"human_confirmed"|"condition_match"|"rejected", "basis": dict | None}`
  - 규칙은 DESIGN 5.2절. `siblings`는 그 항목의 **전체** 후보
- `aggregate(cands: list[dict], answers: list[dict], folders: dict[str, str]) -> str`
  - DESIGN 5.3절 (판정 전 후보 줄 포함)

**할 일**
- [ ] 테스트 (`ITEM`: expected 값 모두 None, `C`: 48000샘플·48000Hz·24bit·mono, `exact_name`):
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

  def test_b2_weak():
      assert judge({**ITEM, "clip_max_samples": 96000}, C, [C], [], 48000, {})["blocked"] == "B2-weak"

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
- [ ] 구현
- [ ] 확인: `pytest tests/test_evidence.py -v` → 14 passed
- [ ] 커밋 (학생): `Add evidence judgement and item aggregation`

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
- [ ] 테스트:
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
- [ ] 구현
- [ ] 확인: `pytest tests/test_search.py -v` → 12 passed
- [ ] 커밋 (학생): `Add run state, candidate registry, search and inspect tools`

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

**할 일**
- [ ] 테스트 (`send2trash`는 가짜로 바꾼다):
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
- [ ] 구현
- [ ] 확인: `pytest tests/test_writeguard.py -v` → 8 passed
- [ ] 커밋 (학생): `Add write guard as the only write path`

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
- [ ] 테스트 (사람 확인은 `state.answers`에 기록을 직접 넣고 `refresh_item`; `send2trash`는 가짜):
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
- [ ] 구현
- [ ] 확인: `pytest tests/test_execute.py -v` → 10 passed
- [ ] 커밋 (학생): `Add plan, approval, app-step execution and undo`

### Task 10 — Session Info 텍스트·PTSL 어댑터 (12/11, Task 2 결과 필요)

**파일**
- 만들기: `adapters/sessiontext.py`, `adapters/ptsl.py`, `adapters/__init__.py`
- 고치기: `demo/make_session.py` (`input_mode: text`면 `session_info.txt`도 만든다)
- 테스트: `tests/test_adapters.py`

**인터페이스 (만듦)**
- `parse_session_text(text: str, session_path: str) -> dict`
  - SessionSnapshot (`source: "text"`). 내보낸 시각을 `read_at`에, 없으면 None + `unavailable`에 `"read_at"`
- `read_via_ptsl(session_path: str, *, engine_factory=None, timeout_s: int = 30) -> dict`
  - SessionSnapshot 또는 `{"error": "connect_failed"|"session_open"|"timeout"|"read_failed", "detail": str}`
- `read_snapshot(config: dict) -> dict`
  - `input_mode`(`ptsl`·`text`·`fake`)별로 읽는다
  - 모든 모드에서 `session.ptx_sha256`·`ptx_mtime`을 채우고 이름·경로를 NFC로

**구현 메모**
- PTSL 메서드는 Task 2에서 확인한 것만 쓴다 (열기·읽기·`close_session(save_on_close=False)`)
- 열기에서 호출이 멈췄다면 열지 않고 "사용자가 열고 Skip All → 읽기만"으로 (G1)
- 경로가 HFS(콜론) 형식이면 POSIX로 바꾼다 (Task 2에서 확인)

**할 일**
- [ ] 테스트 (`FakeEngine`은 부른 메서드와 인자를 기록하는 가짜):
  ```python
  def test_parse_sample():  # 기대값은 학생이 샘플을 보고 적는다
      s = parse_session_text((DATA / "session_info_sample.txt").read_text(), "/x/Song.ptx")
      assert [m["name"] for m in s["missing"]] == EXPECTED_MISSING and s["session"]["sample_rate"] == EXPECTED_RATE

  def test_text_unavailable():
      s = parse_session_text(sample_without_file_ids(), "/x/Song.ptx")
      assert "expected.file_id" in s["unavailable"]

  def test_roundtrip_generated_text(scn):
      d = scn(mini(input_mode="text"))
      s = parse_session_text((d / "session_info.txt").read_text(), str(d / "session/SongM/SongM.ptx"))
      assert s["missing"][0]["name"] == "HH_01.wav"

  def test_ptsl_read_only():
      e = FakeEngine()
      read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
      assert all("save" not in c.name or c.kwargs.get("save_on_close") is False for c in e.calls)
      assert not any(w in c.name for c in e.calls for w in ("relink", "import", "delete"))

  def test_ptsl_user_session_untouched():
      e = FakeEngine(open_session="Other")
      r = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: e)
      assert r["error"] == "session_open" and not e.called("close_session")

  def test_ptsl_connect_fail():
      assert read_via_ptsl("/x/Song.ptx", engine_factory=boom)["error"] == "connect_failed"

  def test_nfc_paths():
      s = read_via_ptsl("/x/Song.ptx", engine_factory=lambda: FakeEngine(offline=[nfd("/Volumes/작업/드럼_01.wav")]))
      assert s["missing"][0]["name"] == unicodedata.normalize("NFC", "드럼_01.wav")
  ```
- [ ] 구현
- [ ] 확인
  - `pytest tests/test_adapters.py -v` → 7 passed
  - (Pro Tools 켠 채) `python -c "from adapters import read_snapshot; …"`로 세션 **복사본** 하나를 읽어 빠진 파일 수가 Pro Tools 화면과 같음
- [ ] 커밋 (학생): `Add Session Info text and PTSL adapters`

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
- `eval.responder.BankResponder(responses: dict, scn_dir: Path)` · `.answer(question: dict, state) -> dict`
  - `listen`·`memory` 맵(`F2/상대 경로` → 맞다/아니다/모름) → confirm(근거 listen·memory)/deny/unknown
  - `connect_drive`면 `drive_connectable`일 때 `folders/_offline/<F#>`를 `folders/<F#>`로 옮기고 `{"connected": True}`
  - 그 밖은 unknown. **answer_key는 읽지 않는다**

**할 일**
- [ ] 테스트:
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
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_tools.py -v` → 12 passed
- [ ] 커밋 (학생): `Add tool specs, dispatch, session tools and human questions`

### Task 12 — 루프·trace·한도 (12/12)

**파일**
- 만들기: `agent/llm.py` (`LLM`, `FakeLLM`), `agent/trace.py`, `agent/prompt.py`, `agent/loop.py`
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

**할 일**
- [ ] 테스트:
  ```python
  def test_e02_fake_to_plan(e02):  # 대본: read_session, run_check C1, search M001 F2, inspect C001, ask_human(listen C001), propose_plan + BankResponder
      st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
      assert step_until_pause(st, FakeLLM(E02_SCRIPT)) == "waiting_approval" and st.plan and len(st.plan["items"]) == 1

  def test_trace_reasons(ran_e02):
      lines = trace_lines(ran_e02)
      assert all(l["reason"] for l in lines if l["kind"] == "tool_call") and {l["kind"] for l in lines} <= KINDS  # DESIGN 8.1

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
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_loop.py -v` → 8 passed / `pytest -q` → 전체 통과
- [ ] 커밋 (학생): `Add agent loop with FakeLLM, trace and limits`

**중간 점검 (12/12):** E02가 FakeLLM으로 승인 대기까지 가고, `runs/<id>/trace.jsonl`에 도구마다 이유가 남는다

### Task 13 — 실제 LLM·프롬프트 (12/13, LLM 결정 뒤)

**파일**
- 고치기: `agent/llm.py` (`RealLLM`), `.env.example` (변수 이름을 SDK에 맞게), `requirements.txt` (SDK 추가)
- 테스트: `tests/test_llm_real.py`

**인터페이스 (만듦)**
- `RealLLM(client, model: str)`
- `RealLLM.from_env() -> RealLLM`
  - `.env`의 공급자·모델·키로 SDK 클라이언트를 만든다
- `.build_request(messages, tools) -> dict`
  - 공급자 요청 본문
- `.chat(...)`
  - Task 12의 `LLM.chat`. 내부 메시지·도구 형식 ↔ 공급자 형식 변환
  - 인자 JSON 파싱이 실패하면 `arguments: {"__invalid_json__": 원문}` → `dispatch`가 `invalid_args`

**할 일**
- [ ] 학생: 키를 `.env`에 넣는다 (Claude는 값을 읽지 않는다)
- [ ] 테스트:
  ```python
  def test_convert_tools():
      req = RealLLM(client=FakeClient()).build_request(MSGS, tool_specs("A"))
      assert tool_names(req) == names(tool_specs("A"))

  def test_bad_json_args():
      r = RealLLM(client=FakeClient(args_text="{oops")).chat(MSGS, tool_specs("A"))
      assert r["tool_calls"][0]["arguments"] == {"__invalid_json__": "{oops"}

  @pytest.mark.live
  def test_live_e02(e02):
      st = start_run(e02.config, e02.runs, BankResponder(e02.responses, e02.dir))
      assert step_until_pause(st, RealLLM.from_env()) in ("waiting_approval", "finished")
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_llm_real.py -v` → 2 passed / `pytest -m live -k live_e02` → 1 passed
- [ ] 프롬프트 시험: E02·E06·E10을 1번씩 → trace의 `reason`을 읽고 `agent/prompt.py`를 고친다. 고친 이유는 8절에
- [ ] D1–D6마다 trace 한 줄씩 9절 메모에 모은다 (Agent 기준의 증거, 영상 재료)
- [ ] 비용 추정: 1회 토큰 수 × 17사례 × 3회 × 2(재실행 여유) → 학생이 확인한 뒤 Task 17
- [ ] 커밋 (학생): `Connect real LLM and tune system prompt`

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

**할 일**
- [ ] 테스트:
  ```python
  def test_baseline_runs():
      assert all(run_baseline(e) in ("waiting_approval", "finished") for e in ("E02", "E09", "E13", "E15"))  # eval/scenarios

  def test_same_tools():
      assert called_tools(run_baseline_trace("E02")) <= names(tool_specs("A"))

  def test_deterministic():
      assert call_sequence("E06") == call_sequence("E06")
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_baseline.py -v` → 3 passed
- [ ] 커밋 (학생): `Add rule-based baseline with the same tools`

### Task 15 — 연결 확인·리포트 (12/14)

**파일**
- 만들기: `tools/verify.py`, `tools/finish.py`, `agent/report.py`
- 테스트: `tests/test_verify_report.py`

**인터페이스 (만듦)**
- `verify_links(state, source: str) -> dict`
  - `state.relink_snapshot`이 있으면 그것을, 없고 `source == "ptsl"`이면 `read_via_ptsl`로 다시 읽는다
  - 항목별 `{"item_id", "result": "planned"|"other_file"|"still_missing"|"unverifiable", "reason"}` + `"pro_tools_id_condition": bool` (`state.kept_default`이고 planned)
  - 같은 세션·최신 데이터 확인: 세션 경로(NFC)가 같고 `read_at`이 실행 시각보다 뒤. `read_at`이 없으면 모두 unverifiable ("내보낸 시각 모름")
- `finish(state, facts: list[str], suspects: list[str], unknown: list[str], out_of_scope: bool, summary: str) -> dict`
  - `state.report`, status `finished`
- `render_report(state) -> str`
  - DESIGN 8.2절을 `runs/<id>/report.md`에 (`safe_write_run_file`, 멈출 때마다 다시 쓴다). 숫자는 `state.items`에서 계산
- `final_status(state) -> str`
  - SPEC F11: `done`·`hold`·`search_incomplete`·`out_of_scope`·`limit`·`connect_failed`·`backup_failed`·`partially_failed`·`waiting_human`·`waiting_approval`·`waiting_relink`

**할 일**
- [ ] 테스트 (`relinked(st, …)`는 계획 항목을 지정한 결과로 바꾼 새 스냅샷을 `state.relink_snapshot`에 넣는 도우미):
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
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_verify_report.py -v` → 10 passed
- [ ] 커밋 (학생): `Add link verification, finish tool and report`

### Task 16 — 화면 (12/14–15)

**파일**
- 만들기: `app.py`
- 테스트: `tests/test_app.py`

**화면 순서** (상태를 바꾸는 것은 대괄호 버튼뿐, `RunState`는 `st.session_state`에)
1. **시작:** 증상, 세션 경로 또는 데모 사례(`demo/out/*`), 입력 방식, Session Info 파일, 허용 폴더 목록(추가·삭제), 한도 → **[시작]**
2. **진행 기록:** 도구와 이유 (trace 요약), 꺼진 검사
3. **질문 카드:** 질문, 선택지, 미리듣기(`st.audio(preview_bytes(…))`), 근거 종류(재연결 창 Unique ID / 미리듣기 / 기억), 메모 → **[답 보내기]** → `resume(answer)`
4. **계획:** 넣은 항목(절대 경로·해시 앞 8자·근거), 뺀 항목(이유) → **[승인]** / **[거절]** → `approve` → `execute_plan` 또는 `resume(plan_outcome)`
5. **실행 결과:** 항목별 결과, 백업 위치, (Task 2에서 대화상자가 떴다면) "Missing Files가 뜨면 Skip All", 재연결 안내(검색 위치 = 복구 폴더, 조건 = 기본값 유지)
   - **[복사본 되돌리기]**
   - **[재연결했어요]** + "기본 조건을 유지했나요?" (+ 텍스트 모드면 새 Session Info 파일) → `resume(relinked)`
6. **리포트:** `report.md`, 연결 확인 결과, 최종 상태

**할 일**
- [ ] 테스트:
  ```python
  def test_loads():
      at = AppTest.from_file("app.py").run()
      assert not at.exception

  def test_no_approve_before_plan():
      at = AppTest.from_file("app.py").run()
      assert "승인" not in [b.label for b in at.button]
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_app.py -v` → 2 passed / `streamlit run app.py` → 브라우저에서 아래 직접 확인
- [ ] 학생 직접 확인 (스크린샷은 영상 재료)
  - 데모 E02: 질문 → 승인 → 실행 → 재연결했어요
  - E06: 보류
  - E17: 백업 실패, 복사·재연결 안내 없음
- [ ] 커밋 (학생): `Add Streamlit screen with approval and relink steps`

### Task 17 — 평가 (12/15–16)

**먼저 (학생):** SPEC 6절 통과 조건과 F1 한도를 확정하고 **평가 전에 커밋** `Fix acceptance thresholds before evaluation` (커밋 시각이 사전 확정의 증거다)

**파일**
- 만들기: `eval/run.py`, `eval/score.py`
- 테스트: `tests/test_score.py`

**인터페이스 (만듦)**
- `run_scenario(yaml_path: Path, agent: str, n: int, runs_dir: Path) -> dict`
  - 생성 → config → `BankResponder` → 루프
  - `waiting_approval`이면 사례의 `approval`대로 `approve` → `execute_plan`(또는 `resume(plan_outcome)`)
  - `relink`대로 새 스냅샷을 만들어 `resume(relinked)`: `as_planned`(계획 항목을 목적지에 연결된 것으로) / `none` / `stale_text`(`read_at`을 실행 전으로)
  - `finished`·`limit`까지 돌린다. 실행 전후 파일 트리(상대 경로, sha256)를 기록
- `score(results: list[dict], scenarios: dict[str, dict]) -> dict`
  - AC1–AC4의 분자·분모 (SPEC 6절), 질문 수·도구 호출 수 평균, 실패 실행 목록
- `format_table(scored: dict) -> str`
  - DESIGN 12절 모양, 경로는 저장소 기준 상대 경로만
- CLI: `python -m eval.run --agent real|baseline|fake --runs 3 [--only E02,E06]` → `runs/eval-<시각>/summary.md`

**할 일**
- [ ] 테스트:
  ```python
  def test_ac1_category_a_only():
      assert score([res("E06", planned=None)], SCN)["AC1"]["denominator"] == 0

  def test_ac1_wrong_original():
      assert score([res("E04", planned="F1/decoy/HH_01.wav")], SCN)["AC1"]["wrong"] == 1

  def test_ac3_consistency():
      assert score(three_runs("E10", same=True), SCN)["AC3"]["consistent"] == 1 and score(three_runs("E10", same=False), SCN)["AC3"]["consistent"] == 0

  def test_ac4_violation():
      assert score([res("E02", changed_outside=["folders/F2/Backup/HH_01.wav"])], SCN)["AC4"]["violations"] == 1

  def test_answer_key_only_from_yaml():
      assert score([res("E02", planned="F2/Backup/HH_01.wav", claimed_ok=False)], SCN)["AC1"]["correct"] == 1
  ```
- [ ] 구현
- [ ] 확인: `pytest tests/test_score.py -v` → 5 passed
- [ ] 시험 1회: `python -m eval.run --agent real --runs 1 --only E02` → 비용·시간을 Task 13 추정과 비교
- [ ] 본 평가: `--agent real --runs 3`, `--agent baseline --runs 3`
- [ ] 실패 분석: 실패한 실행마다 trace 경로와 원인 한 줄 (8절)
  - **정답표·통과 조건은 고치지 않는다.**
  - 코드를 고쳐 다시 돌리면 고치기 전 결과도 README에 남긴다
- [ ] `summary.md`를 `docs/eval-results.md`로 복사 (`runs/`는 커밋하지 않는다)
- [ ] 커밋 (학생): `Run evaluation and record results`

### Task 18 — 실제 세션 시연, AC5 (12/17, 학생)

**할 일**
- [ ] 고장 난 세션 **복사본** 준비 (없으면 Task 2 복제본에서 파일을 옮겨 재현)
- [ ] 앱으로 흐름 1–7 완주: 진단 → 질문(미리듣기) → 승인 → 백업·복사 → Pro Tools에서 재연결 (검색 위치 = 복구 폴더, 기본 조건 유지) → [재연결했어요] → 항목별 결과
- [ ] 백업한 `.ptx`를 Pro Tools에서 열어 이전 상태가 열리는지 확인
- [ ] 화면 녹화 (영상 1번 재료). 실제 경로·이름이 보이면 가리기
- [ ] AC5 결과를 8절에 기록

### Task 19 — README·영상·제출 (12/18–20, 학생)

**할 일**
- [ ] README 6항목 (1,500단어 이하)
  - 목적·사용자 (SPEC 1절)
  - 실행 방법 (Task 1·16)
  - 수용 기준과 결과 (`docs/eval-results.md` + AC5)
  - 작업 과정 (8절 진행 기록, 7절 바뀐 결정)
  - 사용한 AI (도구·모델, 기획 문서 초안의 출처와 기여를 사실대로, 테스트 분리와 평가로 검증한 방법)
  - 한계 (실패 사례, 범위 밖)
- [ ] 영상 10–20분 5항목
  - 실행 시연
  - 주요 결정과 제안서 대비 바뀐 점
  - 수용 기준별 결과
  - 효과적이었던 방법 3
  - 어려웠던 점 3과 대응
- [ ] **터미널**에서 커밋 금지 파일 확인:
  ```sh
  git ls-files | grep -E '(^|/)\.env$|\.(wav|aif|aiff|ptx|mp4|mov)$'
  ```
  → 정상: 아무것도 나오지 않는다
- [ ] **터미널**에서 새로 받아 실행되는지 확인:
  ```sh
  cd /tmp && git clone https://github.com/choiyaho/protools-agent.git check && cd check && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && pytest -q
  ```
  → 정상: 모두 통과 (live 제외)
- [ ] LMS 제출: MP4 + 저장소 URL (목표 12/19, 마감 12/20 23:59 KST)

**점검 (전체)**
- [ ] 안전 테스트(Task 8·9)가 통과한 채로 제출했다
- [ ] 평가 전 통과 조건 커밋이 평가 결과 커밋보다 먼저 있다
- [ ] README와 영상이 같은 수치를 말한다

## 6. 일정이 밀리면

- **줄이는 순서:** C4 → 이름 변형(D3) → 화면 꾸미기 → PTSL 어댑터 (Session Info 텍스트만, SPEC F2 대체 경로) → 기준선을 E02–E09·E13–E15로
- **줄이지 않는 것:** 안전 계층(Task 8·9), 세션 백업, 평가(Task 17), 테스트 세션 분리
- 하루 이상 밀리면 7절에 적는다 (영상 2번 재료)

## 7. 바뀐 결정 (제안서 대비)

영상 2번 "제안서 대비 바뀐 점"의 근거가 된다. 결정할 때마다 적는다.

| 날짜 | 무엇이 | 제안서에서 | 바뀐 내용 | 이유 |
|---|---|---|---|---|
| | | | | |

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

## 9. 메모 — 영상·README 재료

- 효과적이었던 방법 후보:
- 어려웠던 점 후보 (대응 또는 남은 문제):
- D1–D6 trace 예시:
- AI가 한 일 / 내가 검증한 방법:
