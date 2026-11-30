"""One-second CPU diagnostics. Counters characterize visited prefixes, not total work."""
import json
from mixed import ROOT
from certify import read_entry, classify


def main():
    rows=[]
    for case in ("7zip-lean","zipfile-pdf"):
        e=read_entry(ROOT/"packers"/"cases"/(case+".zip"),None,64<<20)
        bits=8*len(e.data)
        for repeat in range(3):
            for engine in (("fast","brute") if repeat%2==0 else ("brute","fast")):
                r,_=classify(e,engine,seconds=1)
                rows.append(dict(case=case,repeat=repeat,engine=engine,status=r["status"],
                                 raw_bytes=len(e.data),masks_in_ball=1+bits*(bits+1)//2,
                                 elapsed=r["seconds"],counters=r["counters"]))
    print(json.dumps(rows,indent=2))


if __name__=="__main__":main()
