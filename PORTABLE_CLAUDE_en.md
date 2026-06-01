# Portable Working Notes (PORTABLE_CLAUDE.md)

A self-contained `CLAUDE.md` for **computational materials-science researchers**
(ASE · MACE/SevenNet/UMA · VASP · HPC). It is **not tied to any specific person,
path, or cluster**: on first read it **detects and locks in the host server's
environment**, then operates against those values.

> **How the receiving server's Claude uses this file (every request):**
> 1. Read the **§0b Environment block** first. If any `<UNSET>` remains, **run the §0 bootstrap before anything else**.
> 2. Once filled, find the request type in the §3 routing table and treat the named section's skeleton as the **single source of truth**.
> 3. Every code template is reproducible from this file alone (no skill/memory dependency). Skills are "use if installed, otherwise inline the §5 principles."
> 4. For non-trivial work, present a **plan before writing code**.

---

## §0. Bootstrap (run first when this file is read)

**Trigger:** any `<UNSET>` in §0b means "un-localized" → run the steps below. If all filled, skip and proceed.

### Step 1 — Non-interactive auto-detection (probe everything first)

Run these to gather candidates (ignore failures, keep going):

```bash
# conda install/base + env list
conda info --base 2>/dev/null
conda env list 2>/dev/null
# MLIP/analysis packages per env:
#   conda run -n <env> pip list 2>/dev/null | grep -Ei 'mace-torch|sevenn|fairchem|kinisi|scipp|pymatgen|^ase '
# scheduler
command -v qsub; command -v sbatch
# module system (shell function -> use type, not command -v)
type module 2>/dev/null; echo "$LMOD_CMD"
module avail vasp 2>&1 | head -50; module spider vasp 2>&1 | head -20
# GPU
nvidia-smi -L 2>/dev/null
# MLIP model files
find "$HOME" -maxdepth 6 \( -name '*.model' -o -name '*.pth' -o -name '*.pt' \) 2>/dev/null | head -40
# queue/partition candidates
qstat -Q 2>/dev/null; sinfo -s 2>/dev/null
```

Whatever is **uniquely determined, fill into §0b without asking**:
- `CONDA_INIT` = `<conda base>/etc/profile.d/conda.sh` (auto-detect anaconda3/miniconda3/miniforge)
- `MLIP_ENV`·`MODEL_TYPE` = env where an MLIP package (`mace-torch`/`sevenn`/`fairchem`) is installed, and its type
- `ANALYSIS_ENV` = env with `kinisi`/`scipp`/`pymatgen` (usually same as MLIP_ENV)
- `DFT_ENV` = env with `ase` (may differ from MLIP_ENV)
- `SCHEDULER` = `qsub`→`pbs` / `sbatch`→`slurm` / neither → `none`
- `MODULE_SYSTEM` = `yes`/`no`
- `DEVICE` = `cuda` if GPU present else `cpu`
- `MODEL_PATH`·`MODEL_HEAD` = if a single model, its path + head inferred from filename pattern (`mace-mh`/`mp`/`omat`…)

### Step 2 — Batched questions (only what detection couldn't pin down, **all at once**)

Pre-fill each with the detected default and ask "is this right? / pick one." Skip any item already uniquely determined:

1. **Standard conda env** — if no suitable env exists or a clean one is wanted, "create a standard analysis env?" (env name, `PY_VERSION`=3.10 default, packages per **§0a** below). Skip if a suitable env already exists.
2. **MLIP env / model** — only if ≥2 candidates. "Detected envs {…}, models {…}; which is the default?"
3. **MODEL_HEAD confirm** — confirm the head inferred from the filename (e.g. `omat_pbe`).
4. **Queue/partition + resource spec** — show detected queues + default queue and a `RESOURCE_SPEC` line (site convention, not detectable).
5. **Use VASP (DFT)?** — if Yes, lock `VASP_PP_PATH` (if auto-search failed), `VASP_MODULE`, `VASP_COMMAND` (vasp_std), `VASP_GAM_COMMAND` (vasp_gam, for AIMD); if No, mark §3-F/§3-G as N/A.
6. **Response language (`LANG_PREF`)** — the recipient's default.

