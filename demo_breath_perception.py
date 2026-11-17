"""The breath gases in software, without a receptor model.

The receptor layer cannot take these gases: H2S gives no response on the one human receptor
known to detect thiols, dimethyl sulfide has never been tested, and methanethiol has a response
but no EC50, which neither related-compound fitting nor the authors' own QM/MM calculation can
supply (`demo_or2t11_ec50.py`). That blocks one layer of the model, not the model.

Perception is a different layer and its inputs are measured. Nagata's triangle-odour-bag
thresholds (`data/thresholds/sulfur_thresholds.csv`) cover all three gases, and clinical
concentrations are in `data/breath_vsc/`. Together they answer the question a breath instrument
exists to answer -- would a person notice this, and what is driving it -- entirely in software
and entirely from measured values.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _rows(path):
    return list(csv.DictReader(l for l in open(os.path.join(HERE, path)) if not l.startswith("#")))


thr = {r["odorant"]: float(r["threshold_ppb"]) for r in _rows("data/thresholds/sulfur_thresholds.csv")}
vsc = {r["compound"]: r for r in _rows("data/breath_vsc/thresholds_ppb.csv") if r["mw_g_per_mol"]}

print("Breath sulfur gases in units of the human detection threshold (measured values only)\n")
print(f"   {'gas':18s} {'detection':>10s} {'healthy':>21s} {'diagnostic':>20s} {'clinical max':>20s}")
print(f"   {'':18s} {'thr. ppb':>10s} {'ppb':>9s} {'x thr':>11s} {'ppb':>8s} {'x thr':>11s} {'ppb':>8s} {'x thr':>11s}")
HEALTHY = {"hydrogen sulfide": 63.0, "methyl mercaptan": 28.0, "dimethyl sulfide": 29.0}
for g, t in ((g, thr[g]) for g in HEALTHY):
    v = vsc[g]
    cut, mx = float(v["cutoff_standard_ppb"]), float(v["clinical_max_ppb"])
    h = HEALTHY[g]
    print(f"   {g:18s} {t:10.3f} {h:9.0f} {h / t:10.0f}x {cut:8.0f} {cut / t:10.0f}x "
          f"{mx:8.0f} {mx / t:10.0f}x")

print("""
Healthy-control means are from the same OralChroma studies as the cutoffs.

What this gives the model, with no receptor data at all:
 - **Every one of the three gases is perceptible far below the halitosis cutoff.** Even healthy
   breath sits 10-400x over the detection threshold, so these gases are smelt by everyone all
   the time; halitosis is a matter of degree, not of crossing into perceptibility.
 - **The three are not equally weighted.** Methanethiol has the lowest threshold (0.07 ppb) and
   its diagnostic cutoff sits 371x above it; dimethyl sulfide has the highest (3.0 ppb) and its
   cutoff is only 3x above. So the DMS cutoff is set near the edge of what a nose can detect,
   while the other two are set far above it. A breath instrument needs its best sensitivity
   where the human nose has its worst.
 - **Perceived intensity should track threshold-normalised concentration**, which is the
   quantity above, not raw ppb. That is a software-side prediction this project can make now
   and a psychophysics study could test.

What it does not give: which receptors fire, or any response to a gas Nagata did not measure.
Those still need the receptor layer, which stays blocked for these three.""")
