# Validation report

Adapter: `sbr_aeration`. Settings: `{'core': {'delta': 0.95, 'noise_sd': 0.3, 'resamples_per_case': 20, 'test_share': 0.3, 'seed': 0, 'grid': 'readings', 'policy_grid': 'readings'}, 'adapter': {'rate': 0.2, 'energy_price': 0.02, 'limit': 2.0, 'limit_penalty': 1.0, 'nh4_price': 0.1, 'hidden_effect': 0.0}}`

2180 cases from 109 real cases; decision points per case (590.0, 591.0, 592.0) (p10 / median / p90).

## 1. Realism (generated vs real, p10 / median / p90)

| Quantity | Generated | Real |
|---|---|---|
| full-timer arm: effluent NH4 (mg/L) | (0.05, 1.47, 17.36) | (0.2, 0.9, 17.3) |
| aeration length, all arms (min) | (18.33, 80.0, 113.33) | (113.17, 113.33, 113.5) |

Cycles with a hindsight pH valley: 42 of 109; their real effluent NH4 median 0.20 mg/L vs 4.70 mg/L without a valley (the marker is supported by the real data).

Composition (presbench/stream):

- source: `SBRSource`, decision channel `pH01`
- events before the window: Recorded(all)
- events inside the window: Periodic(every 600 s from t_open); ChangePoint(pH01, CUSUM h=10, k=0.5, warmup=10); Threshold(do01 >= 2, dwell 120 s)
- response: Truncate (the stream ends at the action) [data]
- outcome: `AmmoniumOutcome`: observed effluent NH4 [real (lab, per cycle)], end of nitrification (pH valley) [real per cycle, found in hindsight], nitrification rate [chosen (0.2 mg/L/min; swept)], energy, limit, prices [chosen]

## 2. Baselines and confounding (defaults; mean +- sd over seeds [0, 1, 2])

| Quantity | Value |
|---|---|
| historical policy | -12.29 +- 1.06 |
| best fixed delay | -6.72 +- 0.50 |
| best threshold, current reading | -7.09 +- 0.29 |
| best threshold, 10 s mean | -7.09 +- 0.29 |
| oracle | -6.34 +- 0.54 |
| best is the first point (share) | 0.01 +- 0.01 |
| naive error | 0.34 +- 0.87 |

Naive error = (naive estimate - truth) of the effect of intervening 3600-5940 s instead of 0-1800 s after the window opens.

## 3. Knobs

`delta`:

| delta | historical | best threshold, current reading | best threshold, 10 s mean | oracle | naive error |
|---|---|---|---|---|---|
| 0.0 | -12.82 +- 1.33 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | 0.03 +- 0.95 |
| 0.5 | -12.54 +- 1.23 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | 0.14 +- 0.75 |
| 0.95 | -12.29 +- 1.06 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | 0.34 +- 0.87 |

`rate`:

| rate | historical | best threshold, current reading | best threshold, 10 s mean | oracle | naive error |
|---|---|---|---|---|---|
| 0.1 | -8.81 +- 0.71 | -6.87 +- 0.38 | -6.87 +- 0.38 | -6.24 +- 0.55 | 0.02 +- 0.72 |
| 0.2 | -12.29 +- 1.06 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | 0.34 +- 0.87 |
| 0.3 | -15.79 +- 1.42 | -7.31 +- 0.27 | -7.30 +- 0.27 | -6.34 +- 0.54 | 0.69 +- 1.02 |

`energy_price`:

| energy_price | historical | best threshold, current reading | best threshold, 10 s mean | oracle | naive error |
|---|---|---|---|---|---|
| 0.01 | -11.61 +- 1.10 | -5.99 +- 0.29 | -5.99 +- 0.29 | -5.39 +- 0.52 | 0.47 +- 0.88 |
| 0.02 | -12.29 +- 1.06 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | 0.34 +- 0.87 |
| 0.04 | -13.65 +- 0.99 | -9.30 +- 0.29 | -9.30 +- 0.29 | -8.12 +- 0.59 | 0.08 +- 0.86 |

## 4. Scenarios

| scenario | historical | best threshold, current reading | best threshold, 10 s mean | observable oracle | oracle | naive error |
|---|---|---|---|---|---|---|
| realistic | -12.29 +- 1.06 | -7.09 +- 0.29 | -7.09 +- 0.29 | -6.34 +- 0.54 | -6.34 +- 0.54 | 0.34 +- 0.87 |
| slow-nitrification | -8.81 +- 0.71 | -6.87 +- 0.38 | -6.87 +- 0.38 | -6.24 +- 0.55 | -6.24 +- 0.55 | 0.02 +- 0.72 |
| fast-nitrification | -15.79 +- 1.42 | -7.31 +- 0.27 | -7.30 +- 0.27 | -6.34 +- 0.54 | -6.34 +- 0.54 | 0.69 +- 1.02 |
| hidden-confounding | -13.63 +- 1.26 | -7.20 +- 0.25 | -7.20 +- 0.25 | -6.34 +- 0.54 | -6.31 +- 0.54 | 1.11 +- 1.44 |
