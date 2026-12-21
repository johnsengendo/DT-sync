"""Physical-to-digital synchronisation simulator (numba-compiled).

Digital twin (DT) model per KPI k (twin side):
    prediction:   x_hat <- mu + a (x_hat - mu),   P <- a^2 P + q_hat
    sync update:  delayed Kalman update with the measurement z_s taken at the
                  physical side at time s and delivered at t = s + d,
                  then forward-propagated d steps. Out-of-date packets are dropped.
    uncertainty:  q_hat fixed (from training) or adapted online from
                  innovations (innovation-based adaptive estimation).

Synchronisation policies (who decides / on what information):
    0 PERIODIC   twin pulls at a fixed rate                    (time-driven)
    1 RANDOM     Bernoulli sampling at a fixed rate            (baseline)
    2 UNC_PULL   twin pulls when max_k P_k / tol_k^2 > gamma   (uncertainty-driven, twin side)
    3 EVENT_PUSH physical side pushes when the twin's estimate
                 (mirrored locally) deviates > delta tolerances (value-of-information, physical side)
    4 HYBRID     EVENT_PUSH + age cap A_max                    (VoI + AoI guarantee)
"""
import numpy as np
from numba import njit

PERIODIC, RANDOM, UNC_PULL, EVENT_PUSH, HYBRID = 0, 1, 2, 3, 4
POLICY_NAMES = {PERIODIC: "Periodic", RANDOM: "Random", UNC_PULL: "Uncertainty-pull",
                EVENT_PUSH: "Event-push (VoI)", HYBRID: "Hybrid VoI+AoI"}


@njit(cache=True)
def simulate(X, a, q0, r, tol, policy, param, amax, delay, loss, adaptive, seed, qfloor=1e-3, relax=0.0):
    np.random.seed(seed)
    T, K = X.shape
    xh = X[0].copy(); P = r.copy(); mu = X[0].copy(); qh = q0.copy()
    xh_out = np.empty((T, K)); P_out = np.empty((T, K)); age = np.empty(T)
    pri_m = np.empty((T, K)); pri_P = np.empty((T, K))
    xh_out[0] = xh; P_out[0] = P; age[0] = 0.0
    pri_m[0] = xh; pri_P[0] = P
    # in-flight packets
    MAXQ = 512
    q_send = np.full(MAXQ, -1, np.int64); q_arr = np.full(MAXQ, -1, np.int64)
    nq = 0
    last_applied = 0          # timestamp of freshest measurement held by the twin
    last_post_t = 0           # time of last posterior (for adaptive q)
    n_sent = 0
    acc = 0.0
    pending_until = -1        # for pull policies
    # physical-side mirror for push policies
    m_z = X[0].copy(); m_mu = X[0].copy(); m_s = 0; last_send = 0
    for t in range(1, T):
        # 1) twin prediction step (with optional forgetting of the learned
        #    process noise towards the prior: 'uncertainty about uncertainty')
        for k in range(K):
            if adaptive:
                qh[k] += relax * (q0[k] - qh[k])
            xh[k] = mu[k] + a[k] * (xh[k] - mu[k])
            P[k] = a[k] * a[k] * P[k] + qh[k]
        pri_m[t] = xh; pri_P[t] = P
        # 2) deliveries
        best = -1
        for i in range(nq):
            if q_arr[i] == t and q_send[i] > last_applied:
                if best < 0 or q_send[i] > q_send[best]:
                    best = i
        if best >= 0:
            s = q_send[best]
            d = t - s
            for k in range(K):
                m0 = pri_m[s, k]; P0 = pri_P[s, k]
                nu = X[s, k] - m0
                S = P0 + r[k]
                if adaptive and s > last_post_t:
                    g = s - last_post_t
                    sumg = 0.0; ap = 1.0
                    for j in range(g):
                        sumg += ap; ap *= a[k] * a[k]
                    carried = P0 - qh[k] * sumg
                    q_imp = (nu * nu - r[k] - carried) / sumg
                    if q_imp < qfloor * q0[k]:
                        q_imp = qfloor * q0[k]
                    qh[k] = 0.7 * qh[k] + 0.3 * q_imp
                Kg = P0 / S
                mpost = m0 + Kg * nu
                Ppost = (1.0 - Kg) * P0
                mu[k] = 0.95 * mu[k] + 0.05 * X[s, k]
                # forward-propagate d steps
                for j in range(d):
                    mpost = mu[k] + a[k] * (mpost - mu[k])
                    Ppost = a[k] * a[k] * Ppost + qh[k]
                xh[k] = mpost; P[k] = Ppost
            last_applied = s
            last_post_t = s
        # purge delivered/expired
        j = 0
        for i in range(nq):
            if q_arr[i] > t:
                q_send[j] = q_send[i]; q_arr[j] = q_arr[i]; j += 1
        nq = j
        # 3) synchronisation decision
        send = False
        if policy == PERIODIC:
            acc += param
            if acc >= 1.0:
                acc -= 1.0; send = True
        elif policy == RANDOM:
            send = np.random.random() < param
        elif policy == UNC_PULL:
            if t > pending_until:
                u = 0.0
                for k in range(K):
                    v = P[k] / (tol[k] * tol[k])
                    if v > u:
                        u = v
                if u > param:
                    send = True
                    pending_until = t + delay      # wait for response (or time-out)
        else:  # EVENT_PUSH / HYBRID : physical side mirror of the twin estimate
            dev = 0.0
            g = t - m_s
            for k in range(K):
                est = m_mu[k] + (a[k] ** g) * (m_z[k] - m_mu[k])
                v = abs(X[t, k] - est) / tol[k]
                if v > dev:
                    dev = v
            if dev > param:
                send = True
            if policy == HYBRID and (t - last_send) >= amax:
                send = True
            if send:
                for k in range(K):
                    m_z[k] = X[t, k]
                    m_mu[k] = 0.95 * m_mu[k] + 0.05 * X[t, k]
                m_s = t
        if send:
            n_sent += 1
            last_send = t
            if np.random.random() >= loss and nq < MAXQ:
                if delay == 0:
                    # immediate delivery: apply now (same code path, d = 0)
                    for k in range(K):
                        m0 = xh[k]; P0 = P[k]
                        nu = X[t, k] - m0
                        if adaptive and t > last_post_t:
                            g = t - last_post_t
                            sumg = 0.0; ap = 1.0
                            for jj in range(g):
                                sumg += ap; ap *= a[k] * a[k]
                            carried = P0 - qh[k] * sumg
                            q_imp = (nu * nu - r[k] - carried) / sumg
                            if q_imp < qfloor * q0[k]:
                                q_imp = qfloor * q0[k]
                            qh[k] = 0.7 * qh[k] + 0.3 * q_imp
                        Kg = P0 / (P0 + r[k])
                        xh[k] = m0 + Kg * nu
                        P[k] = (1.0 - Kg) * P0
                        mu[k] = 0.95 * mu[k] + 0.05 * X[t, k]
                    last_applied = t; last_post_t = t
                else:
                    q_send[nq] = t; q_arr[nq] = t + delay; nq += 1
        xh_out[t] = xh; P_out[t] = P
        age[t] = t - last_applied
    return xh_out, P_out, age, n_sent
