"""Run the frozen archive follow-up and the independent Calgary replication."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing
from pathlib import Path
import platform
import random
import sys
import tarfile
import time
import zlib

from matched_audit import HERE, INCOMPLETE, SIZE, SYNTAX, audit, fraction_record, input_rows, mean_bounds

ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from certify import Entry, classify
from extra_distance import inflate
from fixtures import flip
from phase_trials import state
from standard_witness import archive, payload

CALGARY_SHA256 = "e109eebdc19c5cee533c58bd6a49a4be3a77cc52f84ba234a089148a4f2093b7"
CALGARY = dict(bib=111261, book1=768771, book2=610856, geo=102400, news=377109,
               obj1=21504, obj2=246814, paper1=53161, paper2=82199, pic=513216,
               progc=39611, progl=71646, progp=49379, trans=93695)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blind_job(job):
    received, size, target, seconds = job
    start = time.process_time()
    info, _ = classify(Entry(received, size, target), radius=2, seconds=seconds)
    return info, time.process_time() - start


def score(received, historical, target, info):
    masks = info["bit_masks"]
    decoded = []
    for mask in masks:
        assert len(set(mask)) == len(mask) <= 2
        assert all(0 <= p < 8 * len(received) for p in mask)
        plain = inflate(flip(received, mask), len(historical))
        assert plain is not None and len(plain) == len(historical)
        assert zlib.crc32(plain) == target
        decoded.append(plain)
    assert len(decoded) == len(set(decoded))
    if info["status"] == "unique":
        assert decoded == [historical] and info["coverage"] == "all-plaintexts"
    elif info["status"] == "ambiguous":
        assert len(decoded) == 2 and info["coverage"] == "two-distinct-witnesses"
    else:
        assert info["status"] == INCOMPLETE and len(decoded) <= 1 and info["coverage"] == "partial"
    return historical in decoded


def old_inputs(folder):
    rows = json.loads((HERE / "phase-inputs.json").read_text(encoding="utf-8"))["rows"]
    sources = {}
    for row in rows:
        base = folder / "entries" / row["key"]
        raw = base.with_suffix(base.suffix + ".raw").read_bytes()
        plain = base.with_suffix(base.suffix + ".plain").read_bytes()
        assert (len(raw), len(plain), sha(raw), sha(plain), f"{zlib.crc32(plain):08x}") == (
            row["compressed"], row["size"], row["raw_sha256"], row["sha256"], row["crc32"])
        sources[row["key"]] = raw, plain
    draws = {(row["key"], row["trial"]): row for row in input_rows(HERE / "phase-five.jsonl")}
    assert len(draws) == 880
    for (key, _), row in draws.items():
        raw, plain = sources[key]
        assert state(flip(raw, row["damage"]), len(plain)) == row["state"], (key, row["trial"])
    focus = audit()["unresolved_cases"]
    assert len(focus) == 122
    return sources, [draws[row["key"], row["trial"]] for row in focus]


def calgary_inputs(path):
    assert sha(path.read_bytes()) == CALGARY_SHA256
    sources, draws, manifest = {}, [], []
    with tarfile.open(path, "r:gz") as tar:
        members = {}
        for member in tar:
            name = Path(member.name).name
            if member.isfile() and name in CALGARY:
                assert name not in members
                members[name] = member
        assert members.keys() == CALGARY.keys()
        for name, expected_size in CALGARY.items():
            member = members[name]
            assert member.size == expected_size
            with tar.extractfile(member) as source:
                file_data = source.read()
            plain = file_data[:32768]
            raw = payload(archive(plain))
            target = zlib.crc32(plain)
            assert inflate(raw, len(plain)) == plain
            sources[name] = raw, plain
            manifest.append(dict(file=name, file_size=len(file_data), file_sha256=sha(file_data),
                                 prefix_size=len(plain), prefix_sha256=sha(plain),
                                 compressed=len(raw), payload_sha256=sha(raw), crc32=f"{target:08x}"))
            rng = random.Random("calgary-matched-v1/122701/" + name)
            for i in range(1, 17):
                damage = sorted(rng.sample(range(8 * len(raw)), 2))
                observed_state = state(flip(raw, damage), len(plain))
                draws.append(dict(key=name, trial=i, damage=damage, state=observed_state))
    assert len(draws) == 224
    return sources, draws, manifest


def run(pool, sources, draws, seconds, output):
    # Only these tuples cross into spawned worker processes.
    jobs = []
    for row in draws:
        raw, historical = sources[row["key"]]
        jobs.append((flip(raw, row["damage"]), len(historical), zlib.crc32(historical), seconds))
    for row, (received, _, target, _), (info, cpu) in zip(draws, jobs, pool.map(blind_job, jobs)):
        historical = sources[row["key"]][1]
        source_seen = score(received, historical, target, info)
        result = {key: row[key] for key in ("key", "trial", "damage", "state")}
        result.update(budget=seconds, solver_cpu_seconds=cpu, source_among_returned=source_seen,
                      independently_replayed=len(info["bit_masks"]), **info)
        output.write(json.dumps(result, separators=(",", ":")) + "\n")
        output.flush()


def calgary_summary(rows):
    totals = Counter(row["status"] for row in rows)
    files = {name: {} for name in CALGARY}
    strata = {}
    for row in rows:
        files[row["key"]].setdefault(row["state"], Counter())[row["status"]] += 1
        strata.setdefault(row["state"], Counter())[row["status"]] += 1
    matched = {key: cells for key, cells in files.items() if SIZE in cells and SYNTAX in cells}
    bounds = [fraction_record(x) for x in mean_bounds(matched)] if matched else None
    return dict(draws=len(rows), totals=totals, strata=strata, files=files,
                matched_files=list(matched), file_matched_bounds=bounds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("frozen", "calgary"))
    parser.add_argument("input", type=Path, help="archived cache or the Calgary tar.gz")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.cohort == "frozen":
        sources, draws = old_inputs(args.input)
        manifest, workers, seconds = None, 4, 10
    else:
        sources, draws, manifest = calgary_inputs(args.input)
        workers, seconds = 2, 4
    engine = ROOT / ("zipcert.dll" if sys.platform == "win32" else "zipcert.so")
    metadata = dict(cohort=args.cohort, plan_sha256=sha((HERE / "MATCHED-PLAN.md").read_bytes()),
                    python=platform.python_version(), zlib=zlib.ZLIB_RUNTIME_VERSION,
                    system=platform.platform(), processor=platform.processor(),
                    engine_sha256=sha(engine.read_bytes()), workers=workers, solver_wall_budget=seconds)
    if manifest:
        metadata.update(dataset_sha256=CALGARY_SHA256, scorer_manifest=manifest)
    start = time.monotonic()
    context = multiprocessing.get_context("spawn")
    with args.output.open("x", encoding="utf-8") as out:
        with ProcessPoolExecutor(workers, mp_context=context) as pool:
            run(pool, sources, draws, seconds, out)
    trials = input_rows(args.output)
    assert len(trials) == len(draws)
    metadata.update(experiment_wall_seconds=time.monotonic() - start,
                    solver_cpu_seconds=sum(row["solver_cpu_seconds"] for row in trials),
                    independently_replayed=sum(row["independently_replayed"] for row in trials))
    if manifest:
        metadata["summary"] = calgary_summary(trials)
    args.output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
