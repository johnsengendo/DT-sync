"""Load and clean the UCC 5G production dataset (Raca et al., MMSys 2020).

Each CSV is one measurement session sampled at 1 Hz by a commercial 5G phone
on an Irish operator. We use the radio KPIs as the *physical twin* state:
    RSRP [dBm], SNR [dB], CQI [0..15]
"""
import glob
import os

import numpy as np
import pandas as pd

KPIS = ["RSRP", "SNR", "CQI"]
# Tolerances that define "faithful" mirroring (native units).
TOL = np.array([3.0, 3.0, 1.0])
# Measurement (reporting) noise variance: integer quantisation + reporting jitter.
R_MEAS = np.array([1.0, 1.0, 0.25])


def load_traces(root, min_len=300):
    files = sorted(glob.glob(os.path.join(root, "**", "*.csv"), recursive=True))
    traces = []
    for f in files:
        d = pd.read_csv(f)
        parts = f.replace(root, "").strip(os.sep).split(os.sep)
        app = parts[0]
        mob = "Driving" if "Driving" in parts else "Static"
        X = pd.DataFrame({k: pd.to_numeric(d[k], errors="coerce") for k in KPIS})
        X.loc[(X.RSRP < -140) | (X.RSRP > -40), "RSRP"] = np.nan
        X.loc[(X.SNR < -20) | (X.SNR > 40), "SNR"] = np.nan
        X = X.ffill().bfill()
        if X.isna().any().any() or len(X) < min_len:
            continue
        traces.append(dict(file=os.path.basename(f), app=app, mobility=mob,
                           X=X.values.astype(np.float64)))
    return traces


def split(traces, train_frac=0.3, seed=0):
    rng = np.random.default_rng(seed)
    train, test = [], []
    for mob in ("Static", "Driving"):
        group = [t for t in traces if t["mobility"] == mob]
        idx = rng.permutation(len(group))
        n_tr = max(1, int(round(train_frac * len(group))))
        train += [group[i] for i in idx[:n_tr]]
        test += [group[i] for i in idx[n_tr:]]
    return train, test


def fit_ar1(train):
    """Pooled AR(1) around each trace's mean, per KPI: x_t-m = a (x_{t-1}-m) + w."""
    a, q, m = [], [], []
    for k in range(len(KPIS)):
        xs, ys = [], []
        for t in train:
            x = t["X"][:, k] - t["X"][:, k].mean()
            xs.append(x[:-1]); ys.append(x[1:])
        x = np.concatenate(xs); y = np.concatenate(ys)
        ak = float(np.dot(x, y) / np.dot(x, x))
        res = y - ak * x
        a.append(min(ak, 0.999)); q.append(float(res.var()))
        m.append(float(np.mean([t["X"][:, k].mean() for t in train])))
    return np.array(a), np.array(q), np.array(m)
