import numpy as np

from .data import KPIS, R_MEAS, TOL
from .metrics import evaluate
from .sim import EVENT_PUSH, HYBRID, PERIODIC, RANDOM, UNC_PULL, simulate


class Config:
    def __init__(self, name, policy, adaptive=True, relax=0.05):
        self.name, self.policy, self.adaptive, self.relax = name, policy, adaptive, relax


CONFIGS = [
    Config("Periodic", PERIODIC),
    Config("Random", RANDOM),
    Config("Uncertainty-pull (fixed Q)", UNC_PULL, adaptive=False),
    Config("Uncertainty-pull (adaptive Q, naive)", UNC_PULL, relax=0.0),
    Config("Uncertainty-pull (adaptive Q)", UNC_PULL),
    Config("Event-push (VoI)", EVENT_PUSH),
    Config("Hybrid VoI+AoI", HYBRID),
]


def run(traces, model, cfg, param, amax=10**9, delay=0, loss=0.0, seed=0, keep=True):
    a, q, _ = model
    runs = []
    for i, tr in enumerate(traces):
        xh, P, age, n = simulate(tr["X"], a, q, R_MEAS, TOL, cfg.policy, float(param),
                                 int(amax), int(delay), float(loss), cfg.adaptive,
                                 seed * 100003 + i, 1e-3, cfg.relax)
        runs.append(dict(X=tr["X"], xh=xh, P=P, age=age, n_sent=n,
                         mobility=tr["mobility"]))
    return runs


def rate_of(runs):
    return sum(u["n_sent"] for u in runs) / sum(len(u["X"]) for u in runs)


def amax_for(target):
    return int(np.ceil(4.0 / target))


def calibrate(train, model, cfg, target, **ch):
    """Find the policy parameter that meets the target update rate on TRAIN traces."""
    if cfg.policy in (PERIODIC, RANDOM):
        return target
    amax = amax_for(target) if cfg.policy == HYBRID else 10**9
    lo, hi = np.log(1e-3), np.log(1e4)
    for _ in range(28):
        mid = 0.5 * (lo + hi)
        rr = rate_of(run(train, model, cfg, np.exp(mid), amax=amax, **ch))
        if rr > target:
            lo = mid  # threshold too low -> too many updates
        else:
            hi = mid
    return float(np.exp(0.5 * (lo + hi)))


def evaluate_cfg(train, test, model, cfg, target, delay=0, loss=0.0, seed=1, by_mobility=True):
    ch = dict(delay=delay, loss=loss)
    p = calibrate(train, model, cfg, target, **ch)
    amax = amax_for(target) if cfg.policy == HYBRID else 10**9
    runs = run(test, model, cfg, p, amax=amax, seed=seed, **ch)
    rows = []
    groups = [("All", runs)]
    if by_mobility:
        groups += [(m, [u for u in runs if u["mobility"] == m]) for m in ("Static", "Driving")]
    for g, rs in groups:
        m = evaluate(rs, TOL, R_MEAS, KPIS)
        m.update(policy=cfg.name, target_rate=target, param=p, delay=delay, loss=loss, subset=g)
        rows.append(m)
    return rows, runs


PERIODIC_FIXED = Config("Periodic (fixed Q)", PERIODIC, adaptive=False)
