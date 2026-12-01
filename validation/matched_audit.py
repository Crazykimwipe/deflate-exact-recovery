"""Audit the archived uniform trials and compute sharp finite-cohort bounds."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SIZE = "size-preserving"
SYNTAX = "syntax-error"
INCOMPLETE = "incomplete"
COMPLETE = {"unique", "ambiguous"}


def input_rows(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def uniform(path, budget):
    rows = {}
    for row in input_rows(path):
        if row["arm"] != "uniform":
            continue
        identity = row["key"], row["trial"]
        assert identity not in rows and row["budget"] == budget and row["radius"] == 2
        assert row["status"] in COMPLETE | {INCOMPLETE}
        bits = row["damage"]
        assert len(bits) == 2 and 0 <= bits[0] < bits[1] < row["compressed"] * 8
        rows[identity] = row
    assert len(rows) == 880
    assert all(v == 16 for v in Counter(key for key, trial in rows).values())
    return rows


def interval(size, syntax):
    a, b = sum(size.values()), sum(syntax.values())
    determinate = Fraction(size["ambiguous"], a) - Fraction(syntax["ambiguous"], b)
    return (determinate - Fraction(syntax[INCOMPLETE], b),
            determinate + Fraction(size[INCOMPLETE], a))


def fraction_record(value):
    return {"fraction": str(value), "points": float(100 * value)}


def matching(rows, sources, group=lambda source, row: source["source"]):
    grouped = defaultdict(lambda: defaultdict(Counter))
    for row in rows.values():
        grouped[group(sources[row["key"]], row)][row["state"]][row["status"]] += 1
    return {name: strata for name, strata in sorted(grouped.items())
            if strata[SIZE] and strata[SYNTAX]}


def mean_bounds(groups):
    pairs = [interval(strata[SIZE], strata[SYNTAX]) for strata in groups.values()]
    return tuple(sum(values) / len(pairs) for values in zip(*pairs))


def audit(followups=()):
    short = uniform(HERE / "phase-two.jsonl", 0.5)
    long = uniform(HERE / "phase-five.jsonl", 5)
    manifest = json.loads((HERE / "phase-inputs.json").read_text(encoding="utf-8"))
    sources = {row["key"]: row for row in manifest["rows"]}
    assert len(sources) == 55 and short.keys() == long.keys()
    assert set(sources) == {key for key, trial in long}

    counts = {time: defaultdict(Counter) for time in ("short", "long", "either")}
    transitions = Counter()
    stable = ("damage", "state", "compressed", "uncompressed", "crc32")
    for identity, old in short.items():
        new = long[identity]
        assert all(old[field] == new[field] for field in stable)
        source = sources[old["key"]]
        assert (new["compressed"], new["uncompressed"], new["crc32"]) == (
            source["compressed"], source["size"], source["crc32"])
        assert new["baseline"] == old["status"]
        old_status, new_status = old["status"], new["status"]
        determinate = {old_status, new_status} & COMPLETE
        assert len(determinate) <= 1
        transitions[f"{old_status} to {new_status}"] += 1
        for label in ("all", new["state"]):
            counts["short"][label][old_status] += 1
            counts["long"][label][new_status] += 1
            counts["either"][label][next(iter(determinate), INCOMPLETE)] += 1

    files = matching(long, sources)
    assert len(files) == 11
    lower, upper = mean_bounds(files)
    entries = matching(long, sources, lambda source, row: row["key"])
    entries_lower, entries_upper = mean_bounds(entries)
    pooled = interval(counts["long"][SIZE], counts["long"][SYNTAX])
    per_file = {}
    pivots = []
    for name, strata in files.items():
        within = interval(strata[SIZE], strata[SYNTAX])
        per_file[name] = {
            "counts": strata,
            "bounds": [fraction_record(x) for x in within],
            "width_contribution": fraction_record((within[1] - within[0]) / len(files)),
        }
    for (key, trial), row in long.items():
        name = sources[key]["source"]
        if name not in files or row["state"] not in (SIZE, SYNTAX) or row["status"] != INCOMPLETE:
            continue
        coefficient = Fraction(1, len(files) * sum(files[name][row["state"]].values()))
        pivots.append((coefficient, name, key, trial, row))
    pivots.sort(key=lambda p: (-p[0], p[1], p[2], p[3]))
    assert sum(weight for weight, *_ in pivots) == upper - lower

    # Compare the independently reconstructed aggregation with the archived report.
    reported = json.loads((HERE / "review-summary.json").read_text(encoding="utf-8"))
    assert counts == {name: {label: cell[name] for label, cell in reported["deadlines"].items()}
                      for name in counts}
    assert transitions == reported["transitions"]
    assert files.keys() == reported["within_file_difference_bounds"].keys()
    assert all(abs(float(x) - y) < 1e-14
               for x, y in zip((lower, upper), reported["equally_weighted_bounds"]))
    assert all(abs(x["points"] / 100 - y) < 1e-14 for name, stats in per_file.items()
               for x, y in zip(stats["bounds"], reported["within_file_difference_bounds"][name]))

    result = {
        "counts": counts,
        "transitions": transitions,
        "pooled_bounds": [fraction_record(x) for x in pooled],
        "file_matched_bounds": [fraction_record(x) for x in (lower, upper)],
        "entry_matched_sensitivity": {
            "entries": len(entries),
            "bounds": [fraction_record(x) for x in (entries_lower, entries_upper)],
        },
        "files": per_file,
        "width_by_state": {state: fraction_record(sum(p[0] for p in pivots if p[4]["state"] == state))
                           for state in (SIZE, SYNTAX)},
        "unresolved_cases": [
            {"file": name, "key": key, "trial": trial, "damage": row["damage"],
             "state": row["state"], "compressed": row["compressed"],
             "width_contribution": fraction_record(weight),
             "status_that_raises_lower_bound": "ambiguous" if row["state"] == SIZE else "unique"}
            for weight, name, key, trial, row in pivots
        ],
    }
    if followups:
        updated = long.copy()
        eligible = {(key, trial) for _, _, key, trial, _ in pivots}
        assert len({(row["key"], row["trial"]) for row in followups}) == len(followups)
        for row in followups:
            key = row["key"], row["trial"]
            old = updated[key]
            assert key in eligible and old["status"] == INCOMPLETE
            assert all(row[field] == old[field] for field in stable)
            assert row["status"] in COMPLETE | {INCOMPLETE}
            updated[key] = {**old, "status": row["status"]}
        new_files = matching(updated, sources)
        assert new_files.keys() == files.keys()
        new_lower, new_upper = mean_bounds(new_files)
        assert lower <= new_lower <= new_upper <= upper
        result["further_decisions"] = {
            "attempted": len(followups),
            "statuses": Counter(row["status"] for row in followups),
            "all_880": Counter(row["status"] for row in updated.values()),
            "file_matched_bounds": [fraction_record(x) for x in (new_lower, new_upper)],
            "entry_matched_bounds": [fraction_record(x) for x in mean_bounds(
                matching(updated, sources, lambda source, row: row["key"]))],
            "by_file": {name: [fraction_record(x) for x in interval(strata[SIZE], strata[SYNTAX])]
                        for name, strata in new_files.items()},
            "unresolved_cases": [case for case in result["unresolved_cases"]
                                 if updated[case["key"], case["trial"]]["status"] == INCOMPLETE],
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--followup", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit(input_rows(args.followup) if args.followup else ())
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
