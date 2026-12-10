"""How often is radius-2 repair ambiguous? Measured against the E_2 law.

For each natural stream x (plaintext y, CRC c) and each trial, a random error
e of weight w (1 or 2) is drawn among flips that leave the stream inflating to
the right length (the received state in which only the CRC detects the error).
For the received stream r = x ^ e, every candidate r ^ f with |f| <= 2 whose
inflated output has length |y| and CRC c is searched:
  |f| = 1: flipscan on r, exhaustive;
  |f| = 2: join of flipscan's single-flip CRCs (non-interacting pairs).
Every candidate is replayed with zlib. The number of candidates whose output
differs from y is compared with
  E_2(r) = n(n-1)/2 / 2^32 + n / 2^32,  n = valid single flips of r,
the expectation if CRC values of the valid streams were uniform.

usage: python3 experiments/ambiguity/sweep.py OUT.jsonl --trials 20 FILE:PREFIX ...
"""
import argparse
import json
import os
import random
import sys
import time
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402


def candidates(r, data, c):
    s, rec = fsio.run_np(r, size=len(data))
    v = rec[rec["cls"] <= 1]
    n = int((rec["cls"] == 0).sum())
    found = {}
    for b in v["bit"][v["crc"] == c].tolist():
        cls, out = fsio.reference(fsio.flip(r, b), len(data))
        if cls == "valid" and zlib.crc32(out) == c:
            found.setdefault(out, [b])
    # base CRC of r (r inflates to len(data) by construction)
    cr = zlib.crc32(fsio.reference(r, len(data))[1])
    order = np.argsort(v["crc"], kind="stable")
    cs = v["crc"][order]
    want = v["crc"] ^ np.uint32(cr ^ c)
    lo = np.searchsorted(cs, want, side="left")
    hi = np.searchsorted(cs, want, side="right")
    checked = 0
    for a in np.nonzero(hi > lo)[0]:
        for p in range(int(lo[a]), int(hi[a])):
            b1, b2 = int(v["bit"][a]), int(v["bit"][order[p]])
            if b2 <= b1:
                continue
            checked += 1
            cls, out = fsio.reference(fsio.flip(r, b1, b2), len(data))
            if cls == "valid" and zlib.crc32(out) == c:
                found.setdefault(out, [b1, b2])
    return found, n, checked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("inputs", nargs="+", help="FILE or FILE:PREFIX")
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--weights", default="1,2")
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    with open(a.out, "a") as f:
        for spec in a.inputs:
            path, _, cut = spec.partition(":")
            data = open(path, "rb").read()
            if cut:
                data = data[:int(cut)]
            x = fsio.deflate(data)
            c = zlib.crc32(data)
            _, rec = fsio.run_np(x, size=len(data))
            valid = rec["bit"][rec["cls"] == 0].tolist()
            for w in [int(t) for t in a.weights.split(",")]:
                for trial in range(a.trials):
                    t0 = time.time()
                    while True:
                        e = sorted(rng.sample(valid, w))
                        r = fsio.flip(x, *e)
                        cls, out = fsio.reference(r, len(data))
                        if cls == "valid" and zlib.crc32(out) != c:
                            break
                    found, n, checked = candidates(r, data, c)
                    truth = data in found
                    wrong = len(found) - (1 if truth else 0)
                    E = n * (n - 1) / 2 / 2 ** 32 + n / 2 ** 32
                    row = {"file": os.path.relpath(path, ROOT), "prefix": len(data), "compressed": len(x),
                           "B": 8 * len(x), "error_weight": w, "trial": trial, "error_bits": e,
                           "truth_found": truth, "wrong_candidates": wrong, "n_valid_singles": n,
                           "E2": E, "pairs_checked": checked, "seconds": round(time.time() - t0, 2),
                           "wrong_examples": [m for o, m in found.items() if o != data][:5]}
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    print(f"{row['file']}[:{len(data)}] comp={len(x)} w={w} t={trial} truth={truth} "
                          f"wrong={wrong} E2={E:.3g} {row['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
