"""Adapter for the Eawag sequencing batch reactor data (Zenodo 3248962, CC0): WHEN TO END AERATION.

A small wastewater SBR runs cycles of filling, anoxic mixing, AERATION, mixing, settling and decanting. During
aeration, bacteria oxidise ammonium; aeration costs energy. The real plant aerated for a FIXED 113.5 min in every
cycle. Ending earlier saves energy but leaves ammonium in the effluent if nitrification was not finished.
Built from the five parts of presbench/stream (docs/STREAM_GENERATOR.md):

  1. source    113 real cycles, sensors every 10 s: pH (pH01, the decision channel), dissolved oxygen (do01; missing
               in a few cycles) and redox potential (orp01). Recorded events: the real PLC step changes before
               aeration. Window: from 15 min after aeration starts until its real end.
  2. events    before the window: the recorded step changes. Inside the window (grid=events): an operator check
               every 10 min, a change point of the pH course (online CUSUM), DO above 2 mg/L for 2 min.
  3. response  Truncate: ending aeration ends the aeration stream. No model of the stream is needed.
  4. outcome   effluent ammonium NH4(t_s) = NH4_obs + r * max(0, min(t_valley, t_end) - t_s), where
                 NH4_obs   the REAL effluent ammonium of the cycle (lab, after the real 113.5 min),
                 t_valley  the REAL pH "ammonium valley" of the cycle (end of nitrification), found in HINDSIGHT on
                           the full pH trace (hidden from methods); cycles without a valley were still nitrifying at
                           the end (their real NH4_obs is much higher: median 4.7 vs 0.2 mg/L, p = 1e-9),
                 r         the nitrification rate (CHOSEN: 0.2 mg N/L/min; not identifiable from these data, so swept).
               KPI = -(energy_price * aeration minutes + limit_penalty * max(0, NH4 - limit) + nh4_price * NH4).
  5. policy    two observable controller types (by cycle number): a TIMER (the real 113.5 min, or one of 60/80/100
               min) and a pH VALLEY CONTROLLER (stop once pH has risen a set amount above its running minimum) --
               the soft sensor of the source paper. The real plant only used the full timer; the other settings
               are chosen to give the log variation (and confounding: the controller reads the same pH as methods).
"""
from dataclasses import dataclass
import os
import numpy as np
import pandas as pd

from presbench import AdapterParams
from presbench.policies import HistoricalPolicy, point_distribution
from presbench.stream import (StreamCase, StreamSource, StreamOutcome, ComposedAdapter, EventRules, Recorded,
                              Threshold, ChangePoint, Periodic, Truncate)
from adapters.sbr_aeration.load_sbr import load as load_raw

STEP_NAMES = {1: "Idle", 2: "Filling", 3: "Anoxic mixing", 4: "Aeration started", 5: "Post-mixing", 6: "Settling",
              7: "Decanting"}
MIN_AERATION = 15 * 60.0          # s of aeration before ending it is allowed (window opens)
MIN_READINGS = 300                # pH readings during aeration needed to keep a cycle
TIMER_MIN = [60.0, 80.0, 100.0]   # chosen timer settings (min of aeration); plus the real full aeration
VALLEY_RISE = [0.02, 0.03, 0.05]  # chosen valley-controller settings (pH rise above the running minimum)


def find_valley(t, ph, t_aer0):
    """Hindsight 'ammonium valley': the minimum of the 5-min median-smoothed pH at least 10 min into aeration,
    counted as a valley if pH rises by > 0.03 after it and it is more than 5 min before the end. Uses the WHOLE
    trace (future readings), so it is truth, never an observable. Returns the valley time or None."""
    s = pd.Series(ph).rolling(31, center=True, min_periods=5).median().to_numpy()
    m = (t - t_aer0) >= 600
    if np.isfinite(s[m]).sum() < 50:
        return None
    i = int(np.nanargmin(np.where(m, s, np.nan)))
    rise = np.nanmax(s[i:]) - s[i]
    return float(t[i]) if rise > 0.03 and t[i] < t[-1] - 300 else None


