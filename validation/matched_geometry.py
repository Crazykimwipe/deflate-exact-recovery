"""Verify clean-endpoint certificates and audit distances of observed witnesses."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from math import comb
from pathlib import Path
import random
import zlib

from matched_audit import HERE, input_rows
from phase_verify import CheckEntry, Libdeflate, xor


def covers(observation, endpoint):
    return len(set(observation).intersection(endpoint)) >= (len(endpoint) + 1) // 2


def shell_count(bits, endpoints):
    close = set()
    far_pairs = set()
    for endpoint in endpoints:
        assert 1 <= len(endpoint) <= 4
        if len(endpoint) <= 2:
            close.update(endpoint)
        else:
            far_pairs.update(combinations(sorted(endpoint), 2))
    additional = sum(not close.intersection(pair) for pair in far_pairs)
    return comb(bits, 2) - comb(bits - len(close), 2) + additional, close, additional


def check_small_cubes():
    rng = random.Random(122702)
    exhaustive = sampled = checked = 0

    def check_family(bits, family, observations):
        direct = sum(any(len(set(pair) ^ set(endpoint)) <= 2 for endpoint in family)
                     for pair in observations)
        assert direct == shell_count(bits, family)[0]
        assert direct == sum(any(covers(pair, endpoint) for endpoint in family)
                             for pair in observations)

    for bits in range(4, 10):
        shells = [list(combinations(range(bits), d)) for d in range(1, 5)]
        observations = shells[1]
        endpoints = sum(shells, [])
        for endpoint in endpoints:
            distance = len(endpoint)
            hits = sum(len(set(pair) ^ set(endpoint)) <= 2 for pair in observations)
            assert hits == (bits - 1, 2 * bits - 3, 3, 6)[distance - 1]
            checked += 1
        if bits == 4:
            for count in range(len(endpoints) + 1):
                for family in combinations(endpoints, count):
                    check_family(bits, family, observations)
                    exhaustive += 1
        else:
            for count in range(1, 22):
                for _ in range(12):
                    check_family(bits, rng.sample(endpoints, count), observations)
                    sampled += 1
    partitions = 0
    for bits in range(2, 13):
        single = [0, *(1 << i for i in range(bits))]
        for p, q in combinations(single[1:], 2):
            brute = {mask for mask in range(1 << bits)
                     if mask.bit_count() <= 2 and (p ^ q ^ mask).bit_count() <= 3}
            union = {mask ^ center for mask in single for center in (0, p, q)}
            assert brute == union and len(union) == 3 * bits - 2
            partitions += 1
    return dict(single_endpoints=checked, exhaustive_families=exhaustive,
                sampled_families=sampled, three_ball_partitions=partitions)


def geometry(cache, followups):
    old = input_rows(HERE / "phase-five.jsonl")
    trials = {(row["key"], row["trial"]): row for row in old}
    for row in followups:
        identity = row["key"], row["trial"]
        assert trials[identity]["status"] == "incomplete" and trials[identity]["damage"] == row["damage"]
        if row["status"] != "incomplete":
            trials[identity] = row
    relative = defaultdict(list)
    for identity, row in trials.items():
        relative[row["key"]].append(row)

    pure = Libdeflate()
    sources = []
    state_counts = defaultdict(Counter)
    decisions = []
    try:
        for spectrum in input_rows(HERE / "phase-spectrum.jsonl"):
            key = spectrum["key"]
            base = cache / "entries" / key
            original = Path(str(base) + ".plain").read_bytes()
            entry = CheckEntry(Path(str(base) + ".zip").read_bytes(), original)
            assert 8 * entry.n == spectrum["B"]
            endpoints = {tuple(endpoint) for endpoint in spectrum["silent_masks"]}
            assert len(endpoints) == len(spectrum["silent_masks"])
            for endpoint in endpoints:
                assert entry.read(endpoint, pure) != original
            predicted, support, additional = shell_count(spectrum["B"], endpoints)
            assert not additional
            sources.append(dict(key=key, payload_bits=spectrum["B"], endpoints=len(endpoints),
                                hit_positions=len(support), certified_observations=predicted,
                                all_weight_two=comb(spectrum["B"], 2)))
            for row in relative[key]:
                state = state_counts[row["state"]]
                state["draws"] += 1
                damage = row["damage"]
                if row["state"] == "size-preserving":
                    changed = entry.changed(damage)
                    received = zlib.decompress(changed[entry.offset:entry.offset + entry.n], -15)
                    assert len(received) == len(original)
                    crc_accepts = zlib.crc32(received) == entry.crc
                    state["received_crc_passes"] += crc_accepts
                    if crc_accepts:
                        assert entry.read(damage, pure) == received
                        state["received_crc_passes_with_different_plaintext"] += received != original
                covered = bool(support.intersection(damage))
                state["archived_close_support_hit"] += covered
                assert not covered or row["status"] != "unique"
                if row["status"] != "ambiguous":
                    if covered:
                        state["close_support_hit_among_incomplete"] += 1
                    continue
                state["ambiguous"] += 1
                state["ambiguous_explained_by_archived_support"] += covered
                outputs, other_endpoints = [], []
                for repair in row["bit_masks"]:
                    assert 0 <= len(repair) <= 2
                    endpoint = xor(damage, repair)
                    plain = entry.read(endpoint, pure)
                    outputs.append(plain)
                    if plain != original:
                        assert 1 <= len(endpoint) <= 4 and covers(damage, endpoint)
                        other_endpoints.append(dict(repair=repair, from_source=endpoint))
                assert len(outputs) == 2 and outputs[0] != outputs[1] and other_endpoints
                nearest = min(len(w["from_source"]) for w in other_endpoints)
                state[f"nearest_returned_alternative_at_{nearest}"] += 1
                state["both_returned_outputs_are_alternatives"] += len(other_endpoints) == 2
                decisions.append(dict(key=key, trial=row["trial"], state=row["state"], damage=damage,
                                      independently_verified_masks=row["bit_masks"],
                                      archived_close_support_hit=covered,
                                      alternative_endpoints=other_endpoints))
    finally:
        pure.free(pure.ctx)
    assert len(sources) == 55 and sum(row["endpoints"] for row in sources) == 4240
    assert sum(g["draws"] for g in state_counts.values()) == 880
    return dict(cube_validation=check_small_cubes(), source_counts=sources,
                draw_counts_by_state=state_counts, ambiguous_draws=decisions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_cache", type=Path)
    parser.add_argument("--followup", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = geometry(args.archive_cache, input_rows(args.followup) if args.followup else ())
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
