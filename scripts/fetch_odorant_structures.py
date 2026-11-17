#!/usr/bin/env python3
"""Resolve the M2OR screening odorants' InChIKeys to SMILES via PubChem, once.

Writes data/m2or/odorant_structures.csv (committed, so the lookup is reviewable and need not
be repeated). Sends chemical identifiers only. Run from the repo root with the project venv:
    .venv/bin/python scripts/fetch_odorant_structures.py
"""
import csv
import os
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sw_enose.m2or_matrix import load_matrix                                    # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data/m2or/odorant_structures.csv")
# Ask for the InChIKey back as a property: PubChem does NOT return rows in request order, and
# zipping the response against the request silently scrambles the table (checked 17 Nov 2026).
URL = ("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/inchikey/"
       "property/SMILES,InChIKey/CSV")
BATCH, PAUSE = 25, 0.4            # PubChem asks for at most 5 requests a second


def fetch(keys):
    body = urllib.parse.urlencode({"inchikey": ",".join(keys)}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": "sw-enose/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return list(csv.DictReader(r.read().decode().splitlines()))


def main():
    m = load_matrix(os.path.join(ROOT, "data/m2or/repo/M2OR_20230428.csv"))
    keys, names = list(m["odorants"]), list(m["names"])
    got = {}
    for i in range(0, len(keys), BATCH):
        chunk = keys[i:i + BATCH]
        try:
            rows = fetch(chunk)
        except Exception as e:                       # fall back to one at a time
            print(f"   batch {i} failed ({e}); retrying singly", flush=True)
            rows = []
            for k in chunk:
                try:
                    rows += fetch([k])
                except Exception:
                    pass
                time.sleep(PAUSE)
        for row in rows:                             # key by the returned InChIKey, never by order
            k = (row.get("InChIKey") or "").strip()
            if k and row.get("SMILES"):
                got[k] = (row["SMILES"], row.get("CID", ""))
        print(f"   {min(i + BATCH, len(keys))}/{len(keys)} resolved {len(got)}", flush=True)
        time.sleep(PAUSE)

    with open(OUT, "w", newline="") as f:
        f.write("# InChIKey -> SMILES for the M2OR human screening odorants, resolved from\n"
                "# PubChem PUG REST (property/SMILES, isomeric) by scripts/fetch_odorant_structures.py.\n"
                "# Retrieved 17 Nov 2026. provenance: measured (public chemical database).\n"
                "# Blank smiles means PubChem had no record for that InChIKey.\n")
        w = csv.writer(f)
        w.writerow(["inchikey", "name", "pubchem_cid", "smiles"])
        for k, n in zip(keys, names):
            s, cid = got.get(k, ("", ""))
            w.writerow([k, n, cid, s])
    print(f"wrote {OUT}: {len(got)}/{len(keys)} resolved")


if __name__ == "__main__":
    main()
