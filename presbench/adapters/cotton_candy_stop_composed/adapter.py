"""cotton_candy_stop, rebuilt from the five parts of presbench/stream (docs/STREAM_GENERATOR.md).

The acceptance test of the stream layer: with the default settings this adapter must give the same benchmark as
adapters/cotton_candy_stop (tests/test_stream.py compares every table). The parts:

  1. source    the real runs as read by cotton_candy_stop (head IR temperature, power, environment); the window is
               the real spinning phase
  2. events    before the window: the real recorded setup events and the real start (Recorded).
               Inside the window (only used with grid=events): the head reaching the fitted cold-penalty level
               (70 C) and the stress level (85 C), and a data-driven change point of the heating curve
  3. response  Truncate: stopping ends the spinning; the stream up to the stop is the real one
  4. outcome   StopStreamOutcome: weight = W_max (1 - exp(-t_spin/tau)) - cold_slope * max(0, T_cold - head at stop);
               KPI = weight - lam t_spin - energy_price * Wh (integral of the real power channel)
               - stress_price * seconds above T_stress (head channel)
  5. policy    the timer policy of cotton_candy_stop (spin durations of comparable real runs)
"""
import numpy as np

from presbench.stream import (StreamCase, StreamSource, StreamOutcome, ComposedAdapter, EventRules, Recorded,
                              Threshold, ChangePoint, Truncate)
from adapters.cotton_candy.adapter import TYPICAL_POWER
from adapters.cotton_candy_stop.adapter import CottonCandyStopAdapter, CottonCandyStopParams

ORIGINAL = CottonCandyStopAdapter()


class CottonCandySource(StreamSource):
    """The runs as cotton_candy_stop reads them, as stream cases: every sensor is a channel."""

    def load(self, path, verbose=True):
        out = []
        for c in ORIGINAL.load(path, verbose=verbose):
            channels = {"ir_head": (c.times, c.signal), **c.channels}
            if "power" in c.info and len(c.info["power"][0]) >= 2:
                channels["power"] = c.info["power"]
            out.append(StreamCase(case_id=c.case_id, group=c.group, t0=c.t0, channels=channels,
                                  window=(c.t_open, c.t_close), attributes=c.attributes, recorded_events=c.events,
                                  info=c.info))
        return out


class StopStreamOutcome(StreamOutcome):
    grounding = {"cold penalty (T_cold, cold_slope)": "fitted on the real runs, batch fixed effects",
                 "spin-up (W_max, tau)": "W_max matched to the real median weight; tau weakly supported",
                 "energy": "real power channel", "thermal stress": "chosen (stress_price, T_stress)"}

    def __init__(self, p):
        self.p = p
        self.uses_hidden = bool(p.hidden_effect)

    def t_cold(self, hidden):
        return self.p.T_cold + self.p.hidden_effect * hidden

    def value(self, case, cf, hidden):
        p, t = self.p, cf.t_a
        t_spin = t - case.t_open
        head = float(cf.at("ir_head", t))
        weight = p.W_max * (1 - np.exp(-t_spin / p.tau)) - p.cold_slope * max(0.0, self.t_cold(hidden) - head)
        weight = max(weight, 0.0)
        if len(case.channels.get("power", ((),))[0]) >= 2:
            energy = float(cf.integral("power", case.t_open, t)) / 3600
        else:
            energy = TYPICAL_POWER * (t - case.t_open) / 3600
        stress = float(cf.seconds_above("ir_head", p.T_stress, case.t_open, t))
        return weight, weight - p.lam * t_spin - p.energy_price * energy - p.stress_price * stress

    def truth_info(self, case, hidden):
        return {"T_cold": self.t_cold(hidden)}


class CottonCandyStopComposed(ComposedAdapter):
    name = "cotton_candy_stop_composed"
    # the same names, knobs and scenarios as the original
    signal_name, signal_unit, signal_direction = ORIGINAL.signal_name, ORIGINAL.signal_unit, ORIGINAL.signal_direction
    intervention_activity, outcome_activity = ORIGINAL.intervention_activity, ORIGINAL.outcome_activity
    outcome_name, outcome_delay = ORIGINAL.outcome_name, ORIGINAL.outcome_delay
    Params = CottonCandyStopParams
    scenarios, sweeps = ORIGINAL.scenarios, ORIGINAL.sweeps
    model_attributes, naive_contrast = ORIGINAL.model_attributes, ORIGINAL.naive_contrast

    source = CottonCandySource()
    decision_channel = "ir_head"
    logged_channels = None          # every channel besides the head is logged, as in the original
    log_rules = EventRules([Recorded()])
    window_rules = EventRules([Threshold("ir_head", 70.0, name="head warm (70 C)"),
                               Threshold("ir_head", 85.0, name="head at stress level (85 C)"),
                               ChangePoint("ir_head", t_from="t_open", name="heating curve changed")])
    response = Truncate()

    def stream_outcome(self, params):
        return StopStreamOutcome(params)

    def policy(self, cases, params):
        return ORIGINAL.policy(cases, params)

    def realism(self, cases, generated, tables):
        return ORIGINAL.realism(cases, generated, tables)

    def realism_notes(self, cases, generated, tables):
        return ORIGINAL.realism_notes(cases, generated, tables) + super().realism_notes(cases, generated, tables)


ADAPTER = CottonCandyStopComposed()
