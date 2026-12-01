"""Measure legal, length-preserving disjoint repair masks and fatal prefixes."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from math import comb
import multiprocessing
from pathlib import Path
import random
import statistics
import zlib

from matched_trials import HERE, SYNTAX, calgary_inputs, flip, inflate, input_rows, old_inputs, sha


EXTENDED = "too many length or distance symbols"


def fatal_prefix(received, expected_size):
    def error(end):
        try:
            zlib.decompressobj(-15).decompress(received[:end], max(8 << 20, expected_size * 4) + 1)
        except zlib.error as exc:
            return str(exc).partition("while decompressing data: ")[2]
        return None

    end = len(received)
    message = error(end)
    if not message or EXTENDED in message:
        return None, message
    start = 0
    while end - start > 1:
        mid = (start + end) // 2
        if error(mid):
            end = mid
        else:
            start = mid
    assert error(end) == message and error(end - 1) is None
    return 8 * end, message


def strict_length(raw, size):
    decoder = zlib.decompressobj(-15)
    try:
        plain = decoder.decompress(raw, size + 1)
    except zlib.error as exc:
        return inflate(raw, size) if EXTENDED in str(exc) else None
    return plain if len(plain) == size and decoder.eof and not decoder.unused_data else None


def available_position(rank, damage):
    for missing in damage:
        rank += rank >= missing
    return rank


def measure(args):
    row, received, size, target = args
    bits = 8 * len(received)
    damage = row["damage"]
    assert damage == sorted(damage) and len(set(damage)) == 2
    total = comb(bits - 2, 2)
    frontier, message = fatal_prefix(received, size) if row["state"] == SYNTAX else (None, None)
    eligible = None
    if frontier is not None:
        available = frontier - sum(bit < frontier for bit in damage)
        eligible = total - comb(bits - 2 - available, 2)

    rng = random.Random("disjoint-pairs-v1/" + row["key"] + "/" + str(row["trial"]))
    exact = total <= 2048
    if exact:
        ranks = combinations(range(bits - 2), 2)
        draws = total
    else:
        draws = 128
        ranks = (rng.sample(range(bits - 2), 2) for _ in range(draws))
    valid_size = accepted = frontier_hits = 0
    witnesses = []
    for i, j in ranks:
        mask = sorted((available_position(i, damage), available_position(j, damage)))
        assert not set(mask).intersection(damage)
        if frontier is not None and mask[0] < frontier:
            frontier_hits += 1
        repaired = flip(received, mask)
        plain = strict_length(repaired, size)
        if plain is None:
            continue
        assert frontier is None or mask[0] < frontier, (row["key"], row["trial"], mask, frontier)
        valid_size += 1
        if zlib.crc32(plain) == target:
            assert inflate(repaired, size) == plain
            accepted += 1
            witnesses.append(mask)
    return dict(key=row["key"], trial=row["trial"], state=row["state"], damage=damage,
                compressed=len(received), expanded=size, population_disjoint_pairs=total,
                exact=exact, tested=draws, valid_length=valid_size, crc_matches=accepted,
                crc_masks=witnesses, fatal_prefix_bits=frontier, fatal_error=message,
                eligible_cap=eligible, sample_hitting_prefix=frontier_hits if eligible is not None else None)


def summarize_group(rows):
    fractions = [r["valid_length"] / r["tested"] for r in rows]
    counts = [r["population_disjoint_pairs"] * f for r, f in zip(rows, fractions, strict=True)]
    bounded = [r for r in rows if r["eligible_cap"] is not None]
    cap = [r["eligible_cap"] / r["population_disjoint_pairs"] for r in bounded]
    position = [r["fatal_prefix_bits"] / (8 * r["compressed"]) for r in bounded]
    return dict(draws=len(rows), tested=sum(r["tested"] for r in rows),
                exact_observations=sum(r["exact"] for r in rows),
                valid_length=sum(r["valid_length"] for r in rows),
                crc_matches=sum(r["crc_matches"] for r in rows),
                with_valid_pairs=sum(r["valid_length"] > 0 for r in rows),
                median_fraction=statistics.median(fractions),
                mean_observation_fraction=statistics.mean(fractions),
                quartile_fractions=statistics.quantiles(fractions, n=4, method="inclusive") if len(rows) > 1 else fractions,
                median_estimated_pair_count=statistics.median(counts),
                with_fatal_prefix=len(bounded),
                median_fatal_prefix_fraction=statistics.median(position) if position else None,
                quartile_fatal_prefix_fractions=statistics.quantiles(position, n=4, method="inclusive") if len(position)>1 else position,
                median_eligible_cap_fraction=statistics.median(cap) if cap else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("archive", "calgary"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.cohort == "archive":
        sources, _ = old_inputs(args.input)
        rows = input_rows(HERE / "phase-five.jsonl")
    else:
        sources, draws, manifest = calgary_inputs(args.input)
        rows = input_rows(HERE / "calgary-matched.jsonl")
        assert all(all(row[k] == draw[k] for k in draw) for row, draw in zip(rows, draws, strict=True))
    # The workers receive the observation and the planted positions for sampling.
    # The candidate acceptance rule never receives a historical plaintext or digest.
    jobs = []
    for row in rows:
        raw, original = sources[row["key"]]
        jobs.append((row, flip(raw, row["damage"]), len(original), zlib.crc32(original)))
    context = multiprocessing.get_context("spawn")
    strata = defaultdict(list)
    with args.output.open("x", encoding="utf-8") as out:
        with ProcessPoolExecutor(args.workers, mp_context=context) as pool:
            for row in pool.map(measure, jobs):
                state = row["state"]
                strata[state].append(row)
                size = row["compressed"]
                bucket = "under-8KiB" if size < 8192 else "8-to-64KiB" if size < 65536 else "64KiB-or-more"
                strata[f"{state}/{bucket}"].append(row)
                out.write(json.dumps(row, separators=(",", ":")) + "\n")
                out.flush()
    metadata = dict(cohort=args.cohort, zlib=zlib.ZLIB_RUNTIME_VERSION,
                    plan_sha256=sha((HERE / "FOLLOWUP-PLAN.md").read_bytes()),
                    summary={k: summarize_group(v) for k, v in sorted(strata.items())})
    args.output.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