### Step 3 — Write §0b + print §0c checklist

- Write confirmed values **into §0b, updating this file** → later sessions never re-detect or re-ask.
- Then **print the §0c mandatory-review checklist once** and set the `unreviewed items` marker at the top of §0b.

### Graceful degradation (when detection finds nothing)

- **No conda** → look for venv/module python; if none, just ask how python should be run.
- **No scheduler (workstation)** → replace §2 batch with `nohup … &` / direct-run guidance.
- **No GPU** → all calcs `device="cpu"`, recommend fewer MD steps.
- **No module system** → ask for conda-installed VASP or an absolute binary path.
- **No MLIP model** → ask for a model path or give download guidance.
- **No suitable env** → offer to create a standard env via the §0a recipe (when conda is present).

---

## §0a. Standard conda env recipe (when needed — the shared base for all code)

> If no suitable env exists or the user wants a fresh one, create it below. `PY_VERSION` defaults to 3.10.
> After install, record the env name in §0b's `MLIP_ENV`/`ANALYSIS_ENV` (usually the same).

```bash
ENV={{ENV_NAME}}        # e.g. mlip
conda create -n "$ENV" python={{PY_VERSION}} -y     # PY_VERSION=3.10 default
source {{CONDA_INIT}}; conda activate "$ENV"

# --- mandatory common packages (assumed by every template) ---
pip install ase numpy matplotlib scienceplots ipykernel nglview
#   ase: structure IO/calc / scienceplots: §3-A plots / ipykernel: notebooks / nglview: §3-E ngl viewer

# --- analysis (§3-B MSD etc.) ---
pip install pymatgen kinisi scipp

# --- MLIP (one matching MODEL_TYPE) ---
pip install mace-torch          # mace
# pip install sevenn            # sevenn
# pip install fairchem-core     # uma

# --- register Jupyter kernel (so this env is selectable in notebooks) ---
python -m ipykernel install --user --name "$ENV" --display-name "Python ($ENV)"
```

- **torch:** `mace-torch` pulls in CPU/CUDA torch. On GPU, verify with `python -c "import torch; print(torch.cuda.is_available())"`. sevenn/uma may require specific torch versions.
- **scienceplots LaTeX:** the `["science"]` style needs LaTeX. If unavailable, install `texlive` or add `"no-latex"` to the style list (`["science","notebook","no-latex"]`).
- **VASP (DFT):** if used, build `DFT_ENV` with the same recipe (MLIP package optional).

---

## §0b. Environment block (filled by bootstrap — single source of truth)

> If any `<UNSET>` remains, run §0 first. Only the values here are referenced by the §1–§5 templates.

```ini
# unreviewed items: <UNSET>   # e.g. [1,2,3,4,5,6] ; drop each as §0c is confirmed, [] when none

CONDA_INIT    = <UNSET>       # e.g. ~/anaconda3/etc/profile.d/conda.sh
PY_VERSION    = 3.10          # default python for new envs (§0a)
MLIP_ENV      = <UNSET>       # conda env for MACE/SevenNet/UMA MD & opt
DFT_ENV       = <UNSET>       # env for ASE->VASP (may equal MLIP_ENV)
ANALYSIS_ENV  = <UNSET>       # env for kinisi/scipp/pymatgen post-processing (usually MLIP_ENV)
MODEL_TYPE    = <UNSET>       # mace | sevenn | uma
MODEL_PATH    = <UNSET>       # absolute path to the MLIP model file
MODEL_HEAD    = <UNSET>       # e.g. omat_pbe (model-specific; blank if none)
DEVICE        = <UNSET>       # cuda | cpu
SCHEDULER     = <UNSET>       # pbs | slurm | none
QUEUE         = <UNSET>       # queue/partition name
RESOURCE_SPEC = <UNSET>       # PBS: select=1:ncpus=64:ngpus=1 / SLURM: --gres=gpu:1 ...
MODULE_SYSTEM = <UNSET>       # yes | no
VASP_MODULE   = <UNSET>       # module load string (N/A if no DFT)
VASP_COMMAND  = <UNSET>       # e.g. mpirun -np $NP vasp_std > stdout (N/A if no DFT)
VASP_GAM_COMMAND = <UNSET>    # for Γ-only AIMD: same as above with vasp_std→vasp_gam (§3-G)
VASP_PP_PATH  = <UNSET>       # POTCAR directory (N/A if no DFT)
LANG_PREF     = <UNSET>       # response language
```

