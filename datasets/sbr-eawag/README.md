# Eawag SBR wastewater data

Schneider, M. Y. et al. (2019). *Data for: Beyond signal quality: the value of unmaintained pH, dissolved oxygen, and oxidation-reduction potential sensors for remote performance monitoring of on-site sequencing batch reactors.* [Zenodo 3248962](https://zenodo.org/records/3248962), CC0. Paper: Water Research (2019), doi:10.1016/j.watres.2019.06.007.

113 cycles of a small sequencing batch reactor. pH (5 sensors), dissolved oxygen (3) and redox (3) are read every 10 s, with the PLC step (idle, filling, anoxic mixing, aeration, mixing, settling, decanting). Each cycle has lab influent and effluent measurements (including ammonium).

Download into `raw/` (gitignored):

```bash
mkdir -p raw && cd raw
curl -L -o data_for_bsq.zip https://zenodo.org/api/records/3248962/files/data_for_bsq.zip/content
python -c "import zipfile; zipfile.ZipFile('data_for_bsq.zip').extractall('.')"
```

The adapter is `presbench/adapters/sbr_aeration` (decision: when to end aeration). Its `--data` folder is `raw/data_for_BSQ`. `screen_features_2026-11-07.csv` holds the screening features per cycle: the hindsight pH valley, the DO ramp, and effluent ammonium.
