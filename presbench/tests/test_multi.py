"""Tests for several actions per case (presbench/stream/multi.py).

    python tests/test_multi.py                                          # synthetic toy_multi
    python tests/test_multi.py ../datasets/sbr-eawag/raw/data_for_BSQ   # + single-action equivalence on SBR
"""
import os
import sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from presbench import make_settings, generate  # noqa: E402
from presbench.stream import (MultiActionEnv, apply_actions, rollout, evaluate, generate_log,  # noqa: E402
                              offpolicy_value, WAIT)
import toy_multi  # noqa: E402

SBR_DATA = sys.argv[1] if len(sys.argv) > 1 else None
A = toy_multi.ADAPTER
CASES = A.load(None)
ST = make_settings(A, resamples_per_case=2)


def test_responses_add_up_and_terminal_ends():
    sc = CASES[0].info["stream"]
    acts = A.actions()
    one = apply_actions(sc, [(60.0, "Booster on")], acts, sc.t_close)
    both = apply_actions(sc, [(60.0, "Booster on"), (120.0, "Finish")], acts, sc.t_close)
    assert one.t_end is None and both.t_end == 120.0
    x1, v1 = one.channel("temp")
    x2, v2 = both.channel("temp")
    assert x2[-1] <= 120.0 and np.allclose(v1[x1 <= 120.0], v2)
    xr, vr = sc.channels["temp"]
    assert np.allclose(v1[x1 < 60.0], vr[xr < 60.0]) and not np.allclose(v1[x1 > 80], vr[xr > 80])


def test_observations_never_depend_on_future_actions():
    env = MultiActionEnv(A, CASES, ST, split=None)
    draws = dict(hidden=0.0, u_arm=0.0, noise=0.0)
    obs_a, obs_b = [], []
    for plan, store in (({10: "Booster on"}, obs_a), ({10: "Booster on", 20: "Finish"}, obs_b)):
        obs = env.reset(0, draws)
        k = 0
        while True:
            store.append({key: obs[key] for key in ("t", "temp", "events")})
            obs, _, done, _ = env.step(plan.get(k, WAIT))
            k += 1
            if done or k > 20:
                break
    assert obs_a[:21] == obs_b[:21]


def test_observed_stream_reflects_earlier_actions():
    env = MultiActionEnv(A, CASES, ST, split=None)
    obs = env.reset(0, dict(hidden=0.0, u_arm=0.0, noise=0.0))
    real = env.sc.channels["temp"]
    obs, *_ = env.step("Booster on")
    for _ in range(30):
        obs, *_ = env.step(WAIT)
    assert obs["temp"] > np.interp(obs["t"], *real) + 1.0, "after boosting, the env shows the boosted stream"
    assert "Booster on" not in obs["available"]


def test_events_are_recomputed_after_an_action():
    env = MultiActionEnv(A, CASES, ST, split=None)
    first = {}
    for plan in ({}, {0: "Booster on"}):
        obs = env.reset(0, dict(hidden=0.0, u_arm=0.0, noise=0.0))
        k, hit = 0, None
        while True:
            if "temp reached 60" in obs["events"]:
                hit = obs["t"]
            obs, _, done, _ = env.step(plan.get(k, WAIT))
            k += 1
            if done:
                break
        first[bool(plan)] = hit
    assert first[True] is not None and (first[False] is None or first[True] < first[False])


def test_single_action_adapter_matches_the_core():
    """A single terminal action in the multi env gives exactly the core's answer key."""
    if not SBR_DATA:
        print("     (skipped: pass the SBR data folder)")
        return
    from adapters import get_adapter
    B = get_adapter("sbr_aeration")
    cases = B.load(SBR_DATA, verbose=False)[:6]
    st = make_settings(B, resamples_per_case=1)
    gen, _ = generate(B, cases, st)
    env = MultiActionEnv(B, cases, st, split=None)
    for i, g in enumerate(gen):
        for k in (0, len(g["dp"]) // 2, len(g["dp"]) - 1):
            j = {"n": 0}

            def act_at_k(obs, k=k, j=j):
                j["n"] += 1
                return "End aeration" if j["n"] - 1 == k else WAIT
            _, info = rollout(env, act_at_k, i, draws=dict(hidden=g["hidden"], u_arm=0.0, noise=0.0))
            assert np.isclose(info["expected_y"], g["kpi"][k]), (i, k)


def test_log_propensities_are_calibrated():
    """For every action, the summed behaviour probabilities match how often it was chosen (Poisson-binomial)."""
    st = make_settings(A, resamples_per_case=20)
    tabs = generate_log(A, CASES, st)
    d = tabs["decisions"]
    assert ((d.p_action > 0) & (d.p_action <= 1)).all()
    pcols = [c for c in d.columns if c.startswith("p_") and c != "p_action"]
    assert np.allclose(d[pcols].sum(axis=1), 1.0)
    assert np.allclose(d.p_action, [r[f"p_{r['action']}"] for _, r in d.iterrows()])
    for c in pcols:
        name = c[2:]
        expected, var = d[c].sum(), (d[c] * (1 - d[c])).sum()
        observed = (d.action == name).sum()
        assert abs(observed - expected) < 4 * np.sqrt(var) + 1, (name, observed, expected)
    assert (d.groupby("case_id").step.max() + 1 == d.groupby("case_id").size()).all()
    m = tabs["cases"].merge(tabs["case_truth"], on="case_id")
    assert np.allclose(m.y, m.expected_y + m.noise)


def test_offpolicy_estimate_moves_towards_the_truth():
    """Self-normalised importance sampling on a coarse grid (fewer steps = more overlap) lands closer to the
    target's true value (rollouts) than the behaviour's average does."""
    st = make_settings(A, resamples_per_case=100, grid="every:30")
    tabs = generate_log(A, CASES, st)

    def target_row(r):
        avail = r.available.split("|") if isinstance(r.available, str) and r.available else []
        if "Booster on" in avail and r.temp < 55:
            return "Booster on"
        if "Finish" in avail and r.temp >= 80:
            return "Finish"
        return WAIT

    def target_obs(o):
        if "Booster on" in o["available"] and o["temp"] < 55:
            return "Booster on"
        if "Finish" in o["available"] and o["temp"] >= 80:
            return "Finish"
        return WAIT
    est, w = offpolicy_value(tabs, target_row, split="train", return_weights=True)
    truth = evaluate(MultiActionEnv(A, CASES, st, split="train"), target_obs)
    beh = tabs["cases"][tabs["cases"].split == "train"].y.mean()
    assert (w > 0).sum() >= 10 and abs(est - truth) < 0.6 * abs(truth - beh), (est, truth, beh, (w > 0).sum())


def test_random_timing_is_uniform_for_one_action():
    from presbench.stream import RandomTiming
    pol, n = RandomTiming(), 7
    alive, dist = 1.0, []
    for j in range(n):
        p = pol.probs(dict(available=["Stop"], points_left=n - j))
        dist.append(alive * p["Stop"])
        alive *= p.get(WAIT, 0.0)
    assert np.allclose(dist, 1 / n) and np.isclose(alive, 0.0)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"all {len(tests)} multi-action tests passed")
