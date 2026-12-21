"""Run all experiments.
Usage (from the repository root):
    python scripts/run_experiments.py [data_dir]
Writes CSV/JSON results to results/.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dtsync.data import KPIS, R_MEAS, TOL, fit_ar1, load_traces, split
from dtsync.metrics import CQI_EFF, goodput_ratio
from dtsync.runner import CONFIGS, PERIODIC_FIXED, evaluate_cfg

ROOT = sys.argv[1] if len(sys.argv) > 1 else "data/raw/5G-production-dataset"
OUT = "results"
os.makedirs(OUT, exist_ok=True)
t0 = time.time()

traces = load_traces(ROOT)
summary = {"n_traces": len(traces),
           "n_samples": int(sum(len(t["X"]) for t in traces)),
           "by_mobility": {m: int(sum(len(t["X"]) for t in traces if t["mobility"] == m))
                           for m in ("Static", "Driving")}}

# ---------------- E1: fidelity / information vs update budget (3 random splits)
RATES = [0.02, 0.05, 0.1, 0.2, 0.33, 0.5]
rows = []
for split_seed in (0, 1, 2):
    train, test = split(traces, seed=split_seed)
    model = fit_ar1(train)
    if split_seed == 0:
        summary["model"] = {k: dict(a=float(model[0][i]), q=float(model[1][i]))
                            for i, k in enumerate(KPIS)}
        summary["n_train"], summary["n_test"] = len(train), len(test)
    for cfg in CONFIGS:
        for r in RATES:
            rs, _ = evaluate_cfg(train, test, model, cfg, r, seed=split_seed + 1)
            for x in rs:
                x["split"] = split_seed
            rows += rs
    print(f"E1 split {split_seed} done {time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(f"{OUT}/E1_budget_sweep.csv", index=False)

# fixed split for the remaining experiments
train, test = split(traces, seed=0)
model = fit_ar1(train)

# ---------------- E2: channel impairments (latency, loss) at 10% budget
SUB = [c for c in CONFIGS if c.name in ("Periodic", "Uncertainty-pull (adaptive Q)",
                                         "Event-push (VoI)", "Hybrid VoI+AoI")]
rows = []
for d in (0, 1, 2, 5, 10):
    for loss in (0.0, 0.1, 0.3, 0.5):
        for cfg in SUB:
            rs, _ = evaluate_cfg(train, test, model, cfg, 0.1, delay=d, loss=loss, by_mobility=False)
            rows += rs
print(f"E2 done {time.time()-t0:.0f}s", flush=True)
pd.DataFrame(rows).to_csv(f"{OUT}/E2_channel.csv", index=False)

# ---------------- E3: uncertainty calibration (fixed vs adaptive Q) at 10% budget
levels = np.array([0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99])
from scipy.stats import norm
rows = []
runs_keep = {}
for cfg in (PERIODIC_FIXED, CONFIGS[0]):
    _, runs = evaluate_cfg(train, test, model, cfg, 0.1)
    runs_keep[cfg.name] = runs
    for mob in ("All", "Static", "Driving"):
        rs = [u for u in runs if mob == "All" or u["mobility"] == mob]
        X = np.concatenate([u["X"] for u in rs]); xh = np.concatenate([u["xh"] for u in rs])
        P = np.concatenate([u["P"] for u in rs])
        z = np.abs(X - xh) / np.sqrt(P + R_MEAS)
        for k, name in enumerate(KPIS):
            for lv in levels:
                rows.append(dict(model=cfg.name, subset=mob, kpi=name, nominal=lv,
                                 empirical=float(np.mean(z[:, k] <= norm.ppf(0.5 + lv / 2)))))
pd.DataFrame(rows).to_csv(f"{OUT}/E3_calibration.csv", index=False)

# ---------------- E4: uncertainty-aware link adaptation (goodput vs BLER)
rows = []
for name, runs in runs_keep.items():
    X = np.concatenate([u["X"] for u in runs]); xh = np.concatenate([u["xh"] for u in runs])
    sd = np.sqrt(np.concatenate([u["P"] for u in runs])[:, 2] + R_MEAS[2])
    for z in np.linspace(0, 2.5, 26):
        g, b = goodput_ratio(X[:, 2], xh[:, 2], sd, z)
        rows.append(dict(model=name, rule="sigma-scaled back-off", knob=z, goodput=g, BLER=b))
    if name == "Periodic":
        for c in np.linspace(0, 6, 25):   # constant back-off of c CQI steps, ignores uncertainty
            g, b = goodput_ratio(X[:, 2], xh[:, 2] - c, np.zeros_like(sd), 0)
            rows.append(dict(model=name, rule="constant back-off", knob=c, goodput=g, BLER=b))
pd.DataFrame(rows).to_csv(f"{OUT}/E4_link_adaptation.csv", index=False)

# ---------------- E5: example timelines for the figure
ex = {}
pick = max(range(len(test)), key=lambda i: (test[i]["mobility"] == "Driving") * len(test[i]["X"]))
for cfg in CONFIGS:
    if cfg.name in ("Periodic", "Event-push (VoI)", "Uncertainty-pull (adaptive Q)"):
        _, runs = evaluate_cfg(train, [test[pick]], model, cfg, 0.1, by_mobility=False)
        u = runs[0]
        sl = slice(600, 900)
        ex[cfg.name] = dict(x=u["X"][sl, 0].tolist(), xh=u["xh"][sl, 0].tolist(),
                            sd=np.sqrt(u["P"][sl, 0] + R_MEAS[0]).tolist(),
                            age=u["age"][sl].tolist())
ex["file"] = test[pick]["file"]
json.dump(ex, open(f"{OUT}/E5_timeline.json", "w"))
summary["runtime_s"] = time.time() - t0
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1)
print("all done", summary["runtime_s"])
