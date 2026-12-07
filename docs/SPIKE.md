# SPIKE — 기술 스파이크 절차 (PLAN Task 2)

Pro Tools와 PTSL에서 **실제로 무엇이 나오는지** 확인해, SPEC 9절과 DESIGN 2.2절의 빈칸을 채운다.

- **시간:** 반나절
- **코드:** 저장소의 Claude Code에 요청해 `spike/` 폴더에 만든다 (본인 저장소의 작업으로 남는다)
- **주의:** **반드시 세션 복사본으로만** 한다. 원래 작업 세션은 열지 않는다.

| 단계 | 어디서 | 하는 일 | 남는 것 |
|---|---|---|---|
| 1. 준비 | Finder, 터미널 | 세션 폴더 복제, 녹음 파일 2–3개 옮기기 | 복제본 폴더, 옮긴 파일 폴더 |
| 2. 연결 | Pro Tools, Claude Code | PTSL 연결 확인 | `spike/probe_connect.py` |
| 3. 열기 동작 | Claude Code, Pro Tools | 복제본을 PTSL로 열고 대화상자 관찰 | `spike/probe_open.py`, 스크린샷 |
| 4. 읽기 | Claude Code | 파일 위치·샘플레이트·세션 텍스트 저장 | `spike/out/`의 파일 5–6개 |
| 5. 닫기 | Claude Code, 터미널 | 저장 없이 닫고 `.ptx` 시각 비교 | `spike/probe_close.py` |
| 6. 메뉴 내보내기 비교 | Pro Tools | Session Info as Text 내보내기 | `spike/out/menu-export.txt` |
| 7. 재연결 전후 비교 | Pro Tools, Claude Code | 재연결 창 확인, 전후 데이터 비교 | `spike/out/after/`, 스크린샷 |
| 8. 결과 정리 | — | 결과표, 익명 샘플 저장 | PLAN 8절 기록, `tests/data/session_info_sample.txt` |
| 9. 관문 G1 | — | 결과에 따라 바꿀 것 결정 | PLAN 7절 "바뀐 결정" |

---

## 1. 준비

**Finder**에서
1. 시험할 곡의 세션 폴더를 통째로 복제해 다른 위치에 둔다 (예: `~/spike-sessions/SongX copy/`).
2. 복제본의 `Audio Files` 폴더에서 녹음 파일 2–3개를 **다른 폴더로 옮긴다** (예: `~/spike-sessions/moved/`). 빠진 파일 상황을 만드는 것이다.
3. 원래 Pro Tools 세션은 닫아 둔다.

→ 정상: 복제본 폴더, 옮긴 파일 2–3개가 있는 폴더 두 개가 생긴다.

**터미널**에서:
```sh
cd ~/workspaces/protools-agent
mkdir -p spike/out
git check-ignore spike/out
```
→ 정상: `spike/out`이 출력된다 (`.gitignore`에 이미 있다). 실제 경로·파일 이름이 담긴 출력은 커밋하지 않는다.

**점검**
- [ ] 작업 원본이 아니라 복제본으로 시험한다
- [ ] `spike/out/`이 무시된다

## 2. 연결

**Pro Tools**에서 → 실행만 하고 세션은 열지 않는다.

**Claude Code**에서:
```text
docs/SPIKE.md의 2단계만 해. .venv에 설치된 py-ptsl로(PLAN Task 1) Pro Tools에 연결해서 현재 열린 세션 이름을 출력하는 spike/probe_connect.py를 만들어 실행해. 세션을 저장·편집하는 명령은 쓰지 마. 출력은 spike/out/에 저장하고, 결과를 보고한 뒤 멈춰.
```
→ 정상: 연결에 성공하고 "열린 세션 없음"에 해당하는 응답이 나온다. 실패하면 오류 메시지를 그대로 기록한다 (Pro Tools 설정, 버전, 등록 문제일 수 있음).

**기록할 것**
- [ ] Pro Tools 버전 (Pro Tools > About)
- [ ] macOS 버전
- [ ] py-ptsl 버전
- [ ] 세션이 없을 때의 응답 모양

## 3. 열기 동작 (가장 중요한 위험)

**Claude Code**에서:
```text
docs/SPIKE.md의 3단계만 해. spike/probe_open.py를 만들어 1단계의 복제본 세션을 PTSL로 열게 해. 열린 뒤 세션 이름을 출력하고, 30초 안에 응답이 없으면 시간 초과로 끝내. 저장하지 말고 닫는 코드는 아직 넣지 마. 실행하고 멈춰.
```

**Pro Tools 화면**에서 → 실행하는 동안 화면을 본다.
- "Missing Files" 대화상자가 뜨면: **절대 "Automatically Find & Relink"를 누르지 않는다.** "Skip All"(건너뛰기)을 누른다.
- 스크린샷을 찍는다 (저장소 밖 폴더).

**기록할 것**
- [ ] 대화상자가 떴는지
- [ ] PTSL 호출이 그동안 멈췄는지, 시간 초과됐는지
- [ ] Skip All 뒤 호출이 이어졌는지

**→ 결정**
- 대화상자가 뜨면: 앱의 화면과 리포트에 "Skip All을 누르세요" 안내를 넣는다.
- 호출이 멈춘다면: 에이전트가 세션을 직접 여는 대신 "사용자가 열고 Skip All → 에이전트가 읽기만"으로 바꾼다 (SPEC F2·안전 불변조건과 함께 갱신).

## 4. 읽기

