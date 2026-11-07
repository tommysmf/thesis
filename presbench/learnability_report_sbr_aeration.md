# Learnability vs decision granularity: sbr_aeration

Seeds 0,1,2,3,4; scenario `realistic`; settings ['resamples_per_case=5']; 840 s. Test cases, TRUE expected KPI (higher is better). In each row the historical policy and the method decide on the same grid. Learners use only the training log (plus the known logging propensities). Best learner per row in **bold**: it is picked on the TEST results, so that column is optimistic; compare a fixed learner (e.g. FQI) across grids for a fair granularity comparison.

## Training data: 25% of the real training cases (~95 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | GBM threshold | LSM-GBM | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 590.9 | 550.7 | -6.210 ± 0.499 | -12.408 ± 0.946 | -8.830 ± 2.806 | -8.830 ± 2.357 | -19.509 ± 2.108 | -9.342 ± 4.734 | **-8.225 ± 1.420** | -9.026 ± 3.624 | -10.409 ± 2.048 | 68% |
| `every:60` | 100.0 | 91.8 | -6.211 ± 0.499 | -11.659 ± 0.999 | -8.667 ± 2.596 | -11.525 ± 4.405 | -19.134 ± 2.100 | **-6.543 ± 0.500** | -7.672 ± 1.190 | -8.626 ± 2.839 | -9.697 ± 1.962 | 94% |
| `every:300` | 21.0 | 19.8 | -6.213 ± 0.499 | -8.731 ± 0.738 | -9.409 ± 3.410 | -13.813 ± 3.408 | -17.163 ± 4.509 | -9.438 ± 4.157 | **-7.819 ± 1.162** | -7.951 ± 1.788 | -9.508 ± 2.006 | 36% |
| `every:600` | 11.0 | 10.7 | -6.214 ± 0.498 | -8.261 ± 0.676 | -9.674 ± 3.951 | -12.188 ± 4.744 | -17.191 ± 4.523 | -8.772 ± 3.023 | **-8.085 ± 1.947** | -9.592 ± 3.669 | -9.922 ± 2.161 | 9% |
| `every:1200` | 6.0 | 6.1 | -6.238 ± 0.494 | -7.693 ± 0.636 | **-8.009 ± 3.103** | -10.600 ± 6.121 | -16.517 ± 4.079 | -10.103 ± 6.260 | -8.689 ± 2.157 | -10.480 ± 6.170 | -9.059 ± 1.158 | -22% |
| `events` | 15.8 | 14.8 | -6.213 ± 0.499 | -8.629 ± 0.687 | -8.679 ± 2.171 | -10.204 ± 3.169 | -17.244 ± 4.545 | -9.682 ± 4.341 | **-7.795 ± 1.052** | -7.909 ± 1.167 | -9.476 ± 2.243 | 35% |

## Training data: 100% of the real training cases (~380 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | GBM threshold | LSM-GBM | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 590.9 | 550.7 | -6.210 ± 0.499 | -12.408 ± 0.946 | -7.485 ± 0.958 | -15.170 ± 2.948 | -20.008 ± 1.239 | **-6.562 ± 0.451** | -6.584 ± 0.614 | -9.744 ± 3.002 | -8.845 ± 0.841 | 94% |
| `every:60` | 100.0 | 91.8 | -6.211 ± 0.499 | -11.659 ± 0.999 | -9.188 ± 4.166 | -14.800 ± 3.389 | -20.022 ± 1.255 | -7.207 ± 1.129 | **-6.594 ± 0.573** | -7.695 ± 1.372 | -8.458 ± 1.205 | 93% |
| `every:300` | 21.0 | 19.8 | -6.213 ± 0.499 | -8.731 ± 0.738 | -9.724 ± 3.234 | -12.017 ± 4.565 | -15.586 ± 6.220 | -8.699 ± 2.150 | **-6.691 ± 0.503** | -8.631 ± 2.295 | -8.107 ± 0.501 | 81% |
| `every:600` | 11.0 | 10.7 | -6.214 ± 0.498 | -8.261 ± 0.676 | -8.339 ± 2.667 | -12.071 ± 4.649 | -14.867 ± 6.207 | -10.423 ± 6.339 | **-6.600 ± 0.453** | -10.008 ± 6.381 | -7.771 ± 0.289 | 81% |
| `every:1200` | 6.0 | 6.1 | -6.238 ± 0.494 | -7.693 ± 0.636 | -6.856 ± 0.861 | -7.983 ± 0.925 | -13.238 ± 4.990 | -9.922 ± 6.441 | **-6.684 ± 0.419** | -7.126 ± 1.124 | -7.899 ± 0.480 | 69% |
| `events` | 15.8 | 14.8 | -6.213 ± 0.499 | -8.629 ± 0.687 | **-6.925 ± 0.711** | -14.163 ± 3.984 | -15.407 ± 6.657 | -10.167 ± 4.913 | -7.112 ± 0.625 | -8.940 ± 2.932 | -7.799 ± 0.542 | 71% |

Learners: see `presbench/learning.py`. `1/p` is the mean inverse logging propensity of the logged decision (how thin the data per decision is). The oracle of the finest grid is -6.210.
