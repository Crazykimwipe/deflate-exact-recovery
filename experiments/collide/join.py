"""Undetectable two-bit errors in a DEFLATE stream, by a birthday join.

For a stream x with plaintext y and CRC c, flipscan lists every single flip i
for which x^e_i inflates completely to len(y) bytes, together with the CRC c_i
of that output. If c_i == c_j for two such flips with different outputs, the
double flip x^e_i^e_j is a candidate undetectable error (exact when the two
edits do not interact through LZ copies). Every candidate is replayed with
zlib: it is reported only if the double flip inflates to len(y) bytes, with
CRC c, and with an output different from y.

The expected number of candidates if CRC values behaved like independent
uniform 32-bit numbers is C(A,2)/2^32, A = number of valid flips that change
the output. CRC-32 is not random on low-weight plaintext differences: any two
flips whose combined plaintext difference has weight <= 2, or weight 3 within
91,639 bits, can never collide (Koopman's HD table for 0x04C11DB7). The
refined expectation removes those pairs.

usage: python3 experiments/collide/join.py FILE [--level L] [--strategy S] [--out JSON]
"""
import argparse
import json
import math
import os
import sys
import time
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402

STRATEGY = {"default": zlib.Z_DEFAULT_STRATEGY, "filtered": zlib.Z_FILTERED, "huffman": zlib.Z_HUFFMAN_ONLY,
            "rle": zlib.Z_RLE, "fixed": zlib.Z_FIXED}
HD4_BYTES = 91639 // 8  # weight-3 plaintext errors within this many bytes are always detected


def guaranteed_detected_pairs(v):
    """Number of pairs (i<j) of valid flips whose combined plaintext error is
    provably detected by CRC-32 (combined weight <= 2, or 3 within the HD=4 span).
    Only flips whose change does not propagate through copies are used."""
    small = (v["flags"] & 2) == 0
    w1 = np.sort(v["a"][small & (v["weight"] == 1)].astype(np.int64))
    w2 = v[small & (v["weight"] == 2)]
    n1 = len(w1)
    pairs = n1 * (n1 - 1) // 2
    if len(w2) and n1:
        lo = w2["a"].astype(np.int64) - (HD4_BYTES - 2 - w2["span"].astype(np.int64))
        hi = w2["a"].astype(np.int64) + (HD4_BYTES - 2)
        pairs += int((np.searchsorted(w1, hi, side="right") - np.searchsorted(w1, lo, side="left")).sum())
    return pairs, n1, len(w2)


