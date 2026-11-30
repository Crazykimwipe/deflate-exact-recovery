"""Generate controlled ZIPs, run three separate processes and score afterwards (Linux)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

from certify import read_entry, replay
from fixtures import AMBIGUOUS, container, deflate, flip, multi, sensor

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent.parent.parent if HERE.parent.name=="deflate-recovery" and HERE.parent.parent.name=="research" else HERE
DATA = HERE / "bench"
SOURCE_FILES = {
    "ranks": "pandigital-magic-squares/kogel-ranks.csv",
    "square": "pandigital-magic-squares/square.csv",
    "lean": "non-overlapping-codes/formal/MarkerNonOverlap.lean",
    "python": "non-overlapping-code-thresholds/verify_bridge.py",
    "paper": "non-overlapping-codes/paper.tex",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def received_state(raw, size, crc):
    d = zlib.decompressobj(-15)
    try:
        b = d.decompress(raw, size+1)
    except zlib.error:
        return "invalid"
    if not d.eof or d.unused_data or len(b) != size:
        return "length-or-boundary"
    return "valid" if zlib.crc32(b) == crc else "crc-only"


def generate():
    DATA.mkdir(exist_ok=True)
    originals, cases = DATA/"originals", DATA/"cases"
    originals.mkdir(exist_ok=True)
    cases.mkdir(exist_ok=True)
    rows = []

    def add(key, original, packed, label, positions):
        member = flip(packed,positions)
        ident = key + "-" + label
        path = cases / (ident + ".zip")
        crc = zlib.crc32(original)
        path.write_bytes(container(member,len(original),crc))
        (originals/key).write_bytes(original)
        rows.append(dict(id=ident,original=key,archive=path.name,entry="member",bits=positions,
                         size=len(original),compressed=len(packed),type=packed[0]&7,
                         received=received_state(member,len(original),crc),zip_sha256=sha(path.read_bytes()),
                         original_sha256=sha(original),expected=None))

    rng = random.Random(20261201)
    for name, source in SOURCE_FILES.items():
        snapshot = originals/name
        original = (snapshot if snapshot.exists() else WORKSPACE/source).read_bytes()
        packed = deflate(original)
        add(name,original,packed,"uniform",sorted(rng.sample(range(8*len(packed)),2)))
        # A separate, explicitly stratified invalid-header experiment.
        add(name,original,packed,"header",[1, rng.randrange(8*len(packed)//2,8*len(packed))])
    plain = sensor()
    packed = deflate(plain)
    add("sensor",plain,packed,"known-pair",[1221,5593])
    add("sensor",plain,packed,"clean",[])
    for j in range(4):
        add("sensor",plain,packed,f"uniform{j+1}",sorted(rng.sample(range(8*len(packed)),2)))
    random_bytes = rng.randbytes(4096)
    add("stored-block",random_bytes,deflate(random_bytes),"uniform", [1731,28594])
    plain = b"bounded history and two blocks\n"*12
    add("multiblock",plain,multi(plain),"uniform",[17,168])
    plain = b"fixed alphabet " * 8
    add("fixed",plain,deflate(plain,strategy=zlib.Z_FIXED),"one",[33])
    path = cases/"ambiguity.zip"
    path.write_bytes(container(AMBIGUOUS,105,0xcfec2b9b,b"x"))
    rows.append(dict(id="ambiguous",original=None,archive=path.name,entry="x",bits=None,
                     size=105,compressed=74,type=7,received="invalid",
                     zip_sha256=sha(path.read_bytes()),original_sha256=None,expected="ambiguous"))
    path = cases/"none.zip"
    path.write_bytes(container(b"\x07",19,0))
    rows.append(dict(id="none",original=None,archive=path.name,entry="member",bits=None,
                     size=19,compressed=1,type=7,received="invalid",
                     zip_sha256=sha(path.read_bytes()),original_sha256=None,expected="none"))
    (DATA/"manifest.json").write_text(json.dumps(rows,indent=2)+"\n")
    return rows


def generate_survey():
    original=sensor()
    packed=deflate(original)
    crc=zlib.crc32(original)
    rng=random.Random(20261201)
    rows=[]
    for folder in ("cases","originals"):
        (DATA/folder).mkdir(parents=True,exist_ok=True)
    (DATA/"originals"/"sensor").write_bytes(original)
    for ordinal in range(100):
        # The earlier study sampled a byte, then a bit, in each half.
        positions=[8*rng.randrange(lo,hi)+rng.randrange(8) for lo,hi in
                   ((0,len(packed)//2),(len(packed)//2,len(packed)))]
        raw=flip(packed,positions)
        key=f"trial-{ordinal+1:03d}"
        path=DATA/"cases"/(key+".zip")
        path.write_bytes(container(raw,len(original),crc))
        rows.append(dict(id=key,original="sensor",archive=path.name,entry="member",
                         bits=positions,size=len(original),compressed=len(raw),type=packed[0]&7,
                         received=received_state(raw,len(original),crc),zip_sha256=sha(path.read_bytes()),
                         original_sha256=sha(original),expected=None))
    (DATA/"manifest.json").write_text(json.dumps(rows,indent=2)+"\n")
    return rows


def generate_packers(sevenzip):
    """Keep real writer-produced ZIP records; alter only the selected payload bits."""
    rng=random.Random(75401)
    rows=[]
    for folder in ("cases","originals"):
        (DATA/folder).mkdir(parents=True,exist_ok=True)
    for writer,key,name in (("7zip","lean","sample.lean"),("7zip","square","square.csv"),
                            ("zipfile","python","sample.py"),("zipfile","pdf","paper.pdf")):
        source=HERE/"bench"/"originals"/key
        if key=="pdf": source=WORKSPACE/"non-overlapping-code-thresholds"/"threshold.pdf"
        snapshot=DATA/"originals"/key
        original=(snapshot if snapshot.exists() else source).read_bytes()
        (DATA/"originals"/key).write_bytes(original)
        with tempfile.TemporaryDirectory() as td:
            work=Path(td)
            src=work/name
            src.write_bytes(original)
            os.utime(src,(978307200,978307200))
            clean=work/"clean.zip"
            if writer=="7zip":
                subprocess.run([sevenzip,"a","-tzip","-mm=Deflate","-mtc=off","-mta=off",
                                "-mtm=off",str(clean),name],cwd=work,check=True,capture_output=True)
            else:
                with zipfile.ZipFile(clean,"w") as z:
                    item=zipfile.ZipInfo(name,(2001,1,1,0,0,0))
                    z.writestr(item,original,compress_type=zipfile.ZIP_DEFLATED)
            with zipfile.ZipFile(clean) as z:
                assert z.read(name)==original
                local=z.getinfo(name).header_offset
            before=read_entry(clean,name,1024*1024)
            whole=bytearray(clean.read_bytes())
            start=local+30+sum(struct.unpack_from("<HH",whole,local+26))
            assert whole[start:start+len(before.data)]==before.data
            positions=sorted(rng.sample(range(len(before.data)*8),2))
            damaged=flip(before.data,positions)
            whole[start:start+len(damaged)]=damaged
        ident=f"{writer}-{key}"
        path=DATA/"cases"/(ident+".zip")
        path.write_bytes(whole)
        rows.append(dict(id=ident,original=key,archive=path.name,entry=name,bits=positions,
                         size=len(original),compressed=len(damaged),type=before.data[0]&7,
                         received=received_state(damaged,len(original),before.crc),
                         zip_sha256=sha(whole),original_sha256=sha(original),expected=None))
    (DATA/"manifest.json").write_text(json.dumps(rows,indent=2)+"\n")
    return rows


def measured(cmd, budget, stdout, stderr, cwd):
    # All three processes get the same end-to-end hard wall deadline. wait4
    # supplies process peak RSS even if the deadline kills the process.
    start=time.monotonic()
    with open(stdout,"wb") as out, open(stderr,"wb") as err:
        proc=subprocess.Popen(cmd,stdout=out,stderr=err,stdin=subprocess.DEVNULL,
                              start_new_session=True,cwd=cwd,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
        killed=False
        while True:
            pid,status,usage=os.wait4(proc.pid,os.WNOHANG)
            if pid: break
            if time.monotonic()-start>=budget:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                _,status,usage=os.wait4(proc.pid,0)
                killed=True
                break
            time.sleep(0.002)
        proc.returncode=os.waitstatus_to_exitcode(status)
    return time.monotonic()-start,usage.ru_maxrss,proc.returncode,killed


def trial(row, engine, competitor, budget):
    archive=DATA/"cases"/row["archive"]
    assert sha(archive.read_bytes())==row["zip_sha256"]
    plain=(DATA/"originals"/row["original"]).read_bytes() if row["original"] else None
    if plain is not None:
        assert sha(plain)==row["original_sha256"]
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        stdout,stderr=tmp/"stdout",tmp/"stderr"
        if engine=="zip-repair":
            cmd=[sys.executable,str(competitor),str(archive),row["entry"],"-o",str(tmp/"candidate")]
        else:
            cmd=[sys.executable,str(HERE/"certify.py"),str(archive),row["entry"],
                 "--engine",engine,"--seconds",str(budget)]
        elapsed,rss,code,killed=measured(cmd,budget,stdout,stderr,tmp)
        log=stdout.read_text(errors="replace")
        result = dict(case=row["id"],engine=engine,budget_s=budget,compressed=row["compressed"],
                      uncompressed=row["size"],received=row["received"],wall_s=round(elapsed,4),
                      peak_kib=rss,exit=code,timed_out=int(killed),status=None,
                      original_match=None,independent_witnesses=0,counters=None)
        entry=read_entry(archive,row["entry"],64*1024*1024)
        if killed:
            result["status"]="incomplete" if engine!="zip-repair" else "timeout"
        elif engine=="zip-repair":
            candidate=tmp/"candidate"
            if code==0:
                if candidate.exists(): recovered=candidate.read_bytes()
                else:
                    assert "no repair required" in log, log[-500:]
                    with zipfile.ZipFile(archive) as z: recovered=z.read(row["entry"])
                result["status"]="candidate"
                result["original_match"]=int(recovered==plain) if plain is not None else None
            elif code in (1,2):
                result["status"]="not-recovered" if code==1 else "partial"
            else: raise RuntimeError((cmd,code,log[-500:],stderr.read_text()[-500:]))
        else:
            if code: raise RuntimeError((cmd,code,stderr.read_text()[-1000:]))
            info=json.loads(log)
            result["status"]=info["status"]
            result["counters"]=info["counters"]
            outputs=[replay(entry,bits) for bits in info["bit_masks"]]
            result["independent_witnesses"]=len(set(outputs))
            if info["status"]=="unique":
                assert len(outputs)==1 and (plain is None or outputs[0]==plain)
            if info["status"]=="ambiguous": assert len(set(outputs))==2
            if plain is not None:
                assert info["status"]!="none"
                result["original_match"]=int(plain in outputs)
            if row["expected"] and info["status"]!="incomplete": assert info["status"]==row["expected"]
        return result


def main():
    global DATA
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--generate",action="store_true")
    experiment=ap.add_mutually_exclusive_group()
    experiment.add_argument("--survey",action="store_true",help="Use the fixed-seed 100-trial sensor population")
    experiment.add_argument("--packers",action="store_true",help="Use ZIPs written by 7-Zip and Python zipfile")
    ap.add_argument("--sevenzip",default="7z",help="7-Zip executable, used by --packers --generate")
    ap.add_argument("--fixtures-only",action="store_true",help="Generate the fixtures without timing subprocesses")
    ap.add_argument("--budget",type=float,default=8)
    ap.add_argument("--engines",nargs="+",choices=("fast","brute","zip-repair"),default=["fast","brute","zip-repair"])
    ap.add_argument("--cases",nargs="+")
    ap.add_argument("--retry-incomplete",type=Path,help="Select cases with an incomplete status in a previous JSONL")
    ap.add_argument("--competitor",type=Path,default=WORKSPACE/"tmp/zip-repair-comparison/zip-repair")
    ap.add_argument("--output",type=Path)
    args=ap.parse_args()
    if args.survey: DATA=HERE/"survey"
    if args.packers: DATA=HERE/"packers"
    if args.output is None: args.output=DATA/"results.jsonl"
    if args.generate:
        rows=generate_packers(args.sevenzip) if args.packers else generate_survey() if args.survey else generate()
    else:
        rows=json.loads((DATA/"manifest.json").read_text())
    if args.fixtures_only: return
    if args.cases: rows=[r for r in rows if r["id"] in args.cases]
    if args.retry_incomplete:
        previous=[json.loads(line) for line in args.retry_incomplete.read_text().splitlines()]
        pending={r["case"] for r in previous if r["status"]=="incomplete"}
        rows=[r for r in rows if r["id"] in pending]
    if not rows: raise ValueError("No cases selected")
    if "zip-repair" in args.engines:
        if not args.competitor.is_file(): raise ValueError("Supply fixed-revision --competitor")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    meta=dict(platform=platform.platform(),python=sys.version,zlib=zlib.ZLIB_RUNTIME_VERSION,
              cpu=next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                        if l.startswith("model name")),None),
              budget=args.budget,engines=args.engines,competitor_commit="cbe5e70944a089947921e79c57a105298cb8c7e6")
    if "zip-repair" in args.engines:
        meta["competitor_files"]={str(p.name):sha(p.read_bytes()) for p in
                                  (args.competitor,args.competitor.with_name("zip-repair.c"),args.competitor.with_name("zip-repair.so"))}
    args.output.with_suffix(".env.json").write_text(json.dumps(meta,indent=2)+"\n")
    with args.output.open("w") as output:
        for row in rows:
            for engine in args.engines:
                record=trial(row,engine,args.competitor.resolve(),args.budget)
                output.write(json.dumps(record)+"\n")
                output.flush()
                print(row["id"],engine,record["status"],record["wall_s"],record["peak_kib"],flush=True)


if __name__=="__main__":
    main()
