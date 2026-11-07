"""Learning a single-decision policy from the OBSERVED log, on a decision grid (the learnability experiment).

What a method may use (all observed, see generator.py):
  * per case: the attributes, the decision signal up to the historical decision (sensor_stream.csv), the chosen
    decision point and the outcome y;
  * the logging propensity of the chosen point (KNOWN behaviour policy; a common offline-learning setting).
Nothing from the answer key. Policies are graded afterwards on the test cases with the true expected KPI.

Features (causal: only readings up to the decision point t): signal, time since the window opened, slope over
the last `slope_window` s, rise above / fall below the running min / max since the window opened, and the adapter's
model_attributes; squares and a few interactions are added, then standardised on the training data.

Learners (each returns a Policy: features of a case's grid points -> the first point where it intervenes):
  naive_delay      best fixed delay after t_open by the naive mean y per delay bin (ignores confounding)
  ipw_delay        best fixed delay by the self-normalised IPW value estimate (SNIPS)
  ipw_threshold    best threshold on the signal (in signal_direction) by SNIPS
  dm_threshold     regression of y on the features at the chosen point (direct method), act at the first point
                   where the predicted y reaches tau; tau chosen by SNIPS
  fqi              fitted value iteration for optimal stopping: Q_stop = the direct-method model; the value of
                   continuing C(x_j) is regressed on max(Q_stop, C)(x_{j+1}) over the transitions seen before each
                   case's historical decision (backward induction until it converges); act when Q_stop >= C
  gbm_threshold    as dm_threshold, but Q_stop is a gradient-boosted tree ensemble
  lsm_gbm          optimal stopping with gradient-boosted trees for Q_stop and the continuation value, with
                   path-wise targets (Longstaff & Schwartz 2001) and policy iteration; see lsm_gbm

Linear learners use the expanded hand-made features. The tree learners use the raw (unexpanded) hand-made features plus
`stream_features`: differences to the readings 1, 2, 4, 8 and 16 readings back and the spread of the last 8 readings,
so a tree model can find patterns in the recent raw stream that the hand-made features miss.
"""
from dataclasses import dataclass
import numpy as np

from sklearn.ensemble import HistGradientBoostingRegressor

SLOPE_WINDOW = 60.0


# ---------------------------------------------------------------------------------------------------------------
def case_features(case, t_points, attrs, slope_window=SLOPE_WINDOW):
    """Raw causal features at each time in t_points (sorted): one row per point."""
    x, v = np.asarray(case.times, float), np.asarray(case.signal, float)
    inwin = x >= case.t_open - 1e-9
    xw, vw = x[inwin], v[inwin]
    run_min, run_max = np.minimum.accumulate(vw), np.maximum.accumulate(vw)
    idx = np.searchsorted(xw, t_points, side="right") - 1
    idx = np.clip(idx, 0, len(xw) - 1)
    s = vw[idx]
    back = np.searchsorted(xw, t_points - slope_window, side="left")
    back = np.minimum(back, idx)
    span = xw[idx] - xw[back]
    slope = np.where(span > 0, (s - vw[back]) / np.where(span > 0, span, 1.0), 0.0)
    rise, fall = s - run_min[idx], run_max[idx] - s
    t_rel = t_points - case.t_open
    a = [float(case.attributes.get(k, 0.0) if np.isfinite(case.attributes.get(k, np.nan)) else 0.0) for k in attrs]
    base = np.column_stack([s, t_rel, slope, rise, fall] + [np.full(len(s), ai) for ai in a])
    return base


LAGS = (1, 2, 4, 8, 16)


def stream_features(case, t_points, lags=LAGS, spread=8):
    """Causal raw-stream features at each time in t_points: s - s[lag readings back] and the std of the last
    `spread` readings (readings since the window opened)."""
    x, v = np.asarray(case.times, float), np.asarray(case.signal, float)
    inwin = x >= case.t_open - 1e-9
    xw, vw = x[inwin], v[inwin]
    idx = np.clip(np.searchsorted(xw, t_points, side="right") - 1, 0, len(xw) - 1)
    s = vw[idx]
    cols = [s - vw[np.maximum(idx - L, 0)] for L in lags]
    c1, c2 = np.concatenate([[0.0], np.cumsum(vw)]), np.concatenate([[0.0], np.cumsum(vw ** 2)])
    lo = np.maximum(idx + 1 - spread, 0)
    n = idx + 1 - lo
    m = (c1[idx + 1] - c1[lo]) / n
    cols.append(np.sqrt(np.maximum((c2[idx + 1] - c2[lo]) / n - m ** 2, 0.0)))
    return np.column_stack(cols)


