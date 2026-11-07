# Learnability vs decision granularity: results (2026-11-07)

**Question.** Deciding at every sensor reading gives a higher ceiling than deciding only at events. Can a method that learns from a historical log actually capture that extra value, or does the larger decision space make learning harder?

**Setup** (`presbench/learnability.py`, `presbench/presbench/learning.py`):
- **One benchmark "world" per decision grid.** In each world the historical policy and the method decide on the same grid. All worlds share the real cases, the train/test split and the hidden draws, so only the granularity differs.
- **What learners see:** the training log only (the sensor stream up to the historical decision, attributes, outcome) plus the known logging propensities.
- **Grading:** on the test cases, with the true expected KPI.
- **Repetition:** 5 seeds, and two data budgets (25% and 100% of the real training cases).

**Learners:**

| learner | model | how the decision rule is formed |
|---|---|---|
| naive delay | none | best fixed delay by mean outcome (ignores confounding) |
| IPW delay / IPW threshold | none | rule tuned with self-normalised importance weighting |
| DM threshold | ridge on hand-made features | predicted outcome thresholded, threshold tuned with IPW |
| FQI | ridge on hand-made features | fitted value iteration for optimal stopping |
| GBM threshold | gradient-boosted trees | as DM threshold |
| **LSM-GBM** | gradient-boosted trees on hand-made + raw-stream features | optimal stopping with path-wise targets (Longstaff & Schwartz 2001) and policy iteration |

- **Raw-stream features** (used only by the tree learners): differences to the readings 1, 2, 4, 8 and 16 readings back, and the spread of the last 8 readings.
- **Linear vs tree:** FQI is the linear benchmark learner; LSM-GBM is its machine-learning counterpart.

Full tables:
- `presbench/learnability_report_cotton_candy_stop.md` (cotton candy, when to stop spinning; 167 real cases)
- `presbench/learnability_report_sbr_aeration.md` (wastewater SBR, when to end aeration; 109 real cycles)

## Result 1: on cotton candy, machine learning captures the extra value of fine grids
Test KPI, mean ± sd over 5 seeds, all training data. Gap closed = (learner − behaviour) / (oracle − behaviour).

| Cotton candy | points per case | ceiling (oracle) | FQI (linear) | LSM-GBM (trees) | gap closed: FQI → LSM-GBM |
|---|---|---|---|---|---|
| every reading | 37 | 8.38 | 8.02 ± 0.05 | **8.25 ± 0.12** | 36% → 76% |
| every 4.6 s | 16.7 | 8.33 | 8.01 ± 0.08 | **8.21 ± 0.11** | 39% → 78% |
| every 11.5 s | 7.6 | 8.33 | 8.00 ± 0.06 | **8.23 ± 0.12** | 35% → 81% |
| every 23 s | 4.6 | 8.30 | 7.98 ± 0.12 | **8.23 ± 0.09** | 37% → 87% |
| events only | 2.8 | 8.17 | 8.01 ± 0.03 | **8.16 ± 0.10** | 64% → 98% |
| events + every 23 s | 5.4 | 8.34 | 8.03 ± 0.04 | **8.26 ± 0.09** | 42% → 84% |

- **LSM-GBM beats FQI in every seed on every grid** with all data (gain +0.07 to +0.42 per seed).
- **Fine grids now pay off.** At every reading LSM-GBM reaches 8.25. That is above the *best possible* events-only policy (8.17), let alone any learned one. Linear learners could not show this: they sat at about 8.0 on every grid.
- **The gain from machine learning grows with granularity:** about +0.23 at fine grids against +0.15 at events only. With 25% data: +0.29 at every reading and +0.40 at every 4.6 s, against +0.05 at events (one seed negative).
- **Why it works:** the non-linear stop model matters. With a linear stop model and a tree continuation model, the result falls back to about 8.0 (diagnostic run, 2 seeds).
- **Best mixed grid:** events + every 23 s (8.26) is as good as every reading with seven times fewer decision points.

