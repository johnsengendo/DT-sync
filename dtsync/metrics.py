import numpy as np
from scipy.stats import norm, spearmanr

# 3GPP TS 38.214 Table 5.2.2.1-2 (CQI table 1) spectral efficiency [bit/s/Hz]
CQI_EFF = np.array([0, 0.1523, 0.2344, 0.3770, 0.6016, 0.8770, 1.1758, 1.4766,
                    1.9141, 2.4063, 2.7305, 3.3223, 3.9023, 4.5234, 5.1152, 5.5547])
WEAK_RSRP = -100.0  # dBm, weak-coverage flag used for a twin-side decision task


def goodput_ratio(cqi_true, cqi_mean, cqi_sd, z=0.0):
    """Link adaptation from the twin: choose CQI = round(mean - z*sd). If the chosen
    CQI exceeds the true one the block fails (0), else it delivers eff(chosen)."""
    c_hat = np.clip(np.floor(cqi_mean - z * cqi_sd + 0.5), 0, 15).astype(int)
    c_true = np.clip(np.round(cqi_true), 0, 15).astype(int)
    got = np.where(c_hat <= c_true, CQI_EFF[c_hat], 0.0)
    return got.sum() / CQI_EFF[c_true].sum(), (c_hat > c_true).mean()


def evaluate(runs, tol, r, kpis):
    """runs: list of dicts with X, xh, P, age, n_sent. Returns a flat metric dict."""
    X = np.concatenate([u["X"] for u in runs]); xh = np.concatenate([u["xh"] for u in runs])
    P = np.concatenate([u["P"] for u in runs]); age = np.concatenate([u["age"] for u in runs])
    T = len(X)
    err = X - xh
    sd = np.sqrt(P + r)
    out = {"rate": sum(u["n_sent"] for u in runs) / T,
           "fidelity": float(np.mean(np.all(np.abs(err) <= tol, axis=1))),
           "mean_AoI": float(age.mean()), "p95_AoI": float(np.percentile(age, 95))}
    # within-trace variance (for the information measure)
    wvar = np.concatenate([u["X"] - u["X"].mean(0) for u in runs]).var(0)
    for k, name in enumerate(kpis):
        mse = float(np.mean(err[:, k] ** 2))
        out[f"RMSE_{name}"] = np.sqrt(mse)
        out[f"fid_{name}"] = float(np.mean(np.abs(err[:, k]) <= tol[k]))
        # Gaussian rate-distortion bound: bits of the physical state captured per sample
        out[f"bits_{name}"] = max(0.0, 0.5 * np.log2(wvar[k] / max(mse, 1e-6)))
        z90 = norm.ppf(0.95)
        out[f"PICP90_{name}"] = float(np.mean(np.abs(err[:, k]) <= z90 * sd[:, k]))
        out[f"NLL_{name}"] = float(np.mean(0.5 * np.log(2 * np.pi * sd[:, k] ** 2) + 0.5 * (err[:, k] / sd[:, k]) ** 2))
        out[f"rho_unc_err_{name}"] = float(spearmanr(sd[:, k], np.abs(err[:, k]))[0])
    out["bits_total"] = sum(out[f"bits_{n}"] for n in kpis)
    out["PICP90"] = float(np.mean([out[f"PICP90_{n}"] for n in kpis]))
    out["NLL"] = float(np.mean([out[f"NLL_{n}"] for n in kpis]))
    # decision 1: weak-coverage detection
    yt = X[:, 0] < WEAK_RSRP; yp = xh[:, 0] < WEAK_RSRP
    tp = np.sum(yt & yp); fp = np.sum(~yt & yp); fn = np.sum(yt & ~yp)
    out["weak_cov_F1"] = float(2 * tp / max(2 * tp + fp + fn, 1))
    # decision 2: link adaptation goodput from the twin's CQI
    out["goodput"], out["BLER"] = goodput_ratio(X[:, 2], xh[:, 2], sd[:, 2], 0.0)
    return out
