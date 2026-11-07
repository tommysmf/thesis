"""Several actions per case (step 4 of docs/STREAM_GENERATOR.md): an online simulator and an offline log generator.

With several actions the full answer key (every possible sequence) is far too large, so:
  * MultiActionEnv  is a simulator: it steps through the decision grid, applies each action's response to the
                    stream, RE-RUNS the event rules on the changed stream, and returns the KPI at the end. Any policy
                    can be evaluated by rolling it out on the test cases (evaluate()).
  * generate_log    rolls out a stochastic BEHAVIOUR policy on the train/test cases and writes an observed log
                    (events, sensor stream as it really evolved, decisions with exact per-step propensities,
                    outcomes) plus the truth (hidden factor, expected KPI). The propensities make off-policy
                    evaluation possible (offpolicy_value(): trajectory-wise importance sampling).

Actions (Action): a name, a ResponseModel, whether it ends the case (terminal, e.g. Truncate = stop), how often it
may be used, and an optional fixed cost. Responses of several actions add up (each starts at its own time);
a terminal action ends the stream. If no terminal action is taken, the case ends at the last grid point.

The adapter is a ComposedAdapter with actions() and, for logging, behaviour(params) -> StepPolicy. Its
StreamOutcome.value(case, cf, hidden) receives the final Counterfactual: cf.actions lists (t, name) of all
actions, cf.t_end is the end of the case (None if it ran to the end of the data), cf.t_a the last action time.
A single-decision ComposedAdapter works too: its default action is its response (terminal if it truncates).
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

from .case import Counterfactual
from .response import ResponseModel
from ..generator import split_cases, draw_case
from ..grid import Grid

WAIT = "wait"


@dataclass
class Action:
    name: str
    response: ResponseModel
    terminal: bool = False
    max_uses: int = 1
    cost: float = 0.0             # subtracted from the KPI per use (on top of what the outcome model charges)


def default_actions(adapter):
    """A single-decision ComposedAdapter as one action: its response, terminal if it truncates the stream."""
    return [Action(adapter.intervention_activity, adapter.response, terminal=adapter.response.truncates)]


def actions_of(adapter):
    fn = getattr(adapter, "actions", None)
    return fn() if callable(fn) else default_actions(adapter)


def apply_actions(case, taken, actions, t_close):
    """Counterfactual after the actions taken: [(t, name), ...] in time order."""
    by_name = {a.name: a for a in actions}
    deltas, t_end = {}, None
    for t, name in taken:
        a = by_name[name]
        if a.terminal:
            t_end = t
            break
        for ch, d in a.response.deltas(case, t).items():
            deltas[ch] = deltas.get(ch, 0.0) + d
    t_last = taken[-1][0] if taken else None
    return Counterfactual(case, t_a=t_last if t_last is not None else t_close, t_end=t_end, deltas=deltas,
                          actions=list(taken))


class StepPolicy:
    """A stochastic per-step policy: probs(obs) -> {action name or 'wait': probability}, over obs['available']
    plus 'wait'. Used as the behaviour policy of a log; must use only what obs contains."""

    def probs(self, obs):
        raise NotImplementedError


class RandomTiming(StepPolicy):
    """Default behaviour: at each step, each available action with probability 1 / (k * points left), k = number
    of available actions. For one action this makes its timing uniform over the remaining grid points (the
    step-wise version of delta = 0, a randomized log)."""

    def probs(self, obs):
        avail = obs["available"]
        if not avail:
            return {WAIT: 1.0}
        each = 1.0 / (len(avail) * obs["points_left"])
        p = {a: each for a in avail}
        p[WAIT] = 1.0 - each * len(avail)
        if p[WAIT] <= 1e-12:
            p.pop(WAIT)
        return p


class MultiActionEnv:
    """Step through a case on the decision grid; act with any available action, or wait.

        env = MultiActionEnv(adapter, cases, settings, split="test")
        obs = env.reset()
        while True:
            obs, reward, done, info = env.step("wait" or an action name)
            if done: break

    obs: t, t_since_open, the value of every channel now (on the CURRENT, possibly changed, stream), the readings
    since the previous step (history), the events since the previous step (events, from the window rules re-run
    on the current stream), actions taken so far, available actions, last_point. reward (at the end) = KPI +
    noise; info: expected_y, actions."""

    def __init__(self, adapter, cases, settings, split="test", seed=None, grid=None):
        splits = split_cases(cases, settings)
        self.cases = [c for c in cases if split is None or splits[c.case_id] == split]
        self.adapter, self.settings = adapter, settings
        self.actions = actions_of(adapter)
        self.so = adapter.stream_outcome(settings.params)
        self.grid = Grid(grid if grid is not None else getattr(settings, "grid", "readings"))
        self.rng = np.random.default_rng(settings.seed + 3 if seed is None else seed)

    # ---------------------------------------------------------------------------------------------------------
    def reset(self, case_index=None, draws=None):
        if case_index is None:
            case_index = int(self.rng.integers(len(self.cases)))
        self.case = c = self.cases[case_index]
        self.sc = c.info["stream"]
        self.draws = draws or draw_case(self.settings, self.rng)
        dp = c.decision_points()
        self.points = dp.t[self.grid.select(self.adapter, c, dp)]
        self.j, self.taken, self.uses = 0, [], {a.name: 0 for a in self.actions}
        self.cf = apply_actions(self.sc, [], self.actions, self.sc.t_close)
        self._detect()
        self.prev_t = -np.inf
        self.seen_events = 0
        before = self.adapter.log_rules.detect(self.sc, self.cf.view())
        self.history_events = before[before.t <= self.sc.t_open + 1e-9]
        return self._obs()

    def _detect(self):
        self.events_all = self.adapter.window_rules.detect(self.sc, self.cf.view())

    def available(self):
        return [a.name for a in self.actions if self.uses[a.name] < a.max_uses]

    def _obs(self):
        t = float(self.points[self.j])
        view = self.cf.view()
        obs = dict(case_id=self.case.case_id, group=self.case.group, **self.case.attributes, t=t,
                   t_since_open=t - self.sc.t_open, point=self.j, last_point=self.j == len(self.points) - 1,
                   points_left=len(self.points) - self.j,
                   available=self.available(), actions=list(self.taken))
        for name, (x, v) in view.items():
            if len(x) and x[0] <= t:
                obs[name] = float(np.interp(t, x, v))
        obs["history"] = {name: list(zip(x[(x > self.prev_t) & (x <= t)].tolist(), v[(x > self.prev_t) & (x <= t)].tolist()))
                          for name, (x, v) in view.items()}
        ev = self.events_all          # rules are causal: events up to t on the whole stream = on the stream cut at t
        ev = ev[(ev.t > self.sc.t_open + 1e-9) & (ev.t > self.prev_t + 1e-9) & (ev.t <= t + 1e-9)]
        obs["events"] = ev.activity.tolist()
        obs["event_times"] = ev.t.tolist()
        if self.j == 0:
            obs["log"] = self.history_events.to_dict("records")
        self.prev_t = t
        return obs

    def step(self, action=WAIT):
        t = float(self.points[self.j])
        if action != WAIT:
            if action not in self.available():
                raise ValueError(f"action {action!r} not available now ({self.available()})")
            self.taken.append((t, action))
            self.uses[action] += 1
            self.cf = apply_actions(self.sc, self.taken, self.actions, self.sc.t_close)
            self._detect()            # the stream changed after t: events after t may move
        ended = self.cf.t_end is not None or self.j == len(self.points) - 1
        if ended:
            return None, self._reward(), True, self._info()
        self.j += 1
        return self._obs(), 0.0, False, {}

    def expected_y(self, hidden=None):
        h = self.draws["hidden"] if hidden is None else hidden
        _, kpi = self.so.value(self.sc, self.cf, h)
        cost = sum(a.cost * self.uses[a.name] for a in self.actions)
        return float(kpi) - cost

    def _reward(self):
        return self.expected_y() + self.draws["noise"]

    def _info(self):
        m, _ = self.so.value(self.sc, self.cf, self.draws["hidden"])
        return dict(expected_y=self.expected_y(), measure=float(m), actions=list(self.taken),
                    t_end=self.cf.t_end if self.cf.t_end is not None else float(self.points[-1]))


def rollout(env, policy, case_index, draws=None, rng=None):
    """Run one case. policy: obs -> action name, or a StepPolicy (sampled with rng). Returns (steps, info)."""
    obs = env.reset(case_index, draws)
    steps = []
    while True:
        if isinstance(policy, StepPolicy):
            p = policy.probs(obs)
            names = list(p)
            a = names[int(rng.choice(len(names), p=np.array([p[n] for n in names])))]
            steps.append(dict(t=obs["t"], action=a, p=p[a], probs=dict(p), obs=obs))
        else:
            a = policy(obs)
            steps.append(dict(t=obs["t"], action=a, obs=obs))
        obs, reward, done, info = env.step(a)
        if done:
            info["reward"] = reward
            return steps, info


def evaluate(env, policy, seed=0, repeats=1):
    """Mean expected KPI of a policy over all cases of the env's split (true value, no noise)."""
    rng = np.random.default_rng(seed)
    vals = []
    for r in range(repeats):
        for i in range(len(env.cases)):
            _, info = rollout(env, policy, i, rng=rng)
            vals.append(info["expected_y"])
    return float(np.mean(vals))