---

## §0c. Mandatory review checklist (print once, right after bootstrap)

> Values the machine **inferred but a human must physically own**. Left as-is they can be silently wrong, so print them to the session and re-raise any unconfirmed item right before the related DFT/MD work.

```
⚠️ Auto-configuration done. The following items you must verify/edit yourself:

[1] POTCAR semi-valence (POTCAR_SETUPS)  — current: {"base":"recommended"}
    Why: transition metals / alkali & alkaline-earth have semicore (p,s) states that
         participate in bonding and need _sv/_pv POTCARs. "recommended" alone gives
         wrong energies/lattice constants for TMs. Depends on the ELEMENTS you study,
         not the server -> cannot be auto-set.
    Check: list system elements -> e.g. {"base":"recommended","Fe":"_pv","Ca":"_sv"}.
           Cross-check the VASP recommended table (README in the POTCAR dir).

[2] INCAR physics (ISMEAR/SIGMA, ENCUT, IVDW, ISIF)
    Why: ismear=0 (Gaussian) is for insulators/molecules. Metals need ismear=1 or -5
         for correct occupations. ENCUT ~= 1.3x POTCAR ENMAX by convention.
         IVDW=11 (D3) may be inappropriate depending on the system.
    Check: decide metal vs insulator -> set ismear. `grep ENMAX POTCAR` for ENCUT floor.
           Judge whether vdW is needed (layered/molecular).

[3] k-point density (KSPACING=0.30 / KPOINTS)
    Why: 0.30 is a starting value, not converged. Metals need finer sampling.
    Check: sweep KSPACING 0.30->0.20, confirm energy convergence (<1 meV/atom), then fix.

[4] MLIP model coverage (MODEL_PATH / MODEL_HEAD={{inferred}})
    Why: confirm the chosen model's training elements/chemistry cover your system.
         Out-of-domain -> forces/energies unreliable.
    Check: verify training-set element coverage. Validate the inferred head once.

[5] Queue/resources/walltime (QUEUE={{val}}, RESOURCE_SPEC={{val}})
    Why: if the batch spec exceeds the detected queue's ncpus/walltime limits it is
         rejected immediately.
    Check: PBS `qstat -Qf {{queue}}` / SLURM `scontrol show partition {{queue}}`.

[6] VASP_PP_PATH integrity ({{path}})
    Why: path found, but PBE/LDA or old versions may be mixed. Wrong set -> all calcs void.
    Check: `ls {{path}}` for the PBE set (potpaw_PBE etc.) and per-element folders.
```

> **Behavior:** after printing, record `[1..6]` in §0b's `unreviewed items`. Drop each item as the user confirms it. Right before generating DFT/MD code, if related items are still unconfirmed, briefly re-raise (e.g. DFT request with [1][2][3] open → recommend confirming first).

---

## §1. Shell aliases (optional — fill to the recipient's environment)

> Personal aliases do not transfer. If the recipient has frequently used aliases in `~/.bashrc`, list them here so Claude can assume them. Fine to leave empty.

| Alias | Meaning | (example) |
|-------|---------|-----------|
| `ww`  | `watch -n 1 qstat` / `watch -n 1 squeue` | queue monitor |
| `www` | `watch -n 1 nvidia-smi` | GPU monitor |
| `ll`  | `ls -l` | |

---

## §2. Common command patterns (HPC)

### Submit / monitor — depends on `SCHEDULER`

```bash
# PBS
qsub batch.sh ; qstat -a ; qstat -f ; tail -f *.log
# SLURM
sbatch batch.sh ; squeue -u $USER ; scontrol show job <id> ; tail -f slurm-*.out
# none (workstation)
nohup python run.py > run.log 2>&1 & ; tail -f run.log
```

