# 이식용 작업 메모 (PORTABLE_CLAUDE.md)

이 파일은 **계산재료과학(ASE·MACE/SevenNet/UMA·VASP·HPC) 연구자**의 서버에 그대로 옮겨 쓰도록
만들어진 자가완결 `CLAUDE.md` 입니다. 특정 사람·경로·클러스터에 묶이지 않고,
**처음 읽힐 때 그 서버 환경을 스스로 탐지·확정**한 뒤 동작합니다.

> **사용법 (받는 서버의 Claude가 매 요청마다):**
> 1. 먼저 **§0b 환경 설정 블록**을 본다. `<UNSET>`이 하나라도 있으면 **§0 부트스트랩을 먼저 수행**한다(다른 작업보다 우선).
> 2. 설정이 모두 채워졌으면 §3 라우팅 표에서 요청 유형을 찾아 지정 섹션 골격을 **단일 출처**로 작성한다.
> 3. 모든 코드 템플릿은 이 파일만으로 재현 가능하다(스킬·메모리 의존 없음). 스킬은 "있으면 사용, 없으면 §5 원칙을 인라인 적용".
> 4. 비자명한 작업은 코드 작성 전 **계획부터** 제시한다.

---

## §0. 부트스트랩 절차 (이 파일을 처음 읽으면 가장 먼저)

**조건:** §0b 블록에 `<UNSET>`이 하나라도 있으면 "미지역화" 상태 → 아래를 수행. 모두 채워졌으면 건너뛰고 바로 작업.

### 1단계 — 비대화식 자동 탐지 (먼저 긁을 수 있는 건 다 긁는다)

아래를 실행해 후보값을 모은다(실패는 무시하고 계속):

```bash
# conda 설치/베이스 + env 목록
conda info --base 2>/dev/null
conda env list 2>/dev/null
# 각 env의 MLIP/분석 패키지 (env마다)
#   conda run -n <env> pip list 2>/dev/null | grep -Ei 'mace-torch|sevenn|fairchem|kinisi|scipp|pymatgen|^ase '
# 스케줄러
command -v qsub; command -v sbatch
# module 시스템 (셸 함수라 command -v로 안 잡힘 → type 사용)
type module 2>/dev/null; echo "$LMOD_CMD"
module avail vasp 2>&1 | head -50; module spider vasp 2>&1 | head -20
# GPU
nvidia-smi -L 2>/dev/null
# MLIP 모델 파일
find "$HOME" -maxdepth 6 \( -name '*.model' -o -name '*.pth' -o -name '*.pt' \) 2>/dev/null | head -40
# 큐/파티션 후보
qstat -Q 2>/dev/null; sinfo -s 2>/dev/null
```

탐지로 **유일하게 확정되는 값은 묻지 말고** §0b에 바로 채운다:
- `CONDA_INIT` = `<conda base>/etc/profile.d/conda.sh` (anaconda3/miniconda3/miniforge 자동 판별)
- `MLIP_ENV`·`MODEL_TYPE` = MLIP 패키지(`mace-torch`/`sevenn`/`fairchem`)가 설치된 env와 그 타입
- `ANALYSIS_ENV` = `kinisi`/`scipp`/`pymatgen` 설치 env (보통 MLIP_ENV와 동일)
- `DFT_ENV` = `ase` 설치 env (MLIP_ENV와 다를 수 있음)
- `SCHEDULER` = `qsub`→`pbs` / `sbatch`→`slurm` / 둘 다 없으면 `none`
- `MODULE_SYSTEM` = `yes`/`no`
- `DEVICE` = GPU 있으면 `cuda`, 없으면 `cpu`
- `MODEL_PATH`·`MODEL_HEAD` = 단일 모델이면 그 경로 + 파일명 패턴(`mace-mh`/`mp`/`omat`…)으로 head 추정

### 2단계 — 묶음 질문 (탐지로 확정 못 한 것만, **한 번에**)

각 항목에 감지된 기본값을 미리 채워 제시하고, "맞나요?/하나 고르세요" 형태로 묻는다. 1개로 확정된 항목은 질문에서 생략:

1. **표준 conda 환경 구성** — 적합한 env가 없거나 새로 깔끔히 만들고 싶으면 "표준 분석 env를 만들까요?" (env 이름, `PY_VERSION`=3.10 기본, 아래 **§0a**의 필수 패키지 설치). 이미 적합한 env가 있으면 생략 가능.
2. **MLIP env / 모델** — 후보가 2개 이상일 때만. "감지: env {…}, 모델 {…} 중 기본은?"
3. **MODEL_HEAD 확인** — 파일명에서 추정한 head(예: `omat_pbe`)가 맞는지.
4. **큐/파티션 + 자원 스펙** — 감지된 큐 목록 제시 + 기본 큐와 `RESOURCE_SPEC` 한 줄(사이트 관례라 탐지 불가).
5. **VASP(DFT) 사용 여부** — Yes면 `VASP_PP_PATH`(자동 검색 실패 시)·`VASP_MODULE`·`VASP_COMMAND`(vasp_std)·`VASP_GAM_COMMAND`(vasp_gam, AIMD용) 확정, No면 §3-F/§3-G를 N/A로 표시.
6. **응답 언어(`LANG_PREF`)** — 받는 사람 기본 언어.

