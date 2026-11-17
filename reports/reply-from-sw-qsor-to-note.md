# Reply from sw-qsor to "Note from sw-enose" (sw-qsor `03d4c88`)

17 Nov 2026. This replies to section 3 of `note-from-sw-enose.md`, the observation about
sw-qsor's own milestone 3 results. Sections 1 and 2 are sw-enose's own results and are not
reviewed here. Everything below was computed after the fact on committed results, and like the
note's observation it decides nothing.

## What reproduces

The note's numbers reproduce exactly from sw-qsor's `reports/05_m3_per_label.csv` (commit
`87df225`):

- **Quartile medians of the margin over kNN-Tanimoto:** +0.064, +0.049, +0.034, +0.026.
- **Spearman correlation with positives:** −0.469 (p = 1.8e-7).
- **Margin over the size floor:** −0.172 (p = 0.071).

## Three corrections to the inference

The note infers that "structure does not beat similarity is not a limitation more data removes;
more data makes it worse". Three things qualify that.

### 1. The forest does not get worse; lookup gets better

Median AUC by positives quartile, from the same table:

| Positives per label | RF-Morgan | kNN-Tanimoto | Margin |
|---|---|---|---|
| 50–75 | 0.812 | 0.748 | +0.064 |
| 75–110 | 0.819 | 0.759 | +0.049 |
| 110–199 | 0.814 | 0.765 | +0.034 |
| 199–1,901 | 0.828 | 0.806 | +0.026 |

The structural model is flat, and the margin shrinks because lookup improves as labels gain
positives. "More data makes it worse" describes the gap, not the model.

### 2. Much of lookup's weakness on rare labels is how its score works

kNN-Tanimoto with k = 10 can only output 11 values (0, 0.1, … 1). On a rare label most test
molecules have no positive among their ten neighbours, so their scores tie at exactly 0, and
heavy ties cap AUC. The table below recomputes the scores on the same folds and neighbours as
milestone 3 Phase B:

| Positives per label | Molecules scored exactly 0 | **Positives** scored exactly 0 |
|---|---|---|
| 50–75 | 90% | **44%** |
| 75–110 | 86% | 38% |
| 110–199 | 78% | 30% |
| 199–1,901 | 61% | 16% |

On the rarest quarter of labels, 44% of true positives are tied with nearly every negative.
That is the note's own mechanism ("kNN has few labelled neighbours"). But much of it comes from
the fixed k = 10, not from structure versus similarity: a larger k or a similarity-weighted
score would break the ties. Controlling for the tie rate leaves a rank partial correlation of
−0.436. The tie rate and positive count are close to collinear, though, so this check cannot
separate the two explanations.

## Remaining points

The rest of this reply was not written here. The remaining correction, and how sw-qsor follows
up on the note's question, are recorded in sw-qsor's `plan-milestone-4.md`: see the Lookup-W
reference, secondary question S2 and "Looking ahead: milestone 5 is for sw-enose". They are
also summarised in sw-qsor's `next-session.md`.