def expand(raw, n_attr):
    """Add squares and interactions of the dynamic features (signal, t_rel, slope, rise, fall)."""
    dyn = raw[:, :5]
    s, t, sl, ri, fa = dyn.T
    extra = [s ** 2, t ** 2, sl ** 2, ri ** 2, s * t, s * sl, t * ri, t * sl, ri * sl]
    if n_attr:
        extra += [s * raw[:, 5 + i] for i in range(n_attr)]
    return np.column_stack([raw] + extra)


class Scaler:
    def fit(self, X):
        self.mu, self.sd = X.mean(axis=0), X.std(axis=0)
        self.sd[self.sd < 1e-12] = 1.0
        return self

    def __call__(self, X):
        return np.column_stack([np.ones(len(X)), (X - self.mu) / self.sd])


def ridge(X, y, lam=1e-2):
    p = X.shape[1]
    reg = lam * len(y) * np.eye(p)
    reg[0, 0] = 0.0
    return np.linalg.solve(X.T @ X + reg, X.T @ y)


# ---------------------------------------------------------------------------------------------------------------
@dataclass
class LogCase:
    """One generated case as a method sees it, on the method's grid."""
    real_id: str
    split: str
    t: np.ndarray            # grid point times
    signal: np.ndarray       # signal at the grid points
    X: np.ndarray            # expanded features at the grid points (unscaled; linear learners)
    F: np.ndarray            # raw hand-made + raw-stream features at the grid points (tree learners)
    j_obs: int               # grid index of the historical decision
    y: float                 # observed KPI (with noise)
    p_obs: float             # logging propensity of the chosen point (known behaviour policy)
    kpi_true: np.ndarray     # TRUE expected KPI at the grid points (grading only; never used by learners)


def log_cases(adapter, generated, grid_of):
    """Build LogCase objects. grid_of(g) -> indices (into g['dp']) of the method's grid points. Cases whose
    historical decision is not on the grid are an error (generate with policy_grid = the method's grid)."""
    attrs = [a for a in adapter.model_attributes]
    cache, out = {}, []
    for g in generated:
        c, dp = g["case"], g["dp"]
        idx = grid_of(g)
        key = (c.case_id, len(idx), int(idx[-1]))
        if key not in cache:
            raw = case_features(c, dp.t[idx], attrs)
            cache[key] = (expand(raw, len(attrs)), np.hstack([raw, stream_features(c, dp.t[idx])]))
        pos = np.nonzero(idx == g["k"])[0]
        if not len(pos):
            raise ValueError("historical decision off the method grid: generate with policy_grid = grid")
        out.append(LogCase(real_id=c.case_id, split=g["split"], t=dp.t_rel[idx], signal=dp.signal[idx],
                           X=cache[key][0], F=cache[key][1], j_obs=int(pos[0]), y=float(g["kpi"][g["k"]] + g["noise"]),
                           p_obs=float(g["pi"][g["k"]]), kpi_true=g["kpi"][idx]))
    return out


# ---------------------------------------------------------------------------------------------------------------
def first_true(mask):
    hit = np.nonzero(mask)[0]
    return int(hit[0]) if len(hit) else len(mask) - 1


class Policy:
    name = "policy"

    def point(self, lc):
        """Grid index where this policy intervenes on case lc (first point its rule fires; else the last)."""
        raise NotImplementedError


class DelayPolicy(Policy):
    def __init__(self, d, name="delay"):
        self.d, self.name = d, name

    def point(self, lc):
        return first_true(lc.t >= self.d - 1e-9)


class ThresholdPolicy(Policy):
    def __init__(self, thr, direction, name="threshold"):
        self.thr, self.dir, self.name = thr, direction, name

    def point(self, lc):
        return first_true(self.dir * lc.signal >= self.dir * self.thr)


class ScorePolicy(Policy):
    """Act at the first point where score(x) >= tau (score = a fitted linear model on scaled features)."""

    def __init__(self, scaler, w, tau, name="score"):
        self.scaler, self.w, self.tau, self.name = scaler, w, tau, name

    def scores(self, lc):
        return self.scaler(lc.X) @ self.w

    def point(self, lc):
        return first_true(self.scores(lc) >= self.tau)


class StoppingPolicy(Policy):
    """Act at the first point where the stop value >= the continuation value (the last point always acts)."""

    def __init__(self, scaler, w_stop, w_cont, name="fqi"):
        self.scaler, self.ws, self.wc, self.name = scaler, w_stop, w_cont, name

    def point(self, lc):
        Z = self.scaler(lc.X)
        return first_true(Z @ self.ws >= Z @ self.wc)


