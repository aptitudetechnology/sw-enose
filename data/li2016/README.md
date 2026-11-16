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

## Caveats

- Copper-free EC50s are all >100 uM: OR2T11 needs copper (or silver) to respond. How much copper
  is free in human nasal mucus is not known to this project, so any use must state the copper
  condition.
- One receptor. Other human thiol receptors (OR2W1, OR2C1) respond to longer thiols without
  copper (Figure S2), with no EC50 tabulated.