class SBRSource(StreamSource):
    def load(self, path, verbose=True):
        cycles, ref = load_raw(path)
        out, dropped = [], {}

        def drop(why):
            dropped[why] = dropped.get(why, 0) + 1

        for name, d in cycles.items():
            r = ref.loc[name] if name in ref.index else None
            if r is None or not np.isfinite(r["NH4 eff"]):
                drop("no effluent ammonium")
                continue
            aer = d[(d.step == 4) & d.pH01.notna()]
            if len(aer) < MIN_READINGS:
                drop("too few pH readings during aeration")
                continue
            t_aer0, t_end = float(aer.t.iloc[0]), float(aer.t.iloc[-1])
            upto = d[d.t <= t_end]
            channels = {}
            for ch in ("pH01", "do01", "orp01"):
                if ch in upto and upto[ch].notna().sum() > MIN_READINGS:
                    ok = upto[ch].notna()
                    channels[ch] = (upto.t[ok].to_numpy(float), upto[ch][ok].to_numpy(float))
            steps = d.loc[np.r_[True, np.diff(d.step.to_numpy()) != 0] & (d.step <= 4).to_numpy(), ["step", "t"]]
            ev = pd.DataFrame({"activity": [STEP_NAMES[int(s)] for s in steps.step], "t": steps.t.to_numpy(float)})
            stamp = pd.to_datetime(name[:13], format="%Y%m%d_%H%M").tz_localize("Europe/Zurich")
            number = int(name.split("_")[-1].split(".")[0])
            x, v = channels["pH01"]
            t_open = t_aer0 + MIN_AERATION
            valley = find_valley(aer.t.to_numpy(float), aer.pH01.to_numpy(float), t_aer0)
            out.append(StreamCase(
                case_id=str(number), group=stamp.strftime("%Y-%m"), t0=stamp, channels=channels,
                window=(t_open, t_end), recorded_events=ev,
                attributes=dict(hour=stamp.hour, ph_at_open=float(np.interp(t_open, x, v)),
                                ph_drop=float(np.interp(t_aer0, x, v) - np.interp(t_open, x, v)),
                                has_do=int("do01" in channels)),
                info=dict(cycle=name, t_aer0=t_aer0, t_valley=valley, nh4_obs=float(r["NH4 eff"]),
                          nh4_below_dl=bool(r["NH4 eff <DL"]), nh4_inf=float(r["NH4 inf"]),
                          real_aeration_min=(t_end - t_aer0) / 60)))
        if verbose:
            print(f"loaded {len(out)} usable cycles of {len(cycles)}; dropped: {dropped}")
        return out


@dataclass
class SBRParams(AdapterParams):
    rate: float = 0.2             # mg NH4-N/L per min of aeration while nitrifying (CHOSEN; swept)
    energy_price: float = 0.02    # KPI points per min of aeration (blower power is constant: cost ~ time)
    limit: float = 2.0            # mg NH4-N/L effluent target (a typical discharge limit; chosen)
    limit_penalty: float = 1.0    # KPI points per mg/L above the limit
    nh4_price: float = 0.1        # KPI points per mg/L of effluent ammonium
    hidden_effect: float = 0.0    # the nitrification rate is multiplied by exp(hidden_effect * u) (0 = off)


class AmmoniumOutcome(StreamOutcome):
    grounding = {"observed effluent NH4": "real (lab, per cycle)",
                 "end of nitrification (pH valley)": "real per cycle, found in hindsight",
                 "nitrification rate": "chosen (0.2 mg/L/min; swept)",
                 "energy, limit, prices": "chosen"}

    def __init__(self, p):
        self.p, self.uses_hidden = p, bool(p.hidden_effect)

    def _parts(self, case, hidden):
        i = case.info
        t_done = i["t_valley"] if i["t_valley"] is not None else case.t_close
        return i["nh4_obs"], t_done, self.p.rate * np.exp(self.p.hidden_effect * hidden)

    def values(self, case, t_as, cfs, hidden):
        p = self.p
        nh4_obs, t_done, rate = self._parts(case, hidden)
        t_as = np.asarray(t_as, dtype=float)
        nh4 = nh4_obs + rate * np.maximum(0.0, t_done - t_as) / 60
        minutes = (t_as - case.info["t_aer0"]) / 60
        kpi = -(p.energy_price * minutes + p.limit_penalty * np.maximum(0.0, nh4 - p.limit) + p.nh4_price * nh4)
        return nh4, kpi

    def value(self, case, cf, hidden):
        m, k = self.values(case, np.array([cf.t_a]), [cf], hidden)
        return float(m[0]), float(k[0])

    def truth_info(self, case, hidden):
        i = case.info
        return {"t_valley_min": (i["t_valley"] - i["t_aer0"]) / 60 if i["t_valley"] is not None else np.nan,
                "nh4_observed": i["nh4_obs"]}


