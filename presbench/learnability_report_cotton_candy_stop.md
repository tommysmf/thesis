# Learnability vs decision granularity: cotton_candy_stop_composed

Seeds 0,1,2,3,4; scenario `realistic`; settings default; 2879 s. Test cases, TRUE expected KPI (higher is better). In each row the historical policy and the method decide on the same grid. Learners use only the training log (plus the known logging propensities). Best learner per row in **bold**: it is picked on the TEST results, so that column is optimistic; compare a fixed learner (e.g. FQI) across grids for a fair granularity comparison.

## Training data: 25% of the real training cases (~580 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | GBM threshold | LSM-GBM | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 36.8 | 34.9 | 8.383 ± 0.080 | 7.822 ± 0.091 | 7.944 ± 0.064 | 7.153 ± 0.827 | 6.165 ± 1.147 | 7.512 ± 0.909 | 7.825 ± 0.268 | 7.999 ± 0.131 | **8.114 ± 0.119** | 52% |
| `every:4.58` | 16.7 | 16.1 | 8.327 ± 0.092 | 7.815 ± 0.088 | 7.832 ± 0.123 | 7.651 ± 0.237 | 6.898 ± 1.170 | 7.692 ± 0.382 | 7.699 ± 0.366 | 8.066 ± 0.150 | **8.095 ± 0.135** | 55% |
| `every:11.5` | 7.6 | 7.5 | 8.329 ± 0.103 | 7.818 ± 0.091 | 7.962 ± 0.104 | 7.523 ± 0.256 | 6.948 ± 1.366 | 7.881 ± 0.208 | 7.907 ± 0.295 | 7.020 ± 1.951 | **8.079 ± 0.143** | 51% |
| `every:22.9` | 4.6 | 4.5 | 8.298 ± 0.095 | 7.789 ± 0.077 | 7.939 ± 0.111 | 7.776 ± 0.278 | 7.804 ± 0.282 | 7.857 ± 0.156 | 7.922 ± 0.107 | 8.001 ± 0.244 | **8.057 ± 0.141** | 53% |
| `events` | 2.8 | 2.7 | 8.169 ± 0.101 | 7.728 ± 0.080 | 7.915 ± 0.124 | 8.043 ± 0.112 | 7.886 ± 0.106 | 8.010 ± 0.071 | 7.978 ± 0.118 | **8.045 ± 0.129** | 8.024 ± 0.085 | 72% |
| `events+every:22.9` | 5.4 | 5.2 | 8.343 ± 0.095 | 7.806 ± 0.075 | 7.960 ± 0.144 | 7.722 ± 0.318 | 7.802 ± 0.293 | 7.620 ± 0.499 | 7.971 ± 0.122 | 8.026 ± 0.285 | **8.096 ± 0.142** | 54% |

## Training data: 100% of the real training cases (~2340 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | GBM threshold | LSM-GBM | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 36.8 | 34.9 | 8.383 ± 0.080 | 7.822 ± 0.091 | 7.932 ± 0.098 | 7.634 ± 0.304 | 6.898 ± 1.247 | 7.899 ± 0.266 | 8.024 ± 0.053 | 8.049 ± 0.142 | **8.251 ± 0.122** | 76% |
| `every:4.58` | 16.7 | 16.1 | 8.327 ± 0.092 | 7.815 ± 0.088 | 7.878 ± 0.156 | 7.653 ± 0.219 | 6.876 ± 1.081 | 7.954 ± 0.283 | 8.013 ± 0.081 | 8.051 ± 0.058 | **8.212 ± 0.110** | 77% |
| `every:11.5` | 7.6 | 7.5 | 8.329 ± 0.103 | 7.818 ± 0.091 | 7.937 ± 0.062 | 7.879 ± 0.263 | 7.907 ± 0.095 | 8.068 ± 0.136 | 7.999 ± 0.061 | 8.036 ± 0.098 | **8.233 ± 0.119** | 81% |
| `every:22.9` | 4.6 | 4.5 | 8.298 ± 0.095 | 7.789 ± 0.077 | 7.959 ± 0.090 | 7.893 ± 0.196 | 7.959 ± 0.088 | 8.042 ± 0.163 | 7.977 ± 0.120 | 8.201 ± 0.109 | **8.234 ± 0.094** | 88% |
| `events` | 2.8 | 2.7 | 8.169 ± 0.101 | 7.728 ± 0.080 | 7.888 ± 0.078 | 8.081 ± 0.130 | 7.927 ± 0.127 | 8.012 ± 0.070 | 8.009 ± 0.033 | 8.153 ± 0.114 | **8.159 ± 0.101** | 98% |
| `events+every:22.9` | 5.4 | 5.2 | 8.343 ± 0.095 | 7.806 ± 0.075 | 7.969 ± 0.092 | 7.798 ± 0.231 | 7.938 ± 0.121 | 7.911 ± 0.152 | 8.033 ± 0.038 | 8.197 ± 0.080 | **8.258 ± 0.085** | 84% |

Learners: see `presbench/learning.py`. `1/p` is the mean inverse logging propensity of the logged decision (how thin the data per decision is). The oracle of the finest grid is 8.383.