### 3단계 — §0b 기록 + §0c 체크리스트 출력

- 확정값을 **§0b에 써 넣어 이 파일을 갱신**한다 → 이후 세션은 재탐지·재질문하지 않는다.
- 이어서 **§0c 필수 검토 체크리스트를 세션에 1회 출력**하고, §0b 상단 `미검토 항목` 마커를 설정한다.

### 그레이스풀 디그레이드 (탐지 0건일 때 분기)

- **conda 없음** → venv/module python 탐지, 없으면 "python 실행 방식"만 질문.
- **스케줄러 없음(워크스테이션)** → §2 batch 대신 `nohup … &`/직접 실행 안내.
- **GPU 없음** → 모든 calc `device="cpu"`, MD 스텝 축소 권고.
- **module 없음** → conda 설치 VASP 또는 절대경로 바이너리 질문.
- **MLIP 모델 0개** → 모델 경로를 묻거나 다운로드 안내.
- **적합한 env 없음** → §0a 레시피로 표준 env 생성 제안(conda가 있을 때).

---

## §0a. 표준 conda 환경 구성 레시피 (필요 시 — 모든 코드의 공통 토대)

> 적합한 env가 없거나 사용자가 새 env를 원하면 아래로 만든다. `PY_VERSION`은 3.10 기본.
> 설치 후 env 이름을 §0b의 `MLIP_ENV`/`ANALYSIS_ENV`(보통 동일)에 기록한다.

```bash
ENV={{ENV_NAME}}        # 예: mlip
conda create -n "$ENV" python={{PY_VERSION}} -y     # PY_VERSION=3.10 기본
source {{CONDA_INIT}}; conda activate "$ENV"

# --- 필수 공통 패키지 (모든 템플릿이 전제) ---
pip install ase numpy matplotlib scienceplots ipykernel nglview
#   ase: 구조 IO/계산 / scienceplots: §3-A 플롯 / ipykernel: 노트북 / nglview: §3-E ngl 뷰어

# --- 분석 (§3-B MSD 등) ---
pip install pymatgen kinisi scipp

# --- MLIP (MODEL_TYPE에 맞는 것 하나) ---
pip install mace-torch          # mace
# pip install sevenn            # sevenn
# pip install fairchem-core     # uma

# --- Jupyter 커널 등록 (노트북에서 이 env 선택 가능하게) ---
python -m ipykernel install --user --name "$ENV" --display-name "Python ($ENV)"
```

- **torch:** `mace-torch`가 CPU/CUDA torch를 끌어온다. GPU면 `python -c "import torch; print(torch.cuda.is_available())"`로 CUDA 인식 확인. sevenn/uma는 별도 torch 버전 요구가 있을 수 있음.
- **scienceplots LaTeX:** `["science"]` 스타일은 LaTeX 필요. 없으면 `texlive` 설치 또는 스타일에 `"no-latex"` 추가(`["science","notebook","no-latex"]`).
- **VASP(DFT)** 쓰면 `DFT_ENV`도 동일 레시피로 만들되 MLIP 패키지는 생략 가능.

---

## §0b. 환경 설정 블록 (부트스트랩이 채움 — 단일 출처)

> 아래 `<UNSET>`이 남아 있으면 §0을 먼저 수행. 이 블록의 값만 §1~§5 템플릿이 참조한다.

```ini
# 미검토 항목: <UNSET>      # 예: [1,2,3,4,5,6] ; §0c 확정 시 하나씩 제거, 비면 []

CONDA_INIT    = <UNSET>     # 예: ~/anaconda3/etc/profile.d/conda.sh
PY_VERSION    = 3.10        # 새 env 생성 시 기본 파이썬 버전 (§0a)
MLIP_ENV      = <UNSET>     # MACE/SevenNet/UMA MD·opt용 conda env
DFT_ENV       = <UNSET>     # ASE→VASP용 env (MLIP_ENV와 같을 수 있음)
ANALYSIS_ENV  = <UNSET>     # kinisi/scipp/pymatgen 후처리용 (보통 MLIP_ENV)
MODEL_TYPE    = <UNSET>     # mace | sevenn | uma
MODEL_PATH    = <UNSET>     # MLIP 모델 파일 절대경로
MODEL_HEAD    = <UNSET>     # 예: omat_pbe (모델별; 없으면 빈값)
DEVICE        = <UNSET>     # cuda | cpu
SCHEDULER     = <UNSET>     # pbs | slurm | none
QUEUE         = <UNSET>     # 큐/파티션 이름
RESOURCE_SPEC = <UNSET>     # PBS: select=1:ncpus=64:ngpus=1 / SLURM: --gres=gpu:1 등
MODULE_SYSTEM = <UNSET>     # yes | no
VASP_MODULE   = <UNSET>     # module load 문자열 (DFT 안 쓰면 N/A)
VASP_COMMAND  = <UNSET>     # 예: mpirun -np $NP vasp_std > stdout (DFT 안 쓰면 N/A)
VASP_GAM_COMMAND = <UNSET>  # Γ-only AIMD용: 위에서 vasp_std→vasp_gam (§3-G)
VASP_PP_PATH  = <UNSET>     # POTCAR 디렉토리 (DFT 안 쓰면 N/A)
LANG_PREF     = <UNSET>     # 응답 언어
```

