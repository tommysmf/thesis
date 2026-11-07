# Learnability vs decision granularity: cotton_candy_stop_composed

Seeds 0,1,2; scenario `realistic`; settings default; 515 s. Test cases, TRUE expected KPI (higher is better). In each row the historical policy and the method decide on the same grid. Learners use only the training log (plus the known logging propensities). Best learner per row in **bold**: it is picked on the TEST results, so that column is optimistic; compare a fixed learner (e.g. FQI) across grids for a fair granularity comparison.

## Training data: 25% of the real training cases (~580 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 36.8 | 32.9 | 8.380 ± 0.077 | 7.801 ± 0.103 | **7.944 ± 0.090** | 7.006 ± 1.128 | 6.414 ± 1.523 | 7.853 ± 0.149 | 7.835 ± 0.148 | 25% |
| `every:4.58` | 16.8 | 15.2 | 8.316 ± 0.097 | 7.799 ± 0.100 | **7.815 ± 0.170** | 7.732 ± 0.179 | 6.501 ± 1.418 | 7.694 ± 0.408 | 7.727 ± 0.206 | 3% |
| `every:11.5` | 7.7 | 7.2 | 8.321 ± 0.109 | 7.802 ± 0.101 | 7.917 ± 0.071 | 7.434 ± 0.232 | 6.894 ± 1.742 | 7.932 ± 0.106 | **7.975 ± 0.135** | 33% |
| `every:22.9` | 4.7 | 4.3 | 8.287 ± 0.110 | 7.774 ± 0.096 | 7.908 ± 0.063 | 7.675 ± 0.281 | 7.945 ± 0.125 | 7.800 ± 0.163 | **7.949 ± 0.103** | 34% |
| `events` | 2.8 | 2.6 | 8.146 ± 0.071 | 7.709 ± 0.077 | 7.876 ± 0.064 | 7.980 ± 0.066 | 7.828 ± 0.100 | **8.004 ± 0.100** | 7.974 ± 0.147 | 67% |
| `events+every:22.9` | 5.4 | 5.0 | 8.329 ± 0.095 | 7.794 ± 0.087 | 7.918 ± 0.087 | 7.647 ± 0.231 | 7.942 ± 0.174 | 7.387 ± 0.536 | **7.986 ± 0.120** | 36% |

## Training data: 100% of the real training cases (~2340 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 36.8 | 32.9 | 8.380 ± 0.077 | 7.801 ± 0.103 | 7.947 ± 0.091 | 7.697 ± 0.401 | 6.442 ± 1.476 | 7.911 ± 0.218 | **7.995 ± 0.020** | 33% |
| `every:4.58` | 16.8 | 15.2 | 8.316 ± 0.097 | 7.799 ± 0.100 | 7.855 ± 0.193 | 7.638 ± 0.261 | 6.544 ± 1.378 | 7.905 ± 0.347 | **7.964 ± 0.061** | 32% |
| `every:11.5` | 7.7 | 7.2 | 8.321 ± 0.109 | 7.802 ± 0.101 | 7.917 ± 0.071 | 8.035 ± 0.080 | 7.878 ± 0.120 | **8.061 ± 0.136** | 7.971 ± 0.039 | 50% |
| `every:22.9` | 4.7 | 4.3 | 8.287 ± 0.110 | 7.774 ± 0.096 | 7.993 ± 0.075 | 7.986 ± 0.096 | 7.945 ± 0.120 | **8.090 ± 0.137** | 7.987 ± 0.055 | 62% |
| `events` | 2.8 | 2.6 | 8.146 ± 0.071 | 7.709 ± 0.077 | 7.871 ± 0.081 | **8.044 ± 0.151** | 7.896 ± 0.169 | 7.994 ± 0.091 | 7.998 ± 0.012 | 76% |
| `events+every:22.9` | 5.4 | 5.0 | 8.329 ± 0.095 | 7.794 ± 0.087 | 8.009 ± 0.066 | 7.786 ± 0.305 | 7.916 ± 0.163 | 7.839 ± 0.159 | **8.026 ± 0.050** | 43% |

Learners: see `presbench/learning.py`. `1/p` is the mean inverse logging propensity of the logged decision (how thin the data per decision is). The oracle of the finest grid is 8.380.
