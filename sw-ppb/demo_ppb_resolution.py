"""Milestone 1 (sw-ppb): can a metal-oxide sensor array resolve a 3x concentration ratio?

Usage:
    python demo_ppb_resolution.py [--data-root ../data] [--reports-dir reports]

Runs sw-ppb/plan.md in its fixed order (no tuning, no best-of-N selection):
  1. Counting (UCI Drift 13,910 rows / 10 batches / 6 gases; MIUN Sulfur 132 exposures / 2 gases).
  2. Within-batch quantification (UCI: 5-fold repeatability + interior leave-one-concentration-out)
     and leave-one-block-out quantification (MIUN), with geometric-mean floor and MIUN clean-air
     pre_features negative control.
  3. Cross-batch drift degradation (UCI: train Batch 1 -> test Batches 2..10, support-matched
     and full-range) and chronological forward split (MIUN, 7.5-day span).
  4. Humidity & temperature analysis (MIUN: env-only floor, sensors-only, sensors+env, residual r).
  5. Pre-registered decision rule (Closed / Not ruled out / Inconclusive) under Rule 7.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from sw_ppb.data import (
    DRIFT_GASES,
    MIUN_LABELS,
    load_miun,
    load_uci_drift,
    miun_exposures,
    miun_pre_features,
    miun_response,
)
from sw_ppb.resolution import (
    MODELS,
    miun_block_cv,
    miun_forward_split,
    resolution_metrics,
    uci_drift_eval,
    uci_within_batch_eval,
)

REPO_ROOT = Path(__file__).resolve().parent
TARGET_RATIO = 3.0


def main(data_root: Path, reports_dir: Path):
    uci = load_uci_drift(data_root / "uci_drift" / "raw")
    miun_raw = load_miun(data_root / "miun_sulfur" / "DATASET01.csv")
    exps = miun_exposures(miun_raw)
    csv_rows = []

    # ======================================================================== 1. Counting
    print("== 1. Counting ==")
    print("UCI Drift (16 MOX sensors, 128 features, 10 batches over 36 months; ppmv):")
    print("  NOTE: UCI page gas-name order carries the caveat documented in sw_enose/sensors.py.")
    for g, gname in enumerate(DRIFT_GASES):
        m = uci["gas"] == g
        c = uci["conc"][m]
        b = uci["batch"][m]
        b_counts = [int((b == k).sum()) for k in range(1, 11)]
        b_uniq = [int(len(np.unique(c[b == k]))) for k in range(1, 11)]
        elig = sum((n >= 15 and u >= 3) for n, u in zip(b_counts, b_uniq))
        print(f"  {g+1} {gname:12s}: n={int(m.sum()):4d}, uniq_conc={len(np.unique(c)):2d}, "
              f"range=[{c.min():4.1f}, {c.max():6.1f}] ppm, <10ppm={int((c < 10).sum()):3d}, "
              f"eligible_batches={elig}/10 (uniq/batch={b_uniq})")

    print("\nMIUN Sulfur (4 vendor-ppm sensors, 654,440 1-Hz rows -> 132 exposures over 7.5 days; ppm):")
    for lab in (1, 2):
        gex = [e for e in exps if e.label == lab]
        ppms = np.array([e.ppm for e in gex])
        blks = sorted({e.block for e in gex})
        hums = np.array([e.humidity for e in gex])
        temps = np.array([e.temperature for e in gex])
        print(f"  {MIUN_LABELS[lab]:6s}: exposures={len(gex):2d}, blocks={len(blks)}, "
              f"uniq_conc={len(np.unique(ppms)):2d}, range=[{ppms.min():.1f}, {ppms.max():.1f}] ppm, "
              f"RH=[{hums.min():.1f}, {hums.max():.1f}]%, T=[{temps.min():.1f}, {temps.max():.1f}]C")
    print("  Low-decade check: ZERO public measurements in clinical 8-112 ppb range (lowest = 1.0 ppm UCI, 2.0 ppm MIUN).")

    # ======================================================================== 2. UCI Within-batch
    print("\n== 2. UCI Drift: within-batch resolution (eligible batches: n >= 15 and >= 3 distinct conc) ==")
    uci_within_summary = {m: {"5fold": [], "loco": []} for m in MODELS}
    for mode in ("5fold", "loco"):
        print(f"\n  -- Mode: {mode} ({'repeatability at known conc' if mode == '5fold' else 'interior leave-one-conc-out interpolation'}) --")
        for g, gname in enumerate(DRIFT_GASES):
            per_model = {m: {"r95_emp": [], "r95_tot": [], "mdare": []} for m in MODELS}
            used_batches = 0
            for b in range(1, 11):
                mask = (uci["gas"] == g) & (uci["batch"] == b)
                if mask.sum() < 15 or len(np.unique(uci["conc"][mask])) < 3:
                    continue
                used_batches += 1
                Xg, cg = uci["X"][mask], uci["conc"][mask]
                for mname in MODELS:
                    ct, cp = uci_within_batch_eval(Xg, cg, mname, mode=mode, seed=0)
                    met = resolution_metrics(ct, cp)
                    per_model[mname]["r95_emp"].append(met["r95_emp"])
                    per_model[mname]["r95_tot"].append(met["r95_tot"])
                    per_model[mname]["mdare"].append(met["mdare"])
                    csv_rows.append({
                        "dataset": "uci", "eval": f"within_{mode}", "gas": gname,
                        "batch": b, "model": mname, "c_min": float(cg.min()), "c_max": float(cg.max()),
                        **met,
                    })
            parts = []
            for mname in MODELS:
                med_emp = float(np.nanmedian(per_model[mname]["r95_emp"]))
                med_tot = float(np.nanmedian(per_model[mname]["r95_tot"]))
                med_err = float(np.nanmedian(per_model[mname]["mdare"]))
                uci_within_summary[mname][mode].append(med_emp)
                parts.append(f"{mname}:{med_emp:.2f}x(tot {med_tot:.2f}x, MdARE {med_err:.2f})")
            print(f"    {gname:12s} ({used_batches:2d} batches): " + " | ".join(parts))

    # ======================================================================== 3. UCI Drift (Batch 1 -> 2..10)
    print("\n== 3. UCI Drift: degradation with time (train Batch 1 -> test Batches 2..10, support-matched) ==")
    for mname in MODELS:
        print(f"\n  -- Model: {mname} (Batch 1 -> Batches 2..10, support-matched) --")
        for g, gname in enumerate(DRIFT_GASES):
            rows = uci_drift_eval(uci, g, mname, support_matched=True)
            b1_mask = (uci["gas"] == g) & (uci["batch"] == 1)
            c_lo, c_hi = float(uci["conc"][b1_mask].min()), float(uci["conc"][b1_mask].max())
            for r in rows:
                csv_rows.append({
                    "dataset": "uci", "eval": "drift_b1_support", "gas": gname,
                    "batch": r["batch"], "model": mname, "c_min": c_lo, "c_max": c_hi,
                    "n": r["n_used"], "mdare": r["mdare"], "rmse_log": r["rmse_log"],
                    "sd_log": r.get("sd_log", np.nan), "bias_factor": r["bias_factor"],
                    "r95_emp": r["r95_emp"], "r95_tot": r["r95_tot"],
                })
            # Show Batch 2, median over Batches 2..5 (early), median over Batches 6..10 (late), and Batch 10
            valid = [r for r in rows if not np.isnan(r["r95_tot"]) and r["n_conc"] >= 2]
            early = [r for r in valid if r["batch"] <= 5]
            late = [r for r in valid if r["batch"] >= 6]
            b2 = next((r for r in rows if r["batch"] == 2), None)
            b10 = next((r for r in rows if r["batch"] == 10), None)
            pass_cnt = sum(r["r95_tot"] <= TARGET_RATIO for r in valid)
            print(f"    {gname:12s} [{c_lo:4.0f}-{c_hi:4.0f}]: "
                  f"b2 tot={b2['r95_tot']:5.2f}x(emp {b2['r95_emp']:4.2f}x, bias {b2['bias_factor']:.2f}) | "
                  f"b2-5 med={np.median([r['r95_tot'] for r in early]):5.2f}x | "
                  f"b6-10 med={np.median([r['r95_tot'] for r in late]):6.2f}x | "
                  f"b10={b10['r95_tot']:6.2f}x(bias {b10['bias_factor']:.2f}) | <=3x: {pass_cnt}/{len(valid)}")

    # Compare full-range vs support-matched on Batch 10 for gbdt/knn to show why support-matching mattered
    print("\n  (Diagnostic: Batch 10 full-range vs support-matched R95_tot for GBDT):")
    for g, gname in enumerate(DRIFT_GASES):
        sup = uci_drift_eval(uci, g, "gbdt", support_matched=True)[-1]
        ful = uci_drift_eval(uci, g, "gbdt", support_matched=False)[-1]
        print(f"    {gname:12s}: support-matched n={sup['n_used']:3d} tot={sup['r95_tot']:6.2f}x | "
              f"full-range n={ful['n_used']:3d} tot={ful['r95_tot']:6.2f}x")

    # ======================================================================== 4. MIUN Sulfur (2-25 ppm)
    print("\n== 4. MIUN Sulfur: leave-one-block-out CV & humidity/temperature (2-25 ppm, 7.5-day span) ==")
    miun_lobo_emp = {}
    for lab in (1, 2):
        gname = MIUN_LABELS[lab]
        gex = [e for e in exps if e.label == lab]
        X_sens = np.array([miun_response(miun_raw, e) for e in gex])
        X_env = np.array([[e.humidity, e.temperature] for e in gex])
        X_both = np.hstack([X_sens, X_env])
        X_pre = np.array([miun_pre_features(miun_raw, e) for e in gex])
        c = np.array([e.ppm for e in gex])
        blks = np.array([e.block for e in gex])

        print(f"\n  -- {gname} ({len(gex)} exposures, {len(np.unique(blks))} blocks, [{c.min():.1f}, {c.max():.1f}] ppm) --")
        for ftag, Xf in [("sensors", X_sens), ("sensors+env", X_both), ("env_only", X_env), ("pre_air_ctrl", X_pre)]:
            parts = []
            for mname in MODELS:
                if ftag != "sensors" and mname == "floor":
                    continue
                ct, cp = miun_block_cv(Xf, c, blks, mname)
                met = resolution_metrics(ct, cp)
                parts.append(f"{mname}:{met['r95_emp']:.2f}x(tot {met['r95_tot']:.2f}x, MdARE {met['mdare']:.2f})")
                if ftag == "sensors":
                    miun_lobo_emp[(gname, mname)] = met
                csv_rows.append({
                    "dataset": "miun", "eval": f"lobo_{ftag}", "gas": gname,
                    "batch": 0, "model": mname, "c_min": float(c.min()), "c_max": float(c.max()),
                    **met,
                })
                # Residual correlation with humidity & temperature for sensors-only
                if ftag == "sensors" and mname in ("ridge", "gbdt"):
                    res = np.log(cp / ct)
                    rh_r = float(np.corrcoef(res, X_env[:, 0])[0, 1])
                    t_r = float(np.corrcoef(res, X_env[:, 1])[0, 1])
                    parts[-1] += f"[r_RH={rh_r:+.2f},r_T={t_r:+.2f}]"
            print(f"    {ftag:13s}: " + " | ".join(parts))

        # Chronological forward split (earlier half of blocks -> later half, 7.5-day span)
        fparts = []
        for mname in MODELS:
            ct, cp = miun_forward_split(X_sens, c, blks, mname, support_matched=True)
            met = resolution_metrics(ct, cp)
            fparts.append(f"{mname}:{met['r95_emp']:.2f}x(tot {met['r95_tot']:.2f}x, bias {met['bias_factor']:.2f})")
            csv_rows.append({
                "dataset": "miun", "eval": "forward_chron", "gas": gname,
                "batch": 0, "model": mname, "c_min": float(ct.min()), "c_max": float(ct.max()),
                **met,
            })
        print(f"    forward_7.5d : " + " | ".join(fparts))

    # ======================================================================== 5. Decision Rule
    print("\n== 5. Pre-registered decision rule (target <= 3.0x at 95% confidence; Rule 7 applies) ==")
    for mname in ("ridge", "knn", "gbdt"):
        uci_5f = float(np.median(uci_within_summary[mname]["5fold"]))
        uci_lo = float(np.median(uci_within_summary[mname]["loco"]))
        ch3 = miun_lobo_emp[("CH3SH", mname)]["r95_tot"]
        h2s = miun_lobo_emp[("H2S", mname)]["r95_tot"]
        print(f"  {mname:5s}: UCI within-batch med R95_emp (5fold={uci_5f:.2f}x, loco={uci_lo:.2f}x) | "
              f"MIUN LOBO R95_tot (CH3SH={ch3:.2f}x, H2S={h2s:.2f}x)")

    # Check if ANY plain comparator achieves <= 3.0x within batch on UCI AND on MIUN
    uci_best_5f = min(float(np.median(uci_within_summary[m]["5fold"])) for m in ("ridge", "knn", "gbdt"))
    miun_h2s_best = min(miun_lobo_emp[("H2S", m)]["r95_tot"] for m in ("ridge", "knn", "gbdt"))
    miun_ch3_best = min(miun_lobo_emp[("CH3SH", m)]["r95_tot"] for m in ("ridge", "knn", "gbdt"))
    if uci_best_5f > TARGET_RATIO and miun_h2s_best > TARGET_RATIO and miun_ch3_best > TARGET_RATIO:
        verdict = "CLOSED (cannot resolve 3x even at ppm within batch)"
    else:
        verdict = "NOT RULED OUT AT PPM (Rule 7: says NOTHING about 8-112 ppb feasibility; see drift collapse above)"
    print(f"\nVERDICT: {verdict}")

    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / "01_ppb_resolution.csv"
    pd.DataFrame(csv_rows).to_csv(out, index=False)
    print(f"Written: {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-root", type=Path, default=REPO_ROOT.parent / "data")
    ap.add_argument("--reports-dir", type=Path, default=REPO_ROOT / "reports")
    args = ap.parse_args()
    main(args.data_root, args.reports_dir)
