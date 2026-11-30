"""Rebuild the case-level CSV and print grouped wall-time/RSS measurements."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def main():
    base=HERE/"bench"
    rows=records(base/"results.jsonl")
    cases=defaultdict(dict)
    for r in rows:
        assert r["engine"] not in cases[r["case"]]
        cases[r["case"]][r["engine"]]=r
    engines=("fast","brute","zip-repair")
    groups=defaultdict(list)
    with (base/"comparison.csv").open("w",newline="") as dest:
        table=csv.writer(dest)
        table.writerow(["case","compressed_bytes","uncompressed_bytes","received"]+
                       [f"{k}_{field}" for k in engines for field in ("status","wall_s","peak_kib","original_match")])
        for case,r in cases.items():
            assert set(r)==set(engines)
            a=r["fast"]
            groups[a["compressed"]].append(r)
            table.writerow([case,a["compressed"],a["uncompressed"],a["received"]]+
                           [r[k][field] for k in engines for field in ("status","wall_s","peak_kib","original_match")])
    print("bytes n | fast completed, median s, max MiB | brute same | zip-repair candidates, median s, max MiB")
    for size,items in sorted(groups.items()):
        summary=[]
        for e in engines:
            rr=[i[e] for i in items]
            resolved=sum(r["status"] in ("unique","none","ambiguous","candidate") for r in rr)
            summary.extend([resolved,round(median(r["wall_s"] for r in rr),3),round(max(r["peak_kib"] for r in rr)/1024,2)])
        print(size,len(items),*summary)
    survey=HERE/"survey"/"results.jsonl"
    if survey.exists():
        pop=records(survey)
        for state in sorted(set(r["received"] for r in pop)):
            rr=[r for r in pop if r["received"]==state]
            print(state,len(rr),dict(Counter(r["status"] for r in rr)),
                  "original matches",sum(r["original_match"]==1 for r in rr))
        print("survey",len(pop),round(sum(r["wall_s"] for r in pop),3),
              round(max(r["peak_kib"] for r in pop)/1024,2))


if __name__=="__main__":
    main()
