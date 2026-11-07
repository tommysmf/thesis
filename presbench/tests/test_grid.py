"""Tests for decision grids (presbench/grid.py, the grid and policy_grid knobs).

    python tests/test_grid.py                                               # synthetic toy adapters
    python tests/test_grid.py cotton_candy_stop ../datasets/cotton-candy/processed   # a real adapter
"""
import os
import sys
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from presbench import make_settings, generate, OnlineEnv  # noqa: E402
from presbench.grid import Grid  # noqa: E402
from presbench.generator import build_case  # noqa: E402

ADAPTER_NAME = sys.argv[1] if len(sys.argv) > 1 else "toy"
DATA = sys.argv[2] if len(sys.argv) > 2 else None
_cache = {}


def setup():
    if not _cache:
        if ADAPTER_NAME in ("toy", "toy_falling"):
            import toy_adapter
            A = toy_adapter.ADAPTER if ADAPTER_NAME == "toy" else toy_adapter.FALLING
        else:
            from adapters import get_adapter
            A = get_adapter(ADAPTER_NAME)
        cases = A.load(DATA, verbose=False)
        sig = np.concatenate([c.decision_points().signal for c in cases])
        levels = ",".join(f"{v:.6g}" for v in np.percentile(sig, [30, 60]))
        _cache.update(A=A, cases=cases, levels=levels)
    return _cache


def coarse_specs():
    s = setup()
    span = np.median([c.decision_points().t_rel[-1] for c in s["cases"]])
    k = max(span / 6, 1e-6)
    return [f"every:{k:.6g}", f"levels:{s['levels']}", f"levels:{s['levels']}+every:{k:.6g}", "events"]


def test_parse_and_errors():
    assert Grid("readings").is_finest and Grid("").is_finest and Grid("every:5+readings").is_finest
    assert not Grid("every:5").is_finest
    for bad in ["hourly", "every:0", "every:-1", "levels:", "events:3"]:
        try:
            Grid(bad)
        except ValueError:
            continue
        raise AssertionError(f"Grid({bad!r}) should fail")


def test_selection_is_a_causal_subset_with_ends():
    s = setup()
    A = s["A"]
    for spec in coarse_specs():
        g = Grid(spec)
        for c in s["cases"][:20]:
            dp = c.decision_points()
            idx = g.select(A, c, dp)
            assert idx[0] == 0 and idx[-1] == len(dp) - 1, spec
            assert np.all(np.diff(idx) > 0), spec
            # causal: cutting the signal after a selected point must not change which earlier points are selected
            for cut in idx[1:-1][:3]:
                short = c.decision_points()
                short.idx, short.t, short.t_rel, short.signal = (x[:cut + 1] for x in (dp.idx, dp.t, dp.t_rel, dp.signal))
                idx_short = g.select(A, c, short)
                assert set(idx[idx < cut]) <= set(idx_short), (spec, cut)


def test_every_k_spacing():
    s = setup()
    c = s["cases"][0]
    dp = c.decision_points()
    k = (dp.t_rel[-1] - dp.t_rel[0]) / 5
    idx = Grid(f"every:{k}").select(s["A"], c, dp)
    slots = np.floor(dp.t_rel[idx[:-1]] / k + 1e-9)
    assert len(np.unique(slots)) == len(slots), "at most one point per slot (besides the forced last point)"
    assert len(idx) <= 7


def test_levels_fire_at_first_reading_reaching_the_level():
    s = setup()
    A = s["A"]
    d = A.signal_direction
    for c in s["cases"][:20]:
        dp = c.decision_points()
        ev = Grid(f"levels:{s['levels']}").events(A, c, dp)
        for _, e in ev.iterrows():
            level = float(e.activity.rsplit(" ", 1)[1])
            k = int(e.point)
            assert d * dp.signal[k] >= d * level - 1e-9
            assert np.all(d * dp.signal[:k] < d * level)


def test_default_is_unchanged():
    s = setup()
    A, cases = s["A"], s["cases"]
    _, t1 = generate(A, cases, make_settings(A, resamples_per_case=2))
    _, t2 = generate(A, cases, make_settings(A, resamples_per_case=2, grid="readings", policy_grid="readings"))
    for name in t1:
        pd.testing.assert_frame_equal(t1[name], t2[name])
    assert "on_grid" not in t1["answer_key"] and "grid_loss" not in t1["case_truth"]


