"""Check 3: after the perturbation ends (recovery), how does the process relax back?
Does a longer perturbation (later recovery) cause a larger / longer deviation? That link is what a
'when to recover' decision needs."""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import runs, timeseries, anomalies, align

PROXY = "T705"  # top temperature: best within-run proxy for top composition (check 2)
SENSORS = None
rows = []
paired_ops = collections.defaultdict(set)
for run in runs():
    mix, op, ex = run.split("/")
    paired_ops[(mix, op)].add(ex.startswith("train_normal"))

for run in runs():
    an = anomalies(run)
    if not an:
        continue
    ts = timeseries(run).sort_values("t").reset_index(drop=True)
    t = ts.t.to_numpy(); t0 = t[0]
    for a in an:
        if str(a["recovery"]) == "None" or "sensor output" in str(a["label"]):
            continue  # only real process disturbances that were actively recovered
        pb, pe, ae = (align(a[k], t0) for k in ("p_begin", "p_end", "a_end"))
        if not (pe > pb) or np.isnan(pb):
            continue
        sig = a["sensor"] if a["sensor"] in ts.columns else PROXY
        r = dict(run=run, type=re.sub(r"\(.*?\)|\d", "", str(a["label"])).strip(), sensor=sig,
                 p_dur=(pe - pb) / 60, anom_after=(ae - pe) / 60 if ae >= pe else np.nan,
                 paired_normal=True in paired_ops[(run.split("/")[0], run.split("/")[1])])
        for name, col in (("eff", sig), ("top", PROXY)):
            x = ts[col].to_numpy(dtype=float)
            pre = x[(t >= pb - 180) & (t < pb)]
            if len(pre) < 60:
                continue
            base, noise = np.nanmedian(pre), np.nanstd(pre) + 1e-6
            during = x[(t >= pb) & (t <= pe)]
            post_m = (t > pe) & (t <= pe + 3600)
            post, tpost = x[post_m], t[post_m]
            if len(during) < 5 or len(post) < 60:
                continue
            dev = np.abs(during - base); peak = np.nanmax(dev)
            r[f"{name}_peak_z"] = peak / noise
            r[f"{name}_peak"] = peak
            # integrated |deviation| (degree-minutes / unit-minutes) from pb until 60 min after recovery
            seg = (t >= pb) & (t <= pe + 3600)
            r[f"{name}_iae"] = np.nansum(np.abs(x[seg] - base)) / 60
            # relaxation: first time after pe that |dev| stays below max(20% of peak, 3 sigma) for 60 s
            thr = max(0.2 * peak, 3 * noise)
            ok = np.abs(post - base) < thr
            k = next((i for i in range(len(ok) - 60) if ok[i:i + 60].all()), None)
            r[f"{name}_relax_min"] = (tpost[k] - pe) / 60 if k is not None else np.nan
            r[f"{name}_returned"] = k is not None
        rows.append(r)

d = pd.DataFrame(rows)
d.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "check3_relaxation.csv"), index=False)
pd.set_option("display.width", 220)
print("actively recovered process disturbances:", len(d), "| in runs with a paired normal run:", d.paired_normal.mean().round(2))
print("signal used:", d.sensor.value_counts().head(8).to_dict())
for name in ("eff", "top"):
    sub = d.dropna(subset=[f"{name}_peak_z"])
    print(f"\n[{name}] n={len(sub)}  visible (peak > 5 sigma): {(sub[f'{name}_peak_z'] > 5).mean():.0%}  "
          f"returned within 60 min: {sub[f'{name}_returned'].mean():.0%}  "
          f"relax median {sub[f'{name}_relax_min'].median():.1f} min (IQR {sub[f'{name}_relax_min'].quantile(.25):.1f}-{sub[f'{name}_relax_min'].quantile(.75):.1f})")
    vis = sub[sub[f"{name}_peak_z"] > 5]
    for y in (f"{name}_peak", f"{name}_iae", f"{name}_relax_min"):
        m = vis[["p_dur", y]].dropna()
        rho = spearmanr(m.p_dur, m[y])
        print(f"   Spearman(perturbation duration, {y}) = {rho.statistic:+.2f}  p={rho.pvalue:.3g}  n={len(m)}")
g = d[d.get("top_peak_z", pd.Series(dtype=float)) > 5].groupby("type").agg(
    n=("run", "size"), dur=("p_dur", "median"), relax=("top_relax_min", "median"),
    returned=("top_returned", "mean"), iae=("top_iae", "median"))
print("\nper type (top temperature, visible disturbances):")
print(g.sort_values("n", ascending=False).round(2).to_string())
print("\nwithin type: Spearman(duration, top_iae)")
for typ, s in d[d.get("top_peak_z", pd.Series(dtype=float)) > 5].groupby("type"):
    m = s[["p_dur", "top_iae"]].dropna()
    if len(m) >= 8:
        rho = spearmanr(m.p_dur, m.top_iae)
        print(f"   {typ[:55]:55s} n={len(m):3d} rho={rho.statistic:+.2f} p={rho.pvalue:.3g}")
