"""Decision grids: at which of a case's decision points a decision may be taken.

The finest grid is every real sensor reading in the window (what RealCase.decision_points() returns). A coarser
grid keeps a subset of those points, so every grid is scored against the same answer key. Grids are given as
text, so they can be set from the command line (--set grid=every:10):

  readings          every reading in the window (default; the core's original behaviour)
  every:K           the first reading at or after t_open + j*K s, for j = 0, 1, 2, ... (a fixed schedule)
  levels:a,b,...    the first reading at which the decision signal reaches each level, in the adapter's
                    signal_direction (a derived threshold event, e.g. "ir_head reached 70")
  events            the first reading at or after each real event inside the window, from the adapter's optional
                    window_events(case) (a DataFrame with columns activity, t)
  A+B               union of grids, e.g. "levels:60,70+every:30"

Every grid also contains the first and the last decision point: the window opening is itself an event, and the
last point is where the intervention is forced. All grids are causal: whether a reading is on the grid depends
only on the signal up to that reading (and on event times that have already happened).

Grids that come from events (levels, events) also say which events they derived; the generator writes those
events to the observed event log, up to the intervention.
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

KINDS = ("readings", "every", "levels", "events")


@dataclass(frozen=True)
class GridPart:
    kind: str
    value: tuple = ()


class Grid:
    def __init__(self, spec="readings"):
        self.spec = str(spec).strip() or "readings"
        self.parts = [self._parse(p) for p in self.spec.split("+")]

    @staticmethod
    def _parse(text):
        kind, _, arg = text.strip().partition(":")
        kind = kind.strip().lower()
        if kind not in KINDS:
            raise ValueError(f"unknown grid '{text}'; use one of {KINDS} (see presbench/grid.py)")
        if kind == "every":
            k = float(arg)
            if not k > 0:
                raise ValueError(f"grid every:K needs K > 0 seconds, got '{text}'")
            return GridPart(kind, (k,))
        if kind == "levels":
            levels = tuple(float(v) for v in arg.split(",") if v.strip())
            if not levels:
                raise ValueError(f"grid levels needs at least one level, e.g. levels:60,70; got '{text}'")
            return GridPart(kind, levels)
        if arg:
            raise ValueError(f"grid '{kind}' takes no argument, got '{text}'")
        return GridPart(kind)

    @property
    def is_finest(self):
        return any(p.kind == "readings" for p in self.parts)

    def __repr__(self):
        return f"Grid('{self.spec}')"

    # ---------------------------------------------------------------------------------------------------------
    def events(self, adapter, case, dp):
        """Derived and window events of this grid: DataFrame with activity, t (event time), point (the decision
        point it maps to: the first reading at or after the event). Sorted by t."""
        rows = []
        for p in self.parts:
            if p.kind == "levels":
                d = getattr(adapter, "signal_direction", 1)
                s = d * np.asarray(dp.signal, dtype=float)
                for level in p.value:
                    hit = np.nonzero(s >= d * level)[0]
                    if len(hit):
                        k = int(hit[0])
                        rows.append(dict(activity=f"{adapter.signal_name} reached {level:g}", t=float(dp.t[k]), point=k))
            elif p.kind == "events":
                ev = window_events(adapter, case)
                for _, e in ev.iterrows():
                    k = int(np.searchsorted(dp.t, float(e.t), side="left"))
                    if k < len(dp):
                        rows.append(dict(activity=str(e.activity), t=float(e.t), point=k))
        out = pd.DataFrame(rows, columns=["activity", "t", "point"])
        return out.drop_duplicates(["activity", "t"]).sort_values(["t", "activity"]).reset_index(drop=True)

    def select(self, adapter, case, dp):
        """Sorted indices (into dp) of the decision points on this grid; always includes the first and last."""
        n = len(dp)
        if self.is_finest:
            return np.arange(n)
        keep = {0, n - 1}
        for p in self.parts:
            if p.kind == "every":
                slot = np.floor(np.asarray(dp.t_rel, dtype=float) / p.value[0] + 1e-9).astype(int)
                keep.update(np.nonzero(np.r_[True, np.diff(slot) > 0])[0].tolist())
        keep.update(self.events(adapter, case, dp).point.astype(int).tolist())
        return np.array(sorted(keep), dtype=int)


def window_events(adapter, case):
    """Real events inside the window, from the adapter's optional window_events(case); empty if it has none."""
    fn = getattr(adapter, "window_events", None)
    ev = fn(case) if fn else None
    if ev is None or len(ev) == 0:
        return pd.DataFrame(columns=["activity", "t"])
    return ev[["activity", "t"]]


def subset(dp, idx):
    """DecisionPoints restricted to positions idx (t_rel stays relative to t_open)."""
    from .case import DecisionPoints
    return DecisionPoints(idx=dp.idx[idx], t=dp.t[idx], t_rel=dp.t_rel[idx], signal=dp.signal[idx])
