"""Certify the minimum clean distance of alternatives to ambiguous observations."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
from pathlib import Path
import time
import zlib

from matched_trials import Entry, HERE, calgary_inputs, classify, flip, inflate, input_rows, old_inputs, sha


def solve(job):
    payload, size, target, engine, seconds = job
    start = time.process_time()
    result, _ = classify(Entry(payload, size, target), engine=engine, radius=1, seconds=seconds)
    result["solver_cpu_seconds"] = time.process_time() - start
    return result


def symmetric_difference(left, right):
    return sorted(set(left) ^ set(right))


def score(raw, original, row, calls):
    damage = row["damage"]
    branches, alternatives, incomplete = [], [], False
    for undo, info in zip(([], damage[:1], damage[1:]), calls, strict=True):
        masks = info["bit_masks"]
        assert all(len(mask) <= 1 for mask in masks)
        assert info["coverage"] == {"none": "all-plaintexts", "unique": "all-plaintexts",
                                    "ambiguous": "two-distinct-witnesses",
                                    "incomplete": "partial"}[info["status"]]
        if undo:
            assert info["status"] != "none"
        incomplete |= info["status"] == "incomplete"
        outputs = []
        for repair in masks:
            received_repair = symmetric_difference(undo, repair)
            from_source = symmetric_difference(damage, received_repair)
            assert len(received_repair) <= 2 and len(from_source) <= 3
            out = inflate(flip(raw, from_source), len(original))
            assert out is not None and zlib.crc32(out) == zlib.crc32(original)
            outputs.append(out)
            if out != original:
                alternatives.append(dict(repair=received_repair, from_source=from_source))
        assert len(set(outputs)) == len(outputs)
        assert ((info["status"], len(outputs)) in
                {("unique", 1), ("none", 0), ("ambiguous", 2), ("incomplete", 0), ("incomplete", 1)})
        if undo and info["status"] == "unique":
            assert outputs == [original]
        branches.append({"undo": undo, **info})
    far = []
    for endpoint in row["alternative_endpoints"]:
        assert 1 <= len(endpoint["from_source"]) <= 4
        assert endpoint["from_source"] == symmetric_difference(damage, endpoint["repair"])
        if len(endpoint["from_source"]) == 4:
            far.append(endpoint)
        elif endpoint not in alternatives:
            alternatives.append(endpoint)
    assert far or alternatives
    finding = "shorter-witness" if alternatives else ("incomplete" if incomplete else "minimum-four")
    return dict(key=row["key"], trial=row["trial"], damage=damage, finding=finding,
                four_bit_witnesses=far,
                shorter_witnesses=alternatives, branches=branches)


def run(sources, trials, outfile, engine, seconds, workers):
    jobs = []
    for row in trials:
        raw, plain = sources[row["key"]]
        target = zlib.crc32(plain)
        p, q = row["damage"]
        for damage in ((p, q), (q,), (p,)):
            jobs.append((flip(raw, damage), len(plain), target, engine, seconds))
    context = multiprocessing.get_context("spawn")
    with outfile.open("x", encoding="utf-8") as out:
        with ProcessPoolExecutor(workers, mp_context=context) as pool:
            replies = iter(pool.map(solve, jobs))
            for row in trials:
                result = score(*sources[row["key"]], row, [next(replies) for _ in range(3)])
                out.write(json.dumps(result, separators=(",", ":")) + "\n")
                out.flush()


def calgary_cases(sources, rows):
    trials = []
    for row in rows:
        if row["status"] != "ambiguous":
            continue
        raw, original = sources[row["key"]]
        endpoints = []
        values = []
        for repair in row["bit_masks"]:
            distance = symmetric_difference(row["damage"], repair)
            plain = inflate(flip(raw, distance), len(original))
            assert plain is not None and zlib.crc32(plain) == zlib.crc32(original)
            values.append(plain)
            if plain != original:
                endpoints.append(dict(repair=repair, from_source=distance))
        assert len(set(values)) == 2 and endpoints
        trials.append({**row, "alternative_endpoints": endpoints})
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_cache", type=Path)
    parser.add_argument("output", type=Path)
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--oracle-control", action="store_true")
    controls.add_argument("--extended-oracle-control", action="store_true")
    controls.add_argument("--calgary", action="store_true")
    parser.add_argument("--geometry", type=Path, default=HERE / "matched-geometry.json")
    parser.add_argument("--additional", type=Path)
    args = parser.parse_args()
    plan = HERE / "MATCHED-DISTANCE.md"
    if args.calgary:
        sources, _, manifest = calgary_inputs(args.archive_cache)
        assert manifest == json.loads((HERE / "calgary-matched.json").read_text(encoding="utf-8"))["scorer_manifest"]
        rows = input_rows(HERE / "calgary-matched.jsonl")
        if args.additional:
            rows += input_rows(args.additional)
        trials = calgary_cases(sources, rows)
        plan = HERE / "FOLLOWUP-PLAN.md"
    else:
        sources, _ = old_inputs(args.archive_cache)
        trials = json.loads(args.geometry.read_text(encoding="utf-8"))["ambiguous_draws"]
        assert len(trials) == 175
    trials.sort(key=lambda row: (len(sources[row["key"]][0]), row["key"], row["trial"]))
    if args.extended_oracle_control:
        trials, engine, seconds, workers = trials[:1], "oracle", 180, 3
        plan = HERE / "MATCHED-DISTANCE-CONTROL.md"
    elif args.oracle_control:
        trials, engine, seconds, workers = trials[:1], "oracle", 60, 1
    else:
        engine, seconds, workers = "fast", 6, 4
    start = time.monotonic()
    run(sources, trials, args.output, engine, seconds, workers)
    rows = input_rows(args.output)
    metadata = dict(plan_sha256=sha(plan.read_bytes()),
                    solver=engine, workers=workers, solver_wall_budget=seconds,
                    queries=3 * len(rows), observations=len(rows),
                    findings=Counter(row["finding"] for row in rows),
                    experiment_wall_seconds=time.monotonic() - start,
                    solver_cpu_seconds=sum(b["solver_cpu_seconds"] for r in rows for b in r["branches"]))
    args.output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