# -------------------------------------------------------------------------------------------------------------
def generate_log(adapter, cases, settings, behaviour=None):
    """Roll out the behaviour policy on every real case (resamples_per_case times). Returns tables:
    observed: cases, decisions (one row per decision step: the action taken, its propensity p_action and the
    behaviour's probability p_<name> of every action incl. wait), event_log, sensor_stream;
    truth: case_truth (hidden, noise, expected y of what was done)."""
    if behaviour is None:
        fn = getattr(adapter, "behaviour", None)
        behaviour = fn(settings.params) if callable(fn) else RandomTiming()
    splits = split_cases(cases, settings)
    rng = np.random.default_rng(settings.seed + 1)
    env = MultiActionEnv(adapter, cases, settings, split=None)
    sig, out = adapter.signal_name, adapter.outcome_name
    names = [WAIT] + [a.name for a in env.actions]      # the behaviour's full step distribution is logged
    rows_c, rows_d, rows_e, rows_s, rows_t = [], [], [], [], []
    for i, c in enumerate(env.cases):
        for rep in range(settings.resamples_per_case):
            cid = f"{c.case_id}-{rep:03d}"
            draws = draw_case(settings, rng)
            steps, info = rollout(env, behaviour, i, draws=draws, rng=rng)
            base = c.t0 + pd.Timedelta(days=rep)
            for k, s in enumerate(steps):
                o = s["obs"]
                rows_d.append(dict(case_id=cid, step=k, t=s["t"], **{sig: o.get(adapter.decision_channel)},
                                   action=s["action"], p_action=s["p"], available="|".join(o["available"]),
                                   **{f"p_{n}": s["probs"].get(n, 0.0) for n in names}))
                for a, te in zip(o["events"], o["event_times"]):
                    rows_e.append(dict(case_id=cid, t=te, activity=a))
                if k == 0:
                    for e in o["log"]:
                        rows_e.append(dict(case_id=cid, t=e["t"], activity=e["activity"]))
            for t, name in info["actions"]:
                rows_e.append(dict(case_id=cid, t=t, activity=name))
            t_fin = info["t_end"] + adapter.outcome_delay
            rows_e.append(dict(case_id=cid, t=t_fin, activity=adapter.outcome_activity))
            x, v = env.cf.channel(adapter.decision_channel)
            keep = x <= info["t_end"] + 1e-9
            for xi, vi in zip(x[keep], v[keep]):
                rows_s.append(dict(case_id=cid, t=xi, **{sig: vi}))
            y = info["reward"]
            rows_c.append(dict(case_id=cid, real_case_id=c.case_id, split=splits[c.case_id], group=c.group,
                               **c.attributes, t_open=c.t_open, n_actions=len(info["actions"]),
                               **{out: info["measure"] + draws["noise"], "y": y}))
            rows_t.append(dict(case_id=cid, hidden=draws["hidden"], noise=draws["noise"],
                               expected_y=info["expected_y"], actions=info["actions"]))
    ev = pd.DataFrame(rows_e)
    ev["timestamp"] = [cases_t0(env, cid) + pd.Timedelta(seconds=float(t)) for cid, t in zip(ev.case_id, ev.t)]
    return dict(cases=pd.DataFrame(rows_c), decisions=pd.DataFrame(rows_d),
                event_log=ev.sort_values(["case_id", "t"], kind="stable").reset_index(drop=True),
                sensor_stream=pd.DataFrame(rows_s), case_truth=pd.DataFrame(rows_t))


