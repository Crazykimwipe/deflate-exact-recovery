"""Cross-check the published cohort and worksheet totals from the exported rows."""

import csv
import json
from pathlib import Path


DATA = Path(__file__).resolve().parent / "data"


def rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    all_rows = rows("entries.csv")
    report = json.loads((DATA / "validation.json").read_bytes())
    releases = json.loads((DATA / "releases.json").read_bytes())
    if len({r["key"] for r in all_rows}) != len(all_rows):
        raise ValueError("duplicate case ID")
    for split in ("primary", "development"):
        group = [r for r in all_rows if r["split"] == split]
        for source in (r for r in releases if r["split"] == split):
            observed = sum(r["archive"] == source["archive"] for r in group)
            if observed != source["selected"] or observed > source["eligible"]:
                raise ValueError(f"entry selection differs for {source['archive']}")
        if len(group) != report[split]["rows"]:
            raise ValueError(f"row count differs for {split}")
        for r in group:
            if sum(int(r[k]) for k in ("certified", "variable", "unresolved")) != int(r["post"]):
                raise ValueError("byte counts do not cover the evaluation interval")
        for name in ("post", "cold", "warm", "certified", "variable", "unresolved", "verified_basis"):
            if sum(int(r[name]) for r in group) != report[split][name]:
                raise ValueError(f"total differs for {split}/{name}")
        print(split, len(group), report[split]["certified"], "/", report[split]["post"])
    sheet = rows("worksheet.csv")
    for col, field in (("numeric_elements", "numeric_element_exposures"),
                       ("certified_elements", "certified_element_exposures"),
                       ("variable_integer_cells", "variable_integer_exposures_with_markup_fixed")):
        if sum(int(r[col]) for r in sheet) != report["workbook"][field]:
            raise ValueError(f"worksheet total differs for {field}")
    chosen = next(r for r in sheet if int(r["archive_sector"]) == 8)
    print("worksheet sector 8", chosen["variable_integer_cells"], "/", chosen["numeric_elements"],
          "numeric cells admit more than one integer")


if __name__ == "__main__":
    main()
