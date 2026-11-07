"""Learnability vs decision granularity: how well do policies LEARNED FROM THE LOG do on each decision grid?

    python learnability.py --adapter cotton_candy_stop_composed --data ../datasets/cotton-candy/processed
    python learnability.py --adapter sbr_aeration --data ../datasets/sbr-eawag/raw/data_for_BSQ \
        --grids "readings;every:60;every:300;every:600;events" --set resamples_per_case=5 --seeds 0,1,2 \
        --train-fracs 0.25,1 --out learnability_report_sbr_aeration.md

For each grid G, one benchmark "world" is generated in which the historical policy AND the method decide on G
(grid = policy_grid = G). All worlds share the real cases, the train/test split and the hidden draws, so only the
granularity differs. Learners (presbench/learning.py) see only the observed log of the TRAIN cases (and the known
logging propensities) and are graded on the TEST cases with the true expected KPI:

  points        mean grid points per case (the size of the decision space)
  1/p           mean inverse logging propensity of the logged decision (higher = thinner data per decision)
  oracle        best point on the grid per case (the ceiling on this grid)
  behaviour     the historical policy of this world
  learners      naive delay, IPW delay, IPW threshold, DM threshold, FQI (see presbench/learning.py)

--train-fracs repeats the experiment with a share of the real training cases (the data budget).
"""
import argparse
import time
import numpy as np
import pandas as pd

from adapters import get_adapter
from presbench import make_settings, generate
from presbench.learning import log_cases, learn_all, true_value, LEARNERS
from generate import parse_value


def run(A, cases, grids, seeds, fracs, over, scenario):
    rows = []
    for seed in seeds:
        for spec in grids:
            st = make_settings(A, scenario, **{**over, "seed": seed, "grid": spec, "policy_grid": spec})
            gen, _ = generate(A, cases, st)
            lcs = log_cases(A, gen, lambda g: g["policy_points"])
            test = [lc for lc in lcs if lc.split == "test"]
            train_all = [lc for lc in lcs if lc.split == "train"]
            real_train = sorted({lc.real_id for lc in train_all})
            base = dict(seed=seed, grid=spec, points=np.mean([len(lc.t) for lc in test]),
                        inv_p=np.mean([1 / lc.p_obs for lc in train_all]),
                        oracle_readings=np.mean([g["kpi"].max() for g in gen if g["split"] == "test"]),
                        oracle=np.mean([lc.kpi_true.max() for lc in test]),
                        behaviour=np.mean([lc.kpi_true[lc.j_obs] for lc in test]))
            for frac in fracs:
                rng = np.random.default_rng(1000 + seed)
                keep = set(rng.permutation(real_train)[:max(2, int(round(frac * len(real_train))))].tolist())
                train = [lc for lc in train_all if lc.real_id in keep]
                pols = learn_all(train, A.signal_direction, seed)
                rows.append(dict(base, frac=frac, n_train=len(train),
                                 **{name: true_value(p, test) for name, p in pols.items()}))
    return pd.DataFrame(rows)


def report(A, res, args, elapsed):
    cols = ["oracle", "behaviour"] + LEARNERS
    lines = [f"# Learnability vs decision granularity: {A.name}", "",
             f"Seeds {args.seeds}; scenario `{args.scenario}`; settings {args.set or 'default'}; {elapsed:.0f} s. "
             "Test cases, TRUE expected KPI (higher is better). In each row the historical policy and the "
             "method decide on the same grid. Learners use only the training log (plus the known logging "
             "propensities). Best learner per row in **bold**: it is picked on the TEST results, so that column is "
             "optimistic; compare a fixed learner (e.g. FQI) across grids for a fair granularity comparison.", ""]
    multi = len(res.seed.unique()) > 1
    for frac, sub in res.groupby("frac"):
        lines += [f"## Training data: {frac:.0%} of the real training cases "
                  f"(~{sub.n_train.mean():.0f} logged cases)", "",
                  "| grid | points | 1/p | " + " | ".join(cols) + " | best learner (picked on test): share of the grid's oracle gap closed |",
                  "|---|---|---|" + "---|" * len(cols) + "---|"]
        g = sub.groupby("grid", sort=False)
        m, s = g[cols + ["points", "inv_p"]].mean(), g[cols].std()
        for grid, r in m.iterrows():
            best = max(LEARNERS, key=lambda c: r[c])
            cells = []
            for c in cols:
                txt = f"{r[c]:.3f}" + (f" ± {s.loc[grid, c]:.3f}" if multi else "")
                cells.append(f"**{txt}**" if c == best else txt)
            gap = r.oracle - r.behaviour
            closed = (r[best] - r.behaviour) / gap if abs(gap) > 1e-12 else np.nan
            lines.append(f"| `{grid}` | {r.points:.1f} | {r.inv_p:.1f} | " + " | ".join(cells) + f" | {closed:.0%} |")
        lines.append("")
    lines += ["Learners: see `presbench/learning.py`. `1/p` is the mean inverse logging propensity of the logged "
              "decision (how thin the data per decision is). The oracle of the finest grid is "
              f"{res.oracle_readings.mean():.3f}."]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--grids", default="readings;every:10;every:30;events")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--train-fracs", default="1")
    ap.add_argument("--scenario", default="realistic")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    A = get_adapter(args.adapter)
    over = {k: parse_value(v) for k, v in (kv.split("=", 1) for kv in args.set)}
    cases = A.load(args.data, verbose=False)
    grids = [g.strip() for g in args.grids.split(";") if g.strip()]
    t0 = time.time()
    res = run(A, cases, grids, [int(s) for s in args.seeds.split(",")],
              [float(f) for f in args.train_fracs.split(",")], over, args.scenario)
    text = report(A, res, args, time.time() - t0)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        res.to_csv(args.out.replace(".md", ".csv"), index=False)
        print(f"\n-> {args.out}")


if __name__ == "__main__":
    main()