### Standard batch template (use only the header matching `SCHEDULER`)

```bash
#!/bin/bash
### --- PBS header (SCHEDULER=pbs) ---
#PBS -N {{job_name}}
#PBS -q {{QUEUE}}
#PBS -l {{RESOURCE_SPEC}}        # e.g. select=1:ncpus=64:ngpus=1
#PBS -j oe
### --- SLURM header (SCHEDULER=slurm) ---
# #SBATCH -J {{job_name}}
# #SBATCH -p {{QUEUE}}
# #SBATCH {{RESOURCE_SPEC}}      # e.g. --gres=gpu:1 --cpus-per-task=64
# #SBATCH -o %x-%j.out

source {{CONDA_INIT}}
conda activate {{MLIP_ENV}}      # or {{DFT_ENV}}
# {{VASP_MODULE}}                # only when using VASP (MODULE_SYSTEM=yes)

cd "${PBS_O_WORKDIR:-$SLURM_SUBMIT_DIR}"
python run.py
```

- conda activation must live **inside** the submitted `.sh` (not the calling shell).
- Work dir: `$PBS_O_WORKDIR` (PBS) or `$SLURM_SUBMIT_DIR` (SLURM).

### git upload

```bash
git add . && git commit -m "<msg>" && git push -u origin main
```

---

## §3. Code request → template routing

| Request type | Section |
|--------------|---------|
| Plot / graph | **§3-A** (SciencePlots style·rcParams) |
| MSD / diffusivity | **§3-B** (kinisi or time-origin average) |
| MD simulation | **§3-C** (MLIP NPT→NVT chain) |
| Structure optimization/relaxation | **§3-D** (MLIP + FrechetCellFilter) |
| MD trajectory visualization | **§3-E** (minimal ngl) |
| DFT (VASP, ASE) | **§3-F** (job.sh + opt.py recursive batch / opt_single.py single+KPOINTS) |
| AIMD (VASP NVT MD, Γ-only) | **§3-G** (vasp_gam, Nosé-Hoover NVT) |
| conda env / package install | **§0a** (standard env recipe, python 3.10) |
| Job submission | **§2** (batch template) |

**Common ASE conventions** (assumed by the sections below):
- IO: `read("*.cif"/"*.vasp"/"*.extxyz")`, `atoms.write("POSCAR", format="vasp", sort=True)`.
- Symmetry-preserving: `FixSymmetry` + `symprec=1e-5`; cell relaxation via `FrechetCellFilter`.
- Fix seeds for reproducibility (MD `seed_value=2026`, post-processing/analysis `42`).
- Analysis/plot scripts take `--base-dir`/`--out` argparse; keep analysis and plotting separate.
- Visualization: `from ase.visualize import view; view(atoms, viewer="ngl")` (interactive ngl, Ball-size slider).

**Add the recipient's recurring patterns / project index freely in §4.**

---

## §3-A. Default plot style (SciencePlots)

Use the `["science","notebook"]` theme — globally (`plt.style.use([...])`) or locally (`with plt.style.context([...]):`).

```python
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import scienceplots

plt.style.use(["science", "notebook"])
plt.rcParams.update({
    'figure.figsize': (10, 6),     # comparison subplots: (12, 8)
    'font.family': 'Arial',
    'font.size': 18,
    'axes.labelsize': 20, 'axes.titlesize': 22,
    'xtick.labelsize': 18, 'ytick.labelsize': 18,
    'xtick.major.size': 8, 'ytick.major.size': 8,
    'xtick.minor.size': 4, 'ytick.minor.size': 4,
    'legend.fontsize': 18, 'legend.frameon': True,
    'lines.linewidth': 3.5,        # 4-6 when emphasizing
    'figure.dpi': 100, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
})
```

**Conventions:** first series `C1` (orange), second `C0` (blue) / formulas in LaTeX (`Cu$_2$O`, `$\AA^2$`, `cm$^2$/s`) / save to `plots_detail/` (`mkdir(exist_ok=True)`) at `dpi=300` / convert time axis to ps then label `'Time (ps)'` / comparisons via `subplots(2,1,figsize=(12,8),sharex=True)` / ticks via `ticker.MultipleLocator`.

