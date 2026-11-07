# Learnability vs decision granularity: sbr_aeration

Seeds 0,1,2; scenario `realistic`; settings ['resamples_per_case=5']; 184 s. Test cases, TRUE expected KPI (higher is better). In each row the historical policy and the method decide on the same grid. Learners use only the training log (plus the known logging propensities). Best learner per row in **bold**: it is picked on the TEST results, so that column is optimistic; compare a fixed learner (e.g. FQI) across grids for a fair granularity comparison.

## Training data: 25% of the real training cases (~95 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 590.9 | 521.7 | -6.337 ± 0.661 | -12.385 ± 1.304 | -8.808 ± 3.068 | -7.905 ± 0.733 | -18.828 ± 2.663 | **-7.292 ± 0.182** | -7.676 ± 1.612 | 84% |
| `every:60` | 100.0 | 87.5 | -6.337 ± 0.661 | -11.707 ± 1.402 | -7.560 ± 0.952 | -8.700 ± 1.432 | -18.828 ± 2.663 | **-6.664 ± 0.667** | -6.979 ± 0.995 | 94% |
| `every:300` | 21.0 | 18.1 | -6.340 ± 0.660 | -8.910 ± 0.960 | -8.062 ± 1.028 | -11.779 ± 2.330 | -18.365 ± 2.359 | -8.496 ± 3.275 | **-7.332 ± 0.753** | 61% |
| `every:600` | 11.0 | 10.1 | -6.341 ± 0.659 | -8.392 ± 0.869 | **-6.904 ± 0.359** | -9.362 ± 2.554 | -18.411 ± 2.379 | -7.344 ± 1.101 | -6.990 ± 0.645 | 73% |
| `every:1200` | 6.0 | 5.8 | -6.365 ± 0.652 | -7.893 ± 0.752 | **-6.718 ± 0.615** | -7.849 ± 1.634 | -18.411 ± 2.379 | -7.337 ± 0.993 | -7.665 ± 0.915 | 77% |
| `events` | 15.8 | 14.4 | -6.340 ± 0.660 | -8.869 ± 0.795 | -7.298 ± 0.699 | -8.696 ± 1.502 | -18.541 ± 2.448 | -8.235 ± 1.724 | **-7.211 ± 0.531** | 66% |

## Training data: 100% of the real training cases (~380 logged cases)

| grid | points | 1/p | oracle | behaviour | naive delay | IPW delay | IPW threshold | DM threshold | FQI | best learner (picked on test): share of the grid's oracle gap closed |
|---|---|---|---|---|---|---|---|---|---|---|
| `readings` | 590.9 | 521.7 | -6.337 ± 0.661 | -12.385 ± 1.304 | -7.860 ± 0.985 | -14.190 ± 0.088 | -19.432 ± 1.333 | **-6.694 ± 0.584** | -6.768 ± 0.790 | 94% |
| `every:60` | 100.0 | 87.5 | -6.337 ± 0.661 | -11.707 ± 1.402 | -9.753 ± 5.784 | -15.163 ± 2.944 | -19.427 ± 1.340 | -7.155 ± 1.322 | **-6.764 ± 0.740** | 92% |
| `every:300` | 21.0 | 18.1 | -6.340 ± 0.660 | -8.910 ± 0.960 | -9.003 ± 3.421 | -14.227 ± 4.797 | -16.572 ± 5.520 | -7.451 ± 1.792 | **-6.801 ± 0.678** | 82% |
| `every:600` | 11.0 | 10.1 | -6.341 ± 0.659 | -8.392 ± 0.869 | -9.655 ± 2.780 | -11.037 ± 2.975 | -16.572 ± 5.520 | -8.160 ± 2.093 | **-6.703 ± 0.595** | 82% |
| `every:1200` | 6.0 | 5.8 | -6.365 ± 0.652 | -7.893 ± 0.752 | -7.183 ± 1.039 | -7.902 ± 1.298 | -14.414 ± 4.269 | -7.028 ± 1.150 | **-6.744 ± 0.562** | 75% |
| `events` | 15.8 | 14.4 | -6.340 ± 0.660 | -8.869 ± 0.795 | -7.298 ± 0.699 | -14.475 ± 1.326 | -16.702 ± 5.614 | -9.868 ± 6.037 | **-7.100 ± 0.750** | 70% |

Learners: see `presbench/learning.py`. `1/p` is the mean inverse logging propensity of the logged decision (how thin the data per decision is). The oracle of the finest grid is -6.337.
