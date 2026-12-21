# dtsync: Digital–Physical Synchronization for Mobile Network Digital Twins

This repository contains the code to reproduce the experiments and figures of
our study on synchronizing a mobile network digital twin (DT) with the physical
network, evaluated in terms of **information**, **fidelity** and
**uncertainty**.

A DT mirrors the radio state of a network element (RSRP, SNR, CQI), and every
synchronization update costs signalling. We benchmark seven synchronization
schemes under an equal update budget and an imperfect channel (latency and
loss), using real 5G measurement traces:

| Family | Schemes |
| --- | --- |
| Time-triggered | Periodic, Random |
| Uncertainty-driven pull | Fixed, adaptive and naive process-noise models |
| Value-of-information push | Event-push, Hybrid VoI + AoI cap |

## Repository structure

```
dtsync/                  Python package
  data.py                dataset loading, cleaning, train/test split, AR(1) fit
  sim.py                 Numba simulator: Kalman twin, delayed updates, policies, latency/loss
  metrics.py             fidelity, information, AoI, PICP/NLL, weak-coverage F1, goodput
  runner.py              policy configurations and budget calibration (bisection)
scripts/
  get_data.sh            downloads the 5G dataset
  run_experiments.py     runs experiments E1–E5, writes results/
  make_tikz.py           writes pgfplots/TikZ figures from results/ (journal style)
  make_standalone.py     compiles each figure to a standalone .tex + vector PDF
paper/                   LaTeX sources (IEEEtran): system model, setup, results
  fig_concept.tex        concept figure (schematic, standalone)
run_all.sh               runs the complete pipeline
requirements.txt
```

## Requirements

- Python 3.10 or newer (tested with 3.13)
- `git` and `unzip` to download the dataset
- Optional, for PDFs: a LaTeX distribution with `pgfplots` (e.g. TeX Live).
  Compiling the full paper also needs `IEEEtran.cls` (included in TeX Live full
  and on Overleaf).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Quick start

Run everything from the repository root:

```bash
bash run_all.sh
```

This downloads the data, runs all experiments (about one minute on two CPU
cores), generates the figures and compiles them to PDF.

## Step-by-step pipeline

**1. Download the dataset.** The UCC 5G production dataset is cloned from
GitHub and unzipped into `data/raw/5G-production-dataset`:

```bash
bash scripts/get_data.sh
```

**2. Run the experiments.** Results are written to `results/`:

```bash
python scripts/run_experiments.py data/raw/5G-production-dataset
```

| Output | Experiment |
| --- | --- |
| `E1_budget_sweep.csv` | All policies × 6 budgets × 3 train/test splits |
| `E2_channel.csv` | 4 policies × 5 latencies × 4 loss rates (ρ = 0.1) |
| `E3_calibration.csv` | Reliability of the twin's prediction intervals |
| `E4_link_adaptation.csv` | Goodput vs block error rate for CQI back-off rules |
| `E5_timeline.json` | Example trajectories for illustration |
| `summary.json` | Dataset statistics and fitted AR(1) parameters |

**3. Generate the figures (TikZ, journal style).** This writes pgfplots code
with the data embedded into `paper/figures/tikz/`:

```bash
python scripts/make_tikz.py paper/figures/tikz
```

The default colour theme is `journal`. Other themes (`okabeito`, `tableau`,
`dark2`, `grayscale`) are written to `paper/figures/tikz/themes/`; to switch,
edit the last line of `paper/figures/tikz/styles.tex`.

**4. Compile standalone figure PDFs.** Each figure becomes a self-contained
`.tex` file and a vector PDF (plus a 300-dpi PNG if `pdftoppm` is installed)
in `figures/`:

```bash
python scripts/make_standalone.py figures journal paper
```

| Figure | Content | Width |
| --- | --- | --- |
| `fig_system` | System model diagram | one column |
| `fig_budget` | Information, fidelity and AoI vs budget | two columns |
| `fig_channel` | Information vs latency and packet loss | one column |
| `fig_calibration` | Reliability of the twin's uncertainty | one column |
| `fig_link_adaptation` | Goodput vs BLER for CQI back-off rules | one column |

**5. Compile the paper (optional).**

```bash
cd paper
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

## Reproducibility notes

- All random draws (train/test splits, random policy, packet loss) use fixed
  seeds, so repeated runs give identical results.
- Policy thresholds are calibrated on the training sessions only, and all
  metrics are computed on held-out test sessions.
- The 3GPP CQI-to-efficiency mapping (TS 38.214, CQI table 1) used for link
  adaptation is in `dtsync/metrics.py`.

## Dataset

D. Raca, D. Leahy, C. J. Sreenan and J. J. Quinlan, "Beyond Throughput, The
Next Generation: A 5G Dataset with Channel and Context Metrics," in *Proc. ACM
MMSys*, 2020, pp. 303–308. Data: <https://github.com/uccmisl/5Gdataset>.
Please cite the dataset if you use it.

## Citation

If you use this code, please cite our paper (reference to be added).