---

## §3-B. MSD / diffusivity (kinisi)

**Option 1 — kinisi DiffusionAnalyzer (recommended, XDATCAR-based):**

```python
import numpy as np, matplotlib.pyplot as plt, scipp as sc, scienceplots
from pathlib import Path
from pymatgen.io.vasp import Xdatcar
from kinisi.analyze import DiffusionAnalyzer

params = {
    'specie': 'O',                                   # element to track
    'time_step': 1.0 * sc.Unit('fs'),
    'step_skip': 100.0 * sc.Unit('dimensionless'),   # save interval
    'progress': False, 'dimension': 'xyz',
}
rng = np.random.RandomState(42)
diffusivity_time = 100000                            # fit start time (fs)

xd = Xdatcar('CuO/CuO_total_XDATCAR')                # convert traj -> vasp-xdatcar first
diff = DiffusionAnalyzer.from_xdatcar(xd, **params)
diff.diffusion(diffusivity_time * sc.Unit('fs'), progress=False, random_state=rng)

mean_d, std_d = np.mean(diff.D.values), np.std(diff.D.values)   # cm^2/s
time_ps = diff.dt.values / 1000

with plt.style.context(["science", "notebook"]):
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(time_ps, diff.msd.values, '-', label=f"CuO (D = {mean_d:.2e} cm$^2$/s)")
    lower, upper = np.percentile(diff.distributions, [16, 84], axis=1)   # 1-sigma band
    ax.fill_between(time_ps, lower, upper, alpha=0.3, lw=0)
    ax.set_xlabel('Time (ps)'); ax.set_ylabel(r'Mean sq. disp. of O atoms ($\AA^2$)')
    ax.legend(loc='best'); plt.tight_layout()
    Path('plots_detail').mkdir(exist_ok=True)
    plt.savefig('plots_detail/MSD.png', dpi=300)
```

- For multiple systems use a `systems = {name: path}` dict and tidy labels with `display_names`.
- traj → XDATCAR: `from ase.io import read, write; write('X_XDATCAR', read('x.traj', index=':'), format='vasp-xdatcar')`

**Option 2 — time-origin average (no kinisi, lower noise):**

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

## §3-C. MLIP MD simulation (NPT → NVT chain)

> Key points: (1) fully fix seeds (2) relax cell with NPT then NVT (3) auto-restart from traj frame count (4) custom step/time/temp/pressure log (5) convert to extxyz when done.

**Config & seeds (top of file) — pick the calculator by `MODEL_TYPE`:**

```python
import os, datetime, numpy as np, torch, random
seed_value = 2026
random.seed(seed_value); np.random.seed(seed_value)
torch.manual_seed(seed_value); torch.cuda.manual_seed_all(seed_value)

from ase import units
from ase.io import read, write, Trajectory
from ase.md.nose_hoover_chain import IsotropicMTKNPT, NoseHooverChainNVT
from ase.md.velocitydistribution import MaxwellBoltzmannDistribution, Stationary

# --- calculator: use only the one matching MODEL_TYPE ---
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

**Conventions (must follow):**
- **Auto-restart:** if `{input_file}_{stage}.traj` exists, completed steps = `(len(frames)-1)*log_interval` → skip if ≥ target, else continue from the last frame with `mode='a'` for the remaining steps. Fresh start → `mode='w'`.
- **Initial velocities:** only on fresh start, `MaxwellBoltzmannDistribution(atoms, temperature_K=..., rng=np.random.default_rng(seed_value))` + `Stationary(atoms)`.
- **NPT:** `IsotropicMTKNPT(atoms, timestep=timestep_fs*units.fs, temperature_K=..., pressure_au=..., tdamp=npt_tdamp_fs*units.fs, pdamp=npt_pdamp_fs*units.fs)`.
- **NVT:** continue from the NPT last frame (`read(npt.traj, index=-1)`) with `NoseHooverChainNVT(atoms, timestep=..., temperature_K=..., tdamp=nvt_tdamp_fs*units.fs)`.
- **Logger:** `dyn.attach` a traj (`Trajectory(fname, mode, atoms)`, interval=log_interval) and a text log. Columns = Step/Time(ps)/Temp(K)/Pressure(GPa)/Timestamp. Pressure = `-(stress[0]+stress[1]+stress[2])/3/units.GPa` (`get_stress(include_ideal_gas=True)`). On restart, skip the duplicate internal_step==0 line.
- **Post:** after finishing, `write(..._{stage}.extxyz, read(traj, index=":"))`.
- Variants: NVT-only, multi-temperature chains, etc.

---

## §3-D. Structure optimization (MLIP + cell relaxation)

```python
from ase.io import read, write
from ase.optimize import BFGS, BFGSLineSearch
from ase.filters import FrechetCellFilter
from ase.constraints import FixSymmetry          # if preserving symmetry