def analyze(data, raw, base_crc, verify_limit=100000):
    t0 = time.time()
    summary, rec = fsio.run_np(raw, size=len(data))
    t_scan = time.time() - t0
    v = rec[rec["cls"] == 0]  # valid, output differs from y
    n = len(v)
    order = np.argsort(v["crc"], kind="stable")
    crc_sorted = v["crc"][order]
    dup = np.nonzero(crc_sorted[1:] == crc_sorted[:-1])[0]
    groups = {}
    for k in dup:
        c = int(crc_sorted[k])
        groups.setdefault(c, set()).update((int(order[k]), int(order[k + 1])))
    pairs_out = []
    verdicts = {"undetected": 0, "duplicate_single_output": 0, "benign_same_output": 0,
                "invalid": 0, "crc_changed": 0}
    zero_delta = int((v["crc"] == base_crc).sum())
    # simple: the change is one output byte and is never copied later
    simple = ((v["flags"] & 2) == 0) & (v["span"] <= 1)
    pair_kinds = {}
    checked = 0
    for c, idx in groups.items():
        idx = sorted(idx)
        for x in range(len(idx)):
            for y in range(x + 1, len(idx)):
                if checked >= verify_limit:
                    break
                checked += 1
                i, j = int(v["bit"][idx[x]]), int(v["bit"][idx[y]])
                oi = fsio.reference(fsio.flip(raw, i), len(data))[1]
                oj = fsio.reference(fsio.flip(raw, j), len(data))[1]
                cls, out = fsio.reference(fsio.flip(raw, i, j), len(data))
                if oi == oj:
                    verdict = "duplicate_single_output"
                elif cls != "valid":
                    verdict = "invalid"
                elif out == data:
                    verdict = "benign_same_output"
                elif zlib.crc32(out) != base_crc:
                    verdict = "crc_changed"
                else:
                    verdict = "undetected"
                verdicts[verdict] += 1
                if verdict == "undetected":
                    diff = [k for k in range(len(data)) if out[k] != data[k]]
                    simple_i = bool(simple[idx[x]]); simple_j = bool(simple[idx[y]])
                    pair_kinds[("simple" if simple_i else "complex") + "+" + ("simple" if simple_j else "complex")] = \
                        pair_kinds.get(("simple" if simple_i else "complex") + "+" + ("simple" if simple_j else "complex"), 0) + 1
                    pairs_out.append({"i": i, "j": j, "role_i": fsio.ROLE[v["role"][idx[x]]],
                                      "role_j": fsio.ROLE[v["role"][idx[y]]],
                                      "changed_bytes": len(diff), "first_changed": diff[0] if diff else None,
                                      "last_changed": diff[-1] if diff else None})
    total_pairs = n * (n - 1) // 2
    det, n1, n2 = guaranteed_detected_pairs(v)
    e_naive = total_pairs / 2 ** 32
    e_ref = (total_pairs - det) / 2 ** 32
    obs = verdicts["undetected"]
    ns = int(simple.sum())
    e_complex = (total_pairs - ns * (ns - 1) // 2) / 2 ** 32
    roles = {fsio.ROLE[r]: int((v["role"] == r).sum()) for r in np.unique(v["role"])}
    return {
        "N": len(data), "compressed": len(raw), "B": 8 * len(raw),
        "blocks": summary["block_types"],
        "valid_flips": int(((rec["cls"] == 0) | (rec["cls"] == 1)).sum()),
        "A1": n, "A1_same_output": int((rec["cls"] == 1).sum()), "q": n / (8 * len(raw)),
        "single_flip_undetected": zero_delta,
        "w1_nodesc": n1, "w2_nodesc": n2,
        "pairs_total": total_pairs, "pairs_guaranteed_detected": det,
        "expected_naive": e_naive, "expected_refined": e_ref,
        "simple_flips": ns, "expected_complex_pairs": e_complex, "observed_by_kind": pair_kinds,
        "observed_undetected_pairs": obs, "verdicts": verdicts,
        "poisson_p_le_obs": poisson_cdf(obs, e_ref),
        "poisson_p_ge_obs": 1 - poisson_cdf(obs - 1, e_ref) if obs else 1.0,
        "valid_roles": roles, "pairs": pairs_out,
        "seconds_scan": round(t_scan, 3), "seconds_total": round(time.time() - t0, 3),
    }


def poisson_cdf(k, lam):
    if k < 0:
        return 0.0
    if lam > 1e4:  # normal approximation
        z = (k + 0.5 - lam) / math.sqrt(lam)
        return 0.5 * math.erfc(-z / math.sqrt(2))
    term = math.exp(-lam)
    s = term
    for i in range(1, k + 1):
        term *= lam / i
        s += term
    return min(1.0, s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--level", type=int, default=6)
    ap.add_argument("--strategy", default="default")
    ap.add_argument("--out")
    a = ap.parse_args()
    data = open(a.file, "rb").read()
    raw = fsio.deflate(data, a.level, STRATEGY[a.strategy])
    res = analyze(data, raw, zlib.crc32(data))
    res.update({"file": a.file, "level": a.level, "strategy": a.strategy, "env": fsio.env()})
    s = json.dumps(res)
    if a.out:
        with open(a.out, "w") as f:
            f.write(s + "\n")
    short = {k: v for k, v in res.items() if k != "pairs"}
    print(json.dumps(short, indent=1))


if __name__ == "__main__":
    main()
