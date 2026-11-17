# Audit of `sources/OralChroma-Breath-VSC-Concentrations.md` (17 Nov 2026)

Deep-research result run by the project owner, on their own prompt, asking what human breath
actually contains of the three halitosis volatile sulfur compounds (VSCs) and whether the
2-25 ppm range of the Hussain sensor dataset is relevant to it. Unlike the two earlier Gemini
reports, this one **closes its question with sourced numbers**.

## Verification done here

- **The unit conversion was recomputed from first principles and is exact.** At 1 atm, molar
  volume 25.4501 L/mol (37 degC) and 24.4654 L/mol (25 degC); 1 ng/10 mL gives 74.68 / 52.90 /
  40.96 ppb for H2S / CH3SH / DMS at 37 degC, and the published mass cutoffs 1.5 / 0.5 /
  0.2 ng per 10 mL give 112.02 / 26.45 / 8.19 ppb. Every figure matches the report to the
  digit. This matters because the report's citation [19] for that arithmetic is a dead
  `unknown_url`; the arithmetic stands on its own.
- **One typo found.** The summary table's "Mass Cutoff (ng/10 mL)" column reads 1.55, 0.55,
  0.25. The correct values are 1.5, 0.5, 0.2, as the body text says and as the arithmetic
  confirms. A trailing citation marker appears to have merged into each number.
- Primary sources were **not** re-fetched. Most clinical rows cite PMC articles; several
  supporting claims cite vendor or distributor literature and the report labels them as such.

## What it establishes

| Claim | Status |
|---|---|
| Real breath VSCs sit at roughly 5-1,500 ppb (0.005-1.5 ppm) | ESTABLISHED, many cohorts |
| Diagnostic cutoffs 112 / 26 / 8 ppb (H2S / CH3SH / DMS) | ESTABLISHED (manufacturer standard, widely used) |
| Clinic-optimised cutoffs 26.5-30.5 / 6.5-10.5 / 2-7.5 ppb | One centre (Leuven), ROC-derived |
| Clinical maxima ~1,025 / ~430 / ~679 ppb | ESTABLISHED |
| The OralChroma's own range is 0-1,000 ppb | Vendor literature |
| CH3SH up to 2,000 ppb in severe periodontitis | Distributor document only; the report flags its own 44 ng normalisation as assuming a denominator the slide omits. Treat as an outer edge case, not a measurement. |
| H2S from tongue dorsum, CH3SH from periodontal pockets, DMS from blood-borne halitosis | ESTABLISHED |
| CH3SH:H2S ratio rises with pocket depth (0.37 at <3 mm to 6.10 at >6 mm) | Vendor presentation, small n (6-11 per group) |

## Consequence for this project

**The Hussain dataset is not a breath benchmark.** Its 2-25 ppm is 18-250x above the diagnostic
cutoffs at its *lower* bound, and above the OralChroma's measurement ceiling throughout. The
result in `demo_sulfur.py` is a valid gas-discrimination result and nothing more; it must not be
presented as evidence that a breath meter would work. Wording corrected in README.md,
to-do.md, `sw_enose/sulfur.py` and `demo_sulfur.py` on 17 Nov 2026.

A breath-relevant front end would have to work at **5-1,500 ppb**, three orders of magnitude
below what has been tested here, and no public sensor dataset in that range has been found.

One finding points the same way as our own: clinical practice separates the gases by **ratio**
(CH3SH:H2S above 3:1 suggests periodontitis), not by absolute level. `demo_sulfur.py`
independently found gas identity is carried by the pattern across sensors rather than response
size. Concentrations are recorded in `data/breath_vsc/`.