# calculator: match MODEL_TYPE (see §3-C). opt prefers float64 for accuracy:
from mace.calculators import MACECalculator
calc = MACECalculator(model_paths="{{MODEL_PATH}}", device="{{DEVICE}}",
                      head="{{MODEL_HEAD}}", default_dtype="float64")

input_file = "CuO_interface"; input_format = "vasp"
atoms = read(f"{input_file}.{input_format}"); atoms.calc = calc

# atoms.set_constraint(FixSymmetry(atoms, symprec=1e-5))   # if preserving symmetry
cell_filter = FrechetCellFilter(atoms)        # relax cell + positions together
opt = BFGS(cell_filter)
opt.run(fmax=1e-2)

atoms.write(f"{input_file}_relaxed.vasp", format="vasp")
sc = read(f"{input_file}_relaxed.vasp") * (3, 3, 1)        # supercell for MD input
sc.write(f"{input_file}_rep.vasp", format='vasp', sort=True)
```

- Default optimizer `BFGS`; for tough cases `BFGSLineSearch`/`FIRE`. `fmax=1e-2` is common.
- Positions-only: drop `FrechetCellFilter` and use `BFGS(atoms)`.

---

## §3-E. MD trajectory visualization (ngl, minimal form)

> Prefer reading the whole traj straight into ngl with no processing. Do not add subsampling, manual Atoms reconstruction, or plots. Provide as a notebook cell.

**ASE traj/extxyz:**
```python
from ase.io import read
from ase.visualize import view
view(read("md_nvt.traj", index=":"), viewer="ngl")   # or .extxyz
```

**torch-sim h5md (file-lock workaround is mandatory while writing):**
```python
import os
os.environ["HDF5_USE_FILE_LOCKING"] = "FALSE"
from torch_sim.trajectory import TorchSimTrajectory
from ase.visualize import view
with TorchSimTrajectory("process_torchsim/md_nvt.h5md") as traj:
    frames = [traj.get_atoms(i) for i in range(len(traj.get_steps("positions")))]
view(frames, viewer="ngl")
```

- Passing a frame list gives ngl a play button + slider for animation. Use the Ball-size slider to adjust atom size.

---

## §3-F. DFT calculation (VASP, ASE) — batch (manual submit)

> Active only when `Use VASP (DFT)=Yes`. Self-contained — write the blocks below as files.
> Layout: `job.sh` (batch) + `opt.py` (recursive batch, KSPACING) / `opt_single.py` (single, uses KPOINTS if present).
> **If §0c [1][2][3][6] are unconfirmed, recommend confirming first.**

**Conventions (must follow):**
- **Batch `opt.py`**: `rglob` all `.vasp` under cwd, compute each in `parent/stem/`. Convert `.cif` → `.vasp` first. **Always `KSPACING`** (ignores KPOINTS). Log failures to `error_summary.log` and skip.
- **Single `opt_single.py`**: compute one `--file` structure in its directory. If a `KPOINTS` is present there, use it. ⚠️ ASE `Vasp.read_kpoints` is ignored unless `kspacing` is None, so the order must be `calc.set(kspacing=None)` → `calc.read_kpoints(path)`.
- `setups` semi-valence must **match the actual system elements** (§0c [1]). `--testmode` = write inputs only.

**job.sh:**
```bash
#!/bin/sh
### --- PBS (SCHEDULER=pbs) ---
#PBS -N DFT
#PBS -q {{QUEUE}}
#PBS -l {{RESOURCE_SPEC}}        # e.g. nodes=1:ppn=64
### --- SLURM (SCHEDULER=slurm) ---
# #SBATCH -J DFT
# #SBATCH -p {{QUEUE}}
# #SBATCH {{RESOURCE_SPEC}}

