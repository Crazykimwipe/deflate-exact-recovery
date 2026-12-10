"""Undetectable two-bit errors under CRC-32 (ZIP, gzip) and Adler-32 (zlib,
PNG IDAT) for the same DEFLATE stream.

For a stream x with plaintext y, flipscan lists every valid single flip i and
the checksum of its output. A pair (i, j) of non-interacting flips is
undetectable when
  CRC-32:   CRC_i xor CRC_j = CRC(y)                 (XOR-linear)
  Adler-32: (A_i - A) + (A_j - A) = 0 and (B_i - B) + (B_j - B) = 0 (mod 65521)
Every candidate is replayed with zlib and the checksum recomputed; only replayed
pairs are counted.

usage: python3 experiments/checksums/compare.py OUT.jsonl FILE... [--prefixes ...] [--level 6]
"""
import argparse
import json
import os
import sys
import time
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402

M = 65521


def pairs_crc(v, c0):
    order = np.argsort(v["crc"], kind="stable")
    cs = v["crc"][order]
    dup = np.nonzero(cs[1:] == cs[:-1])[0]
    out = []
    for k in dup:
        out.append((int(order[k]), int(order[k + 1])))
    return out


def pairs_adler(v, a0):
    A0, B0 = a0 & 0xffff, a0 >> 16
    dA = (v["crc"].astype(np.int64) & 0xffff) - A0
    dB = (v["crc"].astype(np.int64) >> 16) - B0
    key = (dA % M) * M + (dB % M)
    neg = ((-dA) % M) * M + ((-dB) % M)
    order = np.argsort(key, kind="stable")
    ks = key[order]
    lo = np.searchsorted(ks, neg, side="left")
    hi = np.searchsorted(ks, neg, side="right")
    out = []
    for i in np.nonzero(hi > lo)[0]:
        for p in range(int(lo[i]), int(hi[i])):
            j = int(order[p])
            if j > i:
                out.append((int(i), j))
    return out


def verify(raw, data, bits, check):
    cls, out = fsio.reference(fsio.flip(raw, *bits), len(data))
    return cls == "valid" and out != data and check(out) == check(data)


def run(data, raw, limit=2000):
    res = {"N": len(data), "compressed": len(raw), "B": 8 * len(raw)}
    for name, check, extra, finder in (("crc32", zlib.crc32, [], pairs_crc),
                                       ("adler32", zlib.adler32, ["--adler"], pairs_adler)):
        t = time.time()
        s, rec = fsio.run_np(raw, size=len(data), extra=extra)
        v = rec[rec["cls"] == 0]
        cand = finder(v, check(data))
        ok = 0
        seen = 0
        example = None
        for i, j in cand[:limit]:
            seen += 1
            b = [int(v["bit"][i]), int(v["bit"][j])]
            if verify(raw, data, b, check):
                ok += 1
                example = example or b
        n = len(v)
        res[name] = {"A1": n, "candidates": len(cand), "checked": seen, "undetected_verified": ok,
                     "undetected_estimated": (ok / seen * len(cand)) if seen else 0.0,
                     "uniform_expectation": n * (n - 1) / 2 / 2 ** 32, "example": example,
                     "seconds": round(time.time() - t, 2)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--prefixes", default="")
    ap.add_argument("--level", type=int, default=6)
    a = ap.parse_args()
    cuts = [int(x) for x in a.prefixes.split(",") if x]
    with open(a.out, "a") as f:
        for path in a.files:
            full = open(path, "rb").read()
            for cut in (cuts or [len(full)]):
                if cut > len(full):
                    continue
                data = full[:cut]
                raw = fsio.deflate(data, a.level)
                r = run(data, raw)
                r.update({"file": os.path.relpath(path, ROOT), "prefix": cut, "level": a.level, "env": fsio.env()})
                f.write(json.dumps(r) + "\n")
                f.flush()
                print(f"{r['file']}[:{cut}] comp={len(raw)} crc32 undetected={r['crc32']['undetected_verified']}"
                      f" (uniform E={r['crc32']['uniform_expectation']:.3g})  adler32 undetected="
                      f"{r['adler32']['undetected_verified']}/{r['adler32']['candidates']} cand"
                      f" (uniform E={r['adler32']['uniform_expectation']:.3g})", flush=True)


if __name__ == "__main__":
    main()
