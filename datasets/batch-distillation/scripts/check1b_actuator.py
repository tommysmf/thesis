"""Check 1b: does the *perturbed actuator itself* step at perturbation begin/end (vs random-time baseline)?"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import runs, timeseries, anomalies, align
W = 30; rng = np.random.default_rng(0)
res = collections.defaultdict(list); systems = collections.Counter()
for run in runs():
    an = anomalies(run)
    if not an: continue
    ts = timeseries(run); t = ts.t.to_numpy(); t0 = t[0]
    for a in an:
        systems[a["system"]] += 1
        col = f"act_{a['system']}"
        if col not in ts or str(a["recovery"]) == "None": continue
        x = ts[col].to_numpy(); step = np.abs(np.diff(x)) > 0.05 * (np.nanmax(np.abs(x)) + 1e-9); ts_step = t[1:][step]
        hit = lambda tt: bool((np.abs(ts_step - tt) <= W).any())
        pb, pe = align(a["p_begin"], t0), align(a["p_end"], t0)
        if not pe > pb: continue
        res["begin"].append(hit(pb)); res["end"].append(hit(pe))
        res["base"].append(hit(rng.uniform(np.nanmin(t), np.nanmax(t))))
print("perturbed system ids:", systems.most_common(15))
for k, v in res.items(): print(f"{k}: perturbed actuator steps within ±{W}s in {np.mean(v):.0%} (n={len(v)})")
