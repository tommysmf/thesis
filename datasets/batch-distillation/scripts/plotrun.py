import sys, os
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = "bd/Batch_Distillation_Plant_M-202210"
rels = sys.argv[1:]


def sec(x):
    p = str(x).split(":")
    return int(p[0]) * 3600 + int(p[1]) * 60 + int(p[2]) if len(p) == 3 else np.nan


fig, axes = plt.subplots(5, len(rels), figsize=(6 * len(rels), 15), squeeze=False, sharex="col")
for j, rel in enumerate(rels):
    S, A, bounds = [], [], []
    for ph in ("Startup", "Operation", "Shutdown"):
        if not os.path.exists(f"{R}/01_Timeseries_Sensors/{ph}/{rel}"): continue
        s = pd.read_csv(f"{R}/01_Timeseries_Sensors/{ph}/{rel}")
        a = pd.read_csv(f"{R}/02_Timeseries_Actuators/{ph}/{rel}")
        S.append(s); A.append(a)
        bounds.append(sec(s.Time.iloc[0]))
    s = pd.concat(S, ignore_index=True); a = pd.concat(A, ignore_index=True)
    t0 = sec(s.Time.iloc[0])
    ts = (s.Time.map(sec) - t0) / 60; ta = (a.Time.map(sec) - t0) / 60
    ax = axes[0, j]
    for c in ["T702", "T703", "T704", "T706", "T708", "T709", "T711", "T712", "T705"]:
        ax.plot(ts, s[c], lw=.8, label=c)
    ax.set_ylabel("temp °C"); ax.legend(fontsize=6, ncol=3); ax.set_title(rel.replace("batch_dist_ternary_", "")[:60], fontsize=8)
    ax = axes[1, j]
    for c in ["FT703", "FT704", "FYI702"]:
        ax.plot(ts, s[c], lw=.8, label=c)
    ax.set_ylabel("flows"); ax.legend(fontsize=6)
    ax = axes[2, j]
    for c in ["P701", "P702", "H702", "H704", "H706", "H708"]:
        ax.plot(ta, a[c], lw=.8, label=c)
    ax2 = ax.twinx(); ax2.plot(ta, a["H701"], "k--", lw=.8, label="H701"); ax2.set_ylabel("H701 W")
    ax.set_ylabel("actuators"); ax.legend(fontsize=6)
    ax = axes[3, j]
    for c in ["LS701", "LS702", "PDI701", "PDI702"]:
        ax.plot(ts, s[c], lw=.8, label=c)
    ax2 = ax.twinx(); ax2.plot(ts, s["PY23"], "k--", lw=.8); ax2.set_ylabel("PY23 mbar")
    ax.legend(fontsize=6)
    ax = axes[4, j]
    g_f = f"{R}/10_GC_Composition/tabular/{rel}"
    if os.path.exists(g_f):
        g = pd.read_csv(g_f)
        tg = (g.time.map(sec) - t0) / 60
        comps = [c[:-9] for c in g.columns if c.endswith("_mol mean")]
        for c in comps:
            for typ, mk in (("S", "o-"), ("K", "s--")):
                m = g.Type == typ
                ax.plot(tg[m], g.loc[m, c + "_mol mean"], mk, ms=3, label=f"{c} {typ}")
    ax.set_ylabel("GC mol frac (S=reboiler,K=top)"); ax.legend(fontsize=6, ncol=2); ax.set_xlabel("min")
    for ax in axes[:, j]:
        for b in bounds[1:]:
            ax.axvline((b - t0) / 60, color="grey", ls=":")
plt.tight_layout(); plt.savefig("bd/runs.png", dpi=80)
