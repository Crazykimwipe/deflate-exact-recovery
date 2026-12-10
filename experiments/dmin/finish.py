"""Second pass over sweep.jsonl: longer radius-2 certification and larger
triple searches, run in parallel. Writes sweep-final.jsonl (one row per input,
same fields as dmin.py, updated bounds).

usage: python3 experiments/dmin/finish.py [--seconds 900] [--workers 12]
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dmin  # noqa: E402

fsio = dmin.fsio


def job(args):
    row, seconds = args
    path = os.path.join(dmin.ROOT, row["file"])
    data = open(path, "rb").read()[:row["prefix"]]
    raw = fsio.deflate(data, row["level"])
    if row["upper"] is None:
        r = dmin.search(data, raw, max_triple=400000, max_quad=6000)
        for k in ("witness", "candidates", "upper"):
            row[k] = r[k]
        row["second_pass_search"] = True
    if row["lower"] == 2 and row["upper"] != 2 and len(raw) <= 128 * 1024:
        t = time.time()
        os.environ["OMP_NUM_THREADS"] = "1"
        row["radius2_engine"] = dmin.certify_radius2(raw, data, seconds)
        row["radius2_seconds"] = round(time.time() - t, 2)
        row["radius2_budget"] = seconds
        if row["radius2_engine"] == "unique":
            row["lower"] = 3
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=900.0)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(os.path.join(HERE, "sweep.jsonl"))]
    todo = [(r, a.seconds) for r in rows if r["upper"] is None or (r["lower"] == 2 and r["upper"] != 2)]
    keep = [r for r in rows if not (r["upper"] is None or (r["lower"] == 2 and r["upper"] != 2))]
    print(len(todo), "rows to finish", flush=True)
    with Pool(a.workers) as p:
        for r in p.imap_unordered(job, todo):
            keep.append(r)
            print(r["file"], r["prefix"], r["compressed"], "lower", r["lower"], "upper", r["upper"],
                  r.get("radius2_engine"), r.get("radius2_seconds"), flush=True)
    keep.sort(key=lambda r: (r["file"], r["prefix"]))
    with open(os.path.join(HERE, "sweep-final.jsonl"), "w") as f:
        for r in keep:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
