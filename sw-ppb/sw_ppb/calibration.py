"""Drift recalibration for concentration regression (sw-ppb Milestone 2).

Implements ``sw-ppb/plan-milestone-2.md`` strictly without cross-project imports:
  - Strict unseen-concentration hold-out: whenever ``k`` calibration concentrations are drawn from
    a drifted test batch, ALL measurements at those ``k`` concentrations are excluded from scoring.
  - Strictly non-transductive recalibration mechanisms (Batch 1 + ``k`` labelled calibration points
    only; zero unlabelled test-batch statistics):
      * ``uncalibrated`` (k = 0 baseline)
      * ``output_cal`` (frozen Batch 1 log-predictions + 1-pt offset or 2-pt affine zero/span)
      * ``augment`` (Batch 1 + k fresh points combined, refit)
      * ``fresh_only`` (control: discard Batch 1, fit on k fresh points alone)
  - Preprocessing control: ``raw`` (standardised on train) vs ``log_l2`` (``OnOffFrontEnd`` +
    ``log1p(250 * z)`` + row-wise L2 norm, copied from ``sw-enose/sw_enose/sensors.py`` and
    ``sw-enose/demo_drift_svm.py``).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from sw_ppb.data import DRIFT_GASES
from sw_ppb.resolution import fit_predict_log, resolution_metrics

MECHANISMS = ("uncalibrated", "output_cal", "augment", "fresh_only")
PROTOCOLS = ("span", "span_rep3", "random")
PREPROCESSORS = ("raw", "log_l2")
KS = (1, 2, 3, 5)


@dataclass(frozen=True)
class DriftSlice:
    gas_idx: int
    gas_name: str
    batch: int
    X_b1: np.ndarray
    c_b1: np.ndarray
    X_te: np.ndarray
    c_te: np.ndarray
    c_lo: float
    c_hi: float
    n_conc: int


class LogL2FrontEnd:
    """Generic log-compress-then-L2 front end (copied from sw-enose/sensors.py & demo_drift_svm.py).

    Splits each feature into positive (ON) and negative (OFF) channels scaled by the training 95th
    percentile of |X|, clips to [0, 1], applies log1p(250 * z), and L2-normalises each row.
    """

    def __init__(self, percentile: float = 95.0, gain: float = 250.0):
        self.percentile = percentile
        self.gain = gain
        self.scale: np.ndarray | None = None

    def fit(self, X: np.ndarray) -> "LogL2FrontEnd":
        s = np.percentile(np.abs(np.asarray(X, dtype=float)), self.percentile, axis=0)
        self.scale = np.where(s > 0, s, 1.0)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.scale is None:
            raise RuntimeError("fit LogL2FrontEnd on training data first")
        z = np.asarray(X, dtype=float) / self.scale
        on_off = np.clip(np.concatenate([z, -z], axis=-1), 0.0, 1.0)
        L = np.log1p(self.gain * on_off)
        norm = np.maximum(np.linalg.norm(L, axis=1, keepdims=True), 1e-12)
        return L / norm


def eligible_drift_slices(
    uci: dict[str, np.ndarray],
    *,
    min_n: int = 15,
    min_conc: int = 6,
    support_matched: bool = True,
) -> list[DriftSlice]:
    """Return eligible (gas, batch) slices in Batches 2..10, ordered by gas then batch."""
    slices: list[DriftSlice] = []
    for g, gname in enumerate(DRIFT_GASES):
        m_b1 = (uci["gas"] == g) & (uci["batch"] == 1)
        X_b1, c_b1 = uci["X"][m_b1], uci["conc"][m_b1]
        c_lo, c_hi = float(c_b1.min()), float(c_b1.max())
        for b in range(2, 11):
            m_te = (uci["gas"] == g) & (uci["batch"] == b)
            if support_matched:
                m_te = m_te & (uci["conc"] >= c_lo) & (uci["conc"] <= c_hi)
            if int(m_te.sum()) < min_n:
                continue
            c_te = uci["conc"][m_te]
            n_conc = int(len(np.unique(c_te)))
            if n_conc < min_conc:
                continue
            slices.append(DriftSlice(
                gas_idx=g,
                gas_name=gname,
                batch=b,
                X_b1=X_b1,
                c_b1=c_b1,
                X_te=uci["X"][m_te],
                c_te=c_te,
                c_lo=c_lo,
                c_hi=c_hi,
                n_conc=n_conc,
            ))
    return slices


def choose_span_concentrations(unique_concs: np.ndarray, k: int) -> np.ndarray:
    """Deterministically choose ``k`` log-spaced concentrations bracketing the slice range."""
    u = np.sort(np.unique(np.asarray(unique_concs, dtype=float)))
    if k < 1 or k >= len(u):
        raise ValueError(f"k={k} must be in [1, {len(u) - 1}]")
    log_u = np.log(u)
    if k == 1:
        mid = 0.5 * (log_u[0] + log_u[-1])
        idx = int(np.argmin(np.abs(log_u - mid)))
        return np.array([u[idx]], dtype=float)
    targets = np.linspace(log_u[0], log_u[-1], k)
    avail = list(range(len(u)))
    chosen = []
    for t in targets:
        best = min(avail, key=lambda i: (abs(log_u[i] - t), i))
        chosen.append(best)
        avail.remove(best)
    return np.sort(u[chosen])


def sample_calibration_split(
    c_te: np.ndarray,
    k: int,
    *,
    protocol: str = "span",
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Sample calibration indices and strictly unseen-concentration test indices.

    Guarantees ``set(c_te[cal_idx]).isdisjoint(set(c_te[test_idx]))`` so no replicate of any
    calibration concentration ever appears in the scored test set.
    """
    c_te = np.asarray(c_te, dtype=float)
    uniq = np.sort(np.unique(c_te))
    if k < 1 or k >= len(uniq):
        raise ValueError(f"k={k} incompatible with {len(uniq)} distinct concentrations")

    rng = np.random.default_rng(seed)
    if protocol in ("span", "span_rep3"):
        cal_concs = choose_span_concentrations(uniq, k)
        n_rep = 3 if protocol == "span_rep3" else 1
    elif protocol == "random":
        cal_concs = np.sort(rng.choice(uniq, size=k, replace=False))
        n_rep = 1
    else:
        raise ValueError(f"unknown protocol {protocol!r}")

    cal_idx_parts = []
    for cv in cal_concs:
        pool = np.flatnonzero(c_te == cv)
        take = min(n_rep, len(pool))
        cal_idx_parts.append(rng.choice(pool, size=take, replace=False))
    cal_idx = np.sort(np.concatenate(cal_idx_parts))
    test_mask = ~np.isin(c_te, cal_concs)
    test_idx = np.flatnonzero(test_mask)
    return cal_idx, test_idx


