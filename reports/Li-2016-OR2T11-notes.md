# Li et al. 2016, "Smelling Sulfur": OR2T11 and the breath sulfur gases

Li S, Ahmed L, Zhang R, Pan Y, Matsunami H, Burger JL, Block E, Batista VS, Zhuang H. *J. Am.
Chem. Soc.* 138 (2016) 13281-13288, doi 10.1021/jacs.6b06983. PDF in `sources/li2016.pdf`
(gitignored: ACS copyright). Main text read in full on 17 Nov 2026. **The Supporting
Information (Tables S1, S2, "EC50 data", Figures S2-S5) has not been obtained**; the main text
gives no EC50 values, only normalised dose-response plots.

## Measured findings (as reported)

- Screen: 330 human receptors against tert-butyl mercaptan (TBM). OR2T11 is the one human
  receptor with a strong **copper effect** (30 µM CuCl2 enhances the response; the chelator TEPA
  abolishes it). CuCl (Cu(I)) works like CuCl2. Silver (ionic or nanoparticle) can stand in for
  copper; OR2T11 also responds to silver alone.
- **Methanethiol activates OR2T11** in the presence of copper, as do ethanethiol, 1- and
  2-propanethiol, 1-butanethiol, all branched C4 thiols, some branched/cyclic C5 thiols, short
  dithiols, allyl mercaptan, MTMT and related disulfides, and the cyclic sulfide thietane.
- **OR2T11 does not respond to hydrogen sulfide** (tested as NaSH at pH 6): a measured negative.
- Not active: C5-C10 straight-chain thiols, and the alcohol counterparts of the active thiols.
- OR2W1 and OR2C1 respond to longer straight-chain thiols (C5-C8) without a copper effect;
  OR2W1 responds only weakly to C1-C4 thiols.
- Dimethyl sulfide is not named; "sulfides" are said to have been screened (details only in SI).
- Earlier metal screen: 35 mouse and 7 human receptors × 30 acids/amines showed no metal effect,
  so the copper effect looks restricted to a few thiol receptors.
- Computed (QM/MM, not measured) binding order: t-BuSH > i-PrSH > n-PrSH > EtSH > MeSH > AllSH
  > H2S. Two Cu(I) sites proposed, supported by mutagenesis.
- Thresholds quoted: TBM 0.029 ppb (human; Nagata); ethanethiol 0.05 ppb (Fischer 1887); spider
  monkey ethanethiol 0.00096 ppb.

## For sw-enose

- **Methyl mercaptan: closable**, if the SI gives an EC50 for methanethiol on OR2T11 with copper.
  It would be one receptor, so methyl mercaptan would activate a single channel in the model;
  copper would be an explicit condition (with copper: measured; without: response much reduced,
  size from the SI if given).
- **Hydrogen sulfide:** now a *measured* non-response at the one human thiol receptor known to
  use copper. Still no human receptor that responds to it. The model should keep refusing H2S,
  with this as the documented reason.
- **Dimethyl sulfide:** still no data; check the SI's sulfide list.
- Assay caveat: luciferase and GloSensor responses in HEK-derived cells, normalised to each
  receptor's maximum; the same kind of data as M2OR's EC50s, so compatible with the model.

## Next

Obtain the Supporting Information: ACS file `ja6b06983_si_001.pdf`, normally free on the
article page (https://pubs.acs.org/doi/10.1021/jacs.6b06983, "Supporting Information").
