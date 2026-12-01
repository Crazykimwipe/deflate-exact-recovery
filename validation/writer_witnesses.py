"""Archive writer-compatible alternatives and independently inspect their token changes."""

import argparse
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile
import zlib

from matched_trials import HERE, ROOT, calgary_inputs, flip, inflate, input_rows, old_inputs, sha
from deflate_trace import token_trace
from fixtures import container
from certify import read_entry
from writer_consistency import compare, summarize


def structure(clean, alternate):
    a, b = token_trace(clean), token_trace(alternate)
    layout = [x[0] for x in a] == [x[0] for x in b]
    block_types = [x[0][3] for x in a]
    report = dict(clean_block_types=block_types, alternate_block_types=[x[0][3] for x in b],
                  identical_block_boundaries=layout,
                  identical_huffman_tables=[x[1] for x in a] == [x[1] for x in b])
    if not layout:
        return report
    additions, substitutions, other = 0, [], []
    histograms_equal = True
    for x, y in zip(a, b, strict=True):
        old, new = x[2], y[2]
        additions += abs(len(old) - len(new))
        old_histogram = Counter(token[3] for token in old if token[2] == "literal")
        new_histogram = Counter(token[3] for token in new if token[2] == "literal")
        histograms_equal &= old_histogram == new_histogram
        for first, second in zip(old, new):
            if first == second:
                continue
            if first[:3] == second[:3] and first[2] == "literal":
                substitutions.append(dict(offset_bits=first[0], code_width=first[1] - first[0],
                                          original_byte=first[3], alternative_byte=second[3]))
            else:
                other.append({"original": first, "alternative": second})
    report.update(equal_per_block_literal_histograms=histograms_equal, literal_substitutions=substitutions[:32],
                  literal_substitution_count=len(substitutions), other_changed_tokens=len(other),
                  changed_nonliteral_or_shifted_tokens=other[:32],
                  unmatched_tokens=additions,
                  identical_copy_schedule=additions == 0 and not other)
    changes = int.from_bytes(clean, "little") ^ int.from_bytes(alternate, "little")
    changed_regions = []
    while changes:
        low = changes & -changes
        bit = low.bit_length() - 1
        changes ^= low
        region = "padding"
        for (start, body, end, _), _, tokens in a:
            if not start <= bit < end:
                continue
            region = "header" if bit < body else next(
                token[2] for token in tokens if token[0] <= bit < token[1])
            break
        changed_regions.append({"bit": bit, "field": region})
    report["changed_regions"] = changed_regions
    return report


def selected(rows):
    examples = {}
    for row in rows:
        if row["historical"] or not row["catalogue_accepts"]:
            continue
        use = row["writer"] if row["known_writer_accepts"] else next(
            name for name, check in row["checks"].items() if check["status"] == "pass")
        category = row["writer"] if row["known_writer_accepts"] else "catalogue-only"
        key = row["cohort"], category
        ordering = row["checks"][use]["encoded_bytes"], row["key"], row["trial"], row["candidate_mask"]
        if key not in examples or ordering < examples[key][0]:
            examples[key] = ordering, row, use
    return [(key, row, use) for key, (_, row, use) in sorted(examples.items())]


def source_case(row, archive, calgary, errors):
    cohort, key = row["cohort"], row["key"]
    if cohort == "pdf":
        description = json.loads((HERE / "phase-pdf.json").read_text(encoding="utf-8"))
        entry = read_entry(ROOT / "packers/cases/zipfile-pdf.zip", "paper.pdf", 4 << 20)
        original = (ROOT / "packers/originals/pdf").read_bytes()
        return original, flip(entry.data, description["original_mask"]), entry.data
    if cohort == "dickens-midpoint":
        clean = read_entry(HERE / "witnesses/dickens-source.zip", "x", 1 << 20)
        received = read_entry(HERE / "witnesses/dickens-received.zip", "x", 1 << 20)
        return archive[key][1], clean.data, received.data
    clean, original = (calgary if cohort == "calgary" else archive)[key]
    received = clean if cohort == "clean" else flip(clean, errors[cohort, key, row["trial"]])
    return original, clean, received


