"""How rough is the head-temperature signal at reading level, and how much KPI does that roughness carry?

Run from presbench/:  ../venv/Scripts/python.exe reading_noise_check.py ../datasets/cotton-candy/processed
"""
import sys, os
sys.path.insert(0, os.getcwd())
import numpy as np
from adapters import get_adapter
from presbench import make_settings, generate

A = get_adapter("cotton_candy_stop_composed")
cases = A.load(sys.argv[1], verbose=False)
st = make_settings(A, "realistic", seed=0, resamples_per_case=1)
gen, _ = generate(A, cases, st)
rough, slope_step, below, gain_raw, gain_sm = [], [], [], [], []
for g in gen:
    s, t, k = g["dp"].signal, g["dp"].t, g["kpi"]
    if len(s) < 9:
        continue
    d2 = s[2:] - 2 * s[1:-1] + s[:-2]                 # second differences: ~ sqrt(6) x reading noise sd
    rough.append(np.std(d2) / np.sqrt(6))
    slope_step.append(np.median(np.diff(s)))
    below.append(np.mean(s < 70))
    sm = np.convolve(k, np.ones(5) / 5, mode="same")
    gain_raw.append(k.max() - k[-1])
    gain_sm.append(k[int(np.argmax(sm))] - k[-1])
print(f"cases {len(rough)}")
print(f"reading-level noise sd of head temp (from 2nd differences): median {np.median(rough):.2f} C, "
      f"p90 {np.percentile(rough, 90):.2f} C")
print(f"median change per reading: {np.median(slope_step):.2f} C  -> noise/step ratio {np.median(rough)/np.median(slope_step):.2f}")
print(f"share of decision points with head < 70 C (cold penalty active): {np.mean(below):.2f}")
print(f"hindsight gain over stopping at the end: raw profile {np.mean(gain_raw):.3f}, argmax of 5-pt smoothed profile {np.mean(gain_sm):.3f}")