def cases_t0(env, cid):
    real, rep = cid.rsplit("-", 1)
    c = next(x for x in env.cases if x.case_id == real)
    return c.t0 + pd.Timedelta(days=int(rep))


def write_log(tables, out_dir):
    import os
    obs, tru = os.path.join(out_dir, "observed"), os.path.join(out_dir, "truth")
    os.makedirs(obs, exist_ok=True)
    os.makedirs(tru, exist_ok=True)
    for name in ["cases", "decisions", "event_log", "sensor_stream"]:
        tables[name].to_csv(os.path.join(obs, f"{name}.csv"), index=False)
    tables["case_truth"].to_csv(os.path.join(tru, "case_truth.csv"), index=False)


def offpolicy_value(tables, target, split="test", normalised=True, return_weights=False):
    """Trajectory-wise importance sampling estimate of a DETERMINISTIC target policy's value from a log:
    target(decision row) -> action name. Weight = prod over steps of 1{target agrees} / p_action.
    normalised=False: mean of weight * y (unbiased with exact propensities, but with many steps almost every weight
    is 0 and the estimate is very noisy); normalised=True (default): sum(weight * y) / sum(weight) (self-normalised,
    consistent, far less variance). Few non-zero weights = little overlap: coarser grids help (fewer steps)."""
    d = tables["decisions"].merge(tables["cases"][["case_id", "split", "y"]], on="case_id")
    d = d[d.split == split]
    w = d.assign(agree=[target(r) == r.action for r in d.itertuples()])
    w["ratio"] = np.where(w.agree, 1.0 / w.p_action, 0.0)
    per_case = w.groupby("case_id").agg(weight=("ratio", "prod"), y=("y", "first"))
    if normalised:
        tot = per_case.weight.sum()
        est = float((per_case.weight * per_case.y).sum() / tot) if tot > 0 else float("nan")
    else:
        est = float((per_case.weight * per_case.y).mean())
    return (est, per_case.weight) if return_weights else est
