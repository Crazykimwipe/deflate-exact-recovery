"""Recreate the corpus tables, vector figures and per-source bounds from measurement logs."""
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE=Path(__file__).resolve().parent
PAPER=HERE.parent/"paper"
COLORS={"unique":"#00775b","ambiguous":"#a04418","incomplete":"#c0c6cc"}
MODES=("brute","prefix","suffix","history","crc-replay","interaction","multiblock")
STATUS=("unique","ambiguous","incomplete")


def read(name):
    return [json.loads(l) for l in (HERE/("phase-"+name+".jsonl")).read_text().splitlines()]


def save(fig,name):
    fig.savefig(PAPER/"fig"/name,metadata={"CreationDate":None});plt.close(fig)


def rate_bars(ax,pos,groups,labels):
    bottom=np.zeros(len(pos))
    for status in STATUS:
        val=np.array([sum(r["status"]==status for r in group)/len(group) if group else 0 for group in groups])
        ax.bar(pos,val,bottom=bottom,label=status,color=COLORS[status],width=.72)
        bottom+=val
    ax.set_xticks(pos,labels); ax.set_ylim(0,1.06)
    ax.set_ylabel("Fraction of observations")


def texrows(name,rows):
    macro={"corpus-states.tex":"CorpusStateRows","corpus-size.tex":"CorpusSizeRows",
           "corpus-blocks.tex":"CorpusBlockRows","corpus-ablation.tex":"CorpusAblationRows"}[name]
    body="\n".join(" & ".join(map(str,r))+r" \\%" for r in rows)
    (PAPER/name).write_text("\\newcommand{\\"+macro+"}{%\n"+body+"\n}\n")


