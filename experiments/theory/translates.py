"""Translate classes: pairs of valid flips that can never be undetected.

For a valid same-length flip i let D_i = CRC(y_i) xor CRC(y) (the linear CRC of
its output change) and a_i its first changed byte. Two flips cancel iff
D_i = D_j. Define the key K_i = D_i * x^(8 a_i) mod P. If K_i = K_j and
a_i != a_j then D_i = D_j x^(8 (a_j - a_i)) != D_j, because x has order
2^32 - 1 > 8 |a_j - a_i|: such pairs are never undetected. (Simple flips all
share one key, which is Theorem 1 for distances below 2^32 - 1; the
145,212-byte bound needs the byte values.)

For each file this script counts the pairs inside key classes, which a
random-CRC model wrongly includes, and the corrected expectation
  E2' = (C(n,2) - sum_K C(n_K,2)) / 2^32.

usage: python3 experiments/theory/translates.py OUT.jsonl FILE...
       python3 experiments/theory/translates.py OUT.jsonl --from-corpus CORPUS.jsonl --max-compressed 4096
"""
import json
import os
import sys
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402

POLY = np.uint32(0xEDB88320)


def mult(a, b):
    """Vectorised multmodp in zlib's reflected representation."""
    a = a.astype(np.uint32)
    b = b.astype(np.uint32).copy()
    p = np.zeros_like(a)
    m = np.uint32(1 << 31)
    for _ in range(32):
        p ^= np.where(a & m, b, np.uint32(0))
        b = np.where(b & np.uint32(1), (b >> np.uint32(1)) ^ POLY, b >> np.uint32(1))
        m = np.uint32(m >> np.uint32(1))
    return p


def xpow8(k):
    """x^(8k) for an array of k."""
    k = k.astype(np.uint64)
    r = np.full(k.shape, 1 << 31, dtype=np.uint32)
    b = np.full(k.shape, 1 << 23, dtype=np.uint32)
    for _ in range(40):
        r = np.where(k & np.uint64(1), mult(r, b), r)
        b = mult(b, b)
        k = k >> np.uint64(1)
    return r


def analyze(data, raw):
    c = zlib.crc32(data)
    s, r = fsio.run_np(raw, size=len(data))
    v = r[r["cls"] == 0]
    n = len(v)
    D = (v["crc"] ^ np.uint32(c)).astype(np.uint32)
    K = mult(D, xpow8(v["a"]))
    _, cnt = np.unique(K, return_counts=True)
    same = int((cnt.astype(np.int64) * (cnt - 1) // 2).sum())
    simple = int(((v["span"] == 1) & ((v["flags"] & 2) == 0)).sum())
    total = n * (n - 1) // 2
    return {"N": len(data), "compressed": len(raw), "n": n, "simple": simple, "pairs": total,
            "pairs_in_key_classes": same, "pairs_simple": simple * (simple - 1) // 2,
            "largest_class": int(cnt.max()) if n else 0, "classes": int(len(cnt)),
            "E2_naive": total / 2 ** 32, "E2_simple_removed": (total - simple * (simple - 1) // 2) / 2 ** 32,
            "E2_translates_removed": (total - same) / 2 ** 32}


def main():
    out = sys.argv[1]
    args = sys.argv[2:]
    files = []
    if args and args[0] == "--from-corpus":
        mx = int(args[3]) if len(args) > 3 else 4096
        for l in open(args[1]):
            r = json.loads(l)
            if r["compressed"] <= mx:
                files.append((r["file"], r.get("observed_undetected_pairs", 0)))
    else:
        files = [(f, None) for f in args]
    with open(out, "w") as f:
        for k, (path, obs) in enumerate(files):
            data = open(path, "rb").read()
            row = analyze(data, fsio.deflate(data))
            row["file"] = path
            row["observed"] = obs
            f.write(json.dumps(row) + "\n")
            if k % 500 == 0:
                print(k, len(files), flush=True)


if __name__ == "__main__":
    main()