---

## §0c. 필수 검토 체크리스트 (부트스트랩 직후 1회 출력)

> 기계가 추정은 했지만 **사람이 물리적으로 책임져야 하는 값**이다. 그대로 두면 조용히 틀릴 수 있으므로 세션에 출력하고, 관련 DFT/MD 작업 직전 미확정 항목이 남아 있으면 다시 환기한다.

```
⚠️ 자동 설정을 마쳤습니다. 아래는 직접 확인·수정해야 하는 항목입니다.

[1] POTCAR semi-valence (POTCAR_SETUPS)  — 현재: {"base":"recommended"}
    왜: 전이금속/알칼리·알칼리토류는 semicore(p,s) 상태가 결합에 관여해
        _sv/_pv POTCAR가 필요. recommended만 쓰면 전이금속에서 에너지/격자상수가 어긋남.
        서버가 아니라 '계산할 원소'에 종속 → 자동 불가.
    확인: 시스템 원소 나열 → 예 {"base":"recommended","Fe":"_pv","Ca":"_sv"}.
          VASP 권장표(POTCAR 디렉토리 README) 대조.

[2] INCAR 물리 파라미터 (ISMEAR/SIGMA, ENCUT, IVDW, ISIF)
    왜: ismear=0(가우시안)은 절연체/분자용. 금속이면 ismear=1 또는 -5라야 점유수가 맞음.
        ENCUT는 POTCAR ENMAX의 ~1.3배가 관례. IVDW=11(D3)은 시스템에 따라 부적절.
    확인: 금속/절연체 판정 → ismear 결정. `grep ENMAX POTCAR`로 ENCUT 하한 확인.
          vdW 필요 여부(층상/분자) 판단.

[3] k-point 밀도 (KSPACING=0.30 / KPOINTS)
    왜: 0.30은 출발값일 뿐 수렴 보장 안 됨. 금속은 더 촘촘해야 함.
    확인: KSPACING 0.30→0.20 스윕으로 에너지 수렴(<1 meV/atom) 확인 후 고정.

[4] MLIP 모델 적용범위 (MODEL_PATH / MODEL_HEAD={{추정값}})
    왜: 선택 모델의 학습 원소·화학에 대상 시스템이 포함되는지 확인 필요.
        벗어나면(OOD) 힘/에너지 신뢰 불가.
    확인: 모델 학습셋 원소 커버리지 확인. head 추정값 1회 검증.

[5] 큐/자원·walltime (QUEUE={{값}}, RESOURCE_SPEC={{값}})
    왜: 감지한 큐의 ncpus/walltime 상한과 batch 스펙이 안 맞으면 즉시 거절됨.
    확인: PBS `qstat -Qf {{큐}}` / SLURM `scontrol show partition {{큐}}`로 상한 대조.

[6] VASP_PP_PATH 정합성 ({{경로}})
    왜: 경로는 찾았지만 PBE/LDA·구버전 혼재 가능. 잘못되면 전 계산 무효.
    확인: `ls {{경로}}` 에서 PBE 세트(potpaw_PBE 등)·원소 폴더 존재 확인.
```

> **동작 규칙:** 위 출력 후 §0b의 `미검토 항목`에 `[1..6]`을 기록. 사용자가 한 항목을 확정하면 마커에서 제거. DFT/MD 코드를 만들기 직전, 그 작업 관련 미검토 항목이 남아 있으면 짧게 환기한다(예: DFT인데 [1][2][3] 미확정 → 먼저 확인 권고).

---

## §1. 셸 별칭 (선택 — 받는 사람 환경에 맞춰 채움)

> 개인 별칭은 이식되지 않는다. 받는 사람이 `~/.bashrc`에서 자주 쓰는 별칭이 있으면 여기에 적어 두면 Claude가 전제로 활용한다. 비어 있어도 무방.

| 별칭 | 의미 | (예시) |
|------|------|--------|
| `ww`  | `watch -n 1 qstat` / `watch -n 1 squeue` | 큐 모니터링 |
| `www` | `watch -n 1 nvidia-smi` | GPU 모니터링 |
| `ll`  | `ls -l` | |

---

## §2. 자주 쓰는 명령 패턴 (HPC)

### 작업 제출/모니터링 — `SCHEDULER`에 따라

```bash
# PBS
qsub batch.sh ; qstat -a ; qstat -f ; tail -f *.log
# SLURM
sbatch batch.sh ; squeue -u $USER ; scontrol show job <id> ; tail -f slurm-*.out
# none(워크스테이션)
nohup python run.py > run.log 2>&1 & ; tail -f run.log
```

### batch 표준 템플릿 (`SCHEDULER`에 맞는 헤더만 사용)

```bash
#!/bin/bash
### --- PBS 헤더 (SCHEDULER=pbs) ---
#PBS -N {{job_name}}
#PBS -q {{QUEUE}}
#PBS -l {{RESOURCE_SPEC}}        # 예: select=1:ncpus=64:ngpus=1
#PBS -j oe
### --- SLURM 헤더 (SCHEDULER=slurm) ---
# #SBATCH -J {{job_name}}
# #SBATCH -p {{QUEUE}}
# #SBATCH {{RESOURCE_SPEC}}      # 예: --gres=gpu:1 --cpus-per-task=64
# #SBATCH -o %x-%j.out

source {{CONDA_INIT}}
conda activate {{MLIP_ENV}}      # 또는 {{DFT_ENV}}
# {{VASP_MODULE}}                # VASP 쓸 때만 (MODULE_SYSTEM=yes)

cd "${PBS_O_WORKDIR:-$SLURM_SUBMIT_DIR}"
python run.py
```

