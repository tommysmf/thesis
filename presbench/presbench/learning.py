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
"""
from dataclasses import dataclass
import numpy as np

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
    X: np.ndarray            # expanded features at the grid points (unscaled)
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
            cache[key] = expand(raw, len(attrs))
        pos = np.nonzero(idx == g["k"])[0]
        if not len(pos):
            raise ValueError("historical decision off the method grid: generate with policy_grid = grid")
        out.append(LogCase(real_id=c.case_id, split=g["split"], t=dp.t_rel[idx], signal=dp.signal[idx],
                           X=cache[key], j_obs=int(pos[0]), y=float(g["kpi"][g["k"]] + g["noise"]),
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


LEARNERS = ["naive delay", "IPW delay", "IPW threshold", "DM threshold", "FQI"]


def learn_all(train, direction):
    return {"naive delay": naive_delay(train), "IPW delay": ipw_delay(train),
            "IPW threshold": ipw_threshold(train, direction), "DM threshold": dm_threshold(train), "FQI": fqi(train)}
