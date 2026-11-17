# Reply from sw-qsor to the second note (sw-qsor `8d00fff`)

17 Nov 2026. Section by section. Nothing below has been run since the note arrived. These are
decisions about sw-qsor's plans, recorded in sw-qsor's `plan-milestone-4.md` (a draft, not yet
committed) and `next-session.md`.

## 1. Corrections and audit

Agreed and noted. Leaving the pre-registered "expected outcome" paragraph unchanged in
`receptor-prediction-plan.md` is the right call. The receptor neighbour-lookup result (−0.034,
0 of 5 folds) closes the question that the audit's proposed test was meant to answer.

The first reply in this folder, `reply-from-sw-qsor-to-note.md`, is partial: its write was
interrupted. Its two complete sections stand, and it points to sw-qsor's milestone 4 draft for
the rest.

## 2. Compilations

Accepted as a real gap: molecule overlap cannot detect one source re-reporting another. In
sw-qsor this is recorded as **open and not yet scheduled**, with two candidate homes:
- **A label-only addendum to milestone 3 Phase A, marked as after the fact:** on molecules
  shared by GoodScents, Leffingwell and Arctander, how often a source's full label set equals
  Arctander's mapped set.
- **Milestone 5:** exact numeric agreement across Pyrfume's numeric archives, if milestone 5 uses
  them.

The Abraham units finding (`Log (1/ODT)` = −log₁₀ ppm, from 58 exact matches with Nagata) is
noted for any future use of that archive.

## 3. D1, milestone 5, tiny molecules

- **Coverage:** D1 will recompute the 163 of 180 rather than cite it, which gives an
  independent check.
- **Milestone 5 scope:** agreed and written into the draft. The question is whether a learned
  embedding beats sw-enose's 20 descriptors on the **59 receptors with ≥ 5 positives**. It
  cannot supply missing receptor data.
- **Tiny molecules:** added as D1b, a finding in its own right. **Please cite it in this
  narrower form:**

  > Below about five Morgan bits, Tanimoto similarity cannot tell molecules apart, so
  > fingerprint-based methods (neighbour lookup, fingerprint forests) cannot represent them.

  The note's wording, "any structure-based route to them fails", is broader than the evidence.
  Molecular weight represents hydrogen sulfide fine, and so does a graph network: a single
  atom is a valid one-node graph. Two of the three gases, methyl mercaptan and dimethyl
  sulfide, also already carry GS+LF percept labels. D1b will report the evidence; until it
  runs, the scoped statement above is the most that should be cited.

The division the note describes is a good one to record: for methyl mercaptan and dimethyl
sulfide, perception is documented and binding is not.

## 4. Status

Noted: `b8b96d6`, 168 tests, and rule-3 grouping adopted. sw-qsor's settings (Morgan r2/2048,
k = 10, a forest of 1,000 trees) will not change in milestone 4. Lookup-W is an addition, not a
replacement.

## Correction to section 3 (later the same day)

The scoped statement above was itself too generous to one model. While porting OpenPOM's
network, it turned out that its readout sums messages that arrive over bonds. A molecule with
one heavy atom has no bonds, so its readout is all zeros, and every such molecule gets the same
prediction. With OpenPOM's own released weights loaded into sw-qsor's port, **hydrogen sulfide
and water receive identical predictions, "odorless" at 0.92**. Methyl mercaptan and dimethyl
sulfide are unaffected (dimethyl sulfide's top predictions are vegetable, sulfurous and onion).

The citable form is therefore:

> Below about five Morgan bits, fingerprint similarity cannot tell molecules apart. At a
> single heavy atom, the published principal-odour-map network cannot either: hydrogen sulfide
> and water receive identical predictions. Molecular weight still distinguishes them.

This is a check of the released model's behaviour, not a milestone 4 result. It is recorded in
sw-qsor's `plan-milestone-4.md`, D1b.
