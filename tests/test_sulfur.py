import os

import numpy as np
import pytest

from sw_enose import sulfur

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data/miun_sulfur/DATASET01.csv")


def _fake():
    """air 100 s, CH3SH 50 s at 5 ppm, air 100 s, H2S 50 s at 7 ppm, with a 3 s glitch run."""
    n = 303
    d = {"t": np.arange(n, dtype=float), "sensors": np.zeros((n, 4)),
         "humidity": np.full(n, 30.0), "temperature": np.full(n, 22.0),
         "concentration": np.zeros(n), "label": np.zeros(n, int)}
    d["label"][100:150] = 1; d["concentration"][100:150] = 5.0
    d["label"][250:300] = 2; d["concentration"][250:300] = 7.0
    d["label"][300:303] = 1; d["concentration"][300:303] = 9.0        # 3 s glitch, must be dropped
    d["sensors"][100:150] = 2.0; d["sensors"][250:300] = 3.0
    d["sensors"][:100] = 0.5                                           # air baseline
    d["sensors"][150:250] = 0.5
    return d


def test_exposures_segmentation_and_blocks():
    e = sulfur.exposures(_fake())
    assert [x.label for x in e] == [1, 2]
    assert [x.ppm for x in e] == [5.0, 7.0]
    assert [x.block for x in e] == [0, 1]                 # a switch starts a new block
    assert (e[0].start, e[0].end) == (100, 150)
    assert (e[0].pre_start, e[0].pre_end) == (0, 100)     # the air period before it


def test_response_subtracts_the_air_baseline():
    d = _fake()
    r = sulfur.response(d, sulfur.exposures(d)[0])
    assert np.allclose(r, 1.5)                            # peak 2.0 minus air 0.5


def test_blocks_count_only_switches():
    d = _fake()
    d["label"][250:300] = 1                               # same gas twice: one block
    assert [x.block for x in sulfur.exposures(d)] == [0, 0]


@pytest.mark.skipif(not os.path.exists(DATA), reason="dataset not fetched")
def test_real_file():
    d = sulfur.load_miun(DATA)
    assert len(d["t"]) == 654440 and np.all(np.diff(d["t"]) == 1)
    e = sulfur.exposures(d)
    assert len(e) == 132
    assert sum(x.label == 1 for x in e) == 76 and sum(x.label == 2 for x in e) == 56
    assert max(x.block for x in e) == 11                  # 12 blocks, 11 switches
