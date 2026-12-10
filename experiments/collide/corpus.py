"""Corpus survey of undetectable 1- and 2-bit errors in ZIP-style DEFLATE.

Every regular file under the given roots (deduplicated by SHA-256, size range
configurable) is compressed exactly as Python's zipfile does by default
(zlib level 6, raw DEFLATE, memLevel 8). flipscan lists every single flip and
the CRC-32 of its output; equal CRCs are joined and every candidate pair is
replayed with zlib (see join.py). One JSON line per file.

usage: python3 experiments/collide/corpus.py OUT.jsonl ROOT... [--min 200] [--max 4000000]
       [--levels 6] [--workers 12]
"""
import argparse
import hashlib
import json
import os
import sys
import time
import zlib
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import join  # noqa: E402

fsio = join.fsio


def files(roots, lo, hi):
    seen = set()
    for root in roots:
        for d, _, names in os.walk(root):
            for n in sorted(names):
                p = os.path.join(d, n)
                try:
                    if os.path.islink(p) or not os.path.isfile(p):
                        continue
                    s = os.path.getsize(p)
                except OSError:
                    continue
                if lo <= s <= hi:
                    yield p


def work(args):
    path, level = args
    try:
        data = open(path, "rb").read()
    except OSError:
        return None
    raw = fsio.deflate(data, level)
    try:
        res = join.analyze(data, raw, zlib.crc32(data))
    except Exception as e:  # report, never hide
        return {"file": path, "level": level, "error": repr(e)}
    res.pop("valid_roles", None)
    res.update({"file": path, "level": level, "sha256": hashlib.sha256(data).hexdigest()})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--min", type=int, default=200)
    ap.add_argument("--max", type=int, default=4_000_000)
    ap.add_argument("--levels", default="6")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    levels = [int(x) for x in a.levels.split(",")]
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out):
            r = json.loads(line)
            done.add((r["file"], r["level"]))
    shas = set()
    jobs = []
    for p in files(a.roots, a.min, a.max):
        try:
            h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        except OSError:
            continue
        if h in shas:
            continue
        shas.add(h)
        for lv in levels:
            if (p, lv) not in done:
                jobs.append((p, lv))
    print(f"{len(jobs)} jobs over {len(shas)} distinct files", flush=True)
    os.environ["FLIPSCAN_THREADS"] = "1"
    t0 = time.time()
    agg = {"files": 0, "B": 0, "exp": 0.0, "obs": 0, "single": 0}
    with open(a.out, "a") as f, Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(work, jobs, chunksize=4)):
            if r is None:
                continue
            f.write(json.dumps(r) + "\n")
            if "error" in r:
                print("ERROR", r, flush=True)
                continue
            agg["files"] += 1
            agg["B"] += r["B"]
            agg["exp"] += r["expected_complex_pairs"]
            agg["obs"] += r["observed_undetected_pairs"]
            agg["single"] += r["single_flip_undetected"]
            if r["observed_undetected_pairs"] or r["single_flip_undetected"]:
                print(f"HIT {r['file']} L{r['level']} comp={r['compressed']} obs={r['observed_undetected_pairs']} "
                      f"exp={r['expected_complex_pairs']:.3f} single={r['single_flip_undetected']}", flush=True)
            if k % 500 == 0:
                print(f"[{k}/{len(jobs)}] {time.time()-t0:.0f}s {agg}", flush=True)
    print("DONE", agg, f"{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
