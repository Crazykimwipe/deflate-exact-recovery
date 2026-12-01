"""Aggregate the paired deadlines and document checks from the archived rows."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys


def main():
    here = Path(__file__).resolve().parent
    def trials(name):
        rows = [r for r in map(json.loads, (here / name).read_text().splitlines()) if r["arm"] == "uniform"]
        keyed = {(r["key"], r["trial"]): r for r in rows}
        assert len(keyed) == len(rows) == 880
        return keyed

    short = trials("phase-two.jsonl")
    long = trials("phase-five.jsonl")
    assert short.keys() == long.keys()
    states = {}
    transitions = Counter()
    with (here / "phase-radius.csv").open() as source_table:
        source = {r["key"]: r["source"] for r in csv.DictReader(source_table)}
    by_file = {}
    for key, old in short.items():
        new = long[key]
        assert new["damage"] == old["damage"] and new["state"] == old["state"]
        assert old["budget"] == 0.5 and new["budget"] == 5
        assert new["baseline"] == old["status"]
        decided = {old["status"], new["status"]} - {"incomplete"}
        assert len(decided) <= 1 and decided <= {"unique", "ambiguous"}
        transitions[old["status"] + " to " + new["status"]] += 1
        subgroup = by_file.setdefault(source[old["key"]], {}).setdefault(old["state"], Counter())
        subgroup[new["status"]] += 1
        for label in ("all", old["state"]):
            group = states.setdefault(label, {k: Counter() for k in ("short", "long", "either")})
            group["short"][old["status"]] += 1
            group["long"][new["status"]] += 1
            group["either"][next(iter(decided), "incomplete")] += 1

    doc = json.loads((here / "document-checks.json").read_text())
    pdf = doc["pdf"]
    orig = doc["original"]
    assert len(pdf) == len({r["sha256"] for r in pdf}) == 720
    assert all(orig[t + "_rc"] == 0 and not orig[t + "_stderr"] for t in ("pdfinfo", "qpdf", "pdftotext"))
    assert orig["text_bytes"] > 0
    counts = {"original_pages": orig["pages"], "original_text_bytes": orig["text_bytes"]}
    for tool in ("pdfinfo", "qpdf", "pdftotext"):
        counts[tool + "_exit_zero"] = sum(r[tool + "_rc"] == 0 for r in pdf)
        counts[tool + "_clean"] = sum(r[tool + "_rc"] == 0 and not r[tool + "_stderr"] for r in pdf)
    counts["same_page_count"] = sum(r["pages"] == orig["pages"] for r in pdf)
    counts["same_extracted_text"] = sum(r["text_sha256"] == orig["text_sha256"] for r in pdf)
    counts["all_clean"] = sum(all(r[t + "_rc"] == 0 and not r[t + "_stderr"]
                                  for t in ("pdfinfo", "qpdf", "pdftotext")) for r in pdf)
    raster = json.loads((here / "page-checks.json").read_text())
    rows = raster["rows"]
    clean_alternatives = {r["sha256"] for r in pdf if r["sha256"] != doc["original_sha256"]
                          and all(r[t + "_rc"] == 0 and not r[t + "_stderr"]
                                  for t in ("pdfinfo", "qpdf", "pdftotext"))}
    assert len(rows) == len(clean_alternatives) == raster["pool"]
    assert {r["sha256"] for r in rows} == clean_alternatives
    comparable = [r["changed_pixels"] for r in rows if r["changed_pixels"] is not None]
    assert all(len(c) == orig["pages"] for c in comparable)
    counts["raster"] = dict(alternatives=len(rows), comparable=len(comparable),
                            exit_zero=sum(r["returncode"] == 0 for r in rows),
                            diagnostics=sum(r["stderr"] for r in rows),
                            changed_pages=dict(Counter(sum(x > 0 for x in c) for c in comparable)))
    file_bounds = {}
    for filename, strata in by_file.items():
        if "size-preserving" in strata and "syntax-error" in strata:
            a, b = strata["size-preserving"], strata["syntax-error"]
            file_bounds[filename] = [
                a["ambiguous"] / sum(a.values()) - (b["ambiguous"] + b["incomplete"]) / sum(b.values()),
                (a["ambiguous"] + a["incomplete"]) / sum(a.values()) - b["ambiguous"] / sum(b.values())]
    if sys.argv[1:] == ["--tex"]:
        print(r"\newcommand{\DeadlineRows}{%")
        for label in ("size-preserving", "syntax-error", "wrong-length", "framing-error", "all"):
            group = states[label]
            cells = [label.replace("-", " "), sum(group["long"].values())]
            cells += [group[t][s] for t in ("short", "long") for s in ("unique", "ambiguous", "incomplete")]
            print(" & ".join(map(str, cells)) + r" \\%")
        print("}")
        return
    print(json.dumps(dict(deadlines=states, transitions=transitions, documents=counts,
                          within_file_difference_bounds=file_bounds,
                          equally_weighted_bounds=[sum(v[i] for v in file_bounds.values()) / len(file_bounds) for i in (0, 1)],
                          versions=doc["versions"], dickens=doc["dickens"]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