# ---------------------------------------------------------------------------------------------------------------
def snips(policy, cases):
    """Self-normalised IPW value of a deterministic policy: sum(w y) / sum(w), w = 1{same point} / p."""
    w = np.array([(policy.point(lc) == lc.j_obs) / lc.p_obs for lc in cases])
    y = np.array([lc.y for lc in cases])
    return float((w * y).sum() / w.sum()) if w.sum() > 0 else -np.inf


def true_value(policy, cases):
    return float(np.mean([lc.kpi_true[policy.point(lc)] for lc in cases]))


def _best(cands, cases):
    vals = [snips(p, cases) for p in cands]
    return cands[int(np.argmax(vals))]


def naive_delay(train, n_bins=8):
    d = np.array([lc.t[lc.j_obs] for lc in train])
    y = np.array([lc.y for lc in train])
    edges = np.unique(np.percentile(d, np.linspace(0, 100, n_bins + 1)))
    if len(edges) < 2:
        return DelayPolicy(float(d.mean()), "naive delay")
    b = np.clip(np.searchsorted(edges, d, side="right") - 1, 0, len(edges) - 2)
    means = [y[b == i].mean() if np.any(b == i) else -np.inf for i in range(len(edges) - 1)]
    i = int(np.argmax(means))
    return DelayPolicy(float(np.median(d[b == i])), "naive delay")


def ipw_delay(train, n=60):
    t_all = np.concatenate([lc.t for lc in train])
    cands = [DelayPolicy(float(v), "IPW delay") for v in np.unique(np.percentile(t_all, np.linspace(0, 100, n)))]
    return _best(cands, train)


def ipw_threshold(train, direction, n=60):
    s_all = np.concatenate([lc.signal for lc in train])
    cands = [ThresholdPolicy(float(v), direction, "IPW threshold")
             for v in np.unique(np.percentile(s_all, np.linspace(0, 100, n)))]
    return _best(cands, train)


def fit_stop_model(train, lam=1e-2):
    X = np.array([lc.X[lc.j_obs] for lc in train])
    y = np.array([lc.y for lc in train])
    sc = Scaler().fit(np.vstack([lc.X for lc in train]))
    return sc, ridge(sc(X), y, lam)


def dm_threshold(train, lam=1e-2, n=60):
    sc, w = fit_stop_model(train, lam)
    pred = np.concatenate([sc(lc.X) @ w for lc in train])
    cands = [ScorePolicy(sc, w, float(v), "DM threshold") for v in np.unique(np.percentile(pred, np.linspace(0, 100, n)))]
    return _best(cands, train)


def fqi(train, lam=1e-2, max_iter=500, tol=1e-4):
    """Fitted value iteration for optimal stopping on the transitions observed before each historical decision."""
    sc, ws = fit_stop_model(train, lam)
    Z0, Z1, last1 = [], [], []
    for lc in train:
        Z = sc(lc.X)
        n_obs = lc.j_obs                       # transitions j -> j+1 with j+1 <= j_obs are observed
        if n_obs >= 1:
            Z0.append(Z[:n_obs])
            Z1.append(Z[1:n_obs + 1])
            last1.append(np.arange(1, n_obs + 1) == len(lc.t) - 1)
    if not Z0:
        return StoppingPolicy(sc, ws, ws - 1e9, "FQI")
    Z0, Z1, last1 = np.vstack(Z0), np.vstack(Z1), np.concatenate(last1)
    q1 = Z1 @ ws
    wc = ridge(Z0, q1, lam)
    for _ in range(max_iter):
        target = np.where(last1, q1, np.maximum(q1, Z1 @ wc))
        new = ridge(Z0, target, lam)
        if np.max(np.abs(new - wc)) < tol * (1 + np.max(np.abs(wc))):
            wc = new
            break
        wc = new
    return StoppingPolicy(sc, ws, wc, "FQI")


# ---------------------------------------------------------------------------------------------------------------
# Tree-ensemble learners
GBM_PARAMS = dict(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0,
                  early_stopping=False)


def gbm(X, y, seed=0):
    return HistGradientBoostingRegressor(random_state=seed, **GBM_PARAMS).fit(X, y)


class _Cached(Policy):
    """A policy whose per-case scores come from a model, cached per case (threshold tuning reuses them)."""

    def __init__(self, name, cache=None):
        self.name = name
        self._cache = {} if cache is None else cache

    def _scores(self, lc):
        hit = self._cache.get(id(lc))
        if hit is None or hit[0] is not lc:
            hit = (lc, self.compute(lc))
            self._cache[id(lc)] = hit
        return hit[1]


class ModelScorePolicy(_Cached):
    """Act at the first point where the model's predicted stop value >= tau."""

    def __init__(self, model, tau=-np.inf, name="model score", cache=None):
        super().__init__(name, cache)
        self.model, self.tau = model, tau

    def compute(self, lc):
        return self.model.predict(lc.F)

    def point(self, lc):
        return first_true(self._scores(lc) >= self.tau)


