"""Check 2: do column temperatures track GC top (K) / reboiler (S) composition within a run?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import runs, timeseries, gc, align

TEMPS = ["T701", "T702", "T703", "T704", "T705", "T706", "T708", "T709", "T711", "T712"]
LIGHT = {"acetone+butan-1-ol+methanol": "acetone", "butan-1-ol+propan-2-ol+water": "propan-2-ol",
         "ethanol+propan-2-ol": "ethanol"}
rows = []
for run in runs():
    g = gc(run)
    if g is None:
        continue
    mix = run.split("/")[0].replace("batch_dist_binary_", "").replace("batch_dist_ternary_", "")
    comp = LIGHT[mix] + "_mol mean"
    ts = timeseries(run).sort_values("t")
    t0 = ts.t.min()
    for typ in ("K", "S"):
        sub = g[(g.Type == typ) & g[comp].notna()]
        if len(sub) < 4:
            continue
        tt = sub.t.map(lambda x: align(x, t0)).to_numpy()
        # 60 s mean of each temperature around the sample time
        vals = {c: [ts.loc[(ts.t >= x - 30) & (ts.t <= x + 30), c].mean() for x in tt] for c in TEMPS + ["PY23"]}
        y = sub[comp].to_numpy()
        r = dict(run=run, mix=mix, type=typ, n=len(sub), y_range=np.ptp(y), p_range=np.nanmax(vals["PY23"]) - np.nanmin(vals["PY23"]))
        for c in TEMPS:
            v = np.array(vals[c])
            r[c] = spearmanr(v, y).statistic if np.isfinite(v).sum() >= 4 and np.nanstd(v) > 0 else np.nan
        rows.append(r)

d = pd.DataFrame(rows)
d.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "check2_temp_vs_gc.csv"), index=False)
pd.set_option("display.width", 220)
print("runs x sample type:", len(d))
print("\nmedian within-run Spearman(temp, light-component fraction) by mixture and sample type:")
print(d.groupby(["mix", "type"])[["n", "y_range"] + TEMPS].median().round(2).to_string())
print("\nshare of runs with |rho| >= 0.8:")
print(d.groupby(["mix", "type"])[TEMPS].agg(lambda s: (s.abs() >= 0.8).mean()).round(2).to_string())
print("\nwithin-run composition range (light comp, mol frac) median:", d.groupby(["mix", "type"]).y_range.median().round(3).to_dict())
