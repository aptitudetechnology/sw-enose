"""Change-emphasising front ends for time-varying sensor signals, for comparison on one task.

The wind-tunnel milestone asks whether the biomimetic stages that act on *change over time*
(short-term synaptic depression, adaptation) do anything an engineered filter does not. To make
that a fair question, every front end here takes the same smoothed input and returns a signal of
the same shape, so the downstream steps (bout detection, regression) can be held identical and
only this stage varies. See `temporal-plan.md`.

The engineered comparison is Schmuker, Bahr & Huerta 2016's cascaded filter, which lives in
`sw_enose.plume` because it came with that paper's reproduction.

Units: a metal-oxide sensor's resistance *falls* when gas arrives, so `relative_response` turns a
resistance trace into a non-negative quantity that rises with gas, the analogue of a receptor
neuron's firing rate. Converting that to spikes/s needs a scale factor that nothing measures:
`RATE_SCALE_HZ` is a stated guess, swept in the demo, and labelled synthetic wherever it is used.
"""
import numpy as np

from .depression import NAGEL_2015_F, NAGEL_2015_TAU_MS, depress

RATE_SCALE_HZ = 100.0     # synthetic: firing rate a full-scale (100%) resistance drop stands for
SPONT_FRACTION = 0.1      # synthetic: spontaneous rate, as a fraction of RATE_SCALE_HZ


def relative_response(resistance, baseline):
    """Fractional fall in resistance below baseline: rises with gas, signed.

    Not clipped at zero. In clean air the trace fluctuates either side of zero, and that
    fluctuation is what sets the noise threshold for bout detection downstream; clipping it
    away flattens the baseline and leaves the threshold meaningless (it cut bout counts by about
    an order of magnitude when this module first did it). Non-negativity is a requirement of the
    firing-rate models only, and `synaptic_depression` handles it by adding a spontaneous rate.
    """
    b = np.where(np.asarray(baseline, float) > 0, baseline, 1.0)
    return (b - np.asarray(resistance, float)) / b


def gaussian_smooth(x, std_samples):
    """Trailing Gaussian window, as plumy's pandas rolling(win_type='gaussian') does.

    Returns len(x) - int(10*std) + 1 samples: the filter is causal, so the first window is
    dropped rather than padded.
    """
    w = int(10 * std_samples)
    k = np.exp(-0.5 * ((np.arange(w) - (w - 1) / 2) / std_samples) ** 2)
    k /= k.sum()
    x = np.asarray(x, float)
    if x.ndim == 1:
        return np.convolve(x, k[::-1], mode="valid")
    return np.column_stack([np.convolve(x[:, j], k[::-1], mode="valid") for j in range(x.shape[1])])


def identity(x, **_):
    """No change-emphasis: the control that says what the smoothed signal alone supports."""
    return np.asarray(x, float)


def exp_highpass(x, dt_s, tau_s):
    """x minus its exponential moving average: the generic 'emphasise change' stage.

    The non-biological analogue named in temporal-plan.md. One pole, causal.
    """
    x = np.asarray(x, float)
    a = 1.0 - np.exp(-dt_s / tau_s)
    lp = np.empty_like(x)
    lp[0] = x[0]
    for t in range(1, len(x)):
        lp[t] = lp[t - 1] + a * (x[t] - lp[t - 1])
    return x - lp


def adaptation(x, dt_s, tau_s, strength=1.0):
    """Subtractive adaptation with a time constant: x - strength * (its moving average).

    strength = 1 is complete adaptation (exp_highpass); below 1 leaves a sustained component.
    """
    return np.asarray(x, float) - strength * (np.asarray(x, float) - exp_highpass(x, dt_s, tau_s))


def synaptic_depression(x, dt_s, rate_scale_hz=RATE_SCALE_HZ, spont_fraction=SPONT_FRACTION,
                        f=NAGEL_2015_F, tau_ms=NAGEL_2015_TAU_MS):
    """Nagel 2015 short-term depression applied to a signed response trace.

    The trace is turned into a firing rate as spont + rate_scale_hz * x, floored at zero, then
    passed through the measured depression model, and the result is returned on the original
    scale with the spontaneous level removed again. Real receptor neurons fire spontaneously,
    so the offset is what keeps clean-air fluctuation from being clipped flat; neither it nor
    rate_scale_hz is measured by anything, and both are swept where they matter.
    """
    x = np.asarray(x, float)
    flat = x[:, None] if x.ndim == 1 else x
    spont = spont_fraction * rate_scale_hz
    rate = np.clip(spont + flat * rate_scale_hz, 0.0, None)
    out = (depress(rate, r=1 - f, tau_ms=tau_ms, dt_ms=dt_s * 1000.0) - spont) / rate_scale_hz
    return out[:, 0] if x.ndim == 1 else out