def test_method_grid_flags_and_loss():
    s = setup()
    A, cases = s["A"], s["cases"]
    _, base = generate(A, cases, make_settings(A, resamples_per_case=2))
    for spec in coarse_specs():
        _, t = generate(A, cases, make_settings(A, resamples_per_case=2, grid=spec))
        key, truth = t["answer_key"], t["case_truth"]
        # the method grid does not change the data, only adds flags
        pd.testing.assert_frame_equal(key.drop(columns="on_grid"), base["answer_key"])
        assert (key.groupby("case_id").on_grid.sum() >= 2).all()
        assert (truth.grid_loss >= -1e-12).all(), spec
        best_on = key[key.on_grid == 1].groupby("case_id").expected_y.max()
        assert np.allclose(best_on.loc[truth.case_id].to_numpy(), truth.expected_y_best_grid.to_numpy())
        assert set(t["decision_points"].columns) >= {"on_grid"}


def test_policy_grid_propensities():
    s = setup()
    A, cases = s["A"], s["cases"]
    for spec in coarse_specs():
        st = make_settings(A, resamples_per_case=2, policy_grid=spec, delta=0.7)
        gen, t = generate(A, cases, st)
        key, obs = t["answer_key"], t["cases"]
        assert np.allclose(key.groupby("case_id").p_start_here.sum(), 1), spec
        for g in gen[:40]:
            off = np.setdiff1d(np.arange(len(g["dp"])), g["policy_points"])
            assert np.all(g["pi"][off] == 0) and g["k"] in set(g["policy_points"].tolist())
        # sampled decisions match the propensities (one case, many draws)
        policy, outcome = A.policy(cases, st.params), A.outcome(st.params)
        rng = np.random.default_rng(5)
        c = cases[1]
        draws = [build_case(c, 0, st, rng, "train", policy, outcome, A) for _ in range(3000)]
        pi = draws[0]["pi"]
        counts = np.bincount([d["k"] for d in draws], minlength=len(pi)) / len(draws)
        tol = 3 * 0.5 * np.sum(np.sqrt(pi * (1 - pi) / len(draws))) + 0.01
        assert np.abs(counts - pi).sum() / 2 < tol, (spec, np.abs(counts - pi).sum() / 2, tol)
        assert set(obs.start_point) <= set(key[key.p_start_here > 0].point)


def test_derived_events_in_log_up_to_intervention():
    s = setup()
    A, cases = s["A"], s["cases"]
    spec = f"levels:{s['levels']}"
    _, t = generate(A, cases, make_settings(A, resamples_per_case=2, grid=spec))
    log, obs = t["event_log"], t["cases"].set_index("case_id")
    derived = log[log.activity.str.contains(" reached ")]
    assert len(derived), "levels grid should add derived events to the log"
    assert (derived.t.to_numpy() <= obs.t_start.loc[derived.case_id].to_numpy() + 1e-9).all()


def test_online_env_on_a_grid():
    s = setup()
    A, cases = s["A"], s["cases"]
    for spec in coarse_specs():
        st = make_settings(A, grid=spec)
        env = OnlineEnv(A, cases, st, split="test")
        for i in range(min(5, len(env.cases))):
            obs = env.reset(case_index=i)
            dp = env.case.decision_points()
            allowed = set(Grid(spec).select(A, env.case, dp).tolist())
            visited, seen = [obs["point"]], len(obs["history"])
            while True:
                obs, reward, done, info = env.step(0)
                if done:
                    break
                visited.append(obs["point"])
                seen += len(obs["history"])
            assert set(visited) <= allowed and visited[-1] == len(dp) - 1
            assert info["started_at"] == len(dp) - 1 and info["regret_grid"] >= -1e-12
            assert info["regret"] >= info["regret_grid"] - 1e-12
            # a coarse-grid method still sees every reading up to the last step (the first decision point's
            # reading is obs["signal"] at reset, not part of the history)
            assert seen + 1 == int(np.sum(env.case.times <= dp.t[-1]))


def test_twostage_refuses_grids():
    import toy_twostage
    from presbench import twostage
    A = toy_twostage.ADAPTER
    cases = A.load(None, verbose=False)
    try:
        twostage.generate(A, cases, make_settings(A, grid="every:10"))
    except NotImplementedError:
        return
    raise AssertionError("twostage should refuse non-default grids")


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok  ", t.__name__)
    print(f"all {len(tests)} grid tests passed on adapter '{ADAPTER_NAME}'")