## Result 2: on SBR, the linear learner stays better, and fine grids hurt the tree learner most
All training data:

| SBR | points per case | ceiling | FQI (linear) | LSM-GBM (trees) |
|---|---|---|---|---|
| every reading (10 s) | 591 | −6.21 | **−6.58 ± 0.61** | −8.85 ± 0.84 |
| every 60 s | 100 | −6.21 | **−6.59 ± 0.57** | −8.46 ± 1.20 |
| every 5 min | 21 | −6.21 | **−6.69 ± 0.50** | −8.11 ± 0.50 |
| every 10 min | 11 | −6.21 | **−6.60 ± 0.45** | −7.77 ± 0.29 |
| every 20 min | 6 | −6.24 | **−6.68 ± 0.42** | −7.90 ± 0.48 |
| events | 16 | −6.21 | **−7.11 ± 0.63** | −7.80 ± 0.54 |

Why trees fail here, and why most at fine grids:
- **Little headroom to win.** Coarse grids cost almost nothing on SBR (ceiling −6.21 to −6.24), and linear FQI is already close to the ceiling. The outcome is nearly linear in elapsed time (nitrification), which linear models capture with ~380 logged decisions and trees approximate poorly.
- **The "many looks" failure.** A stopping rule is checked at every grid point. Tree predictions are stepwise, so on a 591-point grid there are hundreds of chances for a dip to trigger a stop. The tree learners stop too early far more often at fine grids (diagnostic at every reading: 21% of test cases more than 10% of the window too early, against 0% for linear FQI).
- **Bootstrapping horizon (found and fixed).** The first tree version used one-step FQI with 30 iterations. That propagates value only 30 grid steps, about 5 minutes at 10 s readings, so it was myopic: −13.8 at every reading, with 58% of cases stopped too early. Path-wise (Longstaff–Schwartz) targets fixed most of that (−8.8). A one-step method needs as many iterations as there are grid points, so this failure is itself specific to fine grids.

## Result 3: importance weighting breaks down on fine grids (unchanged)
- The mean inverse logging propensity grows with the number of grid points: cotton candy 2.7 at events and 35 at every reading; SBR 15 at events and **551** at every reading.
- IPW-tuned rules fall apart on fine grids (SBR: IPW threshold −15 to −20 against a ceiling of −6.2; on cotton candy it drops from 7.9 at events to 6.5 at every reading). Model-based learners degrade much less.

## What this says about the research question
- **Fine-grained decisions can pay off,** but only with a learner flexible enough to use the extra information *and* a process whose value depends on precise timing. Cotton candy shows both: the gain is real, and it exceeds the best possible events-only policy.
- **Granularity raises the bar for the learner.** Three failure modes are specific to fine grids:
  1. importance weights explode;
  2. one-step bootstrapping needs as many iterations as grid points;
  3. a noisy stopping rule gets more chances to fire early.
  Each needs a method choice: model-based instead of weighting, path-wise targets instead of one-step, and smooth or regularised models.
- **When the process is slow relative to the sensor rate (SBR),** coarse grids are almost free, and the simple linear learner is the better choice. A useful thesis statement is when to decide at sensor level, not that one should always do so.

## Caveats
- **Seeds:** 5. The cotton candy gain of trees over linear is consistent across seeds; the differences between grids for one learner are mostly within 1 sd.
- **Optimistic column:** the "best learner" column in the full reports is picked on test results. The tables above compare fixed learners.
- **Known propensities:** learners get the logging propensities. With estimated propensities, the IPW learners would likely do worse; the model-based learners do not use them.
- **Untuned trees:** the gradient-boosting settings are fixed (150 trees, 15 leaves, min 20 per leaf) and were not tuned per dataset. The SBR result may improve with smoothing (for example monotone constraints in time, or a neural network); that's untested.
- **Partly chosen outcomes:** both outcomes are partly specified (cotton candy: fitted cold penalty and chosen costs; SBR: chosen nitrification rate). The patterns should be checked under the scenario and knob sweeps.
