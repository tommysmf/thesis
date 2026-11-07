"""Tests specific to the sbr_aeration adapter.

    python adapters/sbr_aeration/test_adapter.py ../datasets/sbr-eawag/raw/data_for_BSQ
"""
import os
import sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from adapters import get_adapter  # noqa: E402
from presbench import make_settings, generate  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "..", "datasets", "sbr-eawag", "raw", "data_for_BSQ")
A = get_adapter("sbr_aeration")
CASES = A.load(DATA, verbose=False)


def test_readings_every_10_s_and_window_inside_aeration():
    for c in CASES:
        assert np.median(np.diff(c.times)) == 10.0
        assert c.t_open - c.info["t_aer0"] == 15 * 60 and c.t_close > c.t_open
        assert abs(c.info["real_aeration_min"] - 113.4) < 1.0


def test_hindsight_truth_is_not_observable():
    for c in CASES[:20]:
        assert not {"t_valley", "nh4_obs", "nh4_inf"} & set(c.attributes)
        assert (c.events.t <= c.t_open).all()
        assert set(c.events.activity) <= {"Idle", "Filling", "Anoxic mixing", "Aeration started"}


def test_outcome_shape():
    """Ammonium never rises with longer aeration and equals the real effluent value at the real end."""
    out = A.outcome(A.Params())
    for c in CASES:
        dp = c.decision_points()
        nh4, kpi = out.expected(c, dp, 0.0)
        assert np.all(np.diff(nh4) <= 1e-12)
        assert np.isclose(nh4[-1], c.info["nh4_obs"])
        if c.info["t_valley"] is not None and c.info["t_valley"] < dp.t[-1]:
            after = dp.t >= c.info["t_valley"]
            assert np.allclose(nh4[after], c.info["nh4_obs"])


def test_vectorised_outcome_matches_pointwise():
    so = A.stream_outcome(A.Params(hidden_effect=0.5))
    for c in CASES[:5]:
        sc = c.info["stream"]
        dp = c.decision_points()
        cfs = [A.response.apply(sc, t) for t in dp.t[::50]]
        m, k = so.values(sc, dp.t[::50], cfs, 0.7)
        pw = np.array([so.value(sc, cf, 0.7) for cf in cfs])
        assert np.allclose(m, pw[:, 0]) and np.allclose(k, pw[:, 1])


def test_valley_marker_separates_real_outcomes():
    has = [c.info["nh4_obs"] for c in CASES if c.info["t_valley"] is not None]
    no = [c.info["nh4_obs"] for c in CASES if c.info["t_valley"] is None]
    assert len(has) > 30 and np.median(has) < 1.0 < np.median(no)


def test_both_policy_arms_and_overlap():
    _, t = generate(A, CASES, make_settings(A, resamples_per_case=3))
    truth = t["case_truth"]
    assert set(truth.arm) >= {"timer", "valley", "random"}
    key = t["answer_key"]
    assert (key.groupby("case_id").p_start_here.min() > 0).all(), "the random share gives every point a chance"


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"all {len(tests)} sbr_aeration adapter tests passed")
