"""Concentration-resolution metrics, plain comparators, and time/batch/block splits for sw-ppb.

Implements Milestone 1 of ``sw-ppb/plan.md``:
  - Resolvable ratio at 95% confidence:
      * ``r95_emp`` = exp(q_{0.95}(|e_i - e_j|))  (assumption-free two-sample precision ratio)
      * ``r95_tot`` = exp(1.96 * sqrt(2) * RMSE_log)  (bias-inclusive total-error ratio)
      * ``bias_factor`` = exp(median(e))  (systematic multiplicative drift factor)
  - Plain zero-tuned comparators on log-concentration (standardised on train only):
      ``floor`` (geometric mean), ``ridge`` (Ridge alpha=1.0), ``knn`` (k=5), ``gbdt`` (HGBR).
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler

MODELS = ("floor", "ridge", "knn", "gbdt")
TWO_SAMPLE_Z95 = 1.96 * np.sqrt(2.0)


def resolution_metrics(c_true: np.ndarray, c_pred: np.ndarray, *,
                       max_exact_n: int = 600, max_pairs: int = 50_000, seed: int = 0) -> dict:
    """Compute relative error, bias factor, and 95%-confidence resolvable concentration ratios."""
    ct = np.asarray(c_true, dtype=float)
    cp = np.asarray(c_pred, dtype=float)
    if len(ct) == 0:
        return {"n": 0, "mdare": np.nan, "rmse_log": np.nan, "sd_log": np.nan,
                "bias_factor": np.nan, "r95_emp": np.nan, "r95_tot": np.nan}
    if np.any(ct <= 0) or np.any(cp <= 0):
        raise ValueError("concentrations must be strictly positive")

    e = np.log(cp / ct)
    mdare = float(np.median(np.abs(cp - ct) / ct))
    rmse_log = float(np.sqrt(np.mean(e ** 2)))
    sd_log = float(np.std(e, ddof=1)) if len(e) > 1 else np.nan
    bias_factor = float(np.exp(np.median(e)))
    r95_tot = float(np.exp(TWO_SAMPLE_Z95 * rmse_log))

    n = len(e)
    if n < 2:
        r95_emp = np.nan
    elif n <= max_exact_n:
        iu = np.triu_indices(n, k=1)
        diffs = np.abs(e[iu[0]] - e[iu[1]])
        r95_emp = float(np.exp(np.percentile(diffs, 95.0)))
    else:
        rng = np.random.default_rng(seed)
        i = rng.integers(0, n, size=max_pairs)
        j = (i + rng.integers(1, n, size=max_pairs)) % n
        diffs = np.abs(e[i] - e[j])
        r95_emp = float(np.exp(np.percentile(diffs, 95.0)))

    return {
        "n": int(n),
        "mdare": mdare,
        "rmse_log": rmse_log,
        "sd_log": sd_log,
        "bias_factor": bias_factor,
        "r95_emp": r95_emp,
        "r95_tot": r95_tot,
    }


def fit_predict_log(model_name: str, X_tr: np.ndarray, c_tr: np.ndarray, X_te: np.ndarray) -> np.ndarray:
    """Fit plain comparator predicting log(c) on standardised X_tr; return predicted c > 0."""
    y_tr = np.log(np.asarray(c_tr, dtype=float))
    n_te = len(X_te)
    if model_name == "floor":
        return np.full(n_te, float(np.exp(y_tr.mean())), dtype=float)

    scaler = StandardScaler().fit(X_tr)
    Xtr_s = scaler.transform(X_tr)
    Xte_s = scaler.transform(X_te)

    if model_name == "ridge":
        reg = Ridge(alpha=1.0).fit(Xtr_s, y_tr)
    elif model_name == "knn":
        reg = KNeighborsRegressor(n_neighbors=min(5, len(Xtr_s))).fit(Xtr_s, y_tr)
    elif model_name == "gbdt":
        reg = HistGradientBoostingRegressor(random_state=0).fit(Xtr_s, y_tr)
    else:
        raise ValueError(f"unknown model {model_name!r}")

    # Clip extreme log predictions to avoid numeric overflow on drifted inputs while preserving large errors
    y_hat = np.clip(reg.predict(Xte_s), -20.0, 20.0)
    return np.exp(y_hat)


def uci_within_batch_eval(X: np.ndarray, c: np.ndarray, model_name: str, *,
                          mode: str = "5fold", seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Within-batch out-of-fold predictions for one (gas, batch) slice.

    ``mode='5fold'``: 5-fold shuffled CV (repeatability at known concentrations).
    ``mode='loco'``: leave-one-concentration-out on strictly interior concentrations
                     ``c_min < c < c_max`` (calibration-curve interpolation).
    Returns ``(c_true_scored, c_pred_scored)``.
    """
    c = np.asarray(c, dtype=float)
    X = np.asarray(X, dtype=float)
    if mode == "5fold":
        kf = KFold(n_splits=min(5, len(c)), shuffle=True, random_state=seed)
        pred = np.empty(len(c), dtype=float)
        for tr, te in kf.split(X):
            pred[te] = fit_predict_log(model_name, X[tr], c[tr], X[te])
        return c, pred
    if mode == "loco":
        uniq = np.sort(np.unique(c))
        if len(uniq) < 3:
            return np.empty(0), np.empty(0)
        interior = uniq[1:-1]
        ys, ps = [], []
        for cv in interior:
            te = c == cv
            tr = ~te
            ys.append(c[te])
            ps.append(fit_predict_log(model_name, X[tr], c[tr], X[te]))
        return np.concatenate(ys), np.concatenate(ps)
    raise ValueError(f"unknown mode {mode!r}")