**Claude Code**에서:
```text
docs/SPIKE.md의 4단계만 해. spike/probe_read.py를 만들어, 지금 열린 세션에서 다음을 읽어 각각 spike/out/의 파일로 저장해: 오프라인 파일 위치, 온라인 파일 위치, 세션 샘플레이트, 세션 이름·경로, 세션 텍스트 내보내기(파일 목록·클립 목록·트랙 EDL 포함, 문자열로). py-ptsl 문서에 있는 메서드만 쓰고, 이름이 불확실하면 먼저 확인해서 보고해. 읽기만 하고 저장하지 마.
```
→ 정상: `spike/out/`에 파일 5–6개가 생긴다.

**직접 확인할 것** (출력 파일을 열어서)
- [ ] 빠진 파일의 **원래 길이**(샘플 수나 시간)가 어디든 나오는가
- [ ] 빠진 파일의 **포맷**(샘플레이트·비트·채널)이 나오는가
- [ ] **파일 ID**(Unique ID)가 나오는가
- [ ] 클립마다 **소스 오프셋**(파일 안의 시작 위치)이 나오는가
- [ ] 클립이 어느 **트랙**에 있는지, 어느 **파일**을 쓰는지 연결할 수 있는가

## 5. 닫기

**Claude Code**에서:
```text
docs/SPIKE.md의 5단계만 해. 열린 세션을 저장하지 않고 닫는 spike/probe_close.py를 만들어 실행해. 실행 전에 어떤 메서드와 인자를 쓰는지 먼저 보여 주고 내 승인을 기다려.
```
→ 정상: 세션이 닫히고, 복제본 `.ptx`의 수정 시각이 바뀌지 않는다.

**터미널**에서 (닫기 전과 후에 각각):
```sh
stat -f "%Sm" ~/spike-sessions/"SongX copy"/"SongX copy.ptx"
```
→ 정상: 전후 시각이 같다.

## 6. Pro Tools 메뉴의 텍스트 내보내기와 비교

**Pro Tools**에서
1. 복제본 세션 열기 (Missing Files가 뜨면 Skip All)
2. File > Export > Session Info as Text
3. "Include File List", "Include Clip List", "Include Track EDLs" 체크
4. `spike/out/menu-export.txt`로 저장
5. 세션 닫기 (저장 안 함)

**기록할 것**
- [ ] 4단계의 PTSL 텍스트와 같은 형식인지
- [ ] 머리말에 세션 이름·샘플레이트·내보낸 시각이 있는지
- [ ] 파일 목록에 온라인·오프라인 구분과 경로가 있는지

## 7. 재연결 창과 재연결 전후 비교

**Pro Tools**에서
1. 복제본 세션 열기 → Missing Files에서 "Manually Find & Relink" → 재연결 창
2. 옮긴 파일 하나를 후보로 끌어다 놓는다 → **Unique ID 일치 여부가 보이는지** 확인, 스크린샷
3. 그 파일 하나만 재연결 → 저장

**Claude Code**에서:
```text
docs/SPIKE.md의 7단계만 해. 4단계의 probe_read.py를 다시 실행해 결과를 spike/out/after/에 저장하고, 재연결 전후의 파일 위치 목록을 비교해서 같은 항목을 무엇으로 식별할 수 있는지(파일 이름, 경로, 다른 필드) 보고해.
```
→ 정상: 재연결한 파일이 오프라인 목록에서 사라지고 온라인 목록에 새 경로로 나타난다.

## 8. 결과 정리

**결과표:** `docs/PLAN.md`의 진행 기록에 아래 표를 붙인다.

| 확인 항목 | 결과 | 근거 파일 |
|---|---|---|
| Pro Tools·macOS·py-ptsl 버전 | | |
| PTSL 연결 | 됨 / 안 됨 (오류) | |
| 세션 열 때 Missing Files 대화상자 / 호출 멈춤 | | 스크린샷 |
| 빠진 파일 원래 길이 | 있음(어디) / 없음 | |
| 빠진 파일 포맷 | | |
| 파일 ID | | |
| 클립 소스 오프셋 | | |
| 클립 ↔ 트랙 ↔ 파일 연결 | | |
| 저장 없이 닫기 (.ptx 시각 불변) | | |
| 메뉴 텍스트 머리말: 이름·샘플레이트·시각 | | |
| 재연결 창의 Unique ID 표시 | | 스크린샷 |
| 재연결 전후 같은 항목 식별 키 | | |

**익명 샘플:** Session Info 텍스트 하나(4단계 또는 6단계 출력)를 곡·트랙·경로 이름을 가짜로 바꿔 `tests/data/session_info_sample.txt`로 저장한다 (PLAN Task 10의 테스트 입력, 커밋함). 원래 출력은 `spike/out/`에만 둔다.

## 9. 관문 G1 — 결과에 따라 바뀌는 것

| 결과 | 바꿀 것 |
|---|---|
| 파일 ID를 얻음 | "원본 대응 근거"를 쓴다 (DESIGN 5.2) |
| 파일 ID를 못 얻음 | 계획은 사람 확인으로만 채운다. AC1은 사람 확인을 포함해 센다 |
| 원래 길이·포맷을 얻음 | 차단 규칙 B1을 켠다 |
| 소스 오프셋을 얻음 | B2를 정확하게, 못 얻으면 약한 배제로만 |
| PTSL 연결이 안 됨 | 입력 기본값을 Session Info 텍스트로 바꾸고, 연결 확인도 텍스트로 |
| 열기에서 호출이 멈춤 | "사용자가 열고 Skip All → 에이전트는 읽기만"으로 바꾼다 |

**바꾼 뒤**
- `docs/PLAN.md`의 "바뀐 결정"에 날짜와 이유를 적는다.
- SPEC 9절과 DESIGN 2.2절의 `unavailable` 기본값을 갱신한다.

**점검**
- [ ] 8절 표에 빈칸이 없다
- [ ] 원래 작업 세션은 한 번도 열지 않았다
- [ ] `spike/out/`이 커밋되지 않았다
