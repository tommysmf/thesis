"""ComposedAdapter: an Adapter built from the five parts of docs/STREAM_GENERATOR.md.

    class MyAdapter(ComposedAdapter):
        name, signal_name, ... = ...              # the usual Adapter attributes
        source = MySource()                       # 1. StreamSource: reads StreamCases
        decision_channel = "temp"                 #    the channel a decision point shows (the core's signal)
        log_rules = EventRules([Recorded()])      # 2. events logged BEFORE the window (the case's history)
        window_rules = EventRules([...])          #    events inside the window: grid=events decides at them
        response = Truncate()                     # 3. ResponseModel: what acting does to the future stream
        def stream_outcome(self, params): ...     # 4. StreamOutcome: the KPI of the counterfactual stream
        def policy(self, cases, params): ...      # 5. the historical policy (presbench/policies.py)

It runs on the existing single-decision core (generator.py, online.py, grids). Before the action the stream is the
real one (delta = 0 before t_a), so the events before a decision point and the logged sensor stream (which ends at
the intervention) are always real; only the outcome is computed on the counterfactual stream.
"""
import numpy as np

from ..adapter import Adapter
from ..case import RealCase
from .events import EventRules, Recorded
from .outcome import StreamOutcomeBridge
from .response import Truncate


class StreamSource:
    def load(self, path, verbose=True):
        """Return a list of StreamCase (presbench/stream/case.py)."""
        raise NotImplementedError


class ComposedAdapter(Adapter):
    source = None
    decision_channel = None
    log_rules = EventRules([Recorded()])
    window_rules = EventRules([])
    response = Truncate()
    logged_channels = None          # channels written to sensor_stream.csv besides the decision channel
                                    # (None: all of them)
    horizon = None                  # end of the counterfactual stream for non-truncating responses: a time or
                                    # a function of the StreamCase (None: the end of the real data)

    def stream_outcome(self, params):
        raise NotImplementedError

    # ---- the Adapter contract -----------------------------------------------------------------------
    def load(self, path, verbose=True):
        out = []
        for sc in self.source.load(path, verbose=verbose):
            x, v = sc.channels[self.decision_channel]
            real = sc.real().view()
            ev = self.log_rules.detect(sc, real)
            ev = ev[ev.t <= sc.t_open + 1e-9].reset_index(drop=True)
            names = [n for n in sc.channels if n != self.decision_channel] if self.logged_channels is None \
                else list(self.logged_channels)
            out.append(RealCase(case_id=sc.case_id, group=sc.group, t0=sc.t0, times=np.asarray(x, dtype=float),
                                signal=np.asarray(v, dtype=float), t_open=sc.t_open, t_close=sc.t_close,
                                attributes=dict(sc.attributes), events=ev,
                                channels={n: sc.channels[n] for n in names},
                                info=dict(sc.info, stream=sc)))
        return out

    def window_events(self, case):
        """Events inside the window, on the real stream (valid: before an action the stream is the real one)."""
        sc = case.info["stream"]
        ev = self.window_rules.detect(sc, sc.real().view())
        return ev[(ev.t > sc.t_open + 1e-9) & (ev.t <= sc.t_close + 1e-9)].reset_index(drop=True)

    def outcome(self, params):
        return StreamOutcomeBridge(self.stream_outcome(params), self.response, self.horizon)

    def describe(self):
        """The composition, for reports: rules and models are fixed before any experiment."""
        so = self.stream_outcome(self.Params())
        return [f"- source: `{type(self.source).__name__}`, decision channel `{self.decision_channel}`",
                f"- events before the window: {self.log_rules.describe()}",
                f"- events inside the window: {self.window_rules.describe()}",
                f"- response: {self.response.describe()} [{self.response.grounding}]",
                f"- outcome: `{type(so).__name__}`" + (": " + ", ".join(f"{k} [{v}]" for k, v in so.grounding.items())
                                                      if so.grounding else "")]

    def realism_notes(self, cases, generated, tables):
        return ["", "Composition (presbench/stream):", ""] + self.describe()
