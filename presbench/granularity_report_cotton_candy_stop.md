# Decision granularity: cotton_candy_stop

Generated with seeds 0,1,2; test cases; true expected KPI (higher is better). Median reading interval 2.29 s. Historical policy: **7.801**.

| grid | points/case | oracle | loss vs every reading | best threshold rule (thr) | best delay rule (s) |
|---|---|---|---|---|---|
| `readings` | 36.8 | 8.380 ± 0.077 | 0.000 | 7.989 ± 0.100 (87.2) | 8.026 ± 0.042 (58.4) |
| `every:4.58` | 16.8 | 8.316 ± 0.097 | 0.064 | 7.988 ± 0.094 (87.2) | 7.993 ± 0.075 (61.1) |
| `every:11.5` | 7.7 | 8.321 ± 0.109 | 0.059 | 7.944 ± 0.096 (87.2) | 8.004 ± 0.099 (52.9) |
| `every:22.9` | 4.7 | 8.287 ± 0.110 | 0.093 | 7.839 ± 0.170 (84) | 7.994 ± 0.078 (48.6) |
| `every:45.8` | 3.0 | 8.113 ± 0.109 | 0.267 | 7.825 ± 0.175 (85.3) | 7.865 ± 0.090 (48.4) |
| `every:115` | 2.0 | 7.847 ± 0.077 | 0.533 | 7.847 ± 0.077 (87.2) | 7.834 ± 0.053 (6.11) |
| `levels:67.13,76.91` | 2.9 | 8.036 ± 0.096 | 0.344 | 7.847 ± 0.077 (87.2) | 7.891 ± 0.056 (53.2) |
| `levels:62.97,69.09,75.17,80.91` | 3.7 | 8.191 ± 0.034 | 0.189 | 7.847 ± 0.077 (87.2) | 7.962 ± 0.069 (45.3) |
| `levels:59.58,63.67,67.13,70.43,73.93,76.91,80.09,85.18` | 5.2 | 8.277 ± 0.075 | 0.103 | 7.870 ± 0.227 (83.4) | 7.919 ± 0.036 (52.7) |
| `events` | 2.0 | 7.847 ± 0.077 | 0.533 | 7.847 ± 0.077 (87.2) | 7.834 ± 0.053 (6.11) |
| `levels:62.97,69.09,75.17,80.91+every:45.8` | 4.7 | 8.279 ± 0.063 | 0.101 | 7.805 ± 0.178 (84.7) | 8.001 ± 0.038 (48.4) |

Columns: see the docstring of granularity.py. Rules are tuned on train with the answer key, so they show what the grid costs, not what learning costs.
