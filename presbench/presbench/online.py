"""Online mode (like SimBank's): step through a case and let a policy decide when to intervene.

    env = OnlineEnv(adapter, cases, settings, split="test")
    obs = env.reset()                     # obs["history"]: signal readings before the window opened
    while True:
        action = 1 if obs["signal"] >= 62 else 0          # your policy: 1 = intervene now, 0 = wait
        obs, reward, done, info = env.step(action)
        if done: break
    # reward = the KPI of this case; info["regret"] = how much better the best decision point was

Each decision point on the method grid (settings.grid, see presbench/grid.py; default: every signal reading in the
window) is one step; the last one intervenes automatically. On a coarser grid the environment skips the readings
in between, but obs["history"] still holds every reading up to now, so a method at a coarse grid knows as much as
one at the finest grid; only WHEN it may act differs. obs["events"] lists the grid's events at this point.
info["regret"] is measured against the best point of the finest grid, info["regret_grid"] against the best point
on the method's own grid.
"""
import numpy as np

from .generator import split_cases, draw_case
from .grid import Grid


class OnlineEnv:
    def __init__(self, adapter, cases, settings, split="test", seed=None, grid=None):
        splits = split_cases(cases, settings)
        self.cases = [c for c in cases if split is None or splits[c.case_id] == split]
        self.adapter, self.settings = adapter, settings
        self.grid = Grid(grid if grid is not None else getattr(settings, "grid", "readings"))
        self.outcome = adapter.outcome(settings.params)
        self.rng = np.random.default_rng(settings.seed + 2 if seed is None else seed)

    def reset(self, case_index=None):
        if case_index is None:
            case_index = int(self.rng.integers(len(self.cases)))
        self.case = c = self.cases[case_index]
        d = draw_case(self.settings, self.rng)
        self.dp = c.decision_points()
        self.kpi = self.outcome.expected(c, self.dp, d["hidden"])[1]
        self.noise = d["noise"]
        self.points = self.grid.select(self.adapter, c, self.dp)
        self.events = None if self.grid.is_finest else self.grid.events(self.adapter, c, self.dp)
        self.j = 0
        return self._obs()

    @property
    def k(self):
        return int(self.points[self.j])

    def _obs(self):
        c, k, dp = self.case, self.k, self.dp
        obs = dict(point=k, t=float(dp.t[k]), t_since_open=float(dp.t_rel[k]), signal=float(dp.signal[k]),
                   group=c.group, **c.attributes, last_point=self.j == len(self.points) - 1)
        seen = c.times <= dp.t[k] if not self.grid.is_finest or self.j == 0 else None
        if self.j == 0:
            before = c.times < dp.t[0]
            obs["history"] = list(zip(c.times[before].tolist(), c.signal[before].tolist()))
        elif seen is not None:                       # coarse grid: all readings since the previous step
            prev = dp.t[self.points[self.j - 1]]
            new = (c.times > prev) & seen
            obs["history"] = list(zip(c.times[new].tolist(), c.signal[new].tolist()))
        if self.events is not None:
            obs["events"] = self.events.activity[self.events.point == k].tolist()
        return obs

    def step(self, action):
        if action == 1 or self.j == len(self.points) - 1:
            k = self.k
            best_grid = float(self.kpi[self.points].max())
            reward = float(self.kpi[k] + self.noise)
            info = dict(started_at=k, t_start=float(self.dp.t[k]), expected_y=float(self.kpi[k]),
                        best_expected_y=float(self.kpi.max()), regret=float(self.kpi.max() - self.kpi[k]),
                        best_expected_y_grid=best_grid, regret_grid=float(best_grid - self.kpi[k]))
            return None, reward, True, info
        self.j += 1
        return self._obs(), 0.0, False, {}
