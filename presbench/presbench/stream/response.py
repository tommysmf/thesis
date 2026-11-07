"""Response models: what an action at t_a does to the future stream.

counterfactual channel(t) = real channel(t) + delta(t), with delta = 0 for t < t_a. The real noise, drift and
outside influences stay in; only the difference the action makes is modelled (docs/STREAM_GENERATOR.md).

  Truncate()                              the stream ends at t_a (stop / finish / service): no model needed
  FirstOrder(channel, gain, tau)          a step towards a new level: gain * (1 - exp(-(t - t_a) / tau))
  Impulse(channel, gain, decay)           a bump that fades: gain * exp(-(t - t_a) / decay)
  Saturating(channel, gain, tau, limit)   FirstOrder, but the channel never passes `limit` (an effect that shrinks
                                          as the stream nears a physical bound)
  Combined([...])                         several responses on different channels

`gain` may be a number or a function of the observable state at t_a (StreamCase.state_at): a STATE-DEPENDENT gain
is what makes the timing of an action matter. Each model's `describe()` is printed in reports, and `grounding`
says where it comes from: "fitted", "physics" or "chosen".
"""
import numpy as np

from .case import Counterfactual


def _gain(gain, case, t_a):
    return float(gain(case.state_at(t_a))) if callable(gain) else float(gain)


class ResponseModel:
    truncates = False
    grounding = "chosen"

    def deltas(self, case, t_a):
        """channel -> delta at that channel's real times (0 before t_a)."""
        return {}

    def apply(self, case, t_a, horizon=None):
        """The counterfactual stream after acting at t_a. horizon: optional end time of the stream."""
        t_end = t_a if self.truncates else horizon
        return Counterfactual(case, t_a=float(t_a), t_end=t_end, deltas=self.deltas(case, t_a))

    def describe(self):
        return repr(self)


class Truncate(ResponseModel):
    truncates = True
    grounding = "data"

    def __repr__(self):
        return "Truncate (the stream ends at the action)"


class _Shaped(ResponseModel):
    def __init__(self, channel, gain, grounding="chosen"):
        self.channel, self.gain, self.grounding = channel, gain, grounding

    def shape(self, s):
        raise NotImplementedError

    def deltas(self, case, t_a):
        x, v = case.channels[self.channel]
        s = np.asarray(x, dtype=float) - t_a
        d = np.where(s >= 0, _gain(self.gain, case, t_a) * self.shape(np.maximum(s, 0.0)), 0.0)
        return {self.channel: d}


class FirstOrder(_Shaped):
    def __init__(self, channel, gain, tau, grounding="chosen"):
        super().__init__(channel, gain, grounding)
        self.tau = float(tau)

    def shape(self, s):
        return 1.0 - np.exp(-s / self.tau)

    def __repr__(self):
        g = "state-dependent" if callable(self.gain) else f"{self.gain:g}"
        return f"FirstOrder({self.channel}, gain {g}, tau {self.tau:g} s, {self.grounding})"


class Impulse(_Shaped):
    def __init__(self, channel, gain, decay, grounding="chosen"):
        super().__init__(channel, gain, grounding)
        self.decay = float(decay)

    def shape(self, s):
        return np.exp(-s / self.decay)

    def __repr__(self):
        g = "state-dependent" if callable(self.gain) else f"{self.gain:g}"
        return f"Impulse({self.channel}, gain {g}, decay {self.decay:g} s, {self.grounding})"


class Saturating(FirstOrder):
    def __init__(self, channel, gain, tau, limit, grounding="chosen"):
        super().__init__(channel, gain, tau, grounding)
        self.limit = float(limit)

    def deltas(self, case, t_a):
        d = super().deltas(case, t_a)[self.channel]
        v = np.asarray(case.channels[self.channel][1], dtype=float)
        if _gain(self.gain, case, t_a) >= 0:
            d = np.minimum(d, np.maximum(self.limit - v, 0.0))
        else:
            d = np.maximum(d, np.minimum(self.limit - v, 0.0))
        return {self.channel: d}

    def __repr__(self):
        return super().__repr__().replace("FirstOrder", "Saturating").replace(")", f", limit {self.limit:g})", 1)


class Combined(ResponseModel):
    def __init__(self, parts):
        self.parts = list(parts)
        self.truncates = any(p.truncates for p in self.parts)
        self.grounding = ", ".join(sorted({p.grounding for p in self.parts}))

    def deltas(self, case, t_a):
        out = {}
        for p in self.parts:
            for ch, d in p.deltas(case, t_a).items():
                out[ch] = out.get(ch, 0.0) + d
        return out

    def __repr__(self):
        return "Combined(" + "; ".join(repr(p) for p in self.parts) + ")"