def uci_drift_eval(uci: dict[str, np.ndarray], gas_idx: int, model_name: str, *,
                   support_matched: bool = True) -> list[dict]:
    """Train on Batch 1 for ``gas_idx``; evaluate on Batches 2..10.

    When ``support_matched=True``, restricts each test batch to concentrations inside Batch 1's
    ``[min, max]`` range so tree/kNN models are not confounded by out-of-range flat clipping.
    """
    m_b1 = (uci["gas"] == gas_idx) & (uci["batch"] == 1)
    X_tr, c_tr = uci["X"][m_b1], uci["conc"][m_b1]
    c_lo, c_hi = float(c_tr.min()), float(c_tr.max())

    rows = []
    for b in range(2, 11):
        m_te = (uci["gas"] == gas_idx) & (uci["batch"] == b)
        n_total = int(m_te.sum())
        if support_matched:
            m_te = m_te & (uci["conc"] >= c_lo) & (uci["conc"] <= c_hi)
        n_used = int(m_te.sum())
        if n_used < 2:
            rows.append({"batch": b, "n_total": n_total, "n_used": n_used, "n_conc": 0,
                         "mdare": np.nan, "rmse_log": np.nan, "bias_factor": np.nan,
                         "r95_emp": np.nan, "r95_tot": np.nan})
            continue
        c_te = uci["conc"][m_te]
        c_hat = fit_predict_log(model_name, X_tr, c_tr, uci["X"][m_te])
        met = resolution_metrics(c_te, c_hat)
        rows.append({"batch": b, "n_total": n_total, "n_used": n_used,
                     "n_conc": int(len(np.unique(c_te))), **met})
    return rows


def miun_block_cv(X: np.ndarray, c: np.ndarray, blocks: np.ndarray, model_name: str) -> tuple[np.ndarray, np.ndarray]:
    """Leave-one-block-out out-of-fold predictions on MIUN exposures (zero within-block leakage)."""
    X = np.asarray(X, dtype=float)
    c = np.asarray(c, dtype=float)
    blocks = np.asarray(blocks, dtype=int)
    pred = np.empty(len(c), dtype=float)
    for blk in np.unique(blocks):
        te = blocks == blk
        tr = ~te
        pred[te] = fit_predict_log(model_name, X[tr], c[tr], X[te])
    return c, pred


def miun_forward_split(X: np.ndarray, c: np.ndarray, blocks: np.ndarray, model_name: str, *,
                       support_matched: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Chronological split on MIUN: train on earlier half of gas blocks, test on later half."""
    uniq = np.sort(np.unique(blocks))
    cut = uniq[len(uniq) // 2]
    tr = blocks < cut
    te = blocks >= cut
    if support_matched:
        c_lo, c_hi = float(c[tr].min()), float(c[tr].max())
        te = te & (c >= c_lo) & (c <= c_hi)
    if te.sum() == 0:
        return np.empty(0), np.empty(0)
    return c[te], fit_predict_log(model_name, X[tr], c[tr], X[te])
