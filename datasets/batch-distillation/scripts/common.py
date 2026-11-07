"""Shared loaders for the RPTU batch distillation data (datasets/batch-distillation/raw)."""
import os, glob
import numpy as np, pandas as pd, yaml

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "..", "raw", "Batch_Distillation_Plant_M-202210")
PHASES = ("Startup", "Operation", "Shutdown")


def sec(x):
    p = str(x).strip().split(":")
    try:
        return int(p[0]) * 3600 + int(p[1]) * 60 + int(float(p[2]))
    except Exception:
        return np.nan


def runs():
    """Relative run paths '<mix>/<op>/<exp>' (no extension)."""
    fs = glob.glob(f"{R}/01_Timeseries_Sensors/Operation/*/*/*.csv")
    return sorted(os.path.relpath(f, f"{R}/01_Timeseries_Sensors/Operation")[:-4].replace("\\", "/") for f in fs)


def _unwrap(t):
    t = np.asarray(t, dtype=float)
    return t + np.cumsum(np.r_[0, np.diff(t) < -43200]) * 86400


def timeseries(run):
    """Stitched sensors + actuators with absolute clock seconds 't' (midnight-unwrapped) and 'phase'."""
    parts = []
    for ph in PHASES:
        fs, fa = f"{R}/01_Timeseries_Sensors/{ph}/{run}.csv", f"{R}/02_Timeseries_Actuators/{ph}/{run}.csv"
        if not os.path.exists(fs):
            continue
        s = pd.read_csv(fs)
        a = pd.read_csv(fa).drop(columns="Time")
        d = pd.concat([s, a.add_prefix("act_")], axis=1)
        d["phase"] = ph
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["t"] = _unwrap(d.Time.map(sec))
    return d


def oplog(run):
    f = f"{R}/07_Tabular_Operation_Logs/{run}.csv"
    if not os.path.exists(f):
        return None
    d = pd.read_csv(f, dtype=str, keep_default_na=False)
    d.columns = ["Time", "Property", "Value", "ID"][: len(d.columns)]
    d["t"] = d.Time.map(sec)
    return d


def gc(run):
    f = f"{R}/10_GC_Composition/tabular/{run}.csv"
    if not os.path.exists(f):
        return None
    d = pd.read_csv(f)
    d["t"] = d.time.map(sec)
    return d


def anomalies(run):
    f = f"{R}/00_Timeseries_Label_Anomaly_Metadata/Operation/{run}.yaml"
    if not os.path.exists(f):
        return []
    y = yaml.safe_load(open(f, encoding="utf-8")) or {}
    out = []
    for a in y.get("anomalies") or []:
        if a.get("class") != "ConfirmedAnomaly":
            continue
        pm = a.get("PerturbationMode") or {}
        sys_ = ((pm.get("happenedAt") or {}).get("System") or {})
        le = ((pm.get("hasLocalEffect") or {}).get("LocalEffect") or {})
        sensor = (((le.get("madeBySensor") or {}).get("Sensor")) or {}).get("id")
        out.append(dict(id=a.get("id"), category=a.get("hasCategory"), recovery=a.get("hasRecoveryAction"),
                        label=pm.get("label"), system=sys_.get("id"), sensor=sensor,
                        a_begin=sec(a.get("hasBeginning")), a_end=sec(a.get("hasEnd")),
                        p_begin=sec(pm.get("hasBeginning")), p_end=sec(pm.get("hasEnd"))))
    return out


def align(t, t0):
    """Shift a clock time into the unwrapped frame of a run starting at t0."""
    if np.isnan(t):
        return t
    return t + 86400 if t < t0 - 43200 else t
