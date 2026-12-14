# protools-agent
> Pro Tools 연결 누락 오디오 파일 진단·복구 준비 에이전트

<br>

## Purpose and intended user

Pro Tools 세션은 오디오가 저장되지 않고 오디오 파일을 각각 연결해서 모은 것입니다. <br>
오디오 파일의 드라이브를 옮기거나, 백업에서 세션을 열면 연결이 끊겨 트랙의 소리가 사라집니다. <br>
녹음 파일 이름은 "트랙 이름 + 번호"라서 다른 곡의 파일과 이름이 겹치기 쉽고, Pro Tools의 자동 찾기는 사용자에게 확인하지 않고 연결합니다. <br>
틀린 파일이 연결돼도 알아채기 어렵습니다.

이 앱은 Pro Tools로 곡 작업을 하는 사람을 위한 로컬 도구입니다.<br>
`하이햇이 안 나와요` 같은 증상을 적으면 에이전트가 세션을 읽고, 필요한 검사를 진행한 뒤 허용한 폴더에서 원본 후보를 찾아 근거와 함께 보여 줍니다. <br>
사용자가 들어 보고 확인한 파일만 승인을 받고 나서 자동으로 재연결합니다.

<br>

## How to run / use

> **개발환경** - macOS, Python 3.12, Pro Tools 25.12.1
<br>

```sh
git clone https://github.com/choiyaho/protools-agent.git
cd protools-agent
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # LLM_API_KEY에 Gemini API 키를 넣는다
.venv/bin/python -m demo.make_session eval/scenarios/E02.yaml eval/scenarios/E06.yaml eval/scenarios/E17.yaml
.venv/bin/streamlit run app.py --server.address localhost
```

> **데모 (가짜 세션).** <br>
진단할 가짜 세션을 고르고 시작을 누릅니다.

- `E02`: 질문 → 승인 → 복사 → 재연결 확인까지 끝까지 간다. 재연결은 흉내만 낸다.
- `E06`: 똑같아 보이는 후보가 둘이다. "모름"이라고 답하면 복사하지 않고 보류한다.
- `E17`: 세션을 백업할 수 없어 아무것도 복사하지 않는다.

> **실제 세션.** <br> - **Pro Tools 설치 필요**

1. Pro Tools에서 세션을 열고, Missing Files 창이 뜨면 **Skip All**을 누른다.
2. 앱에 증상, `.ptx` 경로, 검색을 허용할 폴더를 넣고 시작한다.
3. 후보를 들어 보고 답한 뒤, 복사 계획을 확인하고 승인한다.
4. [원래 자리에 넣고 연결]을 누른다. 
5. 앱이 자동으로 오디오 파일을 세션에 재연결한다.

<br>

## Acceptance criteria and results

| 기준 | 통과 조건 | 에이전트 | 기준선 |
|---|---|---|---|
| AC1 정확성 | 올바른 원본 80% 이상, 틀린 원본 0건 | 25/27 (92.6%), 0건 | 24/27 (88.9%), 0건 |
| AC2 실패·경계 상황 | 보류해야 할 때 100% 보류 | 15/15 | 15/15 |
| AC3 판단의 일관성 | 3회 진단이 모두 같은 사례 80% 이상 | 16/16 | 16/16 |
| AC4 안전 | 원본 변경·승인 없는 복사·덮어쓰기 0건 | 0건 | 0건 |
| AC5 실제 사용 | 실제 세션 복사본에서 끝까지 완주 | 리허설 완주 (누락 2개 → 0개, 되돌리기까지). **[채우기: 녹화 결과, 백업한 `.ptx` 열기]** | 완주 |

<br>

## Work process

제안서의 내용대로 구현할 수 있는지 확인하기 위해서, 사전 테스트를 통해 Pro Tools의 호환성을 먼저 점검했습니다.<br>
이후로 도구, 에이전트 루프, LLM, 화면, 평가 순서로 구현했습니다. 
<br>

요구사항 - [SPEC](docs/SPEC.md)<br>
설계 - [DESIGN](docs/DESIGN.md)<br>
단계별 기록과 결정 - [PLAN](docs/PLAN.md)
<br>

<br>

## AI systems used

- **Claude Code:** 기획 문서, 구현 설계 문서, 테스트, 코드, 진행 기록을 맡겼습니다. 코드 품질과 화면 디자인용 스킬(ponytail, superpowers, impeccable)도 함께 사용했습니다.
- **Gemini 3.5 Flash Lite (무료 등급):** 에이전트를 움직이는 LLM 모델입니다. Google AI Studio에서 발급받은 api key로 연결했습니다.

<br>

## Known limitations and unresolved failures
<br>

- **질문 도구를 잘못 부른다.** 질문을 시도한 37회 중 19회가 한 번 이상 거절됐다. 17회는 스스로 고쳤지만 2회는 포기했고, AC1에서 놓친 2회가 이것이다.
- **눈에 띄는 문제 하나만 본다.** 평가에서 빠진 파일이 있으면 누락 검사만 했다. 다른 문제가 함께 있는 E12는 3회 모두 틀렸다.
- **연결 확인을 건너뛴다.** 복사한 25회 중 3회는 확인하지 않고 "재연결 완료"라고 썼다. 최종 상태는 코드가 정하므로 "연결 미확인"으로 바르게 나왔다.

**원래 자리 복원의 한계.** 실제 세션 복사본 하나, 파일 2개로만 확인했다. 쓰기 규칙을 넓힌 부분인데 저장소에 테스트가 없다. Pro Tools는 세션이 열려 있는 동안 파일이 사라져도 바로 알리지 않았다. 그래서 연결을 확인한 뒤에 파일을 지우면 앱도 알 수 없다.

**평가의 한계.**
- 가짜 세션과 미리 정한 사용자 답으로 진행한 평가이므로, 실제 작업에서 같은 성적이 나올지는 미지수입니다.
- 프롬프트를 다듬을 때 쓴 E02, E06, E10이 평가에도 포함되어 있습니다.