- conda 활성화는 반드시 제출되는 `.sh` **안에** 둘 것(호출 셸이 아니라).
- PBS는 `$PBS_O_WORKDIR`, SLURM은 `$SLURM_SUBMIT_DIR`로 작업 디렉토리 이동.

### git 업로드

```bash
git add . && git commit -m "<msg>" && git push -u origin main
```

---

## §3. 코드 제작 요청 → 템플릿 라우팅

| 요청 유형 | 사용할 섹션 |
|-----------|-------------|
| 플롯/그래프 | **§3-A** (SciencePlots 스타일·rcParams) |
| MSD·확산계수 | **§3-B** (kinisi 또는 time-origin 평균) |
| MD 시뮬레이션 | **§3-C** (MLIP NPT→NVT 체인) |
| 구조 최적화/이완 | **§3-D** (MLIP + FrechetCellFilter) |
| MD trajectory 시각화 | **§3-E** (ngl 최소 형식) |
| DFT(VASP, ASE) | **§3-F** (job.sh + opt.py 재귀배치 / opt_single.py 단일+KPOINTS) |
| AIMD (VASP NVT MD, Γ-only) | **§3-G** (vasp_gam, Nosé-Hoover NVT) |
| conda 환경/패키지 설치 | **§0a** (표준 env 레시피, python 3.10) |
| 작업 제출 | **§2** (batch 템플릿) |

**공통 ASE 관례** (아래 섹션들이 전제로 함):
- 입출력: `read("*.cif"/"*.vasp"/"*.extxyz")`, `atoms.write("POSCAR", format="vasp", sort=True)`.
- 대칭 보존 시 `FixSymmetry` + `symprec=1e-5`; 셀 이완은 `FrechetCellFilter`.
- 재현성 시드 고정(MD `seed_value=2026`, 후처리/분석 `42` 계열).
- 분석/플롯 스크립트는 `--base-dir`/`--out` argparse, 분석과 플롯 분리.
- 구조 시각화는 `from ase.visualize import view; view(atoms, viewer="ngl")` (인터랙티브 ngl, Ball size 슬라이더).

**받는 사람의 반복 작업 패턴 / 프로젝트 색인은 §4에 자유롭게 추가.**

---

## §3-A. 플롯 기본 스타일 (SciencePlots)

핵심: `scienceplots`의 `["science","notebook"]` 테마. 전역(`plt.style.use([...])`) 또는 국소(`with plt.style.context([...]):`).

```python
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import scienceplots

plt.style.use(["science", "notebook"])
plt.rcParams.update({
    'figure.figsize': (10, 6),     # 비교 서브플롯은 (12, 8)
    'font.family': 'Arial',
    'font.size': 18,
    'axes.labelsize': 20, 'axes.titlesize': 22,
    'xtick.labelsize': 18, 'ytick.labelsize': 18,
    'xtick.major.size': 8, 'ytick.major.size': 8,
    'xtick.minor.size': 4, 'ytick.minor.size': 4,
    'legend.fontsize': 18, 'legend.frameon': True,
    'lines.linewidth': 3.5,        # 강조 시 4~6
    'figure.dpi': 100, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
})
```

**관례:** 첫 계열 `C1`(주황)·둘째 `C0`(파랑) / 화학식은 LaTeX(`Cu$_2$O`, `$\AA^2$`, `cm$^2$/s`) / 저장은 `plots_detail/`(`mkdir(exist_ok=True)`)에 `dpi=300` / 시간축은 ps 변환 후 `'Time (ps)'` / 비교는 `subplots(2,1,figsize=(12,8),sharex=True)` / 눈금은 `ticker.MultipleLocator`.

---

## §3-B. MSD / 확산계수 (kinisi)

**방식 1 — kinisi DiffusionAnalyzer (권장, XDATCAR 기반):**

```python
import numpy as np, matplotlib.pyplot as plt, scipp as sc, scienceplots
from pathlib import Path
from pymatgen.io.vasp import Xdatcar
from kinisi.analyze import DiffusionAnalyzer

params = {
    'specie': 'O',                                   # MSD 추적 원소
    'time_step': 1.0 * sc.Unit('fs'),
    'step_skip': 100.0 * sc.Unit('dimensionless'),   # 저장 간격
    'progress': False, 'dimension': 'xyz',
}
rng = np.random.RandomState(42)
diffusivity_time = 100000                            # fit 시작 시각(fs)

xd = Xdatcar('CuO/CuO_total_XDATCAR')                # traj면 먼저 vasp-xdatcar로 변환
diff = DiffusionAnalyzer.from_xdatcar(xd, **params)
diff.diffusion(diffusivity_time * sc.Unit('fs'), progress=False, random_state=rng)

mean_d, std_d = np.mean(diff.D.values), np.std(diff.D.values)   # cm^2/s
time_ps = diff.dt.values / 1000

with plt.style.context(["science", "notebook"]):
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(time_ps, diff.msd.values, '-', label=f"CuO (D = {mean_d:.2e} cm$^2$/s)")
    lower, upper = np.percentile(diff.distributions, [16, 84], axis=1)   # 1σ 밴드
    ax.fill_between(time_ps, lower, upper, alpha=0.3, lw=0)
    ax.set_xlabel('Time (ps)'); ax.set_ylabel(r'Mean sq. disp. of O atoms ($\AA^2$)')
    ax.legend(loc='best'); plt.tight_layout()
    Path('plots_detail').mkdir(exist_ok=True)
    plt.savefig('plots_detail/MSD.png', dpi=300)
```

