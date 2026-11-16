# Dennler et al. 2025, "Neuromorphic principles for machine olfaction": full reading

Dennler N, True A, van Schaik A, Schmuker M. *Neuromorph. Comput. Eng.* 5 (2025) 023001,
doi 10.1088/2634-4386/add0dc. Open access, CC BY 4.0. PDF: `sources/Dennler_2025_Neuromorph._Comput._Eng._5_023001.pdf`
(obtained by the user). Read in full on 16 Nov 2026: 9 pages of text and 143 references. The
supplementary table (sensor counts per e-nose) was not read.

Until now it was listed as "the single most important unread source" in the prior-art report,
which had read only its abstract.

## What kind of paper it is

A **Perspective**, not a systematic review. It argues that odour signals suit event-driven
(spiking, send-on-delta) processing, then surveys neuromorphic olfaction work by mechanism. It
does not benchmark anything, compare methods quantitatively, or recommend datasets or evaluation
protocols. It states that no new data were analysed.

## Its argument (as stated by the authors; not checked here)

1. **Odour signals are not bandlimited.** Turbulent plumes have power-law concentration spectra
   (−2/3 slope) over five orders of magnitude in frequency (their figure 1b; one curve is the UCI
   wind-tunnel data we use, Vergara et al. 2013, at 1.18 m).
2. **They are temporally sparse.** Whiff durations and gaps follow power laws (−3/2; Celani 2014).
3. **Plume timing carries information** about source distance and direction: intermittency, bout
   rate, bout amplitude and slope.
4. **They are chemically sparse at natural concentrations.** At ppb and below, mammalian sensory
   neurons respond sparsely, some to a single odorant (Burton et al. 2022 eLife; Wachowiak et al.
   2025 J Neurosci). Broad combinatorial codes are a high-concentration (ppm) regime.
5. **So event-driven sampling fits olfaction**: change-detection (send-on-delta) events,
   level-crossing events, latency codes, or events that encode plume features (bout onsets).
6. **Key admission (section 4): "none of the reviewed studies in neuromorphic olfaction have
   emphasised speed."** Only recently have sensors approached animal timescales (their own
   high-speed e-nose, Dennler et al. 2024 Sci Adv).

## What it means for sw-enose

**Novelty (PLAUSIBLE, strengthened but not settled).** Every system it surveys processes gas
*sensor* signals with an architecture inspired by the bulb, antennal lobe or mushroom body: VLSI
bulb models (Pearce 2005, Koickal 2006/2007, Hsieh & Tang 2012), insect AL/MB networks (Schmuker
et al. 2014 PNAS, Diamond et al. 2016, Jürgensen et al. 2021), Raman 2006, Imam & Cleland 2020,
feed-forward and reservoir SNNs (Vanarse 2019–2022, Han 2022, Huo 2023, Yan 2023, Stasenko 2023).
**None starts from receptor affinity data or models air-to-mucus transfer**, which is what
sw-enose does. Limits on that reading: the paper only covers neuromorphic (spiking/event-based)
work, and sw-enose is not spiking, so a non-spiking simulation of the same kind could fall outside
its scope. Not found here is still a search gap, not evidence of absence.

Already in our prior-art notes: Raman 2006, Schmuker 2014, Diamond 2016, Pearce, Koickal,
Vanarse, Imam & Cleland and the critique. **New to us:** Jürgensen 2021 (Drosophila larva model,
same journal), Borthakur & Cleland 2019 (STDP, applied to drift), Jing 2017 (bulb-inspired e-nose
processing), Huo 2023, Yan 2023, Han 2022, Stasenko 2023, Pearce 2013 (moth macroglomerular
complex, rapid processing of sensor *transients*). None looks like a receptor-level simulation from
the titles, but none has been read.

**The wind-tunnel milestone.**
- It does not address the session leak we found, and gives no evaluation protocol beyond citing
  their critique of Imam & Cleland ("evaluation protocols are not conclusive").
- It supports question 1 as genuinely open: speed has not been the focus of any neuromorphic
  olfaction study they reviewed.
- Its send-on-delta change detector is the standard engineering form of "emphasise change". It
  belongs alongside the exponential high-pass in `temporal-plan.md` as a generic control.
- It points to work that uses **plume structure** in MOX recordings, which is what question 2
  needs: Schmuker, Bahr & Huerta 2016 (decoding source distance from bout features with MOX
  sensors, Sens. Actuators B 235:636), Drix & Schmuker 2021 (resolving fast transients with MOX
  sensors, ACS Sensors 6:688; Kalman-filtered bout onsets), Martinez et al. 2019 (blind
  deconvolution, Sensors 19:4029). Schmuker 2016 may use the same UCI wind-tunnel data and
  should be read before question 2 is designed (UNTESTED).
- **Possible cleaner dataset (UNTESTED):** Dennler et al. 2024 Sci Adv (high-speed miniaturised
  e-nose, ms response). Whether its data is public, and whether its presentations avoid a
  pre-release leak, is not known.

**Concentration regime.** Point 4 bears on the receptor and threshold work: our panels use M2OR
EC50s (often µM in the liquid), and natural odours are ppb in air. Burton et al. 2022 measured
odorant sensitivities across mouse bulb glomeruli and could be a source of real
concentration–response data (UNTESTED; mouse, not human).

## Leads added to the to-do

1. Read Schmuker, Bahr & Huerta 2016 before designing wind-tunnel question 2.
2. Check whether the Dennler et al. 2024 Sci Adv data is public and suitable for question 1.
3. Add a send-on-delta change detector as a second generic control for the temporal stages.
4. Skim the unread systems above for anything receptor-level (expected: none).
