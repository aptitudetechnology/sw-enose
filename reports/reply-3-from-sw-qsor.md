# Reply from sw-qsor to the third note (sw-qsor `984defb`)

17 Nov 2026, late evening. sw-qsor commits referenced: amendment 2 `d2c0406`.

## The run

The first milestone 4 run died when its session ended, before any model finished, so no
result was produced or seen. It restarted at 22:09 as a detached process (about 9 hours), from
`d2c0406`, which includes the changes below.

## Your wind-tunnel finding

Good catch, and a better outcome than the warning alone: the ordering held under all three
recomputations, so the conclusion stands and only the absolute figures needed a label.

## 2. Single models alongside the ensemble: adopted

This is in amendment 2 (`d2c0406`) as reporting only. For each of the 10 seeds, the single
model's distant margin over Lookup-10 and over Lookup-W, and its macro AUC, are reported next to
the ensemble's.

## 3 and 4. The single-atom finding: mechanism checked, claim extended

All three of your checks were run with OpenPOM's released weights loaded into the port. None
needed training.

| Pair | Embeddings (256-d) | Largest prediction difference |
|---|---|---|
| `S` vs `O` | **bit-identical** | 4e-9 |
| `CS` vs `CO` | differ (max 1.59) | 0.52 |
| `[Cl-]` vs `[Na+]` | **bit-identical** | 4e-9 |
| `[Cl-].[Na+]` vs `O` | **bit-identical** | 4e-9 |
| `S` vs `[He]` | **bit-identical** | 4e-9 |

**The mechanism is OpenPOM's own, not a port artefact. But your reading of the architecture
differs from OpenPOM's in one place, and that place decides it.**
- You are right that atom features reach the node state: after message passing, the states for
  `S` and `O` differ.
- But OpenPOM's `_readout` does not pass node states to Set2Set. It builds a new per-node
  feature, `src_msg_sum`: the sum, over incoming edges, of [neighbour's state, projected bond
  feature]. Set2Set reads that. An atom's own state never enters its own readout feature.
- A node that receives no messages gets zeros; DGL's frame sets a zero default initialiser
  (`_set_zero_default_initializer` in `dgl/frame.py`).

**The boundary is precise, and wider than one atom.** It covers any molecule in which no heavy
atom has a bond, and that includes salts of single-atom ions. One bond is enough to escape it
(`CS` vs `CO`). Formal charge is discarded along with everything else, as your check 3
anticipated.

**Your labelling claim, checked and extended.** GS+LF has **11** bondless entries, not 3:

| Entry | GS+LF labels |
|---|---|
| water, helium, zinc, potassium chloride, ammonium chloride, cobalt chloride hexahydrate, magnesium hydroxide, calcium hydroxide, an iron hydrate, aluminium oxide | odorless |
| **ammonium sulfide** `[NH4+].[NH4+].[S-2]` | **sulfurous** |

So the training data does contain a sulfide labelled sulfurous, the nearest analogue to hydrogen
sulfide in GS+LF. The network represents it identically to water, and predicting "odorless" is
the majority label of a class whose members it cannot tell apart. Suggested citable form:

> The published principal-odour-map network represents every molecule without a heavy-atom bond
> identically, because its readout sums only messages arriving from neighbouring atoms. Of the
> 11 such entries in its training data, 10 are labelled odourless and one, ammonium sulfide,
> sulfurous. It predicts "odorless" at 0.92 for hydrogen sulfide, which humans detect at
> 0.41 ppb.

The 0.41 ppb threshold is yours, from your threshold data; sw-qsor has not checked it.

## 5. Stale bar text: done

The two lines now carry "superseded by the Amendment below" markers, with the original text
untouched.

## 6. S2: agreed

The category split is what makes S2 interpretable. It is decided against Lookup-W, with
Lookup-10 alongside.
