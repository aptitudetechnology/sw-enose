"""Loader for the Mid Sweden University H2S / methyl mercaptan multi-sensor dataset.

Hussain, M. (2023). Multi-sensor dataset for normal air, Methyl Mercaptan and Hydrogen Sulfide
gas classification. Mid Sweden University, doi 10.5878/7zs8-5611, CC BY 4.0. Fetch with
`scripts/fetch_miun_sulfur.sh` into data/miun_sulfur/ (gitignored).

Two of the three gases of oral malodour; the third, dimethyl sulfide, is not in it. These are
lab exposures in air, not breath, and at 2-25 ppm. Real breath holds these gases at 5-1,500 ppb
(`data/breath_vsc/`), so this dataset sits one to three orders of magnitude above the clinical
range and nothing measured on it transfers to breath without that caveat.

Verified from the file (17 Nov 2026), not from the record:
  - 654,440 rows at 1 Hz, one continuous timeline (no gaps, no duplicate stamps).
  - Columns: Time[sec], Sensor1-4[ppm], Humidity[%], Temperature[C], True_concentration[ppm],
    Labels (0 air, 1 CH3SH, 2 H2S). The four sensor outputs are already converted to ppm by the
    vendor or the authors; sensor models and type are not stated anywhere in the deposit.
  - 132 gas exposures over 5 s (76 CH3SH, 56 H2S), 2-25 ppm, humidity 20-50%, separated by air
    periods of 244 s to 12.5 h (median 27 min). Sensors 1-3 return to about zero between
    exposures; sensor 4 sits at about 0.7 ppm.
  - Concentrations overlap well between the gases (17 shared set-points), so concentration
    alone does not identify the gas.
  - **The gases run in blocks** (11 switches in 132 exposures), so a split by exposure leaks
    block identity; `blocks` numbers them for a leave-one-block-out split.
  - Within an exposure the response rises slowly and peaks about 70% of the way through; the
    2 ppm exposures never plateau.
  - One stray row (index 89855) is labelled air with a concentration of 4 ppm, at the edge of
    an H2S exposure. It is a single sample and is left as it is.
"""
from dataclasses import dataclass

import numpy as np

LABELS = {0: "air", 1: "CH3SH", 2: "H2S"}
MIN_RUN_S = 5


@dataclass(frozen=True)
class Exposure:
    label: int          # 1 CH3SH, 2 H2S
    ppm: float          # true concentration set-point
    humidity: float     # mean relative humidity during the exposure
    temperature: float
    start: int          # row index, inclusive
    end: int            # row index, exclusive
    pre_start: int      # the air period immediately before (empty if none)
    pre_end: int
    block: int          # index of the run of consecutive same-gas exposures


def load_miun(path):
    """The whole file as arrays. Pure text parsing; nothing in the file is executed."""
    A = np.loadtxt(path, delimiter=",", skiprows=1)
    assert A.shape[1] == 9, f"expected 9 columns, got {A.shape[1]}"
    return {"t": A[:, 0], "sensors": A[:, 1:5], "humidity": A[:, 5], "temperature": A[:, 6],
            "concentration": A[:, 7], "label": A[:, 8].astype(int)}


def exposures(data, min_run_s=MIN_RUN_S):
    """Gas exposures with the air period before each, and a block index.

    A run is a stretch with one label and one concentration set-point. Runs of at most
    min_run_s samples are ignored (they are transition glitches, not exposures).
    """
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
        out.append(Exposure(label=l, ppm=c, humidity=float(data["humidity"][s:e].mean()),
                            temperature=float(data["temperature"][s:e].mean()),
                            start=s, end=e, pre_start=ps, pre_end=pe, block=block))
    return out


def response(data, exp, baseline_s=120):
    """Peak sensor response of one exposure, above the air level just before it (4 values).

    baseline_s: how many seconds at the end of the preceding air period define the baseline.
    """
    S = data["sensors"]
    b0 = (S[max(exp.pre_start, exp.pre_end - baseline_s):exp.pre_end].mean(0)
          if exp.pre_end > exp.pre_start else np.zeros(S.shape[1]))
    return S[exp.start:exp.end].max(0) - b0


def pre_features(data, exp, window_s=120):
    """The same four channels measured in clean air before the exposure: the negative control.

    Level over the last window_s seconds of the air period, and its change across that window.
    Nothing here can carry information about a gas that has not been released.
    """
    S = data["sensors"]
    if exp.pre_end - exp.pre_start < 2 * window_s:
        return np.zeros(2 * S.shape[1])
    late = S[exp.pre_end - window_s:exp.pre_end]
    early = S[exp.pre_end - 2 * window_s:exp.pre_end - window_s]
    return np.r_[late.mean(0), late.mean(0) - early.mean(0)]
