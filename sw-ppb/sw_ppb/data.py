"""Pure-text loaders for UCI Gas Sensor Array Drift (dataset 270) and MIUN Sulfur (DATASET01).

Copied from ``sw-enose/sw_enose/sensors.py`` and ``sw-enose/sw_enose/sulfur.py`` and maintained
independently per ``sw-ppb/plan.md`` ("Deliverables"). Nothing here imports ``sw_enose``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

# Copied from sw_enose/sensors.py (with its documented caveat on UCI page gas-name order).
DRIFT_GASES = ("Ethanol", "Ethylene", "Ammonia", "Acetaldehyde", "Acetone", "Toluene")
DRIFT_BATCH_SIZES = (445, 1244, 1586, 161, 197, 2300, 3613, 294, 470, 3600)

# Copied from sw_enose/sulfur.py (Hussain 2023, doi:10.5878/7zs8-5611, CC BY 4.0).
MIUN_LABELS = {0: "air", 1: "CH3SH", 2: "H2S"}
MIN_RUN_S = 5


def load_uci_drift(directory: str | os.PathLike) -> dict[str, np.ndarray]:
    """Parse ``batch1.dat .. batch10.dat`` into ``X (n, 128)``, ``gas (0..5)``, ``conc (ppm)``, ``batch (1..10)``."""
    X, gas, conc, batch = [], [], [], []
    for b in range(1, 11):
        path = os.path.join(directory, f"batch{b}.dat")
        n_before = len(X)
        with open(path, encoding="ascii") as f:
            for line in f:
                parts = line.split()
                if not parts:
                    continue
                g, c = parts[0].split(";")
                row = np.zeros(128, dtype=float)
                for item in parts[1:]:
                    i, v = item.split(":")
                    row[int(i) - 1] = float(v)
                X.append(row)
                gas.append(int(g) - 1)
                conc.append(float(c))
                batch.append(b)
        got = len(X) - n_before
        if got != DRIFT_BATCH_SIZES[b - 1]:
            raise ValueError(f"batch {b}: {got} rows, expected {DRIFT_BATCH_SIZES[b - 1]}")
    return {
        "X": np.asarray(X, dtype=float),
        "gas": np.asarray(gas, dtype=int),
        "conc": np.asarray(conc, dtype=float),
        "batch": np.asarray(batch, dtype=int),
    }


@dataclass(frozen=True)
class Exposure:
    label: int          # 1 CH3SH, 2 H2S
    ppm: float          # true concentration set-point
    humidity: float     # mean relative humidity during exposure
    temperature: float  # mean temperature during exposure
    start: int
    end: int
    pre_start: int
    pre_end: int
    block: int          # contiguous same-gas block index


def load_miun(path: str | os.PathLike) -> dict[str, np.ndarray]:
    """Load MIUN ``DATASET01.csv`` (9 columns) as numpy arrays."""
    A = np.loadtxt(path, delimiter=",", skiprows=1)
    assert A.shape[1] == 9, f"expected 9 columns, got {A.shape[1]}"
    return {
        "t": A[:, 0],
        "sensors": A[:, 1:5],
        "humidity": A[:, 5],
        "temperature": A[:, 6],
        "concentration": A[:, 7],
        "label": A[:, 8].astype(int),
    }


def miun_exposures(data: dict[str, np.ndarray], min_run_s: int = MIN_RUN_S) -> list[Exposure]:
    """Extract contiguous gas exposures (> ``min_run_s`` seconds), ignoring 1-sample glitches."""
    lab, conc = data["label"], data["concentration"]
    key = lab * 1000 + np.round(conc * 10)
    bounds = np.flatnonzero(np.diff(key) != 0) + 1
    runs = [(int(lab[s]), float(conc[s]), int(s), int(e))
            for s, e in zip(np.r_[0, bounds], np.r_[bounds, len(key)]) if e - s > min_run_s]
    out, block, prev = [], -1, None
    for i, (l, c, s, e) in enumerate(runs):
        if l == 0:
            continue
        if l != prev:
            block += 1
        prev = l
        air = [r for r in runs[:i] if r[0] == 0]
        ps, pe = (air[-1][2], air[-1][3]) if air else (s, s)
        out.append(Exposure(
            label=l, ppm=c,
            humidity=float(data["humidity"][s:e].mean()),
            temperature=float(data["temperature"][s:e].mean()),
            start=s, end=e, pre_start=ps, pre_end=pe, block=block,
        ))
    return out


def miun_response(data: dict[str, np.ndarray], exp: Exposure, baseline_s: int = 120) -> np.ndarray:
    """Peak sensor response of one exposure above the preceding air baseline (4 values)."""
    S = data["sensors"]
    b0 = (S[max(exp.pre_start, exp.pre_end - baseline_s):exp.pre_end].mean(0)
          if exp.pre_end > exp.pre_start else np.zeros(S.shape[1]))
    return S[exp.start:exp.end].max(0) - b0


def miun_pre_features(data: dict[str, np.ndarray], exp: Exposure, window_s: int = 120) -> np.ndarray:
    """Clean-air negative control before each exposure (8 values: mean + trend)."""
    S = data["sensors"]
    if exp.pre_end - exp.pre_start < 2 * window_s:
        return np.zeros(2 * S.shape[1])
    late = S[exp.pre_end - window_s:exp.pre_end]
    early = S[exp.pre_end - 2 * window_s:exp.pre_end - window_s]
    return np.r_[late.mean(0), late.mean(0) - early.mean(0)]
