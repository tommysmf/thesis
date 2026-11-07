"""Outcomes of a whole (counterfactual) stream, and the bridge to the core's Outcome interface.

A StreamOutcome scores the stream AFTER the action: value(case, cf, hidden) -> (measure, kpi), where cf is the
Counterfactual returned by the response model for an action at cf.t_a. It may read any channel (cf.at, cf.integral,
cf.seconds_above), so integrated costs (energy, time above a band) and terminal quality are both possible.

Optional: values(case, t_as, cfs, hidden) -> (measures, kpis) as arrays over all action times at once, for speed;
it must agree with value() (tests check this for the adapters that define it).

StreamOutcomeBridge turns it into a core Outcome: for every decision point t of a case it builds the
counterfactual of acting at t and scores it. Counterfactuals do not depend on the hidden factor, so they are built
once per real case and reused for every resample.
"""
import numpy as np

from ..outcomes import Outcome


class StreamOutcome:
    uses_hidden = False
    grounding = {}            # term -> "fitted" / "physics" / "chosen" (+ source), printed in reports

    def value(self, case, cf, hidden):
        raise NotImplementedError

    def truth_info(self, case, hidden):
        return {}


class StreamOutcomeBridge(Outcome):
    def __init__(self, stream_outcome, response, horizon=None):
        self.so, self.response, self.horizon = stream_outcome, response, horizon
        self.uses_hidden = stream_outcome.uses_hidden
        self._cache = {}

    def counterfactuals(self, case, dp):
        sc = case.info["stream"]
        key = (case.case_id, len(dp), float(dp.t[0]), float(dp.t[-1]))
        if key not in self._cache:
            horizon = self.horizon(sc) if callable(self.horizon) else self.horizon
            self._cache[key] = [self.response.apply(sc, float(t), horizon) for t in dp.t]
        return sc, self._cache[key]

    def expected(self, case, dp, hidden):
        sc, cfs = self.counterfactuals(case, dp)
        if hasattr(self.so, "values"):          # optional vectorised version (same results, faster)
            m, k = self.so.values(sc, np.asarray(dp.t, dtype=float), cfs, hidden)
            return np.ascontiguousarray(m, dtype=float), np.ascontiguousarray(k, dtype=float)
        out = np.array([self.so.value(sc, cf, hidden) for cf in cfs], dtype=float)
        return np.ascontiguousarray(out[:, 0]), np.ascontiguousarray(out[:, 1])

    def truth_info(self, case, hidden):
        return self.so.truth_info(case.info["stream"], hidden)
