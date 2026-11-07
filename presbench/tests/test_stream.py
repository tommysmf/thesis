"""Tests for presbench/stream (the credibility checklist of docs/STREAM_GENERATOR.md, points 1-3, plus the
acceptance test: the composed cotton candy stop adapter reproduces the original exactly).

    python tests/test_stream.py                                    # synthetic toy_stream adapter
    python tests/test_stream.py ../datasets/cotton-candy/processed # + equivalence on the real data
"""
import os
import sys
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from presbench import make_settings, generate, OnlineEnv  # noqa: E402
from presbench.stream import (Threshold, PhaseMachine, ChangePoint, Periodic, Recorded, EventRules, Truncate,  # noqa
                              FirstOrder, Impulse, Saturating, Combined, Counterfactual)
import toy_stream  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else None
A = toy_stream.ADAPTER
STREAMS = A.source.load()
RULES = [Threshold("temp", 60.0), Threshold("temp", 75.0, min_dwell=5.0), Threshold("temp", 50, rearm=True,
                                                                                   hysteresis=2.0),
         PhaseMachine("temp", [("warm", 50.0), ("hot", 70.0), ("very hot", 85.0)]),
         ChangePoint("temp", t_from="t_open"), Periodic(30.0), Recorded()]
RESPONSES = [FirstOrder("temp", 10.0, 20.0), Impulse("temp", -8.0, 15.0), Saturating("temp", 30.0, 20.0, limit=88.0),
             FirstOrder("temp", lambda s: 85.0 - s["temp"], 10.0),
             Combined([FirstOrder("temp", 5.0, 10.0), Impulse("power", 200.0, 30.0)])]


def cut(cf_or_case, t):
    """The stream up to time t (as if it ended there)."""
    sc = cf_or_case
    return {n: (x[x <= t + 1e-9], v[x <= t + 1e-9]) for n, (x, v) in sc.real().view().items()}


def test_responses_are_zero_before_the_action():
    for sc in STREAMS[:10]:
        for r in RESPONSES:
            for t_a in (sc.t_open, 60.0, sc.t_close):
                for ch, d in r.deltas(sc, t_a).items():
                    x = np.asarray(sc.channels[ch][0])
                    assert np.all(d[x < t_a] == 0), (r, ch)
                cf = r.apply(sc, t_a)
                x, v = cf.channel("temp")
                xr, vr = sc.channels["temp"]
                assert np.allclose(v[x < t_a], vr[xr < t_a])


def test_factual_stream_is_unchanged():
    for sc in STREAMS[:10]:
        for n, (x, v) in sc.real().view().items():
            assert np.array_equal(x, sc.channels[n][0]) and np.array_equal(v, sc.channels[n][1])


def test_truncate_ends_the_stream():
    sc = STREAMS[0]
    cf = Truncate().apply(sc, 100.0)
    x, _ = cf.channel("temp")
    assert x[-1] <= 100.0 and cf.integral("power", 0.0, 1e9) == cf.integral("power", 0.0, 100.0)
    assert np.isclose(cf.at("temp", 100.0), np.interp(100.0, *sc.channels["temp"]))


def test_saturating_respects_its_limit():
    for sc in STREAMS[:10]:
        r = Saturating("temp", 30.0, 20.0, limit=88.0)
        x, v = r.apply(sc, sc.t_open).channel("temp")
        vr = sc.channels["temp"][1]
        assert np.all(v <= np.maximum(88.0, vr) + 1e-9)


def test_state_dependent_gain_uses_the_state_at_the_action():
    sc = STREAMS[0]
    r = FirstOrder("temp", lambda s: 85.0 - s["temp"], 1e-6)       # instant step to 85 C
    for t_a in (40.0, 120.0):
        cf = r.apply(sc, t_a)
        x, v = cf.channel("temp")
        xr, vr = sc.channels["temp"]
        after = x > t_a + 1
        assert np.allclose(v[after] - vr[after], 85.0 - np.interp(t_a, xr, vr))


def test_event_rules_are_causal():
    """Cutting the stream at any time does not change the events before it."""
    for sc in STREAMS[:8]:
        full_view = sc.real().view()
        for rule in RULES:
            full = rule.detect(sc, full_view)
            for t in (40.0, 90.0, 150.0):
                part = rule.detect(sc, cut(sc, t))
                a = full[full.t <= t].reset_index(drop=True)
                b = part[part.t <= t].reset_index(drop=True)
                pd.testing.assert_frame_equal(a, b, check_dtype=False, obj=f"{rule} cut at {t}")


def test_events_before_the_action_are_the_same_in_every_counterfactual():
    rules = EventRules(RULES)
    for sc in STREAMS[:8]:
        real = rules.detect(sc, sc.real().view())
        for r in RESPONSES:
            for t_a in (50.0, 120.0):
                ev = rules.detect(sc, r.apply(sc, t_a).view())
                pd.testing.assert_frame_equal(real[real.t < t_a].reset_index(drop=True),
                                              ev[ev.t < t_a].reset_index(drop=True), check_dtype=False)


def test_composed_adapter_runs_on_the_core():
    cases = A.load(None)
    for scen in A.scenarios:
        gen, t = generate(A, cases, make_settings(A, scen, resamples_per_case=3))
        key = t["answer_key"]
        assert np.allclose(key.groupby("case_id").p_start_here.sum(), 1)
        assert (key.groupby("case_id").expected_y.std() > 0).all(), "the action timing must matter"
        assert (t["event_log"].groupby("case_id").activity.first() == "Load product").all()
        # the logged sensor stream is the real one (it ends at the intervention, before any change)
        s = t["sensor_stream"].merge(t["cases"][["case_id", "real_case_id"]], on="case_id")
        for _, r in s.sample(200, random_state=0).iterrows():
            sc = next(c for c in cases if c.case_id == r.real_case_id).info["stream"]
            assert np.isclose(r.temp, np.interp(r.t, *sc.channels["temp"]))


def test_grid_events_use_the_window_rules():
    cases = A.load(None)
    _, t = generate(A, cases, make_settings(A, resamples_per_case=1, grid="events"))
    acts = set(t["event_log"].activity)
    assert {"temp reached 60", "Check"} <= acts
    assert (t["case_truth"].grid_loss >= -1e-12).all()
    env = OnlineEnv(A, cases, make_settings(A, grid="events"))
    obs = env.reset(0)
    while not obs["last_point"]:
        obs, _, done, info = env.step(0)
        if done:
            break


def test_cotton_candy_stop_composed_is_identical():
    if not DATA:
        print("     (skipped: pass the cotton candy data folder to run the equivalence test)")
        return
    from adapters import get_adapter
    orig, comp = get_adapter("cotton_candy_stop"), get_adapter("cotton_candy_stop_composed")
    co, cc = orig.load(DATA, verbose=False), comp.load(DATA, verbose=False)
    for scen in ("realistic", "hidden-confounding"):
        _, a = generate(orig, co, make_settings(orig, scen, resamples_per_case=5))
        _, b = generate(comp, cc, make_settings(comp, scen, resamples_per_case=5))
        for name in a:
            assert a[name].equals(b[name]), (scen, name)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"all {len(tests)} stream tests passed")