- 여러 시스템은 `systems = {name: path}` dict로, `display_names`로 라벨 정리.
- traj → XDATCAR: `from ase.io import read, write; write('X_XDATCAR', read('x.traj', index=':'), format='vasp-xdatcar')`

**방식 2 — time-origin 평균 (kinisi 없이, 노이즈 적음):**

```python
import ase.io, numpy as np
def calculate_msd_time_averaged(traj_file, atom_symbol='O', max_dt_frames=None):
    frames = ase.io.read(traj_file, index=':')
    idx = [a.index for a in frames[0] if a.symbol == atom_symbol]
    pos = np.array([f.positions[idx] for f in frames])   # (n_frames, n_atoms, 3)
    n = len(pos)
    max_dt = (n - 1) if max_dt_frames is None else min(max_dt_frames, n - 1)
    msd = [np.mean(np.sum((pos[dt:] - pos[:-dt])**2, axis=2)) for dt in range(1, max_dt + 1)]
    steps = np.arange(1, max_dt + 1)
    return np.insert(steps, 0, 0), np.insert(np.array(msd), 0, 0.0)
```

---

## §3-C. MLIP MD 시뮬레이션 (NPT → NVT 체인)

> 핵심: ① 시드 완전 고정 ② NPT로 셀 이완 후 NVT ③ traj 프레임 수로 자동 재시작 ④ step/time/temp/pressure 커스텀 로그 ⑤ 끝나면 extxyz 변환.

**설정·시드 (맨 위 고정) — `MODEL_TYPE`에 따라 계산기 선택:**

```python
import os, datetime, numpy as np, torch, random
seed_value = 2026
random.seed(seed_value); np.random.seed(seed_value)
torch.manual_seed(seed_value); torch.cuda.manual_seed_all(seed_value)

from ase import units
from ase.io import read, write, Trajectory
from ase.md.nose_hoover_chain import IsotropicMTKNPT, NoseHooverChainNVT
from ase.md.velocitydistribution import MaxwellBoltzmannDistribution, Stationary

# --- 계산기: MODEL_TYPE에 맞는 것만 사용 ---
# mace:
from mace.calculators import MACECalculator
calc = MACECalculator(model_paths="{{MODEL_PATH}}", device="{{DEVICE}}",
                      default_dtype="float32", head="{{MODEL_HEAD}}")
# sevenn:
# from sevenn.calculator import SevenNetCalculator
# calc = SevenNetCalculator(model="{{MODEL_PATH}}", device="{{DEVICE}}")
# uma (fairchem):
# from fairchem.core import pretrained_mlip, FAIRChemCalculator
# calc = FAIRChemCalculator(pretrained_mlip.get_predict_unit("{{MODEL_PATH}}"), device="{{DEVICE}}")

device      = "{{DEVICE}}"
input_file  = "Cu2O_interface_rep"; input_format = "vasp"
temperature_K = 300; timestep_fs = 1.0
npt_steps = 20001; nvt_steps = 20001; log_interval = 100
pressure_au = 0.0; npt_tdamp_fs = 100; npt_pdamp_fs = 1000; nvt_tdamp_fs = 100
if not hasattr(units, 'ps'): units.ps = 1000 * units.fs
```

**관례 (반드시 지킬 것):**
- **자동 재시작:** 기존 `{input_file}_{stage}.traj`가 있으면 `(len(frames)-1)*log_interval`로 완료 스텝 계산 → 목표 이상이면 skip, 미만이면 마지막 프레임에서 `mode='a'`로 이어서. 새로 시작이면 `mode='w'`.
- **초기 속도:** 처음 시작할 때만 `MaxwellBoltzmannDistribution(atoms, temperature_K=..., rng=np.random.default_rng(seed_value))` + `Stationary(atoms)`.
- **NPT:** `IsotropicMTKNPT(atoms, timestep=timestep_fs*units.fs, temperature_K=..., pressure_au=..., tdamp=npt_tdamp_fs*units.fs, pdamp=npt_pdamp_fs*units.fs)`.
- **NVT:** NPT 마지막 프레임(`read(npt.traj, index=-1)`)을 이어받아 `NoseHooverChainNVT(atoms, timestep=..., temperature_K=..., tdamp=nvt_tdamp_fs*units.fs)`.
- **로거:** `dyn.attach`로 traj(`Trajectory(fname, mode, atoms)`, interval=log_interval)와 텍스트 로그. 컬럼 = Step/Time(ps)/Temp(K)/Pressure(GPa)/Timestamp. 압력 = `-(stress[0]+stress[1]+stress[2])/3/units.GPa` (`get_stress(include_ideal_gas=True)`). 재시작 시 internal_step==0 중복 줄 생략.
- **후처리:** 종료 후 `write(..._{stage}.extxyz, read(traj, index=":"))`.
- 변형: NVT만, 여러 온도 체인 등.

