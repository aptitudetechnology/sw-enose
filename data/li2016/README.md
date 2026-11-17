# Li et al. 2016: OR2T11 thiol data

Source: Li S, Ahmed L, Zhang R, Pan Y, Matsunami H, Burger JL, Block E, Batista VS, Zhuang H.
"Smelling Sulfur: Copper and Silver Regulate the Response of Human Odorant Receptor OR2T11 to
Low-Molecular-Weight Thiols." J. Am. Chem. Soc. 138 (2016) 13281-13288, doi 10.1021/jacs.6b06983,
and its Supporting Information (ja6b06983_si_001.pdf). PDFs are in `sources/` (not committed).

`or2t11_ec50.csv`: Table S2, transcribed by hand and checked against the text extraction
(provenance: measured). Not in M2OR (checked 17 Nov 2026).

## The three breath gases (read from the SI figures, not a table)

- **Methanethiol** (supplied as sodium thiomethoxide): GloSensor real-time assay, Figure S3A,
  **one concentration only, 300 uM**. With 30 uM CuCl2 the response reaches roughly 0.9 of
  OR2T11's maximum (normalised to its TBM response); with silver about 0.4 by 33 min; with no
  metal about 0. Values read by eye from the plot. **No dose-response, so no EC50.** (The
  caption says colloidal silver was used for methanethiol; the panel legend shows Cu and Ag.)
- **Hydrogen sulfide** (as NaSH, pH 6.1-6.2): no response in Figure S3A (300 uM, with Cu or Ag)
  or Figure S5 (dose-response to 100 uM, with or without Cu). Measured negative.
- **Dimethyl sulfide**: not in the compound list (Table S1). Not tested.

## Can a methanethiol EC50 be predicted from the 13 measured ones? No.

`demo_or2t11_ec50.py` (17 Nov 2026), rules fixed before running. Leave-one-out over the 13
values: the best descriptor model is 1.8x off at the median against 3.0x for predicting the
geometric mean, worst case 7.4x. But methanethiol (1 carbon) lies below every compound
measured, so the test that matters is extrapolation: train on the C3-C5 monothiols and predict
ethanethiol (C2, measured 24.0 uM). Every model fails, by 3x to 15x. The reason is in the data:
among the training monothiols EC50 *rises* with size (C3 4.2, C4 10.2, C5 28.2 uM geometric
mean), so any fit predicts a smaller thiol to be more potent, while ethanethiol is in fact the
second weakest at 24.0 uM. Across all 8 monothiols size explains nothing (r = +0.27).

So a predicted EC50 for methanethiol would be an invention dressed as a calculation. The model
keeps refusing it. What is usable from Li et al. stays qualitative: methanethiol activates
OR2T11 strongly at 300 uM with copper and not at all without it.

## Does the published QM/MM calculation predict potency? No.

Li et al. built a homology model of OR2T11, found two copper sites, confirmed them by
mutagenesis, and computed QM/MM binding energies for 11 sulfur compounds (SI Table S4,
transcribed in `demo_or2t11_ec50.py`). Nine of those also have a measured EC50 in Table S2, so
the calculation can be scored against the measurement:

- Correlation of binding energy with log10 EC50: Pearson +0.27 (p = 0.48), Spearman +0.18
  (p = 0.64). Stronger binding should mean a lower EC50; it does not.
- **Hydrogen sulfide is computed at -24.6 kcal/mol**, binding more strongly than
  3-methylbutane-2-thiol (-12.8, EC50 28.2 uM) and 2-methylpropane-1-thiol (-22.2, EC50
  9.1 uM), both of which respond. H2S produces no response at all. The calculation would have
  predicted a working odorant.

Binding energy is not potency: an EC50 from a cell assay also depends on how binding becomes
signalling, which this calculation does not model. So neither route to a computed answer works
for methanethiol, and modelling the biochemistry in software is not a way around the missing
measurement.

## Caveats

- Copper-free EC50s are all >100 uM: OR2T11 needs copper (or silver) to respond. How much copper
  is free in human nasal mucus is not known to this project, so any use must state the copper
  condition.
- One receptor. Other human thiol receptors (OR2W1, OR2C1) respond to longer thiols without
  copper (Figure S2), with no EC50 tabulated.