class SBRPolicy(HistoricalPolicy):
    """Per cycle (observable: its number) a timer or a pH valley controller, setting drawn uniformly from a pool.
    Both rules are deterministic given the setting and the pH readings, so the propensity is exact."""

    def __init__(self, kinds, t_aer0):
        self.kinds, self.t_aer0 = kinds, t_aer0

    def _point(self, case, dp, setting):
        if self.kinds[case.case_id] == "timer":
            target = self.t_aer0[case.case_id] + setting * 60
            k = np.searchsorted(dp.t, target - 1e-9)
            return int(min(k, len(dp) - 1))
        rise = np.asarray(dp.signal) - np.minimum.accumulate(np.asarray(dp.signal))
        hit = np.nonzero(rise >= setting)[0]
        return int(hit[0]) if len(hit) else len(dp) - 1

    def _pool(self, case):
        return TIMER_MIN + [1e9] if self.kinds[case.case_id] == "timer" else VALLEY_RISE

    def sample(self, case, dp, hidden, rng):
        setting = float(rng.choice(self._pool(case)))
        return self.kinds[case.case_id], setting, self._point(case, dp, setting)

    def distribution(self, case, dp):
        return point_distribution([self._point(case, dp, s) for s in self._pool(case)], len(dp))


class SBRAerationAdapter(ComposedAdapter):
    name = "sbr_aeration"
    signal_name = "pH01"
    signal_unit = "pH"
    signal_direction = 1                  # the controller waits for pH to rise again
    intervention_activity = "End aeration"
    outcome_activity = "Effluent sampled"
    outcome_name = "nh4_eff"
    outcome_delay = 3600.0
    Params = SBRParams
    scenarios = {"realistic": dict(noise_sd=0.3),
                 "slow-nitrification": dict(noise_sd=0.3, rate=0.1),
                 "fast-nitrification": dict(noise_sd=0.3, rate=0.3),
                 "hidden-confounding": dict(noise_sd=0.3, hidden_effect=0.5)}
    sweeps = [("delta", [0.0, 0.5, 0.95]), ("rate", [0.1, 0.2, 0.3]), ("energy_price", [0.01, 0.02, 0.04])]
    model_attributes = ["hour", "ph_at_open", "ph_drop"]
    naive_contrast = ((0.0, 30 * 60.0), (60 * 60.0, 99 * 60.0))

    source = SBRSource()
    decision_channel = "pH01"
    log_rules = EventRules([Recorded()])
    window_rules = EventRules([Periodic(600.0, name="Operator check"),
                               ChangePoint("pH01", h=10.0, t_from="t_open", name="pH course changed"),
                               Threshold("do01", 2.0, min_dwell=120.0, name="DO above 2 mg/L")])
    response = Truncate()

    def stream_outcome(self, params):
        return AmmoniumOutcome(params)

    def policy(self, cases, params):
        kinds = {c.case_id: ("timer" if int(c.case_id) % 2 else "valley") for c in cases}
        return SBRPolicy(kinds, {c.case_id: c.info["t_aer0"] for c in cases})

    def realism(self, cases, generated, tables):
        pct = lambda s: tuple(float(v) for v in np.percentile(s, [10, 50, 90]).round(2))
        c = tables["cases"].merge(tables["case_truth"][["case_id", "arm", "setting"]], on="case_id")
        full = c[(c.arm == "timer") & (c.setting > 1e8)]
        sc = {x.case_id: x for x in cases}
        return [("full-timer arm: effluent NH4 (mg/L)", pct(full.nh4_eff), pct([x.info["nh4_obs"] for x in cases])),
                ("aeration length, all arms (min)",
                 pct([(r.t_start - sc[r.real_case_id].info["t_aer0"]) / 60 for r in c.itertuples()]),
                 pct([x.info["real_aeration_min"] for x in cases]))]

    def realism_notes(self, cases, generated, tables):
        has = [x for x in cases if x.info["t_valley"] is not None]
        lines = ["", f"Cycles with a hindsight pH valley: {len(has)} of {len(cases)}; their real effluent NH4 median "
                     f"{np.median([x.info['nh4_obs'] for x in has]):.2f} mg/L vs "
                     f"{np.median([x.info['nh4_obs'] for x in cases if x.info['t_valley'] is None]):.2f} mg/L "
                     "without a valley (the marker is supported by the real data)."]
        return lines + super().realism_notes(cases, generated, tables)


ADAPTER = SBRAerationAdapter()