---

## §3-D. 구조 최적화 (MLIP + 셀 이완)

```python
from ase.io import read, write
from ase.optimize import BFGS, BFGSLineSearch
from ase.filters import FrechetCellFilter
from ase.constraints import FixSymmetry          # 대칭 보존 필요 시

# 계산기: MODEL_TYPE에 맞는 것 (§3-C 참고). opt은 정밀도 위해 float64 권장:
from mace.calculators import MACECalculator
calc = MACECalculator(model_paths="{{MODEL_PATH}}", device="{{DEVICE}}",
                      head="{{MODEL_HEAD}}", default_dtype="float64")

input_file = "CuO_interface"; input_format = "vasp"
atoms = read(f"{input_file}.{input_format}"); atoms.calc = calc

# atoms.set_constraint(FixSymmetry(atoms, symprec=1e-5))   # 대칭 보존 시
cell_filter = FrechetCellFilter(atoms)        # 셀+위치 동시 이완
opt = BFGS(cell_filter)
opt.run(fmax=1e-2)

atoms.write(f"{input_file}_relaxed.vasp", format="vasp")
sc = read(f"{input_file}_relaxed.vasp") * (3, 3, 1)        # MD 입력용 슈퍼셀
sc.write(f"{input_file}_rep.vasp", format='vasp', sort=True)
```

- 옵티마이저 `BFGS` 기본, 까다로우면 `BFGSLineSearch`/`FIRE`. `fmax=1e-2` 자주 사용.
- 위치만 이완하면 `FrechetCellFilter` 없이 `BFGS(atoms)`.

---

## §3-E. MD trajectory 시각화 (ngl, 최소 형식)

> 아무 처리 없이 traj를 통째로 읽어 ngl에 넘기는 것을 선호. subsample·수동 Atoms 재구성·plot을 덧붙이지 말 것. 노트북 셀로 제공.

**ASE traj/extxyz:**
```python
from ase.io import read
from ase.visualize import view
view(read("md_nvt.traj", index=":"), viewer="ngl")   # 또는 .extxyz
```

**torch-sim h5md (진행 중 파일 락 충돌 방지 필수):**
```python
import os
os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
from torch_sim.trajectory import TorchSimTrajectory
from ase.visualize import view
with TorchSimTrajectory("process_torchsim/md_nvt.h5md") as traj:
    frames = [traj.get_atoms(i) for i in range(len(traj.get_steps("positions")))]
view(frames, viewer="ngl")
```

- 프레임 리스트를 넘기면 ngl이 play 버튼·슬라이더로 애니메이션 재생. Ball size 슬라이더로 원자 크기 조절.

---

## §3-F. DFT 계산 (VASP, ASE) — 배치 (제출은 수동)

> `VASP(DFT) 사용=Yes`일 때만 활성. 자기완결 — 아래를 그대로 파일로 쓰면 됨.
> 구성: `job.sh`(배치) + `opt.py`(재귀 배치, KSPACING) / `opt_single.py`(단일, KPOINTS 있으면 사용).
> **§0c [1][2][3][6] 미확정이면 먼저 확인 권고.**

**관례 (반드시 지킬 것):**
- **배치 `opt.py`**: cwd 하위 전체 `.vasp`를 `rglob`로 찾아 각각 `parent/stem/`에서 계산. `.cif`는 먼저 `.vasp`로 변환. **항상 `KSPACING`**(KPOINTS 무시). 실패는 `error_summary.log`에 기록 후 건너뜀.
- **단일 `opt_single.py`**: `--file` 단일 구조를 그 디렉토리에서 계산. 같은 디렉토리에 `KPOINTS` 있으면 사용. ⚠️ ASE `Vasp.read_kpoints`는 `kspacing`이 None이 아니면 무시하므로 반드시 `calc.set(kspacing=None)` → `calc.read_kpoints(path)` 순서.
- `setups`의 semi-valence는 **실제 시스템 원소에 맞게**(§0c [1]). `--testmode`=입력파일만 생성.

**job.sh:**
```bash
#!/bin/sh
### --- PBS (SCHEDULER=pbs) ---
#PBS -N DFT
#PBS -q {{QUEUE}}
#PBS -l {{RESOURCE_SPEC}}        # 예: nodes=1:ppn=64
### --- SLURM (SCHEDULER=slurm) ---
# #SBATCH -J DFT
# #SBATCH -p {{QUEUE}}
# #SBATCH {{RESOURCE_SPEC}}

cd "${PBS_O_WORKDIR:-$SLURM_SUBMIT_DIR}"

module purge
{{VASP_MODULE}}                  # MODULE_SYSTEM=yes일 때

source {{CONDA_INIT}}
conda activate {{DFT_ENV}}

NP=$( { cat "$PBS_NODEFILE" 2>/dev/null || echo "${SLURM_NTASKS:-1}"; } | wc -l )
export ASE_VASP_COMMAND="{{VASP_COMMAND}}"     # 예: mpirun -np $NP vasp_std > stdout
export VASP_PP_PATH={{VASP_PP_PATH}}

python ./opt.py                  # 하위 전체 .vasp 재귀 (KSPACING)
# python ./opt_single.py --file POSCAR   # 단일; 같은 디렉토리 KPOINTS 있으면 사용
exit 0
```

