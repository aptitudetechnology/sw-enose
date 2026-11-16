"""Bout detection on metal-oxide sensor signals (Schmuker, Bahr & Huerta 2016), in numpy.

A reimplementation, written from reading `plumy/bouts.py` and `plumy/SensorColumn.py` in
https://github.com/BioMachineLearning/exploiting_plume_structure (MIT licence, (c) 2014 Michael
Schmuker, Viktor Bahr; commit 56bce8d). Their code was read, not run. Choices copied from it,
including the odd ones:

- resample to 100 Hz by linear interpolation on a grid starting at 10 ms, after dropping
  duplicate time stamps (first kept);
- smooth with a *trailing* Gaussian window (pandas `rolling(10*std, win_type="gaussian")`), so
  the smoothed signal lags by about 5 std samples;
- first difference, then exponential moving average with the given half-life (pandas `ewm(...,
  adjust=False)`, which starts from the first valid value);
- a bout is a run where the filtered signal does not fall (`diff >= 0`); its amplitude is the
  filtered value at the end minus at the start. On raw resistance, which falls with gas, this
  is the recovering part of each dip in the derivative;
- the noise threshold is mean + 3 SD of amplitudes of bouts inside the clean-air window, pooled
  over every recording passed in; their helper drops the last baseline bout of each recording
  (`amps[first:last]`), and that is copied too.

Indices returned are into the filtered series, which starts `10*smooth_std` samples after the
resampled signal (first window filled plus one difference).
"""
import numpy as np

RATE_HZ = 100.0
HALFLIFE, SMOOTH_STD = 40, 30.0           # samples at 100 Hz: 0.4 s and 0.3 s (paper values)


def resample_linear(t_s, x, duration_s=260.0, rate_hz=RATE_HZ):
    """Linear interpolation onto a uniform grid t = 1/rate, 2/rate, ..., duration (as plumy)."""
    t_s = np.asarray(t_s, float)
    _, first = np.unique(t_s, return_index=True)          # drop duplicate stamps, keep first
    first = np.sort(first)
    grid = np.arange(1, int(round(duration_s * rate_hz)) + 1) / rate_hz
    x = np.asarray(x, float)
    if x.ndim == 1:
        return grid, np.interp(grid, t_s[first], x[first])
    return grid, np.column_stack([np.interp(grid, t_s[first], x[first, j]) for j in range(x.shape[1])])


def _gaussian_trailing(x, std):
    """pandas rolling(window=int(10*std), win_type='gaussian').mean(std=std), NaNs dropped."""
    w = int(10 * std)
    k = np.exp(-0.5 * ((np.arange(w) - (w - 1) / 2) / std) ** 2)
    k /= k.sum()
    return np.convolve(x, k[::-1], mode="valid")          # value at i uses x[i-w+1 .. i]


def _ewma(x, halflife):
    alpha = 1.0 - np.exp(np.log(0.5) / halflife)
    y = np.empty_like(x)
    y[0] = x[0]
    for i in range(1, len(x)):
        y[i] = (1 - alpha) * y[i - 1] + alpha * x[i]
    return y


def filtered(signal, halflife=HALFLIFE, smooth_std=SMOOTH_STD):
    """Smoothed, differenced, EWMA-filtered signal (plumy `smooth_time_deriv_ewma`)."""
    return _ewma(np.diff(_gaussian_trailing(np.asarray(signal, float), smooth_std)), halflife)


def bouts(y):
    """(starts, ends, amplitudes) of the runs where y does not fall (plumy `_compute_bouts`)."""
    up = (np.diff(y) >= 0).astype(int)
    change = np.diff(up)
    pos = np.flatnonzero(change > 0) + 1
    neg = np.flatnonzero(change < 0) + 1
    if len(pos) == 0 or len(neg) == 0:
        return np.array([], int), np.array([], int), np.array([])
    if pos[0] > neg[0]:
        neg = neg[1:]
    n = min(len(pos), len(neg))
    pos, neg = pos[:n], neg[:n]
    return pos, neg, y[neg] - y[pos]


def baseline_amplitudes(starts, ends, amps, end_index):
    """Amplitudes of bouts inside (0, end_index), dropping the last one as plumy does."""
    inside = np.flatnonzero((starts > 0) & (ends < end_index))
    if len(inside) < 1:
        return np.array([])
    return amps[inside[0]:inside[-1]]


def threshold(baseline_amps):
    """mean + 3 SD of pooled clean-air bout amplitudes."""
    a = np.concatenate([np.asarray(b, float) for b in baseline_amps])
    return a.mean() + 3 * a.std()
