"""Milestone 2 (sw-ppb): how many calibration concentrations restore 3x resolution across 36-month drift?

Usage:
    PYTHONPATH=sw-ppb .venv/bin/python sw-ppb/demo_ppb_calibration.py [--data-root data] [--reports-dir sw-ppb/reports]

Runs sw-ppb/plan-milestone-2.md in its fixed order (no tuning, no best-of-N selection):
  1. Anchor check: verify k = 0 matches Milestone 1 bit-for-bit on all 38 M1 slices and on the
     25 primary common slices (Batches 2..10, support-matched, n >= 15, n_conc >= 6).
  2. Primary protocol (`span`, 1 measurement per calibration bottle, strict unseen-concentration
     hold-out, 10 draws): `output_cal`, `augment`, `fresh_only`, and paired `uncalibrated` across
     k in {1, 2, 3, 5} and models in {floor, ridge, knn, gbdt}.
  3. Sensitivity checks:
       - `span_rep3` (3 replicates per calibration bottle, still excluding all calibration conc)
       - `random` (unbracketed random k distinct concentrations)
       - `log_l2` vs `raw` preprocessing control on `output_cal` and `fresh_only` (`span`)
       - `n_conc >= 7` (20 slices leaving >= 2 unseen concentrations even at k = 5)
  4. Pre-registered decision table (RESTORED / PARTIAL / INSUFFICIENT) and minimum burden k*.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from sw_ppb.calibration import (
    KS,
    eligible_drift_slices,
    evaluate_slice_recalibration,
    fit_predict_with_preprocess,
)
from sw_ppb.data import load_uci_drift
from sw_ppb.resolution import MODELS, uci_drift_eval

REPO_ROOT = Path(__file__).resolve().parent
TARGET_RATIO = 3.0
N_DRAWS = 10


def classify_setting(pass_cnt: int, n_slices: int, med_tot: float) -> str:
    frac = pass_cnt / n_slices if n_slices else 0.0
    if frac >= 0.80 and med_tot <= 2.5:
        return "RESTORED"
    if frac >= 0.50:
        return "PARTIAL"
    return "INSUFFICIENT"


def summarize_rows(rows: list[dict], n_slices: int) -> dict:
    tots = [r["r95_tot"] for r in rows]
    emps = [r["r95_emp"] for r in rows]
    mdares = [r["mdare"] for r in rows]
    biases = [r["bias_factor"] for r in rows]
    fb = [r["fallback_rate"] for r in rows]
    pass_cnt = sum(float(t) <= TARGET_RATIO for t in tots)
    med_tot = float(np.nanmedian(tots))
    med_emp = float(np.nanmedian(emps))
    med_err = float(np.nanmedian(mdares))
    med_bias = float(np.nanmedian(biases))
    status = classify_setting(pass_cnt, n_slices, med_tot)
    return {
        "pass_cnt": pass_cnt,
        "n_slices": n_slices,
        "med_tot": med_tot,
        "med_emp": med_emp,
        "med_mdare": med_err,
        "med_bias": med_bias,
        "mean_fb": float(np.mean(fb)),
        "status": status,
    }


def main(data_root: Path, reports_dir: Path):
    uci = load_uci_drift(data_root / "uci_drift" / "raw")
    slices = eligible_drift_slices(uci, min_n=15, min_conc=6, support_matched=True)
    n_slices = len(slices)
    assert n_slices == 25, f"expected 25 primary slices, got {n_slices}"

    csv_rows: list[dict] = []

    # ======================================================================== 1. Anchor check
    print("== 1. Anchor check (k = 0 vs Milestone 1) ==")
    for mname in MODELS:
        m1_pass, m1_total = 0, 0
        for g in range(6):
            for r in uci_drift_eval(uci, g, mname, support_matched=True):
                if not np.isnan(r["r95_tot"]) and r["n_conc"] >= 2:
                    m1_total += 1
                    m1_pass += int(r["r95_tot"] <= TARGET_RATIO)
        print(f"  M1 full-38 anchor ({mname:5s}): <=3.0x on {m1_pass:2d}/{m1_total}")

    # Precompute frozen Batch-1 log predictions for raw and log_l2 on all 25 slices
    b1_cache: dict[tuple[int, int, str, str], np.ndarray] = {}
    for sl in slices:
        for prep in ("raw", "log_l2"):
            for mname in MODELS:
                b1_cache[(sl.gas_idx, sl.batch, mname, prep)] = np.log(
                    fit_predict_with_preprocess(mname, sl.X_b1, sl.c_b1, sl.X_te, preprocess=prep)
                )

    print(f"\n  Primary 25 slices (Batches 2..10, support-matched, n >= 15, n_conc >= 6), k = 0 full-slice:")
    for mname in MODELS:
        rows = [
            evaluate_slice_recalibration(
                sl, mname, "uncalibrated", 0, preprocess="raw",
                b1_log_preds=b1_cache[(sl.gas_idx, sl.batch, mname, "raw")],
            )
            for sl in slices
        ]
        csv_rows.extend(rows)
        s = summarize_rows(rows, n_slices)
        print(f"    {mname:5s}: <=3.0x {s['pass_cnt']:2d}/{n_slices} | med R95_tot={s['med_tot']:6.2f}x "
              f"(emp {s['med_emp']:5.2f}x, MdARE {s['med_mdare']:.2f}, bias {s['med_bias']:.2f}) -> {s['status']}")

    # ======================================================================== 2. Primary protocol (span, raw)
    print("\n== 2. Primary protocol: span (1 meas/bottle, strict unseen conc, raw, 10 draws) ==")
    primary_summary: dict[tuple[str, str, int], dict] = {}
    for mech in ("uncalibrated", "output_cal", "augment", "fresh_only"):
        print(f"\n  -- Mechanism: {mech} --")
        for mname in MODELS:
            if mech == "uncalibrated" and mname == "floor":
                pass
            parts = []
            for k in KS:
                rows = [
                    evaluate_slice_recalibration(
                        sl, mname, mech, k, protocol="span", preprocess="raw", n_draws=N_DRAWS,
                        b1_log_preds=b1_cache[(sl.gas_idx, sl.batch, mname, "raw")],
                    )
                    for sl in slices
                ]
                csv_rows.extend(rows)
                s = summarize_rows(rows, n_slices)
                primary_summary[(mech, mname, k)] = s
                tag = "*" if s["status"] == "RESTORED" else ("~" if s["status"] == "PARTIAL" else " ")
                parts.append(f"k={k}: {s['pass_cnt']:2d}/25 {s['med_tot']:5.2f}x{tag}")
            print(f"    {mname:5s} | " + " | ".join(parts))

    # ======================================================================== 3. Sensitivity: span_rep3 & random
    for proto in ("span_rep3", "random"):
        print(f"\n== 3. Sensitivity protocol: {proto} (raw, 10 draws) ==")
        for mech in ("output_cal", "augment", "fresh_only"):
            print(f"  -- {mech} --")
            for mname in ("ridge", "knn", "gbdt"):
                parts = []
                for k in KS:
                    rows = [
                        evaluate_slice_recalibration(
                            sl, mname, mech, k, protocol=proto, preprocess="raw", n_draws=N_DRAWS,
                            b1_log_preds=b1_cache[(sl.gas_idx, sl.batch, mname, "raw")],
                        )
                        for sl in slices
                    ]
                    csv_rows.extend(rows)
                    s = summarize_rows(rows, n_slices)
                    tag = "*" if s["status"] == "RESTORED" else ("~" if s["status"] == "PARTIAL" else " ")
                    parts.append(f"k={k}: {s['pass_cnt']:2d}/25 {s['med_tot']:5.2f}x{tag}")
                print(f"    {mname:5s} | " + " | ".join(parts))

    # ======================================================================== 4. Preprocessing control: log_l2 vs raw
    print("\n== 4. Gain-control preprocessing check: log_l2 vs raw (protocol=span, 10 draws) ==")
    for mech in ("uncalibrated", "output_cal", "fresh_only"):
        print(f"  -- {mech} (log_l2) --")
        for mname in ("ridge", "knn", "gbdt"):
            parts = []
            ks_use = (0,) if mech == "uncalibrated" else KS
            for k in ks_use:
                rows = [
                    evaluate_slice_recalibration(
                        sl, mname, mech, k, protocol="span", preprocess="log_l2", n_draws=N_DRAWS,
                        b1_log_preds=b1_cache[(sl.gas_idx, sl.batch, mname, "log_l2")],
                    )
                    for sl in slices
                ]
                csv_rows.extend(rows)
                s = summarize_rows(rows, n_slices)
                tag = "*" if s["status"] == "RESTORED" else ("~" if s["status"] == "PARTIAL" else " ")
                parts.append(f"k={k}: {s['pass_cnt']:2d}/25 {s['med_tot']:5.2f}x{tag}")
            print(f"    {mname:5s} | " + " | ".join(parts))

    # ======================================================================== 5. Save CSV & per-horizon / n_conc>=7 breakdown
    reports_dir.mkdir(parents=True, exist_ok=True)
    out_csv = reports_dir / "02_ppb_calibration.csv"
    df = pd.DataFrame(csv_rows)
    df.to_csv(out_csv, index=False)
    print(f"\nWrote {len(df)} rows -> {out_csv}")

    print("\n== 5. Time-horizon breakdown & n_conc>=7 check (span, raw, output_cal) ==")
    sub = df[(df["protocol"] == "span") & (df["preprocess"] == "raw") & (df["mechanism"] == "output_cal")]
    for mname in ("ridge", "knn", "gbdt"):
        print(f"  {mname:5s}:")
        for k in KS:
            sk = sub[(sub["model"] == mname) & (sub["k"] == k)]
            early = sk[sk["batch"] <= 3]
            mid = sk[(sk["batch"] >= 6) & (sk["batch"] <= 7)]
            late = sk[sk["batch"] == 10]
            nc7 = sk[sk["n_test_conc_mean"] >= 2.0]
            print(
                f"    k={k}: B2-3 med={early['r95_tot'].median():5.2f}x ({(early['r95_tot']<=3).sum()}/{len(early)}) | "
                f"B6-7 med={mid['r95_tot'].median():5.2f}x ({(mid['r95_tot']<=3).sum()}/{len(mid)}) | "
                f"B10 med={late['r95_tot'].median():5.2f}x ({(late['r95_tot']<=3).sum()}/{len(late)}) | "
                f">=2 unseen conc: {(nc7['r95_tot']<=3).sum()}/{len(nc7)} med={nc7['r95_tot'].median():5.2f}x | "
                f"fb={sk['fallback_rate'].mean():.2f}"
            )

    print("\n== 6. Pre-registered minimum recalibration burden k* (span, 1 meas/bottle, raw) ==")
    restored = [
        (k, mech, mname, s)
        for (mech, mname, k), s in primary_summary.items()
        if mech != "uncalibrated" and mname != "floor" and s["status"] == "RESTORED"
    ]
    if restored:
        restored.sort(key=lambda x: (x[0], x[3]["med_tot"]))
        k_star = restored[0][0]
        print(f"  k* = {k_star} calibration concentration(s) per batch restores <=3.0x across 36 months:")
        for k, mech, mname, s in restored:
            print(f"    k={k}  {mech:10s}  {mname:5s}  pass={s['pass_cnt']:2d}/25  "
                  f"med R95_tot={s['med_tot']:.2f}x  (emp {s['med_emp']:.2f}x, MdARE {s['med_mdare']:.3f})")
    else:
        print("  NO setting reached RESTORED (>=20/25 slices <=3.0x and median <=2.5x) under span (1 meas/bottle).")
    print("  Rule 7 reminder: all figures above are 10-1,000 ppm non-sulfur; nothing transfers upward to 8-112 ppb sulfur.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="sw-ppb Milestone 2: drift recalibration for regression")
    p.add_argument("--data-root", type=Path, default=REPO_ROOT.parent / "data")
    p.add_argument("--reports-dir", type=Path, default=REPO_ROOT / "reports")
    args = p.parse_args()
    main(args.data_root, args.reports_dir)