**opt.py (재귀 배치 — cwd 하위 전체 .vasp, 항상 KSPACING):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read, write
from ase.build.tools import sort
'''수정 포인트: INCAR / setups의 POTCAR semi-valence / job.sh의 파이썬 경로'''

parser = argparse.ArgumentParser()
parser.add_argument("--testmode", action="store_true", help="입력파일만 생성")
args = parser.parse_args()
testmode = args.testmode

input_scf = dict(                # ← §0c [2]: 시스템에 맞게 검토
    encut=400, nelm=500, nsw=500, ISYM=2, ibrion=2,
    ismear=0, sigma=0.1, lcharg=False, lasph=True,
    kspacing=0.30, kgamma=True, ivdw=11, algo="All",
    lreal=False, ediff=1e-7, potim=0.2, isif=3,   # isif=2부터는 2 사용 필수
)

root_path = Path.cwd()

for cif_file in root_path.rglob("*.cif"):        # .cif → .vasp (재귀)
    vasp_file = cif_file.with_suffix(".vasp")
    if vasp_file.exists():
        continue
    try:
        atoms = sort(read(cif_file))
        write(vasp_file, atoms, format="vasp", direct=True)
        print(f"Converted {cif_file} -> {vasp_file.name}")
    except Exception as e:
        print(f"Error converting {cif_file}: {e}")

vasp_files = sorted(root_path.rglob("*.vasp"))
if not vasp_files:
    print(f"No .vasp files under {root_path}")

for vasp_file in vasp_files:
    try:
        atoms = read(vasp_file)
    except Exception as e:
        print(f"Error reading {vasp_file}: {e}"); continue

    calc_dir = vasp_file.parent / vasp_file.stem
    try:
        calc_dir.mkdir(exist_ok=True)
    except Exception as e:
        print(f"Error mkdir {calc_dir}: {e}"); continue

    old_cwd = os.getcwd(); os.chdir(calc_dir)
    try:
        calc = Vasp(
            xc="PBE",
            setups={"base": "recommended"},      # ← §0c [1]: 시스템 원소 맞춤 (예: "Fe":"_pv")
            **input_scf,
        )
        try:
            if testmode:
                calc.write_input(atoms)
            else:
                atoms.calc = calc; calc.calculate(atoms)
        except Exception as e:
            with open(root_path / "error_summary.log", "a") as log:
                log.write(f"{calc_dir}: {type(e).__name__}: {e}\n")
            print(f"⚠️  {calc_dir} 에러, 건너뜀: {e}"); continue
    finally:
        os.chdir(old_cwd)
```

**opt_single.py (단일 구조 — 같은 디렉토리 KPOINTS 있으면 사용):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read
from ase.build.tools import sort

parser = argparse.ArgumentParser()
parser.add_argument("--file", default="POSCAR", help="단일 구조 (POSCAR/.vasp/.cif)")
parser.add_argument("--testmode", action="store_true", help="입력파일만 생성")
args = parser.parse_args()
testmode = args.testmode

input_scf = dict(                # opt.py와 동일 — §0c [2] 검토
    encut=400, nelm=500, nsw=500, ISYM=2, ibrion=2,
    ismear=0, sigma=0.1, lcharg=False, lasph=True,
    kspacing=0.30, kgamma=True, ivdw=11, algo="All",
    lreal=False, ediff=1e-7, potim=0.2, isif=3,
)

struct = Path(args.file).resolve()
if not struct.is_file():
    raise FileNotFoundError(f"구조 파일 없음: {struct}")
atoms = read(struct)
if struct.suffix == ".cif":
    atoms = sort(atoms)

work_dir = struct.parent
kpoints_path = work_dir / "KPOINTS"
old_cwd = os.getcwd(); os.chdir(work_dir)
try:
    calc = Vasp(xc="PBE", setups={"base": "recommended"}, **input_scf)   # ← §0c [1]
    if kpoints_path.exists():
        calc.set(kspacing=None, kgamma=None)     # KSPACING 먼저 끄고
        calc.read_kpoints(str(kpoints_path))     # KPOINTS 읽기 (순서 중요)
        print(f"Using existing KPOINTS: {kpoints_path}")
    else:
        print(f"No KPOINTS -> KSPACING={input_scf['kspacing']}")
    if testmode:
        calc.write_input(atoms)
    else:
        atoms.calc = calc; calc.calculate(atoms)
finally:
    os.chdir(old_cwd)
```

---

## §3-G. AIMD (VASP NVT MD, Γ-only / vasp_gam)

> VASP로 직접 ab initio MD를 돌릴 때. **Γ-점만 사용**하므로 `vasp_std` 대신 **`vasp_gam`** 바이너리를 쓰고(더 빠름·메모리 적음), 자동 k-mesh(kgamma/kspacing)를 끄고 단일 Γ-점을 명시한다.
> **방법론:** Γ-only는 셀이 충분히 커서 BZ 샘플링이 Γ 한 점으로 수렴할 때만 타당(AIMD는 보통 큰 슈퍼셀이라 OK). 작은 셀이면 부적절. §0c [1][2]도 함께 검토.

