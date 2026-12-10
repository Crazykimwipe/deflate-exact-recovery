"""Fraction of flip pairs that interact, measured by replay.

A pair (i, j) of valid single flips is additive when x ^ e_i ^ e_j is valid
and its output change is the XOR of the two single changes. Only additive
pairs can be found by the CRC join (their combined CRC change is the XOR of
the single ones); a non-additive pair has an unrelated combined CRC. The
expected number of join-visible undetected pairs is therefore
  (additive complex-involving pairs) / 2^32,
not (all complex-involving pairs) / 2^32.

For each file the script samples random pairs of valid flips, replays the
double flip with zlib and reports the additive fraction.

usage: python3 experiments/theory/interact.py OUT.jsonl --from-corpus CORPUS.jsonl SAMPLES PER_BIN
"""
import json
import math
import os
import random
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402


def analyze(data, samples, rng):
    raw = fsio.deflate(data)
    s, r = fsio.run_np(raw, size=len(data))
    v = r[r["cls"] == 0]
    n = len(v)
    bits = v["bit"].tolist()
    simple = ((v["span"] == 1) & ((v["flags"] & 2) == 0)).tolist()
    y = np.frombuffer(data, dtype=np.uint8)
    cache = {}

    def change(b):
        if b not in cache:
            cls, out = fsio.reference(fsio.flip(raw, b), len(data))
            cache[b] = np.frombuffer(out, dtype=np.uint8) ^ y
        return cache[b]

    add = tot = add_c = tot_c = 0
    for _ in range(samples):
        i, j = rng.sample(range(n), 2)
        bi, bj = int(bits[i]), int(bits[j])
        cls, out = fsio.reference(fsio.flip(raw, bi, bj), len(data))
        ok = cls == "valid" and np.array_equal(np.frombuffer(out, dtype=np.uint8) ^ y, change(bi) ^ change(bj))
        tot += 1
        add += ok
        if not (simple[i] and simple[j]):
            tot_c += 1
            add_c += ok
    return {"N": len(data), "compressed": len(raw), "n": n, "samples": tot, "additive": add,
            "samples_complex_involving": tot_c, "additive_complex_involving": add_c}


def main():
    out, _, corpus, samples, per_bin = sys.argv[1:6]
    samples, per_bin = int(samples), int(per_bin)
    rng = random.Random(7)
    bins = {}
    for l in open(corpus):
        r = json.loads(l)
        if "error" in r or r["A1"] < 2:
            continue
        b = int(math.log2(r["compressed"]))
        if 8 <= b <= 17:
            bins.setdefault(b, []).append((r["sha256"], r["file"]))
    with open(out, "a") as f:
        for b in sorted(bins):
            for _, path in sorted(bins[b])[:per_bin]:
                row = analyze(open(path, "rb").read(), samples, rng)
                row["file"] = path
                row["bin"] = b
                f.write(json.dumps(row) + "\n")
                print(f"2^{b} {os.path.basename(path)} comp={row['compressed']} additive "
                      f"{row['additive_complex_involving']}/{row['samples_complex_involving']}", flush=True)


if __name__ == "__main__":
    main()
