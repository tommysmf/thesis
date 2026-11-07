"""Tests for the learnability experiment (presbench/learning.py), on the synthetic toy adapter.

    python tests/test_learning.py
"""
import os
import sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from presbench import make_settings, generate  # noqa: E402
from presbench.learning import (case_features, stream_features, log_cases, learn_all, true_value, snips, DelayPolicy,  # noqa: E402
                                ThresholdPolicy, LEARNERS)
import toy_adapter  # noqa: E402

A = toy_adapter.ADAPTER
CASES = A.load(None, verbose=False, n=60)


def world(grid="readings", **kw):
    st = make_settings(A, **{"resamples_per_case": 10, "grid": grid, "policy_grid": grid, **kw})
    gen, _ = generate(A, CASES, st)
    return gen, log_cases(A, gen, lambda g: g["policy_points"])


def test_features_are_causal():
    c = CASES[0]
    dp = c.decision_points()
    full = case_features(c, dp.t, ["wear"])
    for k in (3, len(dp) // 2):
        cut = type(c)(**{**c.__dict__, "times": c.times[c.times <= dp.t[k]], "signal": c.signal[c.times <= dp.t[k]]})
        part = case_features(cut, dp.t[:k + 1], ["wear"])
        assert np.allclose(full[:k + 1], part)
        assert np.allclose(stream_features(c, dp.t)[:k + 1], stream_features(cut, dp.t[:k + 1]))


def test_log_cases_use_only_the_grid_and_observed_values():
    gen, lcs = world("every:20")
    for g, lc in zip(gen[:50], lcs[:50]):
        assert len(lc.t) == len(g["policy_points"]) and lc.p_obs == g["pi"][g["k"]] > 0
        assert np.isclose(lc.y, g["kpi"][g["k"]] + g["noise"])


def test_off_grid_history_is_rejected():
    st = make_settings(A, resamples_per_case=3, grid="every:20", policy_grid="readings")
    gen, _ = generate(A, CASES, st)
    try:
        log_cases(A, gen, lambda g: np.nonzero(g["on_grid"])[0])
    except ValueError:
        return
    raise AssertionError("a historical decision off the method grid must be rejected")


def test_snips_is_close_to_the_truth_on_a_randomized_log():
    gen, lcs = world(delta=0.0, resamples_per_case=60)
    for pol in (DelayPolicy(40.0), DelayPolicy(90.0), ThresholdPolicy(60.0, 1)):
        est, tru = snips(pol, lcs), true_value(pol, lcs)
        assert abs(est - tru) < 0.4, (pol.name, est, tru)


def test_learners_are_bounded_by_the_oracle_and_learn_something():
    gen, lcs = world(delta=0.0, resamples_per_case=30)
    train = [lc for lc in lcs if lc.split == "train"]
    test = [lc for lc in lcs if lc.split == "test"]
    pols = learn_all(train, A.signal_direction)
    assert set(pols) == set(LEARNERS)
    oracle = np.mean([lc.kpi_true.max() for lc in test])
    behaviour = np.mean([lc.kpi_true[lc.j_obs] for lc in test])
    vals = {n: true_value(p, test) for n, p in pols.items()}
    assert all(v <= oracle + 1e-9 for v in vals.values())
    assert vals["FQI"] > behaviour and vals["DM threshold"] > behaviour, (vals, behaviour)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"all {len(tests)} learning tests passed")