**job_aimd.sh (ASE_VASP_COMMAND를 vasp_gam으로 덮어씀):**
```bash
#!/bin/sh
### --- PBS (SCHEDULER=pbs) ---
#PBS -N AIMD
#PBS -q {{QUEUE}}
#PBS -l {{RESOURCE_SPEC}}
### --- SLURM (SCHEDULER=slurm) ---
# #SBATCH -J AIMD
# #SBATCH -p {{QUEUE}}
# #SBATCH {{RESOURCE_SPEC}}

cd "${PBS_O_WORKDIR:-$SLURM_SUBMIT_DIR}"
module purge
{{VASP_MODULE}}
source {{CONDA_INIT}}; conda activate {{DFT_ENV}}

NP=$( { cat "$PBS_NODEFILE" 2>/dev/null || echo "${SLURM_NTASKS:-1}"; } | wc -l )
export ASE_VASP_COMMAND="{{VASP_GAM_COMMAND}}"    # Γ-only: vasp_std 대신 vasp_gam
export VASP_PP_PATH={{VASP_PP_PATH}}

python ./aimd.py --file POSCAR
exit 0
```

**aimd.py (단일 구조 NVT MD, Γ-only):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read
from ase.build.tools import sort

parser = argparse.ArgumentParser()
parser.add_argument("--file", default="POSCAR", help="시작 구조 (POSCAR/.vasp/.cif)")
parser.add_argument("--testmode", action="store_true", help="입력파일만 생성")
args = parser.parse_args()

input_aimd = dict(             # ← §0c [2]: 시스템에 맞게 검토
    encut  = 400,
    nelm   = 500,
    ISYM   = 0,                # MD는 대칭 끔
    ismear = 0,
    lreal  = "Auto",          # 큰 셀 MD는 실공간 투영이 빠름
    lcharg = False,
    lwave  = False,
    lasph  = True,
    ALGO   = "Normal",
    # --- NVT MD ---
    IBRION = 0,               # MD 켜기
    ISIF   = 0,               # 부피/셀 고정 (NVT의 V)
    NSW    = 10000,           # 스텝 수 (0.5 fs × 10000 = 5 ps)
    POTIM  = 0.5,             # 타임스텝 (fs)
    # --- 온도 조절 (NVT의 T): Nosé-Hoover ---
    MDALGO = 2,
    SMASS  = 0,               # Nosé mass (열욕 결합 세기)
    TEBEG  = 3000,            # 시작 온도 (K)
    TEEND  = 3000,            # 종료 온도 (K)
)

struct = Path(args.file).resolve()
if not struct.is_file():
    raise FileNotFoundError(f"구조 파일 없음: {struct}")
atoms = read(struct)
if struct.suffix == ".cif":
    atoms = sort(atoms)

old_cwd = os.getcwd(); os.chdir(struct.parent)
try:
    calc = Vasp(
        xc="PBE",
        setups={"base": "recommended"},   # ← §0c [1]: 시스템 원소 맞춤
        kspacing=None, kgamma=None,        # 자동 k-mesh 끔
        kpts=(1, 1, 1), gamma=True,        # Γ-only (vasp_gam 전제)
        **input_aimd,
    )
    if args.testmode:
        calc.write_input(atoms)
    else:
        atoms.calc = calc; calc.calculate(atoms)
finally:
    os.chdir(old_cwd)
```

- **재시작(이어달리기):** AIMD는 `CONTCAR`(마지막 구조)를 `POSCAR`로 복사해 다시 제출하면 이어진다. 궤적 `XDATCAR`는 누적이므로 이어붙이려면 백업/병합 필요.
- **후처리:** `XDATCAR`는 §3-B(kinisi) MSD/확산 분석에 바로 입력 가능.
- **vasp_std vs vasp_gam:** Γ-only가 아니면(작은 셀, 정확한 BZ 필요) `vasp_std` + 정상 KPOINTS/KSPACING으로 §3-F 방식 사용.

---

## §4. 프로젝트 경로 / 반복 작업 패턴 (받는 사람이 채움)

> 받는 사람의 프로젝트 디렉토리와 자주 반복하는 작업 유형을 여기에 적어 두면, Claude가 같은 요청 시 이 관례를 단일 출처로 삼는다. 비어 있어도 무방.

| 경로 | 내용 |
|------|------|
| `~/...` | (예: GCGA/AGOX 전역최적화) |
| `~/...` | (예: MLIP-MD 분석 파이프라인) |

---

## §5. 코딩 작업 기본 자세

- 변경은 **최소·외과적으로**, 가정은 드러내고, 검증 가능한 성공 기준을 둘 것.
- 설명은 `LANG_PREF` 언어로, 계산과학 직관에 맞춰서.
- (선택) `karpathy-guidelines`/`simplify` 스킬이 설치돼 있으면 코딩 시작/점검에 사용. 없으면 위 원칙을 그대로 인라인 적용.
- 비자명한 작업은 코드 작성 전 계획부터 제시.

---

*이 파일은 한 연구자의 개인 `CLAUDE.md`를 같은 분야 동료 서버로 이식하기 위해 일반화·자가완결화한 버전입니다. 부트스트랩으로 자기 서버에 맞춰진 뒤, 새 패턴이 반복되면 §3·§4에 계속 추가하세요.*
