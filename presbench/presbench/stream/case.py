"""Stream cases: real sensor channels of one process instance, and counterfactual versions of them.

The real channels are the world WITHOUT any action (see docs/STREAM_GENERATOR.md). An action at t_a changes the
future through a ResponseModel: counterfactual channel = real channel + delta, with delta = 0 before t_a, or the
stream simply ends at t_a (Truncate).
"""
from dataclasses import dataclass, field
import numpy as np
import pandas as pd


def _integral_table(x, v):
    return np.concatenate([[0.0], np.cumsum(np.diff(x) * (v[1:] + v[:-1]) / 2)])


def _integral_at(x, v, t, cum=None):
    """Integral of the piecewise-linear signal (x, v) from x[0] to t (trapezoids), extended with the first / last
    value outside the readings. Vectorised over t."""
    cum = _integral_table(x, v) if cum is None else cum
    t = np.asarray(t, dtype=float)
    return np.interp(t, x, cum) + v[0] * np.minimum(t - x[0], 0) + v[-1] * np.maximum(t - x[-1], 0)


def _above_table(x, v, level):
    hot = np.concatenate([np.diff(x) * (v[:-1] > level), [0.0]])
    return np.concatenate([[0.0], np.cumsum(hot)])[:-1]


def _seconds_above_at(x, v, level, t, cum=None):
    """Seconds from x[0] to t with the signal above `level` (each reading holds until the next one)."""
    cum = _above_table(x, v, level) if cum is None else cum
    return np.interp(np.asarray(t, dtype=float), x, cum)


@dataclass
class StreamCase:
    case_id: str
    group: str
    t0: pd.Timestamp
    channels: dict                    # name -> (times, values): real sensor channels, each on its own times
    window: tuple                     # (t_open, t_close): where an action is possible (s since t0)
    attributes: dict = field(default_factory=dict)   # observable case attributes
    recorded_events: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=["activity", "t"]))
    info: dict = field(default_factory=dict)          # source-private (what really happened); never written out
    _memo: dict = field(default_factory=dict, repr=False, compare=False)   # cached arrays and cumulative tables

    def arrays(self, name):
        """The real channel as float arrays (cached)."""
        key = ("arr", name)
        if key not in self._memo:
            x, v = self.channels[name]
            self._memo[key] = (np.asarray(x, dtype=float), np.asarray(v, dtype=float))
        return self._memo[key]

    def table(self, kind, name, level=None):
        """Cumulative table of a REAL channel ('integral' or 'above' a level), cached per case."""
        key = (kind, name, level)
        if key not in self._memo:
            x, v = self.arrays(name)
            self._memo[key] = _integral_table(x, v) if kind == "integral" else _above_table(x, v, level)
        return self._memo[key]

    @property
    def t_open(self):
        return float(self.window[0])

    @property
    def t_close(self):
        return float(self.window[1])

    def real(self):
        """The real stream as a Counterfactual with no action (the 'factual' check: nothing changes)."""
        return Counterfactual(self, t_a=None, t_end=None, deltas={})

    def state_at(self, t):
        """Observable state at time t: every channel's value (interpolated), time since the window opened, and the
        case attributes. What a state-dependent response gain may use."""
        s = {name: float(np.interp(t, x, v)) for name, (x, v) in self.channels.items() if len(x)}
        return dict(self.attributes, **s, t=float(t), t_rel=float(t - self.t_open))


@dataclass
class Counterfactual:
    """The stream after an action at t_a (None = no action). Channels are real + delta; with t_end set the stream
    ends there (later readings do not exist). All queries take absolute times (s since t0)."""
    case: StreamCase
    t_a: float
    t_end: float
    deltas: dict                      # channel -> delta values at that channel's real times
    actions: list = field(default_factory=list)   # [(t, action name), ...] taken so far (several actions:
                                                  # presbench/stream/multi.py); empty for a single decision

    def channel(self, name, truncate=True):
        """(times, values) of a channel: real + delta, and without the readings after t_end if truncate."""
        x, v = self.case.arrays(name)
        if name in self.deltas:
            v = v + self.deltas[name]
        if truncate and self.t_end is not None:
            keep = x <= self.t_end + 1e-9
            x, v = x[keep], v[keep]
        return x, v

    def _clip(self, t):
        """Queries never look past the end of the stream: nothing happens after t_end."""
        t = np.asarray(t, dtype=float)
        return t if self.t_end is None else np.minimum(t, self.t_end)

    # Point queries and integrals use the readings on both sides of a time (interpolation), so they are taken on
    # the untruncated channel with the query time clipped to t_end: the value AT t_end is the interpolated one.
    def at(self, name, t):
        x, v = self.channel(name, truncate=False)
        return np.interp(self._clip(t), x, v)

    def integral(self, name, t_from, t_to):
        """Integral of a channel between two times (e.g. power -> energy in W*s)."""
        x, v = self.channel(name, truncate=False)
        cum = None if name in self.deltas else self.case.table("integral", name)
        return _integral_at(x, v, self._clip(t_to), cum) - _integral_at(x, v, self._clip(t_from), cum)

    def seconds_above(self, name, level, t_from, t_to):
        x, v = self.channel(name, truncate=False)
        cum = None if name in self.deltas else self.case.table("above", name, float(level))
        return (_seconds_above_at(x, v, level, self._clip(t_to), cum)
                - _seconds_above_at(x, v, level, self._clip(t_from), cum))

    def view(self):
        """name -> (times, values) of every channel up to t_end, as event rules read them."""
        return {name: self.channel(name) for name in self.case.channels}