cd "${PBS_O_WORKDIR:-$SLURM_SUBMIT_DIR}"

module purge
{{VASP_MODULE}}                  # when MODULE_SYSTEM=yes

source {{CONDA_INIT}}
conda activate {{DFT_ENV}}

NP=$( { cat "$PBS_NODEFILE" 2>/dev/null || echo "${SLURM_NTASKS:-1}"; } | wc -l )
export ASE_VASP_COMMAND="{{VASP_COMMAND}}"     # e.g. mpirun -np $NP vasp_std > stdout
export VASP_PP_PATH={{VASP_PP_PATH}}

python ./opt.py                  # recursive .vasp under cwd (KSPACING)
# python ./opt_single.py --file POSCAR   # single; uses KPOINTS if present in that dir
exit 0
```

**opt.py (recursive batch — all .vasp under cwd, always KSPACING):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read, write
from ase.build.tools import sort
'''edit points: INCAR / POTCAR semi-valence in setups / python path in job.sh'''

parser = argparse.ArgumentParser()
parser.add_argument("--testmode", action="store_true", help="write inputs only")
args = parser.parse_args()
testmode = args.testmode

input_scf = dict(                # <- §0c [2]: review for your system
    encut=400, nelm=500, nsw=500, ISYM=2, ibrion=2,
    ismear=0, sigma=0.1, lcharg=False, lasph=True,
    kspacing=0.30, kgamma=True, ivdw=11, algo="All",
    lreal=False, ediff=1e-7, potim=0.2, isif=3,   # from isif>=2 step you must use 2
)

root_path = Path.cwd()

for cif_file in root_path.rglob("*.cif"):        # .cif -> .vasp (recursive)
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
            setups={"base": "recommended"},      # <- §0c [1]: match system elements (e.g. "Fe":"_pv")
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
            print(f"⚠️  {calc_dir} error, skipping: {e}"); continue
    finally:
        os.chdir(old_cwd)
```

**opt_single.py (single structure — uses KPOINTS in the same dir if present):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read
from ase.build.tools import sort

parser = argparse.ArgumentParser()
parser.add_argument("--file", default="POSCAR", help="single structure (POSCAR/.vasp/.cif)")
parser.add_argument("--testmode", action="store_true", help="write inputs only")
args = parser.parse_args()
testmode = args.testmode

input_scf = dict(                # same as opt.py — review §0c [2]
    encut=400, nelm=500, nsw=500, ISYM=2, ibrion=2,
    ismear=0, sigma=0.1, lcharg=False, lasph=True,
    kspacing=0.30, kgamma=True, ivdw=11, algo="All",
    lreal=False, ediff=1e-7, potim=0.2, isif=3,
)

struct = Path(args.file).resolve()
if not struct.is_file():
    raise FileNotFoundError(f"structure not found: {struct}")
atoms = read(struct)
if struct.suffix == ".cif":
    atoms = sort(atoms)

work_dir = struct.parent
kpoints_path = work_dir / "KPOINTS"
old_cwd = os.getcwd(); os.chdir(work_dir)
try:
    calc = Vasp(xc="PBE", setups={"base": "recommended"}, **input_scf)   # <- §0c [1]
    if kpoints_path.exists():
        calc.set(kspacing=None, kgamma=None)     # disable KSPACING first
        calc.read_kpoints(str(kpoints_path))     # then read KPOINTS (order matters)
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

> For running ab initio MD directly in VASP. **Γ-point only**, so use the **`vasp_gam`** binary instead of `vasp_std` (faster, less memory), turn off the automatic k-mesh (kgamma/kspacing), and pin a single Γ-point.
> **Methodology:** Γ-only is valid only when the cell is large enough that BZ sampling converges at Γ alone (AIMD usually uses large supercells, so OK). Inappropriate for small cells. Also review §0c [1][2].

