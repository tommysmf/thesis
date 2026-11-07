# Learnability vs decision granularity: first results (2026-11-07)

**Question.** Deciding at every sensor reading gives a higher ceiling than deciding only at events. Can a method that learns from a historical log actually capture that extra value, or does the larger decision space make learning harder?

**Setup** (`presbench/learnability.py`, `presbench/presbench/learning.py`):
- **One benchmark "world" per decision grid.** In each world the historical policy and the method decide on the same grid. All worlds share the real cases, the train/test split and the hidden draws, so only the granularity differs.
- **What learners see:** the training log only (the sensor stream up to the historical decision, attributes, outcome) plus the known logging propensities.
- **Grading:** on the test cases, with the true expected KPI.
- **Repetition:** 3 seeds, and two data budgets (25% and 100% of the real training cases).

**Learners:**
- naive delay: the best fixed delay by mean outcome, ignoring confounding
- IPW delay and IPW threshold: rules tuned with self-normalised importance weighting
- DM threshold: a regression of the outcome on the state, thresholded and tuned with IPW
- FQI: fitted value iteration for optimal stopping (backward induction over the grid)

Full tables:
- `presbench/learnability_report_cotton_candy_stop.md` (cotton candy, when to stop spinning; 167 real cases)
- `presbench/learnability_report_sbr_aeration.md` (wastewater SBR, when to end aeration; 109 real cycles)

## Result 1: the extra ceiling of fine grids is not captured
**FQI** is the fixed learner used to compare grids; it is also the most stable learner. Mean over 3 seeds, test KPI:

| Cotton candy | points per case | ceiling (oracle) | FQI, all data | FQI, 25% data |
|---|---|---|---|---|
| every reading | 37 | 8.38 | 7.995 ± 0.020 | 7.835 ± 0.148 |
| every 11.5 s | 7.7 | 8.32 | 7.971 ± 0.039 | 7.975 ± 0.135 |
| every 23 s | 4.7 | 8.29 | 7.987 ± 0.055 | 7.949 ± 0.103 |
| events only | 2.8 | 8.15 | 7.998 ± 0.012 | 7.974 ± 0.147 |
| events + every 23 s | 5.4 | 8.33 | 8.026 ± 0.050 | 7.986 ± 0.120 |

| SBR | points per case | ceiling (oracle) | FQI, all data | FQI, 25% data |
|---|---|---|---|---|
| every reading (10 s) | 591 | −6.34 | −6.77 ± 0.79 | −7.68 ± 1.61 |
| every 60 s | 100 | −6.34 | −6.76 ± 0.74 | −6.98 ± 1.00 |
| every 5 min | 21 | −6.34 | −6.80 ± 0.68 | −7.33 ± 0.75 |
| every 10 min | 11 | −6.34 | −6.70 ± 0.60 | −6.99 ± 0.65 |
| every 20 min | 6 | −6.37 | −6.74 ± 0.56 | −7.67 ± 0.92 |
| events | 16 | −6.34 | −7.10 ± 0.75 | −7.21 ± 0.53 |

- **With all the data, the learned value is roughly flat across grids,** even where the ceiling differs (cotton candy: 8.38 at every reading against 8.15 at events). The extra headroom of fine grids is not turned into value by these learners.
- **With less data, the finest grid is worst for FQI on both datasets:** cotton candy 7.84 against about 7.95–7.99 on coarser grids; SBR −7.68 against −6.98 at 60 s. This agrees with the RL result that the best time step depends on the data budget (Zhang 2023; Metelli 2020). **Tentative:** with 3 seeds the differences are of the order of 1 standard deviation.

## Result 2: importance weighting breaks down on fine grids
- The mean inverse logging propensity grows with the number of grid points: on cotton candy 2.6 for events and 33 at every reading; on SBR 14 for events and **522** at every reading.
- Rules tuned with importance weighting become unreliable on fine grids. On SBR the IPW threshold rule falls to −14 to −19 (against −6.3 for the oracle), and the IPW delay rule falls to −14.2 at every reading.
- Model-based learners (DM threshold, FQI) degrade much less.

**Implication:** at sensor-level granularity, PresPM methods that rely on propensity weighting (common in causal PresPM) need either coarser decision grids or model-based / doubly robust estimators.

## Result 3: what limits value differs by process
- **Cotton candy** is a short, fast window (about 85 s). The ceiling falls quickly when the grid is coarsened, but no learner gets near it: about 8.0 against 8.38.
- **SBR** is slow (nitrification takes about an hour). Coarser grids barely lower the ceiling, and learners close about 80–90% of the gap with all the data.

So the granularity question has two parts:
- how fast the process is relative to the sensor rate, which sets what coarsening costs
- how much the learner can extract from the data, which sets what a fine grid can actually deliver

## Caveats
- **Seeds:** only 3, and the standard deviations across seeds are often as large as the differences between grids. Run more seeds before claiming any ranking.
- **Optimistic column:** the "best learner" column in the reports is picked on the test results. The fair comparison is a fixed learner across grids, as in the tables above.
- **Known propensities:** learners get the logging propensities. With estimated propensities, the IPW learners would likely do worse.
- **Simple learners:** linear models on hand-made causal features. A richer model (for example gradient boosting inside FQI) may capture more of the fine-grid headroom; that's a natural next experiment.
- **Partly chosen outcomes:** both outcomes are partly specified (cotton candy: fitted cold penalty and chosen costs; SBR: chosen nitrification rate). The patterns should be checked under the scenario and knob sweeps.
