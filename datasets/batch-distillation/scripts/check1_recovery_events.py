"""Check 1: are perturbation start / recovery visible as operator-log events or actuator changes?"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from common import runs, timeseries, oplog, anomalies, align

W = 60  # seconds tolerance
rows = []
for run in runs():
    an = anomalies(run)
    if not an:
        continue
    ts = timeseries(run)
    t0 = ts.t.iloc[0]
    acts = [c for c in ts.columns if c.startswith("act_")]
    chg = ts[acts].diff().abs().gt(1e-9).any(axis=1).to_numpy()
    tchg = ts.t.to_numpy()[chg]
    ol = oplog(run)
    if ol is not None:
        ol_t = ol.t.map(lambda x: align(x, t0)).to_numpy()
        manual = ol.Property.str.contains("Changed value|changed_value|new step|back to automatic|disabled", regex=True).to_numpy()
    for a in an:
        pb, pe = align(a["p_begin"], t0), align(a["p_end"], t0)
        r = dict(run=run, label=a["label"], recovery=a["recovery"], category=a["category"],
                 has_oplog=ol is not None, p_dur_min=(pe - pb) / 60 if pe > pb else np.nan)
        for k, tt in (("begin", pb), ("end", pe)):
            if np.isnan(tt) or tt <= 0 or (k == "end" and not pe > pb):
                r[f"log_{k}"] = r[f"act_{k}"] = np.nan
                continue
            r[f"act_{k}"] = bool((np.abs(tchg - tt) <= W).any())
            if ol is not None:
                hit = (np.abs(ol_t - tt) <= W) & manual
                r[f"log_{k}"] = bool(hit.any())
                if hit.any():
                    r[f"log_{k}_what"] = "; ".join(sorted(set(re.sub(r"Variant\(val:([^,]+),.*", r"\1", p) for p in ol.Property[hit])))[:80]
            else:
                r[f"log_{k}"] = np.nan
        rows.append(r)

d = pd.DataFrame(rows)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "check1_recovery_events.csv")
d.to_csv(out, index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 60)
print("confirmed anomalies:", len(d), "| with op log:", d.has_oplog.sum())
rec = d[d.recovery.notna() & (d.recovery.astype(str) != "None")]
print("with a recovery action:", len(rec))
for k in ("begin", "end"):
    sub = rec[rec[f"log_{k}"].notna()]
    print(f"perturbation {k}: in op log {sub[f'log_{k}'].mean():.0%} (n={len(sub)}), "
          f"actuator change {rec[f'act_{k}'].dropna().mean():.0%} (n={rec[f'act_{k}'].notna().sum()})")
d["type"] = d.label.astype(str).str.replace(r"\(.*?\)", "", regex=True).str.strip()
g = d[d.recovery.astype(str) != "None"].groupby("type").agg(n=("run", "size"), log_begin=("log_begin", "mean"),
                                                             log_end=("log_end", "mean"), act_end=("act_end", "mean"),
                                                             dur_med=("p_dur_min", "median"))
print(g.sort_values("n", ascending=False).round(2).to_string())
print("\nexample logged recovery entries:")
print(d.log_end_what.dropna().value_counts().head(12).to_string())
