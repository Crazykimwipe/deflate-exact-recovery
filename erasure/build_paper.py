"""Build the manuscript and its cohort figure from the public CSV with TeX Live."""

import csv
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent


def main():
    with (HERE / "data/entries.csv").open(encoding="utf-8", newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["split"] == "primary"]
    rows.sort(key=lambda row: (int(row["certified"]) / int(row["post"]), row["key"]))
    lines = ["idx fixed variable unresolved"]
    for i, row in enumerate(rows, 1):
        values = [100 * int(row[k]) / int(row["post"]) for k in ("certified", "variable", "unresolved")]
        lines.append(" ".join([str(i)] + [f"{v:.6f}" for v in values]))
    exe = shutil.which("pdflatex")
    if not exe:
        raise SystemExit("TeX Live with pdflatex and PGFPlots is required")
    env = {**os.environ, "SOURCE_DATE_EPOCH": "1796173200", "FORCE_SOURCE_DATE": "1"}
    with tempfile.TemporaryDirectory() as temp:
        build = Path(temp)
        (build / "data").mkdir()
        (build / "data/figure.tsv").write_bytes(("\n".join(lines) + "\n").encode("ascii"))
        shipped = (HERE / "data/figure.tsv").read_text(encoding="ascii").splitlines()
        if shipped != lines:
            raise SystemExit("cohort figure data differ from the published rows")
        shutil.copyfile(HERE / "paper.tex", build / "paper.tex")
        for _ in range(2):
            cmd = [exe, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "paper.tex"]
            proc = subprocess.run(cmd, cwd=build, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if proc.returncode:
                raise SystemExit(proc.stdout.decode("utf-8", "replace")[-2500:])
        log = (build / "paper.log").read_text(encoding="utf-8", errors="replace")
        for line in log.splitlines():
            if "Overfull" in line or "undefined references" in line:
                print(line)
        shutil.copyfile(build / "paper.pdf", HERE / "paper.pdf")


if __name__ == "__main__":
    main()
