"""A synthetic ComposedAdapter whose action CHANGES the future stream (FirstOrder), for tests and as an example.

A machine heats a product; the operator can switch on a booster once. The booster raises the temperature towards
a higher level (FirstOrder, tau 20 s), and it helps more when the product is still cold (state-dependent gain).
Outcome: seconds the counterfactual temperature spends inside the quality band [70, 90] C until the window closes,
minus a cost per second of booster use. Events: the temperature reaching 60 C and a periodic check every 30 s.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

from presbench import AdapterParams
from presbench.policies import PooledPolicy
from presbench.stream import (StreamCase, StreamSource, StreamOutcome, ComposedAdapter, EventRules, Recorded,
                              Threshold, Periodic, ChangePoint, FirstOrder)

T0 = pd.Timestamp("2026-01-01", tz="UTC")


class ToySource(StreamSource):
    def load(self, path=None, verbose=True, n=30):
        rng = np.random.default_rng(7)
        cases = []
        for i in range(n):
            times = np.arange(0.0, 240.0, [1.0, 2.0, 3.0][i % 3])
            rate = rng.uniform(0.12, 0.3)
            temp = 30 + 60 * (1 - np.exp(-rate * times / 60)) + rng.normal(0, 0.4, len(times))
            power = 500 + rng.normal(0, 5, len(times))
            ev = pd.DataFrame({"activity": ["Load product", "Heater on"], "t": [0.0, 5.0]})
            cases.append(StreamCase(case_id=str(2000 + i), group=f"m{i % 3}", t0=T0,
                                    channels={"temp": (times, temp), "power": (times, power)},
                                    window=(20.0, 200.0), attributes=dict(load=float(rng.integers(1, 5))),
                                    recorded_events=ev, info=dict(rate=rate)))
        return cases


@dataclass
class ToyStreamParams(AdapterParams):
    boost_level: float = 25.0     # C the booster adds to a cold product
    band_lo: float = 70.0
    band_hi: float = 90.0
    boost_cost: float = 0.3       # band-seconds per second of booster use
    hidden_effect: float = 0.0


class BandOutcome(StreamOutcome):
    grounding = {"time in band": "chosen", "booster cost": "chosen"}

    def __init__(self, p):
        self.p, self.uses_hidden = p, bool(p.hidden_effect)

    def value(self, case, cf, hidden):
        p = self.p
        lo = p.band_lo + p.hidden_effect * hidden
        x, v = cf.channel("temp", truncate=False)
        m = (x >= case.t_open) & (x <= case.t_close)
        dt = np.diff(np.r_[x[m], case.t_close])
        in_band = float(np.sum(dt * ((v[m] >= lo) & (v[m] <= p.band_hi))))
        return in_band, in_band - p.boost_cost * (case.t_close - cf.t_a)


class ToyStreamAdapter(ComposedAdapter):
    name = "toy_stream"
    signal_name = "temp"
    signal_unit = "C"
    intervention_activity = "Booster on"
    outcome_activity = "Batch done"
    outcome_name = "seconds_in_band"
    Params = ToyStreamParams
    scenarios = {"realistic": dict(noise_sd=3.0), "hidden": dict(noise_sd=3.0, hidden_effect=3.0)}
    model_attributes = ["load"]

    source = ToySource()
    decision_channel = "temp"
    log_rules = EventRules([Recorded()])
    window_rules = EventRules([Threshold("temp", 60.0), Periodic(30.0),
                               ChangePoint("temp", t_from="t_open")])

    def __init__(self):
        # the booster helps more when the product is cold: gain shrinks to 0 at 85 C (state-dependent)
        self.response = FirstOrder("temp", gain=lambda s: max(0.0, 25.0 * (85.0 - s["temp"]) / 55.0), tau=20.0)

    def stream_outcome(self, params):
        return BandOutcome(params)

    def policy(self, cases, params):
        kinds = {c.case_id: ("threshold" if int(c.case_id) % 2 else "delay") for c in cases}
        pools = {c.case_id: ([50.0, 55.0, 60.0] if kinds[c.case_id] == "threshold" else [20.0, 60.0, 100.0])
                 for c in cases}
        return PooledPolicy(kinds, pools)


ADAPTER = ToyStreamAdapter()
