"""A synthetic adapter with TWO interacting actions per case, for tests and as an example of presbench/stream/multi.py.

The product of toy_stream heats up. Actions: switch on a BOOSTER once (FirstOrder, helps more when the product is
cold; it changes the future stream) and FINISH the batch (Truncate, ends the case; otherwise it ends when the
window closes). KPI = seconds inside the quality band [70, 90] C until the end - booster cost per second of booster
use - energy cost per second the batch runs. The actions interact: boosting early reaches the band sooner, which
makes finishing earlier worthwhile.

Behaviour policy (the log's decision-maker): at each step it boosts with a hazard that grows when the product is
cold, and finishes with a hazard that grows once the product has been in the band; exact step probabilities.
"""
from dataclasses import dataclass
import numpy as np

from presbench import AdapterParams
from presbench.stream import (StreamOutcome, Truncate, FirstOrder, Action, StepPolicy, WAIT)
from toy_stream import ToyStreamAdapter


@dataclass
class ToyMultiParams(AdapterParams):
    band_lo: float = 70.0
    band_hi: float = 90.0
    boost_cost: float = 0.3       # per second of booster use
    energy_cost: float = 0.4      # per second the batch runs after the window opens
    hidden_effect: float = 0.0    # shift of the band's lower edge per unit of u


class MultiBandOutcome(StreamOutcome):
    grounding = {"time in band": "chosen", "booster and energy costs": "chosen"}

    def __init__(self, p):
        self.p, self.uses_hidden = p, bool(p.hidden_effect)

    def value(self, case, cf, hidden):
        p = self.p
        end = cf.t_end if cf.t_end is not None else case.t_close
        x, v = cf.channel("temp", truncate=False)
        m = (x >= case.t_open) & (x <= end)
        dt = np.diff(np.r_[x[m], end])
        lo = p.band_lo + p.hidden_effect * hidden
        in_band = float(np.sum(dt * ((v[m] >= lo) & (v[m] <= p.band_hi))))
        t_boost = next((t for t, a in cf.actions if a == "Booster on"), None)
        boost_s = 0.0 if t_boost is None else end - t_boost
        return in_band, in_band - p.boost_cost * boost_s - p.energy_cost * (end - case.t_open)


class ToyBehaviour(StepPolicy):
    def probs(self, obs):
        p = {WAIT: 1.0}
        if "Booster on" in obs["available"]:
            p["Booster on"] = 0.03 / (1 + np.exp((obs["temp"] - 55.0) / 5.0))
        if "Finish" in obs["available"]:
            p["Finish"] = 0.002 + 0.03 / (1 + np.exp(-(obs["temp"] - 78.0) / 3.0))
        p[WAIT] = 1.0 - sum(v for k, v in p.items() if k != WAIT)
        return p


class ToyMultiAdapter(ToyStreamAdapter):
    name = "toy_multi"
    outcome_name = "seconds_in_band"
    Params = ToyMultiParams
    scenarios = {"realistic": dict(noise_sd=3.0), "hidden": dict(noise_sd=3.0, hidden_effect=3.0)}

    def actions(self):
        return [Action("Booster on", self.response, terminal=False),
                Action("Finish", Truncate(), terminal=True)]

    def stream_outcome(self, params):
        return MultiBandOutcome(params)

    def behaviour(self, params):
        return ToyBehaviour()


ADAPTER = ToyMultiAdapter()