def apply_output_cal(
    y_hat_cal_b1: np.ndarray,
    y_cal_true: np.ndarray,
    y_hat_te_b1: np.ndarray,
) -> tuple[np.ndarray, str]:
    """Apply 1-point log-offset (k=1) or 2-point affine zero+span recalibration (k>=2).

    Falls back to offset-only if calibration predictions have near-zero variance or non-positive
    slope against true log-concentrations.
    """
    yh_c = np.asarray(y_hat_cal_b1, dtype=float)
    yt_c = np.asarray(y_cal_true, dtype=float)
    yh_t = np.asarray(y_hat_te_b1, dtype=float)

    if len(yt_c) < 2 or len(np.unique(yt_c)) < 2:
        offset = float(np.mean(yt_c - yh_c))
        return np.clip(yh_t + offset, -20.0, 20.0), "offset"

    xc = yh_c - yh_c.mean()
    yc = yt_c - yt_c.mean()
    var_x = float(np.dot(xc, xc))
    if var_x < 1e-10:
        offset = float(np.mean(yt_c - yh_c))
        return np.clip(yh_t + offset, -20.0, 20.0), "offset_fallback"

    b = float(np.dot(xc, yc) / var_x)
    if not np.isfinite(b) or b <= 0.0:
        offset = float(np.mean(yt_c - yh_c))
        return np.clip(yh_t + offset, -20.0, 20.0), "offset_fallback"

    a = float(yt_c.mean() - b * yh_c.mean())
    return np.clip(a + b * yh_t, -20.0, 20.0), "affine"


def fit_predict_with_preprocess(
    model_name: str,
    X_tr: np.ndarray,
    c_tr: np.ndarray,
    X_te: np.ndarray,
    *,
    preprocess: str = "raw",
) -> np.ndarray:
    """Apply optional ``log_l2`` front end (fit on ``X_tr`` only) then ``fit_predict_log``."""
    if preprocess == "raw":
        return fit_predict_log(model_name, X_tr, c_tr, X_te)
    if preprocess == "log_l2":
        fe = LogL2FrontEnd().fit(X_tr)
        return fit_predict_log(model_name, fe.transform(X_tr), c_tr, fe.transform(X_te))
    raise ValueError(f"unknown preprocess {preprocess!r}")