def main():
    geometry=read("geometry"); s={r["key"]:r for r in read("spectrum")}
    one,two,ab,sc,comparison=map(read,("one","two","ablations","scaling","comparators"))
    external=json.loads((HERE/"phase-bounds.json").read_text())
    assert len(geometry)==len(s)==55 and len(one)==110 and len(ab)==105 and len(sc)==28
    two_uniform=[r for r in two if r["arm"]=="uniform"]
    assert len(two_uniform)==880
    assert len(two)==sum(17+bool(g["midpoints"])+(bool(g["silent_masks"]) and
                    (g["key"] in {r["key"] for r in two if r["arm"]=="reserved-with-alternative"})) for g in geometry)
    # Every source has one clean and 16 uniform observations. Structured arms differ by file.
    rows=[]
    for g in geometry:
        key=g["key"]; spectrum=s[key]; bits=8*g["compressed"]
        clean_one,=[r for r in one if r["key"]==key and r["arm"]=="clean"]
        lower=2 if clean_one["status"]=="unique" else 1
        upper=1 if clean_one["status"]=="ambiguous" else None
        for r in [v for v in two if v["key"]==key]+[v for v in external if v["key"]==key]:
            if r.get("status")=="unique" and (r.get("arm")=="clean" or "arm" not in r):
                lower=max(lower,r["radius"]+1)
            if r.get("status")=="ambiguous":
                d=len(r.get("damage",[]))+r["radius"]
                upper=min(upper or d,d)
            if r.get("radius")==4 and all(not t["other_matching_crc"] for t in r["shells"]):
                lower=max(lower,5)
        endpoints=spectrum["silent_masks"]
        if endpoints:
            distance=min(map(len,endpoints))
            upper=min(upper or distance,distance)
        if g["midpoints"]:
            d=min(len(set(p)^set(q)) for p,q in g["midpoints"])
            upper=min(upper or d,d)
        assert upper is None or upper>=lower
        vertices={v for m in endpoints for v in m}
        certified=math.comb(bits,2)-math.comb(bits-len(vertices),2)
        certified+=sum(vertices.isdisjoint(p) for p,_ in g["midpoints"])
        rows.append(dict(key=key,source=g["source"],producer=g["producer"],extent=g["extent"],
                 compressed=g["compressed"],N=g["size"],blocks=len(g["block_ends"]),
                 L_eff=spectrum["L_eff"],p_eff=spectrum["p_eff"],L_literal=g["literal_edits"],
                 silent_pairs=len(endpoints),iid_probability=-math.expm1(-spectrum["L_eff"]**2/2**33),
                 delta_lower=lower,delta_upper=upper,g_lower=(lower-1)//2,
                 g_upper=(upper-1)//2 if upper else None,
                 two_masks=math.comb(bits,2),ambiguous_two_lower=certified,
                 ambiguous_fraction_lower=certified/math.comb(bits,2)))
    with (HERE/"phase-radius.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    by={r["key"]:r for r in rows}
    states=["size-preserving","wrong-length","syntax-error","framing-error","output-cap"]
    strata={k:Counter(r["status"] for r in two_uniform if r["state"]==k) for k in states}
    multi={}
    for group,flag in (("one block",False),("multiple blocks",True)):
        for arm in ("clean","uniform"):
            subset=[r for r in two if r["arm"]==arm and (by[r["key"]]["blocks"]>1)==flag]
            multi[group+", "+arm]=Counter(r["status"] for r in subset)
    texrows("corpus-blocks.tex",[[k,sum(v.values()),*[v[z] for z in STATUS]] for k,v in multi.items()])
    # Resample underlying files and retain all their prefixes and both writers.
    # The change in the completion contrast describes sensitivity to clusters.
    clusters=sorted({r["source"] for r in rows})
    counts=np.zeros((len(clusters),2,2),dtype=int)
    for r in two_uniform:
        if r["state"] not in ("size-preserving","syntax-error"): continue
        i=clusters.index(by[r["key"]]["source"]);j=int(r["state"]=="syntax-error")
        counts[i,j,0]+=r["status"]=="unique";counts[i,j,1]+=1
    rng=np.random.default_rng(122605)
    draws=counts[rng.integers(len(clusters),size=(10000,len(clusters)))].sum(axis=1)
    draws=draws[(draws[:,:,1]>0).all(axis=1)]
    diff=draws[:,1,0]/draws[:,1,1]-draws[:,0,0]/draws[:,0,1]
    texrows("corpus-states.tex",[[k.replace("-"," "),sum(v.values()),*[v[z] for z in STATUS]]
                               for k,v in strata.items() if v])
    texrows("corpus-ablation.tex",[[m,sum(r["status"]!="incomplete" for r in ab if r["mode"]==m),
              f'{sum(r["counters"]["inflates"] for r in ab if r["mode"]==m):,}',
              f'{sum(r["seconds"] for r in ab if r["mode"]==m):.2f}',
              f'{max(r["peak_kib"] for r in ab if r["mode"]==m)/1024:.1f}'] for m in MODES])
    size_rows=[]
    for k in (1,10,30,60,120,250,500):
        group=[by[f"{f}-{k}k-{p}"] for f in ("dickens","sao") for p in ("zlib","7zip")]
        size_rows.append([k,*[r["silent_pairs"] for r in group],
                f'{min(r["iid_probability"] for r in group):.3f}--{max(r["iid_probability"] for r in group):.3f}'])
    texrows("corpus-size.tex",size_rows)
    plt.rcParams.update({"font.size":8,"pdf.fonttype":42,"axes.spines.top":False,"axes.spines.right":False})
    fig,axes=plt.subplots(2,2,figsize=(7.1,5.5),layout="constrained")
    for ax,field,edges,labels,title in [
        (axes[0,0],"compressed",[0,1024,8192,32768,131072,262144,float("inf")],
         ["<1","1–8","8–32","32–128","128–256","≥256"],"a   Compressed size (KiB)"),
        (axes[0,1],"L_eff",[0,4096,32768,131072,524288,1048576,float("inf")],
         ["<4","4–32","32–128","128–512","512–1024","≥1024"],"b   Effective single edits (×1,024)")]:
        groups=[[r for r in two_uniform if lo<=by[r["key"]][field]<hi] for lo,hi in zip(edges,edges[1:])]
        rate_bars(ax,np.arange(len(groups)),groups,labels);ax.set_title(title,loc="left")
        ax.tick_params(axis="x",labelrotation=17)
    axes[0,1].legend(loc="upper right",fontsize=7)
    ax=axes[1,0]; xx=np.geomspace(10,4e6,240)
    ax.plot(xx,-np.expm1(-xx**2/2**33),lw=1.5,color="#334c72",label="iid birthday model")
    edges=[1,4000,16000,64000,256000,1024000,5000000]
    for lo,hi in zip(edges,edges[1:]):
        group=[r for r in rows if lo<=r["L_eff"]<hi]
        if group:
            x=math.exp(mean(math.log(r["L_eff"]) for r in group))
            y=mean(bool(r["silent_pairs"]) for r in group)
            ax.scatter(x,y,color=COLORS["ambiguous"],s=28,zorder=4)
    ax.set_xscale("log");ax.set(xlabel="Effective single edits",ylabel="Source fraction with a witness",ylim=(-.06,1.06))
    ax.set_title("c   Silent two-bit changes at the source",loc="left");ax.legend(fontsize=7)
    ax=axes[1,1]; groups=[[r for r in two_uniform if r["state"]==k] for k in states]
    labels=[k.replace("size-preserving","same size").replace("framing-error","framing").replace("syntax-error","syntax") for k,v in zip(states,groups) if v]
    groups=[v for v in groups if v];rate_bars(ax,np.arange(len(groups)),groups,labels)
    ax.set_title("d   Observed two-bit damage",loc="left");ax.tick_params(axis="x",labelrotation=14)
    save(fig,"phase-map.pdf")
    fig,(a,b)=plt.subplots(1,2,figsize=(7.1,2.75),layout="constrained")
    for eng,color in (("fast","#00775b"),("brute","#a04418")):
        for src,marker in (("dickens","o"),("sao","s")):
            g=sorted((r for r in sc if r["engine"]==eng and by[r["key"]]["source"]==src),
                     key=lambda r:r["compressed"])
            x=[r["compressed"]/1024 for r in g];y=[r["seconds"] for r in g]
            a.plot(x,y,lw=.75,color=color,alpha=.7); b.plot(x,[r["peak_kib"]/1024 for r in g],
                     marker=marker,ms=3,lw=1,color=color,label=f"{eng}, {src}")
            for i,r in enumerate(g):
                a.scatter(x[i],y[i],marker="v" if r["status"]=="incomplete" else marker,s=20,
                          facecolor="white" if r["status"]=="incomplete" else color,edgecolor=color)
    a.set(xscale="log",yscale="log",xlabel="Compressed KiB",ylabel="Solver time (s)",title="a   One-bit classification")
    b.set(xscale="log",yscale="log",xlabel="Compressed KiB",ylabel="Peak process RSS (MiB)",title="b   Memory")
    b.legend(fontsize=6);save(fig,"phase-scaling.pdf")
    pilot=[]
    for g in geometry:
        if "shell2" not in g:continue
        t=g["shell3_sample"]; p=t["same_length"]/t["draws"]; total=math.comb(8*g["compressed"],3)
        eps=math.sqrt(math.log(40)/(2*t["draws"]))
        pilot.append(dict(key=g["key"],A2=g["shell2"]["same_length"],
            A2_masks=g["shell2"]["draws"],A3_estimate=round(p*total),
            A3_Hoeffding95=[max(0,math.floor((p-eps)*total)),min(total,math.ceil((p+eps)*total))]))
    summary=dict(sources=len(rows),source_files=len(set(r["source"] for r in rows)),
        multiblock_sources=sum(r["blocks"]>1 for r in rows),L_eff_total=sum(r["L_eff"] for r in rows),
        silent_pairs=sum(r["silent_pairs"] for r in rows),sources_with_silent=sum(bool(r["silent_pairs"]) for r in rows),
        equal_pairs=sum(r["joined"] for r in s.values()),wrong_crc=sum(r["wrong_crc"] for r in s.values()),
        invalid_equal_pairs=sum(r["invalid_or_wrong_size"] for r in s.values()),unchanged=sum(r["unchanged"] for r in s.values()),
        radius_bounds=Counter(str((r["g_lower"],r["g_upper"])) for r in rows),
        one=Counter(r["status"] for r in one),one_max_seconds=max(r["seconds"] for r in one),
        two={a:Counter(r["status"] for r in two if r["arm"]==a) for a in sorted({r["arm"] for r in two})},
        conditional_states=strata,block_groups=multi,pilots=pilot,
        cluster_resampling=dict(seed=122605,draws=len(diff),completion_contrast_percentiles=np.quantile(diff,[.025,.975]).tolist()),
        comparator_crc_valid_alternatives=sum(r.get("other_crc_valid",False) for r in comparison),
        scaling={e:Counter(r["status"] for r in sc if r["engine"]==e) for e in ("fast","brute")})
    (HERE/"phase-summary.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":main()
