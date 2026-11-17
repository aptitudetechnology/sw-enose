# What human breath actually contains of the three halitosis gases

`thresholds_ppb.csv`. Source and audit: `sources/OralChroma-Breath-VSC-Concentrations.md` and
`sources/AUDIT_OralChroma-Breath-VSC-Concentrations.md` (17 Nov 2026).

**The working range for a breath instrument is 5-1,500 ppb (0.005-1.5 ppm).** That span covers
the diagnostic cutoffs (8-112 ppb) and the severe clinical ceilings (about 1,025 ppb H2S,
430 ppb CH3SH, 679 ppb DMS). The OralChroma's own measurement range is 0-1,000 ppb.

Typical cohort means: healthy controls about 63 / 28 / 29 ppb; oral cancer patients about
274 / 122 / 32 ppb; tongue-coating halitosis medians about 188 / 92 / 10 ppb.

## Why this matters here

The public sensor dataset this project tested (`sw_enose/sulfur.py`, Hussain 2023) runs at
**2-25 ppm**, which is 18-250x above the diagnostic cutoffs at its lower bound and above the
OralChroma's ceiling throughout. `demo_sulfur.py` is therefore a gas-discrimination result, not
a breath result, and the project does not claim otherwise.

The three gases come from different places in the body, so their *ratio* is diagnostic in its
own right: CH3SH:H2S above about 3:1 suggests periodontitis (vendor presentation, small n),
and DMS dominates in blood-borne halitosis. That matches what `demo_sulfur.py` found from the
sensor side: identity is carried by the pattern across sensors, not by response size.

Receptor-level modelling of these gases remains impossible: see `data/li2016/`.
