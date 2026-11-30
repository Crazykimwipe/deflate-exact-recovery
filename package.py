"""Build a deterministic, offline experiment kit and verify the member bytes."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

HERE=Path(__file__).resolve().parent
PREFIX="deflate-exact-recovery/"


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    members={}
    for file in HERE.iterdir():
        if file.is_file() and (file.suffix in (".py",".cpp",".hpp",".inc",".md",".so",".dll") or file.name=="Makefile"):
            members[file.name]=file
    for group in ("bench","survey","packers","notices","examples"):
        for file in (HERE/group).rglob("*"):
            if file.is_file() and "__pycache__" not in file.parts:
                members[file.relative_to(HERE).as_posix()]=file
    for relative in ("ambiguity/verify_small_pair.py","prior-art/assessment.md","prior-art/bibliography.md",
                     "prior-art/map.md","prior-art/log.md"):
        source=HERE/"background"/relative
        if not source.exists(): source=HERE.parent/relative
        members["background/"+relative]=source
    required=("zipcert.dll","zipcert.so","bench/results.jsonl","bench/comparison.csv",
              "bench/long-fast.jsonl","bench/long-brute.jsonl","survey/results.jsonl",
              "survey/retry.jsonl","packers/results.jsonl","PROOF.md","RESULTS.md")
    if any(name not in members for name in required):
        raise ValueError("Missing experiment results or binaries")
    def rows(name):
        return [json.loads(line) for line in members[name].read_text().splitlines()]
    for group,engines in (("bench",{"fast","brute","zip-repair"}),("packers",{"fast","brute","zip-repair"}),
                          ("survey",{"fast"})):
        manifest=json.loads(members[group+"/manifest.json"].read_text())
        measured=rows(group+"/results.jsonl")
        expected={(r["id"],e) for r in manifest for e in engines}
        if len(measured)!=len(expected) or {(r["case"],r["engine"]) for r in measured}!=expected:
            raise ValueError(f"Incomplete measurement log in {group}")
        for r in manifest:
            for path,digest in ((group+"/cases/"+r["archive"],r["zip_sha256"]),
                                (group+"/originals/"+str(r["original"]),r["original_sha256"])):
                if digest and hashlib.sha256(members[path].read_bytes()).hexdigest()!=digest:
                    raise ValueError(f"Changed benchmark input {path}")
    pending={r["case"] for r in rows("survey/results.jsonl") if r["status"]=="incomplete"}
    retries=rows("survey/retry.jsonl")
    if len(retries)!=len(pending) or {r["case"] for r in retries}!=pending:
        raise ValueError("Incomplete survey second pass")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    inventory={}
    with zipfile.ZipFile(args.output,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        def add(name,data):
            info=zipfile.ZipInfo(PREFIX+name,(2026,12,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            archive.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        for name,file in sorted(members.items()):
            data=file.read_bytes()
            inventory[name]=hashlib.sha256(data).hexdigest()
            add(name,data)
        add("SHA256SUMS.txt","".join(f"{v}  {k}\n" for k,v in inventory.items()).encode())
    with zipfile.ZipFile(args.output) as archive:
        assert archive.testzip() is None
        assert all(hashlib.sha256(archive.read(PREFIX+k)).hexdigest()==v for k,v in inventory.items())
    print(len(inventory)+1,"members;",args.output.stat().st_size,"bytes;",hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__=="__main__":
    main()
