"""Spend a fixed budget on the syntax errors with the largest lower-bound weight."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import json
import multiprocessing
from pathlib import Path

from disjoint_pairs import fatal_prefix
from matched_audit import HERE, INCOMPLETE, SIZE, SYNTAX, fraction_record, input_rows, mean_bounds
from matched_trials import calgary_inputs, flip, old_inputs, run, sha


def by_group(rows, group):
    cells = defaultdict(lambda: defaultdict(Counter))
    for row in rows:
        cells[group(row)][row["state"]][row["status"]] += 1
    return {name: states for name, states in cells.items() if SIZE in states and SYNTAX in states}


def update(rows, followup):
    updated = {(r["key"], r["trial"]): r for r in rows}
    for row in followup:
        identity = row["key"], row["trial"]
        old = updated[identity]
        assert old["status"] == INCOMPLETE and (old["state"], old["damage"]) == (row["state"], row["damage"])
        updated[identity] = {**old, **row}
    return list(updated.values())


def ledger(rows, sources, group):
    cells = by_group(rows, group)
    weights = []
    for row in rows:
        key = group(row)
        if (key not in cells or row["status"] != INCOMPLETE or
                row["state"] not in (SIZE, SYNTAX)):
            continue
        weight = Fraction(1, len(cells) * sum(cells[key][row["state"]].values()))
        weights.append((weight, row))
    weights.sort(key=lambda entry: (-entry[0], entry[1]["key"], entry[1]["trial"]))
    out = []
    for weight, row in weights:
        key = row["key"]
        raw, original = sources[key]
        frontier = error = None
        if row["state"] == SYNTAX:
            frontier, error = fatal_prefix(flip(raw, row["damage"]), len(original))
        out.append(dict(key=key, trial=row["trial"], damage=row["damage"], state=row["state"],
                        weight=fraction_record(weight), compressed=len(raw),
                        fatal_prefix_bits=frontier, fatal_error=error))
    return out


def priority(pool, sources, rows, output, expected_groups):
    group = lambda row: row["key"]
    cells = by_group(rows, group)
    assert len(cells) == expected_groups
    unresolved = ledger(rows, sources, group)
    candidates = [row for row in unresolved if row["state"] == SYNTAX][:16]
    assert len(candidates) == 16
    before = mean_bounds(cells)
    plan = sum(Fraction(row["weight"]["fraction"]) for row in candidates)
    with output.open("x", encoding="utf-8") as handle:
        run(pool, sources, candidates, 20, handle)
    measured = input_rows(output)
    assert len(measured) == 16
    completed = update(rows, measured)
    after = mean_bounds(by_group(completed, group))
    return dict(all_draws=len(rows), matched=expected_groups,
                before=[fraction_record(value) for value in before],
                after=[fraction_record(value) for value in after],
                maximum_selected_lower_increase=fraction_record(plan),
                actual_lower_increase=fraction_record(after[0] - before[0]),
                selected=candidates, statuses=Counter(r["status"] for r in measured),
                residual=ledger(completed, sources, group))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_cache", type=Path)
    parser.add_argument("calgary_archive", type=Path)
    parser.add_argument("output_folder", type=Path)
    args = parser.parse_args()
    archive, _ = old_inputs(args.archive_cache)
    long = input_rows(HERE / "phase-five.jsonl")
    more = input_rows(HERE / "matched-followup.jsonl")
    calgary, _, manifest = calgary_inputs(args.calgary_archive)
    assert manifest == json.loads((HERE / "calgary-matched.json").read_text(encoding="utf-8"))["scorer_manifest"]
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(4, mp_context=context) as pool:
        archived = priority(pool, archive, update(long, more), args.output_folder / "priority-archive.jsonl", 41)
        replicated = priority(pool, calgary, input_rows(HERE / "calgary-matched.jsonl"),
                              args.output_folder / "priority-calgary.jsonl", 12)
    manifest = json.loads((HERE / "phase-inputs.json").read_text(encoding="utf-8"))
    files = {row["key"]: row["source"] for row in manifest["rows"]}
    updated = update(update(long, more), input_rows(args.output_folder / "priority-archive.jsonl"))
    cells = by_group(updated, lambda row: files[row["key"]])
    summary = dict(plan_sha256=sha((HERE / "FOLLOWUP-PLAN.md").read_bytes()), archive=archived, calgary=replicated,
                   archived_file_bounds=[fraction_record(value) for value in mean_bounds(cells)])
    (args.output_folder / "priority-results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