**job_aimd.sh (overrides ASE_VASP_COMMAND with vasp_gam):**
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
export ASE_VASP_COMMAND="{{VASP_GAM_COMMAND}}"    # Γ-only: vasp_gam instead of vasp_std
export VASP_PP_PATH={{VASP_PP_PATH}}

python ./aimd.py --file POSCAR
exit 0
```

**aimd.py (single-structure NVT MD, Γ-only):**
```python
import argparse, os
from pathlib import Path
from ase.calculators.vasp import Vasp
from ase.io import read
from ase.build.tools import sort

parser = argparse.ArgumentParser()
parser.add_argument("--file", default="POSCAR", help="initial structure (POSCAR/.vasp/.cif)")
parser.add_argument("--testmode", action="store_true", help="write inputs only")
args = parser.parse_args()

input_aimd = dict(             # <- §0c [2]: review for your system
    encut  = 400,
    nelm   = 500,
    ISYM   = 0,                # MD: symmetry off
    ismear = 0,
    lreal  = "Auto",          # real-space projection is faster for large MD cells
    lcharg = False,
    lwave  = False,
    lasph  = True,
    ALGO   = "Normal",
    # --- NVT MD ---
    IBRION = 0,               # turn on MD
    ISIF   = 0,               # fix volume/cell shape (the 'V' in NVT)
    NSW    = 10000,           # steps (0.5 fs × 10000 = 5 ps)
    POTIM  = 0.5,             # timestep (fs)
    # --- thermostat (the 'T' in NVT): Nosé-Hoover ---
    MDALGO = 2,
    SMASS  = 0,               # Nosé mass (thermostat coupling strength)
    TEBEG  = 3000,            # start temperature (K)
    TEEND  = 3000,            # end temperature (K)
)

struct = Path(args.file).resolve()
if not struct.is_file():
    raise FileNotFoundError(f"structure not found: {struct}")
atoms = read(struct)
if struct.suffix == ".cif":
    atoms = sort(atoms)

old_cwd = os.getcwd(); os.chdir(struct.parent)
try:
    calc = Vasp(
        xc="PBE",
        setups={"base": "recommended"},   # <- §0c [1]: match system elements
        kspacing=None, kgamma=None,        # disable automatic k-mesh
        kpts=(1, 1, 1), gamma=True,        # Γ-only (assumes vasp_gam)
        **input_aimd,
    )
    if args.testmode:
        calc.write_input(atoms)
    else:
        atoms.calc = calc; calc.calculate(atoms)
finally:
    os.chdir(old_cwd)
```

- **Restart (continue):** copy `CONTCAR` (last frame) to `POSCAR` and resubmit to continue. `XDATCAR` accumulates, so back up/merge to stitch trajectories.
- **Post:** `XDATCAR` feeds directly into §3-B (kinisi) MSD/diffusivity analysis.
- **vasp_std vs vasp_gam:** if not Γ-only (small cell, accurate BZ needed), use `vasp_std` + a normal KPOINTS/KSPACING via the §3-F approach.

---

## §4. Project paths / recurring patterns (recipient fills in)

> List the recipient's project directories and recurring task types here so Claude treats these conventions as the single source of truth on similar requests. Fine to leave empty.

| Path | Contents |
|------|----------|
| `~/...` | (e.g. GCGA/AGOX global optimization) |
| `~/...` | (e.g. MLIP-MD analysis pipeline) |

---

## §5. Coding posture

- Make changes **surgical and minimal**, surface assumptions, define verifiable success criteria.
- Explain in the `LANG_PREF` language, framed around computational-science intuition.
- (Optional) If `karpathy-guidelines`/`simplify` skills are installed, use them at start/review of coding. Otherwise inline the principles above.
- For non-trivial work, present a plan before writing code.

---

*This file is a generalized, self-contained version of one researcher's personal `CLAUDE.md`, meant to be transplanted to a same-field colleague's server. Once localized by the bootstrap, keep extending §3·§4 as new patterns recur.*
