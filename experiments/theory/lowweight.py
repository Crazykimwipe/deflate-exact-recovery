"""Pairs of valid flips that CRC-32 always detects because their combined
plaintext change has at most 3 bits (Hamming distance 4 holds for messages up
to 91,607 bits, Koopman 2002).

For files with 8N + 32 <= 91,639 bits, every such pair is detected, so a
random-CRC model that counts them overestimates the number of undetectable
pairs. This script replays every valid single flip with zlib, forms the
plaintext change vectors, and counts pairs (i < j) with
weight(D_i xor D_j) <= 3, split into simple+simple and the rest.

usage: python3 experiments/theory/lowweight.py OUT.jsonl --from-corpus CORPUS.jsonl LO HI COUNT
       (COUNT files with LO <= compressed <= HI and 8N <= 91,607, chosen by sha256 order)
"""
import json
import os
import sys
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402

HD4_BITS = 91607


def analyze(data):
    raw = fsio.deflate(data)
    s, r = fsio.run_np(raw, size=len(data))
    v = r[r["cls"] == 0]
    n = len(v)
    y = np.frombuffer(data, dtype=np.uint8)
    X = np.zeros((n, len(data) * 8), dtype=np.float32)
    for k, b in enumerate(v["bit"].tolist()):
        cls, out = fsio.reference(fsio.flip(raw, int(b)), len(data))
        assert cls == "valid"
        d = np.frombuffer(out, dtype=np.uint8) ^ y
        X[k] = np.unpackbits(d)
    w = X.sum(axis=1)
    G = X @ X.T
    W = w[:, None] + w[None, :] - 2 * G  # weight of D_i xor D_j
    iu = np.triu_indices(n, 1)
    low = W[iu] <= 3
    simple = (v["span"] == 1) & ((v["flags"] & 2) == 0)
    ss = simple[iu[0]] & simple[iu[1]]
    total = n * (n - 1) // 2
    ns = int(simple.sum())
    return {"N": len(data), "compressed": len(raw), "n": n, "simple": ns, "pairs": total,
            "pairs_complex_involving": total - ns * (ns - 1) // 2,
            "lowweight_pairs": int(low.sum()), "lowweight_simple_simple": int((low & ss).sum()),
            "lowweight_complex_involving": int((low & ~ss).sum()),
            "zero_weight_pairs": int((W[iu] == 0).sum())}


def main():
    out, _, corpus, lo, hi, count = sys.argv[1:7]
    lo, hi, count = int(lo), int(hi), int(count)
    cand = []
    for l in open(corpus):
        r = json.loads(l)
        if "error" in r:
            continue
        if lo <= r["compressed"] <= hi and 8 * r["N"] <= HD4_BITS:
            cand.append((r["sha256"], r["file"]))
    cand.sort()
    with open(out, "a") as f:
        for _, path in cand[:count]:
            row = analyze(open(path, "rb").read())
            row["file"] = path
            f.write(json.dumps(row) + "\n")
            frac = row["lowweight_complex_involving"] / max(row["pairs_complex_involving"], 1)
            print(f"{os.path.basename(path)} comp={row['compressed']} n={row['n']} "
                  f"complex-involving pairs={row['pairs_complex_involving']} low-weight={row['lowweight_complex_involving']} "
                  f"({frac:.3f}) zero={row['zero_weight_pairs']}", flush=True)


if __name__ == "__main__":
    main()