def evaluate_slice_recalibration(
    sl: DriftSlice,
    model_name: str,
    mechanism: str,
    k: int,
    *,
    protocol: str = "span",
    preprocess: str = "raw",
    n_draws: int = 10,
    b1_log_preds: np.ndarray | None = None,
) -> dict:
    """Evaluate one (slice, model, mechanism, k, protocol, preprocess) over ``n_draws`` seeds.

    When ``mechanism in ('uncalibrated', 'output_cal')``, passing precomputed ``b1_log_preds``
    (log of Batch-1 predictions on ``sl.X_te``) avoids refitting the frozen Batch-1 model.
    """
    if mechanism not in MECHANISMS:
        raise ValueError(f"unknown mechanism {mechanism!r}")

    if mechanism in ("uncalibrated", "output_cal") and b1_log_preds is None:
        b1_log_preds = np.log(fit_predict_with_preprocess(
            model_name, sl.X_b1, sl.c_b1, sl.X_te, preprocess=preprocess
        ))

    if mechanism == "uncalibrated" and k == 0:
        c_hat = np.exp(b1_log_preds)
        met = resolution_metrics(sl.c_te, c_hat)
        return {
            "gas": sl.gas_name, "batch": sl.batch, "c_min": sl.c_lo, "c_max": sl.c_hi,
            "model": model_name, "mechanism": mechanism, "protocol": "full_slice",
            "preprocess": preprocess, "k": 0, "n_cal_mean": 0.0,
            "n_test_mean": float(len(sl.c_te)), "n_test_conc_mean": float(sl.n_conc),
            "fallback_rate": 0.0,
            "mdare": met["mdare"], "rmse_log": met["rmse_log"], "sd_log": met["sd_log"],
            "bias_factor": met["bias_factor"], "r95_emp": met["r95_emp"], "r95_tot": met["r95_tot"],
            "r95_tot_q25": met["r95_tot"], "r95_tot_q75": met["r95_tot"],
        }

    draw_mets = []
    fallbacks = 0
    n_cals, n_tests, n_test_concs = [], [], []
    for seed in range(n_draws):
        cal_idx, test_idx = sample_calibration_split(sl.c_te, k, protocol=protocol, seed=seed)
        c_test = sl.c_te[test_idx]
        n_cals.append(len(cal_idx))
        n_tests.append(len(test_idx))
        n_test_concs.append(len(np.unique(c_test)))

        if mechanism == "uncalibrated":
            c_hat = np.exp(b1_log_preds[test_idx])
        elif mechanism == "output_cal":
            y_cal_hat, mode = apply_output_cal(
                b1_log_preds[cal_idx], np.log(sl.c_te[cal_idx]), b1_log_preds[test_idx]
            )
            if mode == "offset_fallback":
                fallbacks += 1
            c_hat = np.exp(y_cal_hat)
        elif mechanism == "augment":
            X_aug = np.vstack([sl.X_b1, sl.X_te[cal_idx]])
            c_aug = np.concatenate([sl.c_b1, sl.c_te[cal_idx]])
            c_hat = fit_predict_with_preprocess(
                model_name, X_aug, c_aug, sl.X_te[test_idx], preprocess=preprocess
            )
        elif mechanism == "fresh_only":
            X_cal, c_cal = sl.X_te[cal_idx], sl.c_te[cal_idx]
            if len(np.unique(c_cal)) < 2:
                # Single calibration concentration -> geometric mean prediction
                c_hat = np.full(len(test_idx), float(np.exp(np.log(c_cal).mean())), dtype=float)
            else:
                c_hat = fit_predict_with_preprocess(
                    model_name, X_cal, c_cal, sl.X_te[test_idx], preprocess=preprocess
                )
        draw_mets.append(resolution_metrics(c_test, c_hat))

    def _med(key: str) -> float:
        vals = [m[key] for m in draw_mets]
        return float(np.nanmedian(vals))

    tots = [m["r95_tot"] for m in draw_mets]
    return {
        "gas": sl.gas_name,
        "batch": sl.batch,
        "c_min": sl.c_lo,
        "c_max": sl.c_hi,
        "model": model_name,
        "mechanism": mechanism,
        "protocol": protocol,
        "preprocess": preprocess,
        "k": int(k),
        "n_cal_mean": float(np.mean(n_cals)),
        "n_test_mean": float(np.mean(n_tests)),
        "n_test_conc_mean": float(np.mean(n_test_concs)),
        "fallback_rate": float(fallbacks / n_draws),
        "mdare": _med("mdare"),
        "rmse_log": _med("rmse_log"),
        "sd_log": _med("sd_log"),
        "bias_factor": _med("bias_factor"),
        "r95_emp": _med("r95_emp"),
        "r95_tot": float(np.nanmedian(tots)),
        "r95_tot_q25": float(np.nanpercentile(tots, 25.0)),
        "r95_tot_q75": float(np.nanpercentile(tots, 75.0)),
    }
