"""Differential test: flipscan versus zlib on every single-bit flip.

For each input stream (valid originals and deliberately corrupted bases),
every bit is flipped, the result is inflated by zlib (no output cap), and the
verdict is compared with flipscan's: the coarse class (syntax error, trailing
data, wrong length, valid), whether the output equals the base, and the CRC-32
of every valid output.

usage: python3 flipscan/verify_brute.py [--quick] [--adler]
"""
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fsio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COARSE = {"error": "syntax", "trunc": "syntax", "trail": "trail", "length": "length",
          "valid": "valid", "same": "valid"}


ADLER = "--adler" in sys.argv
CHECK = zlib.adler32 if ADLER else zlib.crc32


def check(name, raw, n, base_out=None):
    summary, recs, cl = fsio.run(raw, size=n, classes=True, extra=["--adler"] if ADLER else [])
    byb = {r[0]: fsio.rec_dict(r) for r in recs}
    bad = 0
    nvalid = 0
    for i in range(8 * len(raw)):
        buf = fsio.flip(raw, i)
        c, out = fsio.reference(buf, n)
        mine = fsio.CLS[cl[i] & 7]
        if COARSE[c] != COARSE[mine]:
            bad += 1
            if bad <= 5:
                print(f"  MISMATCH {name} bit {i}: zlib={c} flipscan={mine} role={fsio.ROLE[cl[i] >> 3]}")
            continue
        if c == "valid":
            nvalid += 1
            same = base_out is not None and out == base_out
            r = byb.get(i)
            if r is None or r["crc"] != CHECK(out) or (base_out is not None and (r["cls"] == "same") != same):
                bad += 1
                if bad <= 5:
                    print(f"  CRC/SAME MISMATCH {name} bit {i}: rec={r} zlib_check={CHECK(out)} same={same}")
    print(f"{name:28s} bytes={len(raw):6d} blocks={summary['block_types']} valid={nvalid:6d} "
          f"bad={bad}", flush=True)
    return bad


def main():
    quick = "--quick" in sys.argv
    rng = random.Random(2026)
    inputs = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "bench", "originals"))):
        data = open(os.path.join(ROOT, "bench", "originals", fn), "rb").read()
        if len(data) > 25000 and quick:
            continue
        inputs.append((fn, data))
    inputs.append(("random600", bytes(rng.randrange(256) for _ in range(600))))
    inputs.append(("zeros300", bytes(300)))
    inputs.append(("abab", b"ab" * 400 + b"xyz" * 50))
    total = 0
    cases = []
    for name, data in inputs:
        if len(data) > 9000:
            data = data[:9000]
        for level, strat, tag in [(6, zlib.Z_DEFAULT_STRATEGY, "6"), (1, zlib.Z_DEFAULT_STRATEGY, "1"),
                                  (9, zlib.Z_FIXED, "fixed"), (6, zlib.Z_HUFFMAN_ONLY, "huff"),
                                  (6, zlib.Z_RLE, "rle"), (0, zlib.Z_DEFAULT_STRATEGY, "stored")]:
            if quick and tag not in ("6", "fixed", "stored"):
                continue
            cases.append((f"{name}/{tag}", fsio.deflate(data, level, strat), data))
        # multi-block: a sync flush and a full flush in the middle
        c = zlib.compressobj(6, zlib.DEFLATED, -15)
        m = len(data) // 3
        raw = c.compress(data[:m]) + c.flush(zlib.Z_SYNC_FLUSH) + c.compress(data[m:2 * m]) + \
            c.flush(zlib.Z_FULL_FLUSH) + c.compress(data[2 * m:]) + c.flush()
        cases.append((f"{name}/multi", raw, data))
    for name, raw, data in cases:
        total += check(name, raw, len(data), data)
    # Corrupted bases: flipscan relative to a received stream (repair mode).
    for name, raw, data in cases[:: 3 if quick else 1]:
        if len(raw) > 3000:
            continue
        for trial in range(2):
            k = 1 + trial
            bits = rng.sample(range(8 * len(raw)), k)
            bad_raw = fsio.flip(raw, *bits)
            c, out = fsio.reference(bad_raw, len(data))
            total += check(f"{name}/corrupt{k}:{c}", bad_raw, len(data), out if c == "valid" or
                           (out is not None and len(out) == len(data)) else None)
    print("TOTAL MISMATCHES", total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
