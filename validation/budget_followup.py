"""Repeat the frozen 880 uniform observations with a five-second solver deadline."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import zlib

from mixed import ROOT
from fixtures import flip
from phase_inputs import sha
from phase_trials import state
from certify import Entry, classify, replay


def measure(job):
    cache, row, source = job
    base = cache / "entries" / row["key"]
    data = Path(str(base) + ".raw").read_bytes()
    plain = Path(str(base) + ".plain").read_bytes()
    assert sha(data) == source["raw_sha256"]
    assert sha(plain) == source["sha256"] and len(plain) == source["size"]
    assert zlib.crc32(plain) == int(source["crc32"], 16)
    observed = flip(data, row["damage"])
    entry = Entry(observed, source["size"], int(source["crc32"], 16))
    assert state(observed, len(plain)) == row["state"]
    info, outputs = classify(entry, radius=2, seconds=5)
    assert info["status"] != "none"
    assert info["status"] != "unique" or outputs == [plain]
    assert info["status"] != "ambiguous" or len(set(outputs)) >= 2
    assert [replay(entry, mask) for mask in info["bit_masks"]] == outputs
    assert row["status"] == "incomplete" or info["status"] in ("incomplete", row["status"])
    return {**{k: row[k] for k in ("key", "arm", "trial", "damage", "state")},
            "budget": 5, "baseline": row["status"], "source_among_returned": plain in outputs, **info}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    val = ROOT / "validation"
    sources = {r["key"]: r for r in map(json.loads, (val / "phase-geometry.jsonl").read_text().splitlines())}
    trials = [r for r in map(json.loads, (val / "phase-two.jsonl").read_text().splitlines()) if r["arm"] == "uniform"]
    assert len({(r["key"], r["trial"]) for r in trials}) == len(trials) == 880
    with ProcessPoolExecutor(args.workers) as pool, args.output.open("w") as out:
        for row in pool.map(measure, ((args.cache, r, sources[r["key"]]) for r in trials)):
            out.write(json.dumps(row, separators=(",", ":")) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