class ModelStoppingPolicy(_Cached):
    """Act at the first point where the stop model >= the continuation model (the last point always acts)."""

    def __init__(self, stop, cont, name="LSM-GBM", advantage=False):
        super().__init__(name)
        self.stop, self.cont, self.advantage = stop, cont, advantage

    def compute(self, lc):
        if self.cont is None:
            return np.zeros(len(lc.F))
        if self.advantage:                       # cont models D = C - Q_stop: stop where D <= 0
            return -self.cont.predict(lc.F)
        return self.stop.predict(lc.F) - self.cont.predict(lc.F)

    def point(self, lc):
        return first_true(self._scores(lc) >= 0)


def fit_stop_gbm(train, seed=0):
    return gbm(np.array([lc.F[lc.j_obs] for lc in train]), np.array([lc.y for lc in train]), seed)


def gbm_threshold(train, seed=0, n=60):
    model = fit_stop_gbm(train, seed)
    cache = {}
    pred = np.concatenate([ModelScorePolicy(model, cache=cache)._scores(lc) for lc in train])
    cands = [ModelScorePolicy(model, float(v), "GBM threshold", cache)
             for v in np.unique(np.percentile(pred, np.linspace(0, 100, n)))]
    return ModelScorePolicy(model, _best(cands, train).tau, "GBM threshold")


def lsm_gbm(train, seed=0, n_iter=8, max_rows=60000, advantage=False):
    """Optimal stopping with gradient-boosted trees, Longstaff-Schwartz style (path-wise targets, policy iteration).

    Q_stop is a tree model of y on the features at the logged decision. The continuation value C(x_j) is regressed on
    the value along the REST OF THE OBSERVED PATH under the current rule: Q_stop at the first later point (up to the
    historical decision) where the rule stops, or max(Q_stop, C) at the historical decision if it has not stopped by
    then. Unlike one-step FQI, information travels along the whole path in each iteration, so the number of
    iterations does not grow with the number of grid points (one-step FQI with 30 iterations on SBR at every reading,
    591 points, saw only ~5 min ahead and stopped too early in 58% of test cases). Targets use Q_stop values, never
    a max over estimates at every step, which also limits the upward bias of FQI.

    advantage=True fits D = C - Q_stop instead of C (stop where D <= 0)."""
    stop = fit_stop_gbm(train, seed)
    paths = [lc for lc in train if lc.j_obs >= 1]
    if not paths:
        return ModelStoppingPolicy(stop, None, "LSM-GBM")
    q = [stop.predict(lc.F[:lc.j_obs + 1]) for lc in paths]
    is_last = [lc.j_obs == len(lc.t) - 1 for lc in paths]
    F0 = np.vstack([lc.F[:lc.j_obs] for lc in paths])
    rows = np.arange(len(F0))
    if len(F0) > max_rows:
        rows = np.sort(np.random.default_rng(seed).choice(len(F0), max_rows, replace=False))
    q0 = np.concatenate([qi[:-1] for qi in q])
    c = [np.full(len(qi), -np.inf) for qi in q]          # first pass: continue everywhere, value at the end
    cont = None
    for _ in range(n_iter):
        targets = []
        for qi, ci, last in zip(q, c, is_last):
            n = len(qi)
            val = np.empty(n)
            val[-1] = qi[-1] if last or not np.isfinite(ci[-1]) else max(qi[-1], ci[-1])
            stops = qi >= ci
            for k in range(n - 2, -1, -1):
                val[k] = qi[k] if stops[k] else val[k + 1]
            targets.append(val[1:])                      # target for x_j is the path value from j+1 on
        target = np.concatenate(targets)
        cont = gbm(F0[rows], (target - q0)[rows] if advantage else target[rows], seed)
        pred = [cont.predict(lc.F[:lc.j_obs + 1]) for lc in paths]
        c = [pi + qi if advantage else pi for pi, qi in zip(pred, q)]
    return ModelStoppingPolicy(stop, cont, "LSM-GBM", advantage=advantage)


LEARNERS = ["naive delay", "IPW delay", "IPW threshold", "DM threshold", "FQI", "GBM threshold", "LSM-GBM"]


def learn_all(train, direction, seed=0):
    return {"naive delay": naive_delay(train), "IPW delay": ipw_delay(train),
            "IPW threshold": ipw_threshold(train, direction), "DM threshold": dm_threshold(train), "FQI": fqi(train),
            "GBM threshold": gbm_threshold(train, seed), "LSM-GBM": lsm_gbm(train, seed)}