def write_example(folder, label, row, use, original, clean, received):
    recovered = flip(received, row["checks"][use]["mask"])
    length, target = len(original), zlib.crc32(original)
    wrong = inflate(recovered, length)
    assert wrong is not None and wrong != original and zlib.crc32(wrong) == target
    assert sha(wrong) == row["sha256"] and inflate(clean, length) == original
    assert compare(recovered, received)["mask"] == row["checks"][use]["mask"]
    paths = {}
    for role, data in (("original", clean), ("received", received), ("alternative", recovered)):
        bundle = container(data, length, target, b"x")
        if role != "received":
            with ZipFile(BytesIO(bundle)) as arc:
                assert arc.read("x") == (original if role == "original" else wrong)
        path = folder / f"{label}-{role}.zip"
        path.write_bytes(bundle)
        paths[role] = dict(file=path.name, sha256=sha(bundle))
    repaired_mask = compare(clean, received)["mask"]
    alt_mask = row["checks"][use]["mask"]
    return dict(cohort=row["cohort"], key=row["key"], trial=row["trial"], producer=use,
                known_writer=row["writer"], damage=repaired_mask, alternative_mask=alt_mask,
                supplied_repair_mask=row["candidate_mask"], crc32=f"{target:08x}", expanded=length,
                compressed=len(clean), differing_plaintext_bytes=sum(a != b for a, b in zip(original, wrong)),
                compressed_distance_from_clean=len(set(repaired_mask) ^ set(alt_mask)),
                structure=structure(clean, recovered), archives=paths)


def observation_outcomes(archive_rows, calgary_rows):
    partition = defaultdict(list)
    for row in archive_rows + calgary_rows:
        if row["cohort"] in ("archive", "calgary"):
            partition[row["cohort"], row["key"], row["trial"]].append(row)
    result = defaultdict(Counter)
    for (cohort, key, trial), rows in partition.items():
        assert sum(r["historical"] for r in rows) == 1
        alternatives = [r for r in rows if not r["historical"]]
        assert len(alternatives) in (1, 2)
        counts = result[cohort]
        counts["observations"] += 1
        counts["known_writer_retains_an_alternative"] += any(r["known_writer_accepts"] for r in alternatives)
        counts["catalogue_retains_an_alternative"] += any(r["catalogue_accepts"] for r in alternatives)
        counts["original_among_returned_two"] += len(alternatives) == 1
        counts["neither_returned_passes_known_writer"] += (
            len(alternatives) == 2 and not any(r["known_writer_accepts"] for r in alternatives))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive_cache", type=Path)
    p.add_argument("calgary_archive", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    archive, _ = old_inputs(args.archive_cache)
    calgary, _, calgary_manifest = calgary_inputs(args.calgary_archive)
    assert calgary_manifest == json.loads((HERE / "calgary-matched.json").read_text(encoding="utf-8"))["scorer_manifest"]
    errors = {}
    for cohort, log in (("archive", "phase-five.jsonl"), ("calgary", "calgary-matched.jsonl")):
        errors.update({(cohort, r["key"], r["trial"]): r["damage"] for r in input_rows(HERE / log)})
    old_rows = input_rows(HERE / "writer-archive.jsonl")
    replicates = input_rows(HERE / "writer-calgary.jsonl")
    args.output.mkdir(parents=True, exist_ok=True)
    examples = [write_example(args.output, "-".join(key), row, use,
                              *source_case(row, archive, calgary, errors))
                for key, row, use in selected(old_rows + replicates)]
    report = dict(counts=summarize(old_rows + replicates),
                  observations=observation_outcomes(old_rows, replicates),
                  clean_known_writer_sources=sorted({row["key"] for row in old_rows if row["cohort"] == "clean"
                                                      and not row["historical"] and row["known_writer_accepts"]}),
                  alternative_with_different_reencoding_mask=Counter(
                      row["cohort"] for row in old_rows + replicates if not row["historical"]
                      and any(check["status"] == "pass" and check["mask"] != sorted(row["candidate_mask"])
                              for check in row["checks"].values())),
                  examples=examples)
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
