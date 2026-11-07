import os, glob, sys, re, collections
import pandas as pd, numpy as np

R = sys.argv[1]
TAG = re.compile(r"\b[A-Z]{1,3}\d{1,4}\b")


def sec(x):
    try:
        h, m, s = map(int, str(x).split(":"))
        return h * 3600 + m * 60 + s
    except Exception:
        return np.nan


types = collections.Counter()
cov = []
for f in sorted(glob.glob(f"{R}/07_Tabular_Operation_Logs/*/*/*.csv")):
    rel = os.path.relpath(f, f"{R}/07_Tabular_Operation_Logs")
    ol = pd.read_csv(f, dtype=str, keep_default_na=False)
    props = ol.iloc[:, 1].tolist()
    for p in props:
        types[TAG.sub("<TAG>", p)] += 1
    s = pd.read_csv(f"{R}/01_Timeseries_Sensors/Operation/{rel}", usecols=["Time"], dtype=str)
    ts0, ts1 = sec(s.Time.iloc[0]), sec(s.Time.iloc[-1])
    ot = ol.iloc[:, 0].map(sec)
    started = ot[[("Started experiment" in p) for p in props]]
    g = f"{R}/10_GC_Composition/tabular/{rel}"
    gt = pd.read_csv(g, dtype=str).time.map(sec) if os.path.exists(g) else pd.Series(dtype=float)
    cov.append(dict(
        ts_start_minus_lastStart_min=(ts0 - started.max()) / 60 if len(started) else np.nan,
        oplog_inside_ts=int(((ot >= ts0) & (ot <= ts1)).sum()),
        oplog_n=len(ol),
        gc_before_ts=int((gt < ts0).sum()),
        gc_after_ts=int((gt > ts1).sum()),
        gc_n=len(gt)))

print("op-log event types (tags generalised):")
for k, v in types.most_common(40):
    print(f"{v:6d}  {k}")
pd.set_option("display.width", 200)
print(pd.DataFrame(cov).describe().round(1))
