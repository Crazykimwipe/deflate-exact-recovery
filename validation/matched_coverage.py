"""Compare full plaintext sets for capped indexes and cross-block LZ77 copies."""

import argparse
from collections import Counter, defaultdict
import ctypes
from itertools import combinations, product
import json
from math import comb
from pathlib import Path
import tempfile

from cross_block import sample as cross_block
from extra_distance import inflate
from fixtures import AMBIGUOUS, flip
from mixed import crc, instrument


def enumerate_plaintexts(raw, size):
    groups = defaultdict(dict)
    for weight in range(3):
        for mask in combinations(range(len(raw) * 8), weight):
            plain = inflate(flip(raw, mask), size)
            if plain is not None:
                groups[crc(plain)].setdefault(plain, []).append(mask)
    return groups


def compare(lib, name, raw, size, targets, groups, policies, mutation_test=False):
    observer_type = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_void_p, ctypes.c_int)
    lib.configure.argtypes = [observer_type, ctypes.c_int, ctypes.c_int]
    fn = lib.certify_payload
    fn.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_uint32, ctypes.c_int,
                   ctypes.c_double, ctypes.c_int, ctypes.POINTER(ctypes.c_int),
                   ctypes.POINTER(ctypes.c_uint64)]

    def observed(crc_target, policy, mutant):
        answers, routes = set(), defaultdict(set)
        failures = []
        expected = groups.get(crc_target, {})
        @observer_type
        def save(i, j, route, buffer, length):
            plain = ctypes.string_at(buffer, length)
            mask = tuple(sorted(bit for bit in (i, j) if bit >= 0))
            if mask not in expected.get(plain, ()):
                failures.append((mask, plain.hex()))
            answers.add(plain)
            if route:
                routes[route].add(mask)
        lib.configure(save, policy, mutant)
        counts = (ctypes.c_uint64 * 12)()
        code = fn(raw, len(raw), size, crc_target, 2, 30, 0, (ctypes.c_int * 5)(), counts)
        assert code == 0 and not failures, (name, crc_target, policy, mutant, code, failures)
        return answers, routes, counts[10]

    result = []
    for policy in policies:
        routed = Counter()
        lost = {}
        interactions = 0
        for target in targets:
            actual, routes, cross = observed(target, policy, 0)
            assert actual == set(groups.get(target, ())), (name, policy, target)
            interactions += cross
            for route, masks in routes.items():
                routed[route] += len(masks)
                if mutation_test and route not in lost:
                    reduced, _, _ = observed(target, policy, route)
                    removed = actual - reduced
                    if removed:
                        lost[route] = dict(crc32=f"{target:08x}", removed_plaintexts=[
                            dict(plaintext_hex=x.hex(), masks=groups[target][x]) for x in sorted(removed)])
        counts = Counter(min(2, len(groups.get(target, ()))) for target in targets)
        result.append(dict(case=name, raw=raw.hex(), output_bytes=size, policy=policy,
                           targets=len(targets), reachable_targets=len(groups),
                           masks_per_target=sum(comb(len(raw) * 8, d) for d in range(3)),
                           empty=counts[0], singleton=counts[1], ambiguous=counts[2],
                           first_only=routed[1], second_only=routed[2],
                           mutation_failures=lost, cross_hits=interactions))
    return result


def run(lib):
    records = []
    for name, raw, size in (
        ("fixed-literals", bytes.fromhex("737472760100"), 4),
        ("fixed-copy", bytes.fromhex("4b4c4a4e04a31400"), 10),
        ("seven-plaintexts", bytes.fromhex("63604000201b4ca288c16888382a098200"), 65),
        ("collision-after-header-change", AMBIGUOUS, 105),
    ):
        groups = enumerate_plaintexts(raw, size)
        absent = next(n for n in range(len(groups) + 1) if n not in groups)
        records.extend(compare(lib, name, raw, size, sorted(set(groups) | {absent}), groups,
                               (0, 1, 2) if name.startswith("fixed") else (0,), mutation_test=True))

    raw, redirect = cross_block()
    size = 20
    base = inflate(raw, size)
    mixed = []
    for first, second in product(range(40, 72), (redirect + 3, redirect + 4)):
        first_out, second_out, joint = [inflate(flip(raw, m), size)
                                        for m in ((first,), (second,), (first, second))]
        assert all(x is not None for x in (base, first_out, second_out, joint))
        term = crc(base) ^ crc(first_out) ^ crc(second_out) ^ crc(joint)
        assert term
        mixed.append(dict(mask=(first, second), target=crc(joint), mixed_crc=f"{term:08x}"))
    groups = enumerate_plaintexts(raw, size)
    absent = next(n for n in range(len(groups) + 1) if n not in groups)
    results = compare(lib, "stored-to-fixed-overlap", raw, size, sorted(set(groups) | {absent}),
                      groups, (0,))
    assert results[0]["cross_hits"] >= len(mixed)
    results[0]["mixed_derivatives"] = mixed
    records.extend(results)

    # Crossing the same physical block boundary can also leave no valid parse.
    damaged = flip(raw, (1, 44))
    groups = enumerate_plaintexts(damaged, size)
    absent = next(n for n in range(len(groups) + 1) if n not in groups)
    assert inflate(damaged, size) is None
    records.extend(compare(lib, "faulted-cross-block", damaged, size, sorted(set(groups) | {absent}),
                           groups, (0,)))
    assert {route for row in records for route in row["mutation_failures"]} == {1, 2}
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        records = run(instrument(Path(folder)))
    args.output.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
