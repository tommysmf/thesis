"""Read the Eawag SBR data (Zenodo 3248962, CC0) into tidy per-cycle sensor traces and reference measurements.

Layout of each sensor file (pH01..05, do01..03, orp01..03): one row per cycle, one column per reading. Row 0 is the
SBR step (1 idle, 2 filling, 3 mixing/denitrification, 4 aeration, 5 mixing, 6 settling, 7 decantation), row 1 the
time since the start of that step ("0 days hh:mm:ss", every 10 s), row 2 the column names of the reference
measurements appended after the sensor columns. Rows 3.. are cycles named yyyyMMdd_hhmm_cyclenumber.csv.

    from load_sbr import load
    cycles, ref = load(raw_dir)      # cycles: {cycle: DataFrame(step, t_step, t, <sensor>...)}, ref: DataFrame
"""
import os
import numpy as np
import pandas as pd

SENSORS = ["pH01", "pH02", "pH03", "pH04", "pH05", "do01", "do02", "do03", "orp01", "orp02", "orp03"]


def _read(path):
    raw = pd.read_csv(path, sep=";", header=None, dtype=str, keep_default_na=False)
    step = pd.to_numeric(raw.iloc[0, 1:], errors="coerce").to_numpy()
    sensor_cols = np.nonzero(~np.isnan(step))[0] + 1
    t_step = pd.to_timedelta(raw.iloc[1, sensor_cols].to_numpy()).total_seconds().to_numpy()
    names = raw.iloc[3:, 0].to_numpy()
    vals = raw.iloc[3:, sensor_cols].replace("", np.nan).apply(pd.to_numeric, errors="coerce").to_numpy()
    ref_cols = [j for j in range(1, raw.shape[1]) if j not in set(sensor_cols) and raw.iloc[2, j].strip()]
    ref = raw.iloc[3:, ref_cols]
    ref.columns = [raw.iloc[2, j].strip() for j in ref_cols]
    ref.index = names
    return names, step[sensor_cols - 1].astype(int), t_step, vals, ref


def _ref_values(ref):
    """Reference measurements as floats; values given as '<x' (below the detection limit) become x, with a flag."""
    out = pd.DataFrame(index=ref.index)
    for c in ref.columns:
        s = ref[c].astype(str).str.strip()
        out[c] = pd.to_numeric(s.str.lstrip("<").str.replace(",", "."), errors="coerce")
        out[c + " <DL"] = s.str.startswith("<")
    return out


def load(raw_dir):
    cycles = {}
    ref = None
    for name in SENSORS:
        f = os.path.join(raw_dir, f"{name}.csv")
        names, step, t_step, vals, r = _read(f)
        # absolute time within a cycle: steps are concatenated in order, each restarting at 0
        starts = np.nonzero(np.r_[True, np.diff(step) != 0])[0]
        t = np.empty(len(step))
        offset = 0.0
        for i, s0 in enumerate(starts):
            s1 = starts[i + 1] if i + 1 < len(starts) else len(step)
            t[s0:s1] = offset + t_step[s0:s1]
            offset = t[s1 - 1] + 10.0
        for cyc, row in zip(names, vals):
            own = pd.DataFrame({"step": step, "t_step": t_step, name: row})
            if cyc not in cycles:
                cycles[cyc] = own.assign(t=t)[["step", "t_step", "t", name]]
            else:                       # files differ in layout: align on (step, time within step)
                cycles[cyc] = cycles[cyc].merge(own, on=["step", "t_step"], how="left")
        if ref is None:
            ref = r
    ref = _ref_values(pd.read_csv(os.path.join(raw_dir, "reference_measurements.csv"), sep=";", skiprows=2,
                                  dtype=str, keep_default_na=False).set_index("cycle"))
    return cycles, ref
