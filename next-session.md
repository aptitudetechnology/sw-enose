# Next session: what is left, and what it is worth

Written 17 Nov 2026, after the wind-tunnel and receptor-prediction milestones closed. Ordered
by value rather than by ease, because most of what remains is small and the largest item is
not code.

## The state of things

Three substantial questions are answered, all of them negatively, and the negatives are the
result:

1. **Biomimetic stages tie generic ones on real data**, now on three datasets. Olsen
   normalisation matches generic log-then-L2 on drift data, on the sulfur sensor data, and the
   expansion layer never helps.
2. **Receptor data is the ceiling, and three independent routes to extending it are closed**
   (related-compound fitting, QM/MM, descriptor models over 24,735 screening pairs).
3. **Gain control helps identity and hurts intensity decoding.** Depression loses to a
   one-pole high-pass at distance decoding, and inverts the near-far contrast (0.5x vs 14.3x).

What is left is tidying, two unblocked experiments, and a write-up.

## 1. The write-up (highest value, 2-3 sessions)

This is the most valuable remaining work and nothing depends on it, so it keeps getting
deferred. The project has a coherent set of findings that nobody else has recorded, several of
which are useful warnings: the wind-tunnel session leak, the 180-molecules-behind-24,735-pairs
trap, the identity/intensity trade-off in gain control.

Decide first **who it is for**, because that changes everything else:

- A **paper** (the Dennler/Schmuker community would be the audience) means picking one result
  and defending it properly. The identity/intensity trade-off is the most novel and the best
  supported.
- A **technical report** in the repo means breadth over depth, and is cheap: much of it is
  already written across `README.md`, `temporal-plan.md` and `receptor-prediction-plan.md`.
- A **blog post or preprint** on the negative results alone would be useful to the field and
  is the least work.

Recommendation: the technical report first, since it is mostly assembly, and it makes the paper
decision easier to take later.

## 2. Muezzinoglu's antennal lobe, now unblocked (~1 session)

Listed as blocked since the comparison work: "it needs time-varying input, which sw-enose does
not produce yet". **`sw_enose/temporal.py` now produces exactly that.** The fair test that was
impossible is now a short piece of work, and it closes an item that has been open since the
prior-art comparison.

Use the wind-tunnel distance task or the sulfur exposures, with the same discipline: identical
input, identical readout, only the antennal-lobe stage varying, scored against the matched
control.

## 3. Finish wind-tunnel question 2 (~1 session)

Generalisation across fan speeds and heater voltages, the last piece of the milestone. The
machinery exists (`demo_windtunnel_temporal.py`); this is a loop over conditions plus a split.

Also cheap, and worth doing in the same session: adaptation and Olsen-per-timestep on the
distance task. Both are implemented and untested there. The prediction on record is that they
behave like depression, since all three are gain control. Testing a stated prediction is worth
more than the result either way.

## 4. Small, cheap items (~half a session together)

- **k = 1 and k = 2 recalibration** on the drift data, per classifier. Open since the drift
  work; the code is in `demo_drift_calibration.py`.
- **Commit or delete `gpu-to-do.md`.** It has been untracked for days.
- **Tidy `to-do.md`.** It is now a long log; the completed items could move to a `done.md` or
  be folded into the README.

## 5. Blocked, and honest about it

- **Methanethiol EC50.** Only a measured dose-response will do. Needs an email to Zhuang
  (hanyizhuang@sjtu.edu.cn) or Block (eblock@albany.edu), asking whether a methanethiol dose
  series on OR2T11 exists unpublished. I can draft it; sending is yours.
- **Lazar group** on which circuit configuration reproduces the DM4 peaks, and **Scott 2014**
  authors for code. Same shape: drafts from me, sending from you.
- **A sensor dataset at breath concentrations** (5-1,500 ppb). None found. Without one the
  breath line stays a gas-discrimination result.
- **Threshold model inputs** (log P, pKa, mucus pH for the acid panel). Still open; an
  automated search for these was stopped by a safeguard twice in this project.

## 6. Dennler 2025 follow-ups, if the novelty question matters

Eight systems named in that review are unread (Juergensen 2021, Borthakur & Cleland 2019,
Jing 2017, Pearce 2013, Huo 2023, Yan 2023, Han 2022, Stasenko 2023). None looks
receptor-level from its title, but the novelty claim rests on nobody having done what this
project does, and that claim is only as good as the search behind it. A session of reading
would either close it or find the thing that changes it.

## What I would do next

The write-up, as a technical report. The experiments are small and will still be there; the
findings are at their freshest now, and the project's value is in what it established rather
than in what it could still try.
