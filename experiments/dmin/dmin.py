"""Minimum weight of an undetectable error, d_min, for natural DEFLATE streams.

d_min(x) is the smallest k such that flipping some k bits of the compressed
stream x gives a stream that zlib inflates completely, to the same length and
the same CRC-32, but to different bytes. A ZIP tester (unzip -t, Python's
zipfile.testzip) cannot detect such an error.

Upper bounds come from verified witnesses. Let D_i = CRC(x^e_i) xor CRC(x) for
every valid single flip i that changes the output (from flipscan).
  k = 1: D_i = 0.   k = 2: D_i = D_j.   k = 3: D_i ^ D_j ^ D_k = 0.
  k = 4: D_i ^ D_j = D_k ^ D_l (meet in the middle).
These relations are exact for non-interacting edits; every candidate is
replayed with zlib, and only replayed witnesses count.

Lower bounds: flipscan decides k = 1 completely (no valid single flip has the
original CRC and a different output means d_min >= 2). For small single-block
streams the repository's radius-2 engine (zipcert.so) on the ORIGINAL stream
proves d_min >= 3 when it returns "unique".

usage: python3 experiments/dmin/dmin.py OUT.jsonl FILE... [--level 6] [--prefixes]
"""
import argparse
import ctypes
import json
import os
import sys
import time
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402


def verify(raw, data, bits):
    cls, out = fsio.reference(fsio.flip(raw, *bits), len(data))
    return cls == "valid" and out != data and zlib.crc32(out) == zlib.crc32(data)


def certify_radius2(raw, data, seconds):
    path = os.path.join(ROOT, "zipcert.so")
    if not os.path.exists(path):
        return None
    lib = ctypes.CDLL(path)
    f = lib.certify_payload
    f.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, ctypes.c_int,
                  ctypes.c_double, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint64)]
    f.restype = ctypes.c_int
    masks = (ctypes.c_int * 5)()
    counts = (ctypes.c_uint64 * 12)()
    st = f(raw, len(raw), len(data), zlib.crc32(data), 2, seconds, 0, masks, counts)
    return ("none", "unique", "ambiguous", "incomplete")[st] if st in range(4) else f"code{st}"


def search(data, raw, max_triple=40000, max_quad=6000, want=3):
    t0 = time.time()
    summary, rec = fsio.run_np(raw, size=len(data))
    c0 = zlib.crc32(data)
    v = rec[rec["cls"] == 0]
    D = (v["crc"] ^ np.uint32(c0)).astype(np.uint32)
    bits = v["bit"].astype(np.int64)
    n = len(D)
    res = {"N": len(data), "compressed": len(raw), "B": 8 * len(raw), "A1": int(n),
           "q": n / (8 * len(raw)), "blocks": summary["block_types"], "witness": {}, "candidates": {}}
    # k = 1 (complete)
    z = np.nonzero(D == 0)[0]
    res["candidates"]["1"] = int(len(z))
    w1 = [[int(bits[i])] for i in z if verify(raw, data, [int(bits[i])])]
    if w1:
        res["witness"]["1"] = w1[:want]
    res["lower"] = 1 if w1 else 2
    order = np.argsort(D, kind="stable")
    Ds = D[order]
    # k = 2
    dup = np.nonzero(Ds[1:] == Ds[:-1])[0]
    w2, c2 = [], 0
    for k in dup:
        i, j = int(order[k]), int(order[k + 1])
        c2 += 1
        if verify(raw, data, [int(bits[i]), int(bits[j])]):
            w2.append(sorted([int(bits[i]), int(bits[j])]))
            if len(w2) >= want:
                break
    res["candidates"]["2"] = c2
    if w2:
        res["witness"]["2"] = w2
    # k = 3
    if n <= max_triple and not w2:
        w3, c3 = [], 0
        for i in range(n - 2):
            t = D[i] ^ D[i + 1:]
            pos = np.searchsorted(Ds, t)
            pos[pos >= n] = n - 1
            hit = np.nonzero(Ds[pos] == t)[0]
            for h in hit:
                j = i + 1 + int(h)
                # all k with D_k == t[h]
                p = int(pos[h])
                while p < n and Ds[p] == t[h]:
                    k = int(order[p])
                    p += 1
                    if k <= j:
                        continue
                    c3 += 1
                    trip = sorted([int(bits[i]), int(bits[j]), int(bits[k])])
                    if verify(raw, data, trip):
                        w3.append(trip)
            if len(w3) >= want:
                break
        res["candidates"]["3"] = c3
        if w3:
            res["witness"]["3"] = w3[:want]
    # k = 4
    if n <= max_quad and not w2 and "3" not in res["witness"]:
        iu, ju = np.triu_indices(n, 1)
        S = D[iu] ^ D[ju]
        o = np.argsort(S, kind="stable")
        Ss = S[o]
        eq = np.nonzero(Ss[1:] == Ss[:-1])[0]
        w4, c4 = [], 0
        for k in eq:
            a, b = int(o[k]), int(o[k + 1])
            quad = {int(iu[a]), int(ju[a]), int(iu[b]), int(ju[b])}
            if len(quad) < 4:
                continue
            c4 += 1
            qb = sorted(int(bits[x]) for x in quad)
            if verify(raw, data, qb):
                w4.append(qb)
                if len(w4) >= want:
                    break
        res["candidates"]["4"] = c4
        if w4:
            res["witness"]["4"] = w4
    res["upper"] = min((int(k) for k in res["witness"]), default=None)
    res["seconds"] = round(time.time() - t0, 2)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--level", type=int, default=6)
    ap.add_argument("--prefixes", default="", help="comma list of prefix lengths (bytes) to cut each file to")
    ap.add_argument("--certify-seconds", type=float, default=60.0)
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
                r = search(data, raw)
                r.update({"file": os.path.relpath(path, ROOT) if path.startswith(ROOT) else path,
                          "prefix": cut, "level": a.level})
                if r["lower"] == 2 and r["upper"] != 2 and len(raw) <= 128 * 1024:
                    t = time.time()
                    cert = certify_radius2(raw, data, a.certify_seconds)
                    r["radius2_engine"] = cert
                    r["radius2_seconds"] = round(time.time() - t, 2)
                    if cert == "unique":
                        r["lower"] = 3
                r["env"] = fsio.env()
                f.write(json.dumps(r) + "\n")
                f.flush()
                print(f"{r['file']}[:{cut}] comp={r['compressed']} A1={r['A1']} lower={r['lower']} "
                      f"upper={r['upper']} cert={r.get('radius2_engine')} {r['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
