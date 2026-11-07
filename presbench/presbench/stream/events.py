"""Event rules: derive an event log from sensor channels, causally and with rules fixed in advance.

Every rule reads `channels` (name -> (times, values), possibly a counterfactual or truncated stream) and returns a
DataFrame with columns activity, t. CAUSAL: an event at time t uses only readings up to t; a rule that needs to
confirm something (min_dwell) reports the event at the moment it is confirmed, not when it started. Therefore cutting
the stream at any time never changes the events before that time (tests/test_stream.py checks this). A rule
whose channel is missing in a case (e.g. a sensor that was not installed) gives no events.

  Threshold(channel, level)     the channel reaches a level (direction, hysteresis, min_dwell, re-arming)
  PhaseMachine(channel, phases) ordered phases entered when the channel passes each phase's level
  ChangePoint(channel)          online two-sided CUSUM on the reading-to-reading changes: a data-driven phase
                                boundary (a strong, non-strawman abstraction)
  Periodic(every)               a check / sample every `every` s from an anchor time
  Recorded(activities)          real recorded events of the case (if the data has any)
  EventRules([...])             several rules together
"""
import numpy as np
import pandas as pd

COLS = ["activity", "t"]


def _frame(rows):
    return pd.DataFrame(rows, columns=COLS) if rows else pd.DataFrame(columns=COLS)


class EventRule:
    def detect(self, case, channels):
        raise NotImplementedError

    def describe(self):
        return repr(self)


class Threshold(EventRule):
    """`name` (default '<channel> reached <level>') when the channel reaches `level` in `direction` (+1 rising,
    -1 falling) and stays there for `min_dwell` s (reported when confirmed). With rearm, the rule fires again after
    the channel has gone back past level - direction * hysteresis."""

    def __init__(self, channel, level, direction=1, hysteresis=0.0, min_dwell=0.0, rearm=False, name=None):
        self.channel, self.level, self.direction = channel, float(level), int(direction)
        self.hysteresis, self.min_dwell, self.rearm = float(hysteresis), float(min_dwell), rearm
        self.name = name or f"{channel} reached {level:g}"

    def detect(self, case, channels):
        if self.channel not in channels:
            return _frame([])
        x, v = channels[self.channel]
        d = self.direction
        rows, armed, since = [], True, None
        for xi, vi in zip(x, v):
            if armed:
                if d * vi >= d * self.level:
                    since = xi if since is None else since
                    if xi - since >= self.min_dwell - 1e-9:
                        rows.append(dict(activity=self.name, t=float(xi)))
                        armed, since = False, None
                        if not self.rearm:
                            break
                else:
                    since = None
            elif d * vi < d * (self.level - d * self.hysteresis):
                armed = True
        return _frame(rows)

    def __repr__(self):
        return (f"Threshold({self.channel} {'>=' if self.direction > 0 else '<='} {self.level:g}, "
                f"dwell {self.min_dwell:g} s{', rearm' if self.rearm else ''})")


class PhaseMachine(EventRule):
    """Ordered phases: phases = [(phase name, level), ...]; the machine enters the next phase at the first reading
    where the channel has passed that phase's level (in `direction`). Emits 'enter <phase>'."""

    def __init__(self, channel, phases, direction=1):
        self.channel, self.phases, self.direction = channel, list(phases), int(direction)

    def detect(self, case, channels):
        if self.channel not in channels:
            return _frame([])
        x, v = channels[self.channel]
        rows, i = [], 0
        for xi, vi in zip(x, v):
            while i < len(self.phases) and self.direction * vi >= self.direction * self.phases[i][1]:
                rows.append(dict(activity=f"enter {self.phases[i][0]}", t=float(xi)))
                i += 1
            if i == len(self.phases):
                break
        return _frame(rows)

    def __repr__(self):
        return f"PhaseMachine({self.channel}: " + " -> ".join(f"{n}@{lv:g}" for n, lv in self.phases) + ")"


class ChangePoint(EventRule):
    """Online two-sided CUSUM on the changes between readings (i.e. on the slope). The noise scale is the median
    absolute change over the first `warmup` readings since the last change point; an alarm is raised when a CUSUM
    exceeds h (in noise units) with allowance k. After an alarm the statistic restarts. Emits '<name>' at the
    alarm reading, so it is causal by construction."""

    def __init__(self, channel, h=8.0, k=0.5, warmup=10, t_from=None, name=None):
        self.channel, self.h, self.k, self.warmup, self.t_from = channel, h, k, int(warmup), t_from
        self.name = name or f"{channel} changed course"

    def detect(self, case, channels):
        if self.channel not in channels:
            return _frame([])
        x, v = channels[self.channel]
        x, v = np.asarray(x, float), np.asarray(v, float)
        start = case.t_open if self.t_from == "t_open" else (self.t_from or -np.inf)
        keep = x >= start
        x, v = x[keep], v[keep]
        dv = np.diff(v) / np.maximum(np.diff(x), 1e-9)
        rows, i0 = [], 0
        while i0 + self.warmup < len(dv):
            ref = dv[i0:i0 + self.warmup]
            mu, scale = np.median(ref), 1.4826 * np.median(np.abs(ref - np.median(ref))) + 1e-9
            hi = lo = 0.0
            fired = None
            for i in range(i0 + self.warmup, len(dv)):
                z = (dv[i] - mu) / scale
                hi, lo = max(0.0, hi + z - self.k), max(0.0, lo - z - self.k)
                if hi > self.h or lo > self.h:
                    fired = i
                    break
            if fired is None:
                break
            rows.append(dict(activity=self.name, t=float(x[fired + 1])))
            i0 = fired + 1
        return _frame(rows)

    def __repr__(self):
        return f"ChangePoint({self.channel}, CUSUM h={self.h:g}, k={self.k:g}, warmup={self.warmup})"


class Periodic(EventRule):
    """'<name>' every `every` s, from `anchor` ('t_open' or a time in s), up to the last reading."""

    def __init__(self, every, anchor="t_open", channel=None, name="Check"):
        self.every, self.anchor, self.channel, self.name = float(every), anchor, channel, name

    def detect(self, case, channels):
        start = case.t_open if self.anchor == "t_open" else float(self.anchor)
        ch = self.channel or next(iter(channels))
        x = channels[ch][0]
        if not len(x):
            return _frame([])
        ts = np.arange(start, float(x[-1]) + 1e-9, self.every)
        return _frame([dict(activity=self.name, t=float(t)) for t in ts])

    def __repr__(self):
        return f"Periodic(every {self.every:g} s from {self.anchor})"


class Recorded(EventRule):
    """The case's real recorded events (optionally only some activities), up to the last reading of the stream."""

    def __init__(self, activities=None):
        self.activities = activities

    def detect(self, case, channels):
        ev = case.recorded_events
        if self.activities is not None:
            ev = ev[ev.activity.isin(self.activities)]
        return ev[COLS].reset_index(drop=True)

    def __repr__(self):
        return f"Recorded({self.activities or 'all'})"


class EventRules(EventRule):
    def __init__(self, rules=()):
        self.rules = list(rules)

    def detect(self, case, channels):
        frames = [r.detect(case, channels) for r in self.rules]
        frames = [f for f in frames if len(f)]
        if not frames:
            return _frame([])
        return pd.concat(frames, ignore_index=True).sort_values("t", kind="stable").reset_index(drop=True)

    def describe(self):
        return "; ".join(r.describe() for r in self.rules) or "none"

    def __repr__(self):
        return f"EventRules({self.rules})"
