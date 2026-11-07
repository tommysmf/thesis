"""How much does decision granularity matter?  A first experiment, for any single-decision adapter.

    python granularity.py --adapter cotton_candy_stop --data ../datasets/cotton-candy/processed
    python granularity.py --adapter cotton_candy_stop --data ... --grids "readings;every:10;levels:60,70;events"
    python granularity.py ... --out granularity_report_cotton_candy_stop.md --seeds 0,1,2

One benchmark is generated (decisions at every reading); each grid (presbench/grid.py) is then a subset of its
decision points, so every grid is scored against the same answer key, on the TEST cases, with the true expected KPI:

  points       mean number of decision points per case on the grid
  oracle       best point on the grid per case (needs the answer key: the ceiling for any method on this grid)
  loss         oracle(finest) - oracle(grid): what the grid alone costs, before anything is learned
  threshold    best single threshold rule on the grid: act at the first grid point where the signal has reached
               the threshold (tuned on the TRAIN cases with the answer key: the best a sensor rule can do)
  delay        best single delay rule on the grid: act at the first grid point at least d s after the window
               opens (tuned the same way: the best a time-only, "event-log" rule can do)
  historical   the historical policy (as generated, at every reading), for reference

The rules are tuned with the answer key on purpose: this isolates what the GRID costs from what LEARNING costs.
Learning from the observed log is the next step (see demo.py for simple learners).
Default grids: every reading; every K s for K = 2, 5, 10, 20, 50 times the median reading interval; 2, 4 and 8
signal levels (evenly spaced percentiles of the signal at the decision points); real window events (if the adapter
defines window_events) and a 4-level + every-20x combination.
"""
import argparse
import numpy as np
import pandas as pd

from adapters import get_adapter
from presbench import make_settings, generate
from presbench.grid import Grid
from generate import parse_value


def default_grids(adapter, cases):
    dps = [c.decision_points() for c in cases]
    dt = float(np.median(np.concatenate([np.diff(d.t) for d in dps if len(d) > 1])))
    sig = np.concatenate([d.signal for d in dps])
    grids = ["readings"] + [f"every:{m * dt:.3g}" for m in (2, 5, 10, 20, 50)]
    for n in (2, 4, 8):
        lv = np.percentile(sig, np.linspace(0, 100, n + 2)[1:-1])
        grids.append("levels:" + ",".join(f"{v:.4g}" for v in lv))
    grids.append("events")
    lv4 = grids[-3].split(":", 1)[1]
    grids.append(f"levels:{lv4}+every:{20 * dt:.3g}")
    return grids, dt


def first_on(points_ok, n):
    hit = np.nonzero(points_ok)[0]
    return int(hit[0]) if len(hit) else n - 1


def evaluate(adapter, generated, grids):
    """Per grid: points, oracle, best threshold rule and best delay rule (tuned on train, scored on test)."""
    d = adapter.signal_direction
    train = [g for g in generated if g["split"] == "train"]
    test = [g for g in generated if g["split"] == "test"]
    sig = np.concatenate([g["dp"].signal for g in train])
    t_rel = np.concatenate([g["dp"].t_rel for g in train])
    thresholds = np.unique(np.percentile(sig, np.linspace(0, 100, 101)))
    delays = np.unique(np.percentile(t_rel, np.linspace(0, 100, 101)))
    rows = []
    cache = {}
    for spec in grids:
        grid = Grid(spec)

        def on(g):
            key = (spec, g["case"].case_id)
            if key not in cache:
                cache[key] = grid.select(adapter, g["case"], g["dp"])
            return cache[key]

        def rule_value(gs, values, feature):
            out = np.zeros(len(values))
            for g in gs:
                idx = on(g)
                x = (d * g["dp"].signal[idx]) if feature == "signal" else g["dp"].t_rel[idx]
                kpi = g["kpi"][idx]
                for i, v in enumerate(values):
                    target = d * v if feature == "signal" else v
                    out[i] += kpi[first_on(x >= target, len(idx))]
            return out / len(gs)

        best_thr = thresholds[int(np.argmax(rule_value(train, thresholds, "signal")))]
        best_del = delays[int(np.argmax(rule_value(train, delays, "time")))]
        rows.append(dict(grid=spec,
                         points=np.mean([len(on(g)) for g in test]),
                         oracle=np.mean([g["kpi"][on(g)].max() for g in test]),
                         threshold=float(rule_value(test, [best_thr], "signal")[0]), thr=best_thr,
                         delay=float(rule_value(test, [best_del], "time")[0]), dly=best_del))
    r = pd.DataFrame(rows)
    r["loss"] = r.oracle.iloc[0] - r.oracle if grids[0] == "readings" else np.nan
    hist = np.mean([g["kpi"][g["k"]] for g in test])
    return r, hist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--grids", default=None, help="';'-separated grid specs (default: a standard sweep)")
    ap.add_argument("--seeds", default="0", help="comma-separated seeds; results are averaged")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--out", default=None, help="write a markdown report here")
    args = ap.parse_args()
    A = get_adapter(args.adapter)
    over = {k: parse_value(v) for k, v in (kv.split("=", 1) for kv in args.set)}
    cases = A.load(args.data, verbose=False)
    grids, dt = default_grids(A, cases)
    if args.grids:
        grids = [g.strip() for g in args.grids.split(";") if g.strip()]
    if grids[0] != "readings":
        grids = ["readings"] + [g for g in grids if g != "readings"]
    res, hists = [], []
    for seed in (int(s) for s in args.seeds.split(",")):
        generated, _ = generate(A, cases, make_settings(A, **{**over, "seed": seed}))
        r, h = evaluate(A, generated, grids)
        res.append(r.assign(seed=seed))
        hists.append(h)
    allr = pd.concat(res)
    tab = allr.groupby("grid", sort=False)[["points", "oracle", "loss", "threshold", "delay", "thr", "dly"]].mean()
    sd = allr.groupby("grid", sort=False)[["oracle", "threshold", "delay"]].std()
    hist = float(np.mean(hists))

    lines = [f"# Decision granularity: {A.name}", "",
             f"Generated with seeds {args.seeds}{' and ' + str(over) if over else ''}; test cases; true expected KPI "
             f"(higher is better). Median reading interval {dt:.3g} s. Historical policy: **{hist:.3f}**.", "",
             "| grid | points/case | oracle | loss vs every reading | best threshold rule (thr) | best delay rule (s) |",
             "|---|---|---|---|---|---|"]
    for g, r in tab.iterrows():
        pm = (lambda c: f" ± {sd.loc[g, c]:.3f}" if len(hists) > 1 else "")
        lines.append(f"| `{g}` | {r.points:.1f} | {r.oracle:.3f}{pm('oracle')} | {r.loss:.3f} | "
                     f"{r.threshold:.3f}{pm('threshold')} ({r.thr:.3g}) | {r.delay:.3f}{pm('delay')} ({r.dly:.3g}) |")
    lines += ["", "Columns: see the docstring of granularity.py. Rules are tuned on train with the answer key, so "
              "they show what the grid costs, not what learning costs."]
    text = "\n".join(lines)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"\n-> {args.out}")


if __name__ == "__main__":
    main()
