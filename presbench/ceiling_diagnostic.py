"""Diagnostic: how much of the 'oracle' is reachable by ANY non-anticipating policy?

The presbench oracle picks, per case, the best decision point in hindsight (it knows the whole real path).
A real policy must decide with the path so far. This script estimates the ceiling for such policies with a
FULL-INFORMATION learner: on the training cases it sees the true expected KPI of EVERY decision point (no
confounding, no censoring, no outcome noise), learns a stopping rule (Longstaff-Schwartz with boosted trees,
advantage form), and is graded on the test cases. Whatever gap remains to the hindsight oracle cannot be blamed
on offline learning.

Run from presbench/:  ../venv/Scripts/python.exe ceiling_diagnostic.py <adapter> <data> [grid ...]
"""
import sys, os, time
sys.path.insert(0, os.getcwd())
import numpy as np
from adapters import get_adapter
from presbench import make_settings, generate
from presbench.learning import log_cases, gbm, first_true


def uniq(lcs):
    seen, out = set(), []
    for lc in lcs:
        if lc.real_id not in seen:
            seen.add(lc.real_id)
            out.append(lc)
    return out


def rule_point(score, k=1):
    """First index where score >= 0 for k consecutive points (else the last point)."""
    ok = score >= 0
    if k > 1:
        run = np.convolve(ok.astype(int), np.ones(k, int), mode="full")[:len(ok)]
        ok = run >= k
    return first_true(ok)


def ema(x, alpha):
    out = np.empty_like(x)
    acc = x[0]
    for i, v in enumerate(x):
        acc = alpha * v + (1 - alpha) * acc
        out[i] = acc
    return out


def full_info(train, test, seed, n_iter=8):
    paths = [lc for lc in train if len(lc.t) >= 2]
    F0 = np.vstack([lc.F[:-1] for lc in paths])
    q = [lc.kpi_true for lc in paths]
    q0 = np.concatenate([qi[:-1] for qi in q])
    target = np.concatenate([qi[1:] for qi in q])           # iteration 0: one-step look-ahead (myopic)
    res = {}
    for it in range(n_iter):
        model = gbm(F0, target - q0, seed)                  # D = value of continuing - value of stopping now
        targets = []
        for lc, qi in zip(paths, q):
            d = model.predict(lc.F)
            n = len(qi)
            val = np.empty(n)
            val[-1] = qi[-1]
            for k in range(n - 2, -1, -1):
                val[k] = qi[k] if d[k] <= 0 else val[k + 1]
            targets.append(val[1:])
        target = np.concatenate(targets)
        if it in (0, n_iter - 1):
            tag = "myopic" if it == 0 else "lsm"
            sc = [-model.predict(lc.F) for lc in test]
            for k in (1, 2, 3):
                res[f"{tag}_k{k}"] = float(np.mean([lc.kpi_true[rule_point(s, k)] for lc, s in zip(test, sc)]))
            res[f"{tag}_ema"] = float(np.mean([lc.kpi_true[rule_point(ema(s, 0.4))] for lc, s in zip(test, sc)]))
    return res


def smooth_oracle(lc, w=5):
    k = lc.kpi_true
    if len(k) < w:
        return k.max()
    sm = np.convolve(k, np.ones(w) / w, mode="same")
    return k[int(np.argmax(sm))]


def main():
    adapter, data = sys.argv[1], sys.argv[2]
    grids = sys.argv[3:] or ["readings"]
    A = get_adapter(adapter)
    cases = A.load(data, verbose=False)
    for spec in grids:
        rows = []
        for seed in (0, 1, 2):
            t0 = time.time()
            st = make_settings(A, "realistic", seed=seed, grid=spec, policy_grid=spec, resamples_per_case=1)
            gen, _ = generate(A, cases, st)
            lcs = log_cases(A, gen, lambda g: g["policy_points"])
            train, test = uniq([l for l in lcs if l.split == "train"]), uniq([l for l in lcs if l.split == "test"])
            r = dict(seed=seed, n_train=len(train), n_test=len(test), points=np.mean([len(l.t) for l in test]),
                     hindsight=np.mean([l.kpi_true.max() for l in test]),
                     hindsight_smooth5=np.mean([smooth_oracle(l) for l in test]),
                     last_point=np.mean([l.kpi_true[-1] for l in test]))
            r.update(full_info(train, test, seed))
            r["secs"] = time.time() - t0
            rows.append(r)
            print(spec, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
        keys = [k for k in rows[0] if k not in ("seed", "secs")]
        print(f"== {adapter} {spec} mean over seeds: " +
              ", ".join(f"{k}={np.mean([r[k] for r in rows]):.3f}" for k in keys), flush=True)


if __name__ == "__main__":
    main()
