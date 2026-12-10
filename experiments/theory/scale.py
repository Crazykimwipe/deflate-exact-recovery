"""Radius-1 scan time at scale: every single-bit flip of one DEFLATE stream.

Input: the first SIZE bytes of a tar of the TeX Live tree (natural mixed text
and binary). Writes one JSON line per size.
usage: python3 experiments/theory/scale.py OUT.jsonl TARFILE SIZE_MB...
"""
import json
import os
import subprocess
import sys
import time
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "flipscan"))
import fsio  # noqa: E402

out, tar = sys.argv[1], sys.argv[2]
for mb in sys.argv[3:]:
    data = open(tar, "rb").read(int(float(mb) * 1e6))
    raw = fsio.deflate(data)
    p = os.path.join("/tmp", "scale.raw")
    open(p, "wb").write(raw)
    t = time.time()
    r = subprocess.run([fsio.BIN, p, "--size", str(len(data)), "--crc", str(zlib.crc32(data)),
                        "--threads", str(os.cpu_count())], capture_output=True, text=True, check=True)
    dt = time.time() - t
    s = json.loads(r.stdout)
    valid = sum(c.get("valid", 0) for c in s["counts"].values())
    row = {"MB": float(mb), "N": len(data), "compressed": len(raw), "B": s["bits"], "seconds": round(dt, 2),
           "q": valid / s["bits"], "crc_match_count": s["crc_match_count"], "threads": os.cpu_count(),
           "env": fsio.env()}
    open(out, "a").write(json.dumps(row) + "\n")
    print(row, flush=True)
