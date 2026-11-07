"""Stitch Startup/Operation/Shutdown per run; check coverage, events and outcome signals."""
import os, glob, sys, re
import pandas as pd, numpy as np

R = sys.argv[1]
S = f"{R}/01_Timeseries_Sensors"
A = f"{R}/02_Timeseries_Actuators"


def sec(x):
    try:
        h, m, s = map(int, str(x).split(":"))
        return h * 3600 + m * 60 + s
    except Exception:
        return np.nan


def load(base, rel):
    parts = []
    for ph in ("Startup", "Operation", "Shutdown"):
        f = f"{base}/{ph}/{rel}"
        if os.path.exists(f):
            d = pd.read_csv(f)
            d["phase"] = ph
            parts.append(d)
    return pd.concat(parts, ignore_index=True) if parts else None


rows = []
for f in sorted(glob.glob(f"{S}/Operation/*/*/*.csv")):
    rel = os.path.relpath(f, f"{S}/Operation")
    s = load(S, rel)
    t = s.Time.map(sec).to_numpy()
    t = t + np.cumsum(np.r_[0, np.diff(t) < -43200]) * 86400  # midnight wrap
    ph = s.phase.value_counts()
    ol_f = f"{R}/07_Tabular_Operation_Logs/{rel}"
    ol = pd.read_csv(ol_f, dtype=str, keep_default_na=False) if os.path.exists(ol_f) else None
    n_in = n_jump = n_step = 0
    if ol is not None:
        ot = ol.iloc[:, 0].map(sec).to_numpy()
        inside = (ot >= t[0]) & (ot <= t[-1])
        props = ol.iloc[:, 1]
        n_in = int(inside.sum())
        n_step = int((inside & props.str.contains("new step|Executing step|Jump to")).sum())
    g_f = f"{R}/10_GC_Composition/tabular/{rel}"
    g_in = g_n = 0
    if os.path.exists(g_f):
        gt = pd.read_csv(g_f, dtype=str).time.map(sec).to_numpy()
        g_n = len(gt)
        g_in = int(((gt >= t[0]) & (gt <= t[-1])).sum())
    rows.append(dict(run=rel, n_start=ph.get("Startup", 0), n_op=ph.get("Operation", 0), n_shut=ph.get("Shutdown", 0),
                     dur_total_min=(t[-1] - t[0]) / 60, gaps_gt5s=int((np.diff(t) > 5).sum()),
                     oplog=ol is not None, oplog_in=n_in, step_events_in=n_step, gc_n=g_n, gc_in=g_in))

d = pd.DataFrame(rows)
d.to_csv("bd/screen_stitched.csv", index=False)
pd.set_option("display.width", 200)
print(d.drop(columns="run").describe().round(1))
print("runs with startup:", (d.n_start > 0).sum(), " with shutdown:", (d.n_shut > 0).sum())
print("runs with oplog:", d.oplog.sum(), " oplog events inside stitched ts (median):", d[d.oplog].oplog_in.median())
print("GC samples inside stitched ts: total", d.gc_in.sum(), "of", d.gc_n.sum())
