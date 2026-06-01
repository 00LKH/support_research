# Multi-Agent Research Dialogue

3명의 Claude 에이전트(**Proposer · Critic · Synthesizer**)가 turn-by-turn 대화로 연구 방향을 함께 develop하는 시스템. 매 라운드마다 당신이 직접 개입해 토론 방향을 바꿀 수 있고, 각 단계 결과가 개별 md 파일로 저장됩니다.

이 문서 하나로 **설치 → 사용 → 트러블슈팅**까지 끝납니다. Claude **Max 구독**으로 터미널에서 쓰는 개인용 구성이며, 외부 서비스 연동(채팅봇 등)은 포함하지 않습니다.

---

## 목차

1. [무엇을 하는가](#1-무엇을-하는가)
2. [사전 요구사항](#2-사전-요구사항)
3. [설치](#3-설치)
4. [빠른 시작](#4-빠른-시작)
5. [라운드마다 직접 참여하기 (인터랙티브 모드)](#5-라운드마다-직접-참여하기-인터랙티브-모드)
6. [명령행 옵션](#6-명령행-옵션)
7. [출력 파일 구조](#7-출력-파일-구조)
8. [내 연구 분야에 맞게 커스터마이징](#8-내-연구-분야에-맞게-커스터마이징)
9. [비용·Quota 관리](#9-비용quota-관리)
10. [트러블슈팅](#10-트러블슈팅)

---

## 1. 무엇을 하는가

세 에이전트가 역할을 나눠 한 주제를 깊게 파고듭니다.

| 에이전트 | 역할 | 기본 모델 | 기본 effort |
|---|---|---|---|
| **Proposer** | 빠른 탐색·연구 방향 제안 | Sonnet 4.6 | medium |
| **Critic** | 문헌 비교·약점 검증 | Opus 4.7 | xhigh |
| **Synthesizer** | 통합·수렴 판정·최종 제언 | Opus 4.7 | xhigh |

한 라운드 = Proposer 제안 → Critic 비판 → Synthesizer 종합. Synthesizer가 충분히 수렴했다고 판단하면(`[STATUS: CONVERGED]`) 조기 종료하고, 아니면 다음 라운드로 이어집니다. 에이전트는 **읽기 전용 도구만** 사용합니다(파일을 수정하지 않음).

실행 파일은 `multi_agent_research_sdk.py` 하나이며, Claude **Max 구독**으로 인증합니다(추가 종량제 비용 없음). 매 라운드 끝에서 당신이 직접 가이던스를 주입할 수 있습니다.

---

## 2. 사전 요구사항

| 항목 | 버전 | 비고 |
|---|---|---|
| OS | macOS / Linux | Windows는 WSL 권장 |
| Python | 3.10+ | `python3 --version` |
| Claude Code CLI | 2.0+ | 필수. `claude --version` |
| Claude Max 구독 | — | CLI 로그인에 사용 |

```bash
python3 --version          # 3.10+
claude --version           # 2.0+
```

Claude Code CLI 설치: https://claude.com/claude-code (설치 후 `claude` 로 한 번 로그인해 두세요)

---

## 3. 설치

### 3.1 파일 배치

이 저장소(또는 받은 파일들)를 원하는 폴더에 두면 됩니다. 이후 예시에서는 그 폴더를 `<프로젝트>`로 표기합니다.

```
<프로젝트>/
├── multi_agent_research_sdk.py   # 실행 파일
├── README.md                     # 본 문서
└── transcripts/                  # 토론 결과 저장 (자동 생성)
```

```bash
cd <프로젝트>
mkdir -p transcripts
```

### 3.2 Python 패키지 설치

```bash
pip install -U claude-agent-sdk
```

> `httpx`는 스크립트가 import하지만 `claude-agent-sdk` 의존성으로 자동 설치되므로 따로 신경 쓰지 않아도 됩니다.

설치 확인:
```bash
python3 -c "import claude_agent_sdk, httpx; print('sdk ok', httpx.__version__)"
```

### 3.3 (선택) Vault 경로

이 시스템은 옵시디언 같은 PKM **vault**의 노트를 읽기 전용으로 참조할 수 있습니다. 스크립트 상단의 `DEFAULT_VAULT` 상수가 원작자 경로(`/Users/kyunghun/Main_obsidian`)로 박혀 있으니, **본인 환경에서는 둘 중 하나**를 하세요:

- 실행할 때마다 `--vault /내/vault/경로` 로 지정, 또는
- 스크립트 상단 `DEFAULT_VAULT = "..."` 를 본인 경로로 수정

vault를 안 쓸 거면 존재하는 아무 폴더나 `--vault`로 줘도 됩니다(웹 검색만으로 동작).

### 3.4 설치 검증

```bash
python3 -c "import claude_agent_sdk; print('claude_agent_sdk OK')" 2>&1
claude --version 2>&1
```

---

## 4. 빠른 시작

```bash
cd <프로젝트>

# 스모크 테스트 (토큰 최소 — 1라운드, 웹검색 끔)
python3 multi_agent_research_sdk.py "test" --rounds 1 --no-web-search

# 본격 실행 (기본 3라운드, 웹검색 켬)
python3 multi_agent_research_sdk.py "Cu oxide MLIP 학습 전략"

# 라운드마다 직접 개입 (각 단계 결과를 md로 읽고 피드백)
python3 multi_agent_research_sdk.py "주제" -i --rounds 5
```

결과는 `transcripts/{YYYYMMDD_HHMMSS}_{주제}/` 폴더에 단계별로 저장됩니다(→ §7).

---

## 5. 라운드마다 직접 참여하기 (인터랙티브 모드)

`-i`(또는 `--interactive`)를 붙이면, 매 라운드 끝(Synthesizer 출력 후)에 토론이 멈추고 당신의 입력을 기다립니다. **이때 그 라운드의 Proposer / Critic / Synthesizer 결과가 이미 각각 md 파일로 저장돼 있으므로**, 에디터(옵시디언 등)로 열어 찬찬히 읽은 뒤 피드백을 주면 됩니다.

```bash
python3 multi_agent_research_sdk.py "주제" -i --rounds 5
```

각 라운드 종료 시 터미널 출력:

```
======================================================================
Round 1 Synthesizer 출력:
... (이번 라운드 종합 결과) ...
======================================================================

이번 라운드 결과 파일 (열어서 읽고 피드백하세요):
  📝 Proposer: transcripts/20260601_.../r1_proposer.md
  🔍 Critic: transcripts/20260601_.../r1_critic.md
  🧭 Synthesizer: transcripts/20260601_.../r1_synthesizer.md

다음 라운드 진행 옵션:
  Enter     — Synthesizer guidance 그대로 사용 (다음 라운드 진행)
  텍스트     — 당신의 가이던스를 Proposer에 최우선 전달
  converge  — 토론 강제 종료 (현재까지 결과 저장)
  quit / q  — 즉시 중단 (현재까지 결과 저장)
>>>
```

| 입력 | 동작 |
|---|---|
| `Enter` (빈 입력) | Synthesizer가 제안한 방향 그대로 다음 라운드 진행 |
| 아무 텍스트 | 당신의 가이던스를 다음 라운드 Proposer에 **최우선(HIGHEST PRIORITY)** 전달. `r{N}_user_guidance.md`로도 저장 |
| `converge` | 강제 수렴 — 현재까지 결과 저장 후 종료 |
| `quit` / `q` / `stop` | 즉시 중단 — 현재까지 결과 저장 후 종료 |

> 단계별 md 파일은 인터랙티브가 아니어도 항상 저장됩니다. 인터랙티브 모드의 차이는 "라운드 사이에 멈춰서 그 파일들을 읽고 피드백할 기회"가 생기는 것입니다.

---

## 6. 명령행 옵션

### 기본 옵션

| 옵션 | 기본값 | 설명 |
|---|---|---|
| `--rounds N` | 3 | 최대 토론 라운드 |
| `--no-web-search` | (off) | 웹 검색 비활성 (vault만 사용) |
| `--vault PATH` | (스크립트 내 상수) | PKM vault 경로 |
| `--output-dir PATH` | `./transcripts` | 결과 저장 위치 |
| `-i`, `--interactive` | (off) | 라운드 사이 사용자 가이던스 받기 |

### 에이전트별 모델/Effort

| 옵션 | 기본값 | 비고 |
|---|---|---|
| `--proposer-model` | `claude-sonnet-4-6` | 탐색용 (가벼움) |
| `--proposer-effort` | `medium` | low/medium/high/xhigh/max |
| `--critic-model` | `claude-opus-4-7` | 검증용 |
| `--critic-effort` | `xhigh` | **Opus 전용** effort |
| `--synthesizer-model` | `claude-opus-4-7` | 제언용 |
| `--synthesizer-effort` | `xhigh` | **Opus 전용** effort |
| `--model NAME` | — | 모든 에이전트 모델 일괄 변경 |

**Effort 등급**: `low`/`medium`(빠르고 저렴) → `high`(대부분의 sweet spot) → `xhigh`(코딩·에이전트 최적, Opus 전용) → `max`(최고 품질·비용, Opus 전용).
⚠️ `xhigh`/`max`를 비-Opus 모델에 지정하면 시작 전 에러로 차단됩니다.

예시:
```bash
# Proposer를 Haiku로 극경량 브레인스토밍
python3 multi_agent_research_sdk.py "주제" \
  --proposer-model claude-haiku-4-5 --proposer-effort low

# Critic만 가장 엄격하게
python3 multi_agent_research_sdk.py "주제" --critic-effort max
```

---

## 7. 출력 파일 구조

실행마다 `transcripts/{YYYYMMDD_HHMMSS}_{주제}/` 폴더가 생기고, 그 안에 단계별 결과가 **완료되는 즉시** 개별 저장됩니다(라운드 진행 중에도 열람 가능):

```
transcripts/20260601_153000_Cu_oxide_MLIP/
├── r1_proposer.md          # 라운드 1 — Proposer
├── r1_critic.md            # 라운드 1 — Critic
├── r1_synthesizer.md       # 라운드 1 — Synthesizer
├── r1_user_guidance.md     # (인터랙티브에서 가이던스 입력 시)
├── r2_proposer.md
├── ...
└── full_transcript.md      # 전체 통합본 (토큰 사용량 요약 포함)
```

각 단계 파일은 헤더(`# Round N — 역할`, `**Topic:**`)와 본문으로 구성됩니다.

**`full_transcript.md` 구조**:
```markdown
# Multi-Agent Research Dialogue (Agent SDK)
**Topic:** ...
**Agent configuration:** ...

## Round 1 — Proposer        (제안)
## Round 1 — Critic          (critique + 인용 논문 링크)
## Round 1 — Synthesizer     (통합 + [STATUS: CONTINUE] 또는 [STATUS: CONVERGED])
## ▶ User Guidance (between R1 and R2)   ← 인터랙티브 모드에서만
## Round 2 — Proposer        (이전 critique + 사용자 가이던스 반영한 수정안)
...
## Token usage (per agent)   (비용 추정)
```

**수렴 판정**: Synthesizer가 `[STATUS: CONVERGED]`를 출력하면 조기 종료, 아니면 `--rounds` 한도까지 진행. **일반적 흐름**: 1라운드(발산·약점 노출) → 2라운드(critique 반영해 sharpen) → 3~4라운드(수렴/최종 방향 도출).

---

## 8. 내 연구 분야에 맞게 커스터마이징

세 에이전트의 페르소나는 스크립트 상단 변수로 정의돼 있습니다:

```python
PROPOSER_SYSTEM    = """..."""  # 탐색자
CRITIC_SYSTEM      = """..."""  # 비판자
SYNTHESIZER_SYSTEM = """..."""  # 통합자
```

- 기본값은 계산재료과학(DFT/MLIP) 도메인으로 작성돼 있습니다. `"materials computational science ..."` 부분을 **본인 분야로 교체**하세요.
- 튜닝 예: `"Always cite arXiv IDs when referencing papers"`, `"Prefer Korean for explanations, English for technical terms"`.

---

## 9. 비용·Quota 관리

Claude **Max 구독** 기준: `full_transcript.md`에 표시되는 USD는 참고용이며 실제로는 Max quota를 소진합니다. 표시 토큰 수는 underreport될 수 있습니다. 3 에이전트가 같은 계정 quota를 동시에 소진하니 burst에 주의하고, 한도 도달 시 5시간 대기하세요.

**절감 팁**:
1. 시작은 `--no-web-search --rounds 1` (웹검색·라운드 수가 비용의 큰 부분)
2. Proposer를 Haiku로: `--proposer-model claude-haiku-4-5 --proposer-effort low`
3. effort를 한 단계씩 낮춤: `--critic-effort high --synthesizer-effort high`
4. 인터랙티브에서 결과가 충분하면 `converge`로 조기 종료

---

## 10. 트러블슈팅

| 증상 | 원인 | 해결 |
|---|---|---|
| `ModuleNotFoundError: No module named 'claude_agent_sdk'` | 패키지 미설치 | `pip install -U claude-agent-sdk` |
| `CLINotFoundError` | Claude Code CLI 미설치 | https://claude.com/claude-code |
| 인증/로그인 오류 | CLI 미로그인 | 터미널에서 `claude` 실행해 Max 계정으로 로그인 |
| `Error: vault not found` | vault 경로 오류 | `--vault /내/경로` 지정 또는 스크립트 상수 수정 (§3.3) |
| `xhigh requires Opus model` | 비-Opus 모델에 xhigh 지정 | `--xxx-effort high` 또는 모델을 Opus로 |
| 토론이 끝나지 않음 | Synthesizer가 CONVERGED 미출력 | `--rounds`를 작게 |
| 빈 출력 / `[REFUSAL]` | 컨텐츠 정책 트리거 | 토픽 표현 완화 |
| Rate limit / 429 | quota 초과 | 5시간 대기 또는 다음날 |

---

**테스트 환경**: macOS, Python 3.10, Claude Code 2.1.x, claude-agent-sdk 0.2.x
