# Decision granularity: cotton_candy_stop_composed

Generated with seeds 0,1,2; test cases; true expected KPI (higher is better). Median reading interval 2.29 s. Historical policy: **7.801**.

| grid | points/case | oracle | loss vs every reading | best threshold rule (thr) | best delay rule (s) |
|---|---|---|---|---|---|
| `readings` | 36.8 | 8.380 ± 0.077 | 0.000 | 7.989 ± 0.100 (87.2) | 8.026 ± 0.042 (58.4) |
| `every:4.58` | 16.8 | 8.316 ± 0.097 | 0.064 | 7.988 ± 0.094 (87.2) | 7.993 ± 0.075 (61.1) |
| `every:11.5` | 7.7 | 8.321 ± 0.109 | 0.059 | 7.944 ± 0.096 (87.2) | 8.004 ± 0.099 (52.9) |
| `every:22.9` | 4.7 | 8.287 ± 0.110 | 0.093 | 7.839 ± 0.170 (84) | 7.994 ± 0.078 (48.6) |
| `events` | 2.8 | 8.146 ± 0.071 | 0.234 | 7.854 ± 0.210 (82.7) | 8.066 ± 0.131 (11.6) |
| `levels:70,85` | 2.7 | 8.146 ± 0.073 | 0.234 | 7.866 ± 0.230 (82.7) | 8.137 ± 0.071 (11.6) |
| `events+every:22.9` | 5.4 | 8.329 ± 0.095 | 0.051 | 7.843 ± 0.169 (84) | 8.057 ± 0.090 (48.6) |

Columns: see the docstring of granularity.py. Rules are tuned on train with the answer key, so they show what the grid costs, not what learning costs.
