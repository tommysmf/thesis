# Screening: RPTU batch distillation dataset (2026-11-07)

Source: Arweiler et al., "Batch Distillation Data for Developing Machine Learning Anomaly Detection Methods", [Zenodo 17395544](https://zenodo.org/records/17395544), CC BY 4.0, [arXiv 2510.18075](https://arxiv.org/abs/2510.18075v1). The full download is one 86 GB zip; 94 GB uncompressed is audio and video. We pulled only the tabular files (451 MB) through HTTP range requests. They are in `datasets/batch-distillation/raw/` (gitignored) and the scripts are in `datasets/batch-distillation/scripts/`. The scripts expect to run from a folder that contains `bd/` (the old name of `raw/`).

## What is in it
- **119 runs, 37 of them fault-free.** Each run is split into three phases (Startup, Operation, Shutdown), which have to be stitched together. A full run takes 2.9 h on average.
- **1 Hz everywhere, no gaps.** 18 sensors: 12 temperatures, mass flows, differential pressures, system pressure and levels. 13 actuators: 6 heaters, reflux and distillate pumps, valves, vacuum pump and throttle.
- **Operator log for 106 runs** (`07_Tabular_Operation_Logs`). These are real recorded events with timestamps:
  - recipe steps executing (Heat, Distillation, End)
  - recipe jumps that fire on sensor thresholds, e.g. "Jump to Heat2 if T > 25 °C", "Jump to Distillation if T705 > 50 °C", "Jump to END if P > 800 mbar"
  - heater step changes, manual setpoint changes, warnings and critical alarms

  Median 26 events per run inside the time series.
- **Composition (the outcome):**
  - Lab gas-chromatography (GC) samples of reboiler and top product, about 10 per run (1,075 of 1,229 fall inside the time series).
  - Inline NMR of the reboiler, about one reading per minute, for 88 runs.
- **Settings:** a designed experiment over 48 operating points (pressure 200 to 950 mbar, reflux ratio 0 to 10, heating 105 to 280 W) and 3 mixtures.
- **Anomaly labels:** 1 Hz anomaly flags plus rich YAML metadata. 321 confirmed anomalies, of which 240 are transient, 51 recurrent and 30 permanent. Each has the perturbation's start and end, the end of the anomaly, and the recovery action ("Restore normal state" in 216 cases). Perturbations include air ingress, reduced heat to the reboiler or a column section, reflux changes, sensor noise or drift, and vacuum throttling.
  - Perturbation duration: median 6 min (middle half 3 to 11 min; 5th to 95th percentile 0.3 to 46 min).
  - The anomaly persists after the perturbation ends: median 5.5 min (5th to 95th percentile 0 to 33 min).

## How runs behave
Three example runs are plotted in [batch_distillation_runs.png](batch_distillation_runs.png).

| Mixture | Runs | Behaviour during Operation |
|---|---|---|
| butan-1-ol + propan-2-ol + water | 91 | **Almost stationary.** The top product is pinned at the isopropanol/water azeotrope (about 0.68/0.32) and the reboiler drifts only slowly. The plant is held at a designed operating point until the experimenter ends the run. |
| acetone + butan-1-ol + methanol | 24 | **Truly dynamic batch.** Top-product acetone falls from 0.66 to 0.41 while methanol rises: a textbook cut-switching problem. |
| ethanol + propan-2-ol | 4 | Too few runs. |

## Fit with the research question
| Criterion | Verdict |
|---|---|
| Real sensors, open access | ✅ CC BY 4.0, real plant |
| Case notion | ✅ run = case, with phases |
| Sensor rate vs event rate | ✅ 1 Hz against about 26 log events and about 10 lab samples per ~3 h run, roughly 300:1 (the tram was about 1.5:1) |
| Real, recorded events (not derived from the sensors) | ✅ operator log, recipe steps, sampling times. Much better than expected. |
| Historical policy is a sensor-threshold rule | ✅ recipe jumps are literally "if sensor > threshold then next step" |
| Timing decision with an outcome | ⚠️ depends on the framing (see below) |
| Size | ⚠️ 119 runs, about the same as cotton candy, spread over 3 mixtures and 48 operating points (heterogeneous) |
| Model for counterfactuals | ⚠️ the simulation paper (arXiv 2604.09166) exists, but no code was found; we would fit our own models, as with `heating.py` |

### Candidate decision framings
1. **When to recover from a disturbance (recommended).** At each moment after a perturbation starts, decide whether to restore normal operation now or wait. For example: when to raise the heater back up, close the air leak, or reset the reflux ratio.
   - Real data supports it: 216 recoveries, with timing that varies a lot.
   - Paired fault-free runs at the same operating point give the "normal" reference.
   - Natural events at coarse granularity: the operator-log entries and the ~20-minute lab samples. That gives a clean comparison of "decide at lab-sample events" against "decide at any 1 Hz reading".
   - Possible KPI: deviation of top product or temperature from the paired normal run (off-spec time or product), plus an intervention cost. The counterfactual needs a fitted relaxation model, because restoring at a different time changes the future. The empirical relaxation (median 5.5 min after the perturbation ends) can be used to fit it.
   - The recovery timing was chosen by the experimenters, so it is close to random. That is good for overlap; any confounding would be simulated by us.
   - This decision is complementary to cotton candy's "when to stop".
2. **Cut switching** (acetone/butanol/methanol only). The classic batch-distillation decision, but only 24 runs, 16 of them perturbed. Better suited to a fitted dynamics model than to direct replay.
3. **Startup: when to start withdrawing distillate.** The historical policy is a recipe threshold ("T705 > 50 °C, hold 600 s"). It's a nice "event = threshold" story, but the KPI link (energy and time against initial purity) is weaker, and the counterfactual needs dynamics.

## Verdict
**Promising, but for a different decision than expected.** The operator log and threshold-triggered recipe make this the closest public match so far to "events abstracted from sensors, decisions in between". Cut switching is too thin. Recovery timing after a disturbance (framing 1) is the strongest use. Main costs:
- A relaxation/dynamics model has to be fitted for the counterfactuals.
- Runs differ a lot across mixtures and operating points.
- Some distillation domain knowledge is needed to pick a credible KPI.

## Follow-up checks (2026-11-07)
Scripts are in `datasets/batch-distillation/scripts/` (`common.py` plus `check1*`, `check2*`, `check3*`). The per-anomaly results are in `datasets/batch-distillation/check*.csv`.

**1. Is the recovery a logged event?** Mostly not.
- Recovery appears in the operator log (within ±60 s) for only **22%** of recoveries; perturbation starts for 24%. Air-leak recoveries are the exception at 59%. Sensor-fault perturbations are never logged.
- The *perturbed actuator's own trace* steps at the recovery moment in **79%** of cases (perturbation start: 72%), against **14%** at random times. So recovery times can be read from the actuator data.
- Consequence: the operator log is a partial, real event log. Recovery events would be partly derived from the actuators, and the YAML annotations give ground truth.
- Data quality: 4 runs have clock jumps or missing times when the phases are stitched together.

**2. Do temperatures track composition?** Yes where composition actually changes; there are only about 5 lab samples per run.
- **Acetone/butanol/methanol:** reboiler temperatures against reboiler composition, median within-run Spearman ≈ −1.0. Top temperatures T705/T711/T712 against top composition: −0.92 / −0.85 / −0.89 (top acetone range 0.26 mol fraction).
- **Butanol/isopropanol/water:** the top composition hardly varies (median range 0.04 mol fraction, about lab-measurement noise), so there's nothing to track. Reboiler composition is tracked by T703 (−1.0) and others (about −0.93).
- So a once-per-second **temperature-based purity proxy is defensible**, mainly for the dynamic mixture and for the reboiler.

**3. Relaxation after recovery** (177 process disturbances with an active recovery; sensor faults excluded; 77% sit in an operating point with a fault-free run):
- Visible: 84% exceed 5σ on the affected sensor, and 77% on top temperature T705.
- Fast return: **median 2.8 to 3.5 min** after recovery (middle half 0 to 6.5 min); 85 to 91% are back within 60 min.
- Recovering later gives a **larger peak deviation** (Spearman +0.54 between perturbation duration and peak top-temperature deviation, p < 1e-10), but **not slower relaxation** (−0.48: long disturbances relax faster) and **no larger total deviation** over the hour after recovery (+0.09, n.s.). Within a single disturbance type, nothing is significant (n ≤ 30 per type).

### What the checks imply
- The disturbances are clearly visible in the once-per-second data and settle back quickly and predictably. A **relaxation model is easy to fit**: roughly exponential, with time constants of a few minutes.
- The physics barely penalises *late* recovery once the plant has reached its disturbed steady state. Cost grows roughly linearly with time spent disturbed, and recovery is then quick. So the "optimal" policy on physics alone is close to "recover as soon as you're sure". The timing trade-off would have to come from **detection uncertainty** (noise vs real disturbance, false-alarm cost) and **intervention cost**, both set by us in the KPI. That's the same weakness cotton candy has: the outcome is largely specified by us.
- **Overall:** usable as a second testbed for a *detect-and-respond* decision. Events are real or easy to derive, the sensor-to-event ratio is high, and the relaxation dynamics are clean. It won't give a richer, data-driven outcome than cotton candy. It is not a clear upgrade, but a complementary case.
