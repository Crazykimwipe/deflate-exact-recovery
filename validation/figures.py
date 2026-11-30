"""Generate vector figures, per-method tables and paired summaries from measured rows."""
import json
from collections import Counter
from pathlib import Path
from statistics import median
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent/"paper"
FIG = PAPER/"fig"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"pdf.fonttype":42,"font.size":8,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.grid":False,"savefig.bbox":"tight"})
BLUE="#125681"; TEAL="#15735c"; RED="#a24423"; GREY="#5b6270"
MODES=["full","unpruned","frontier","forest","history-off","cross-replay","zip-repair"]
SHORT=["Full","Unpruned","Frontier","Forest","History off","Cross replay","zip-repair"]
DONE={"unique","ambiguous","none"}


def schematic(ax,title):
    ax.set(xlim=(0,10),ylim=(0,4)); ax.axis("off")
    ax.set_title(title,loc="left",fontsize=10,fontweight="bold",pad=4)


def box(ax,x,y,w,h,label,color=BLUE):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.04,rounding_size=0.1",
                                facecolor="#f5f8fa",edgecolor=color,linewidth=1))
    ax.text(x+w/2,y+h/2,label,ha="center",va="center",color=color,fontsize=8)


def arr(ax,p,q):
    ax.annotate("",q,p,arrowprops=dict(arrowstyle="->",color=GREY,lw=1,shrinkA=1,shrinkB=1))


def diagrams():
    f,axes=plt.subplots(3,1,figsize=(6.7,4.95),layout="constrained")
    a,b,c=axes
    schematic(a,"a   Recovery decisions")
    for x,w,label in [(0,2.1,"Received payload\nlength, CRC"),(2.75,2.1,"Enumerate and\nfilter repairs"),(5.5,1.8,"Inflate and\ncompare bytes"),(7.9,2.0,"Two witnesses\nor exhaustion")]:
        box(a,x,1,w,2,label)
    for x,y in [(2.14,2.68),(4.9,5.43),(7.34,7.83)]:arr(a,(x,2),(y,2))
    schematic(b,"b   Error model")
    for x,w,label in [(.1,2.2,"ZIP metadata"),(2.5,5.1,"Raw DEFLATE payload"),(7.8,2,"Entry boundary")]:
        box(b,x,1.45,w,1.5,label,TEAL if x==2.5 else GREY)
    for pos in [3.3,6.8]:
        arr(b,(pos,.35),(pos,1.4))
    b.text(5.0,.38,"at most two bit flips",ha="center",va="center")
    schematic(c,"c   A token path after the first edit")
    for x,lab in [(.3,"first edit"),(2.6,"v"),(4.8,"u"),(7.1,"old terminal")]:
        box(c,x,2.1,1.7,1.1,lab)
    for x,y in [(2.05,2.55),(4.34,4.75),(6.55,7.05)]:arr(c,(x,2.65),(y,2.65))
    box(c,7.1,.15,2.3,1.05,"accepted EOB",TEAL)
    arr(c,(6.4,2.1),(7.12,.95))
    c.text(4.65,.60,"edit at u selects a new suffix",ha="center",fontsize=8)
    f.savefig(FIG/"framework.pdf",metadata={"CreationDate":None});plt.close(f)

    f,axes=plt.subplots(3,1,figsize=(6.7,5.15),layout="constrained")
    a,b,c=axes;schematic(a,"a   Byte parents in an overlapping copy")
    for i,letter in enumerate("ABABAB"):
        box(a,.55+1.53*i,1.30,1.00,.85,letter,BLUE if i<2 else TEAL)
        a.text(1.05+1.53*i,1.12,str(i),ha="center",va="top",fontsize=7)
    for i in range(2,6):
        y=2.23 if i%2==0 else 1.24
        a.annotate("",(1.05+1.53*i,y),(1.05+1.53*(i-2),y),
                   arrowprops=dict(arrowstyle="->",connectionstyle="arc3,rad="+("-.34" if i%2==0 else ".34"),color=GREY,lw=.85))
    schematic(b,"b   Two-edit CRC correction")
    for x,lab in [(0,"Edit A changes\nhistory values"),(3.50,"Edit B selects old\nand new sources"),(7.0,"Inject cross term;\npropagate to children")]:
        box(b,x,1,2.86,1.9,lab)
    arr(b,(2.9,1.95),(3.44,1.95));arr(b,(6.40,1.95),(6.95,1.95))
    schematic(c,"c   Three originals under the same ZIP writer and exactly one flip")
    data=json.loads((HERE/"standard.json").read_text())["cases"]["dynamic"]
    masks=[m[0] for m in data["sides"][0]["stock_masks"] if m]
    box(c,0,1.05,3.2,1.8,f"{data['zip_bytes']}-byte archive\nCRC {data['crc']}",TEAL)
    for row,bit in enumerate(masks):
        y=2.7-row*1.25
        box(c,5.25,y,4.6,.85,f"Bit {bit}  /  {data['output_bytes']}-byte original {row+1}",TEAL)
        arr(c,(3.25,1.95),(5.18,y+.43))
    f.savefig(FIG/"dependencies.pdf",metadata={"CreationDate":None});plt.close(f)


def main():
    diagrams()
    env=json.loads((HERE/"matrix-env.json").read_text())
    rows=[json.loads(s) for s in (HERE/"matrix.jsonl").read_text().splitlines()]
    by={(r["case"],r["mode"]):r for r in rows}
    cases=sorted({r["case"] for r in rows})
    assert len(rows)==len(by)==len(cases)*len(MODES)==567
    budget=env["budget"]
    summary={}
    table=[];size_table=[]; tiers=[(0,256),(256,1024),(1024,4096),(4096,10**10)]
    for m,label in zip(MODES,SHORT):
        values=[by[c,m] for c in cases]; cnt=Counter(r["status"] for r in values)
        complete=sum(cnt[k] for k in DONE); mem=[r["peak_kib"]/1024 for r in values]
        limited=sum(r["status"] in ("timeout","incomplete") for r in values)
        observed=[r["first_s"] for r in values if r["first_s"] is not None]
        summary[m]=dict(counts=dict(cnt),peak_mib=max(mem),median_mib=median(mem),first_observed=len(observed),
                        median_first=median(observed) if observed else None,
                        mean_capped_wall=sum(min(budget,r["wall"]) for r in values)/len(values))
        if m!="zip-repair":
            table.append(f"{label} & {cnt['unique']} & {cnt['ambiguous']} & {cnt['none']} & {limited} & {summary[m]['mean_capped_wall']:.2f} & {median(mem):.1f} / {max(mem):.1f} "+r"\\")
    pairs=[(by[c,"full"],by[c,"unpruned"]) for c in cases]
    jointly=[(a,b) for a,b in pairs if a["status"] in DONE and b["status"] in DONE]
    ratios=sorted(b["wall"]/a["wall"] for a,b in jointly)
    summary["paired"]=dict(joint=len(ratios),median=median(ratios),
        full_only=sum(a["status"] in DONE and b["status"] not in DONE for a,b in pairs),
        brute_only=sum(b["status"] in DONE and a["status"] not in DONE for a,b in pairs),
        both_unresolved=sum(a["status"] not in DONE and b["status"] not in DONE for a,b in pairs))
    for lo,hi in tiers:
        v=[(a,b) for a,b in pairs if lo<=a["bytes"]<hi]
        if v:
            label=(f"{lo}--{hi-1}" if hi<10**10 else r"$\geq 4096$")
            size_table.append(f"{label} & {len(v)} & {sum(a['status'] in DONE for a,b in v)} & {sum(b['status'] in DONE for a,b in v)} "+r"\\")
    for filename,align,header,lines in [
        ("methods-table","lrrrrrr",r"Method & Unique & Multiple & Empty & Unfinished & Mean s$^*$ & RSS MiB$^\dagger$",table),
        ("size-table","lrrr","Compressed bytes & Archives & Full completed & Unpruned completed",size_table)]:
        (PAPER/(filename+".tex")).write_text(r"\begin{tabular}{"+align+r"}\toprule"+"\n"+
            header+r"\\\midrule"+"\n"+"\n".join(lines)+"\n"+r"\bottomrule\end{tabular}"+"\n")
    (HERE/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    f,axes=plt.subplots(1,3,figsize=(7.05,2.55),layout="constrained")
    a,b,c=axes
    for m,col,sym in [("unpruned",RED,"s"),("full",BLUE,"o")]:
        v=[by[k,m] for k in cases]
        for ok in [True,False]:
            rr=[r for r in v if (r["status"] in DONE)==ok]
            a.scatter([r["bytes"] for r in rr],[min(budget,r["wall"]) for r in rr],s=9,marker=sym,
                      alpha=.66,facecolors=col if ok else "none",edgecolors=col,linewidths=.65,
                      label=m if ok else None)
    a.set(xscale="log",yscale="log",xlabel="Compressed bytes",ylabel="Wall time (s)");a.legend(fontsize=7,loc="lower right")
    b.step(ratios,[(i+1)/len(ratios) for i in range(len(ratios))],where="post",color=TEAL)
    b.axvline(1,color=GREY,ls=":",lw=.8); b.set(xscale="log",ylim=(0,1.03),xlabel="Unpruned time / full time",ylabel="Empirical fraction")
    c.barh(SHORT,[summary[m]["peak_mib"] for m in MODES],color="#c6d2d9")
    c.barh(SHORT,[summary[m]["median_mib"] for m in MODES],color=BLUE)
    c.invert_yaxis();c.set_xlabel("Peak RSS (MiB)")
    for ax,t in zip(axes,["a   Runtime","b   Joint completions","c   Memory"]):ax.set_title(t,loc="left",fontsize=9,fontweight="bold")
    f.savefig(FIG/"performance.pdf",metadata={"CreationDate":None});plt.close(f)
    f,(a,b)=plt.subplots(1,2,figsize=(6.9,2.55),layout="constrained")
    a.barh(SHORT[:-1],[summary[m]["mean_capped_wall"] for m in MODES[:-1]],color=BLUE);a.invert_yaxis()
    a.set(xlim=(0,budget),xlabel="Mean capped wall time (s)")
    for m,col,ls in [("full",BLUE,"-"),("unpruned",RED,"--"),("frontier",GREY,":"),("forest",TEAL,"-.")]:
        times=sorted(min(r["wall"],budget) for r in rows if r["mode"]==m and r["status"] in DONE)
        b.step([0]+times+[budget],[0]+list(range(1,len(times)+1))+[len(times)],where="post",label=m,color=col,ls=ls,lw=1.2)
    b.set(xlabel="Wall time (s)",ylabel="Completed / 81",xlim=(0,budget),ylim=(0,81));b.legend(fontsize=7)
    for ax,t in [(a,"a   Ablations"),(b,"b   Completion over time")]:ax.set_title(t,loc="left",fontsize=9,fontweight="bold")
    f.savefig(FIG/"ablations.pdf",metadata={"CreationDate":None});plt.close(f)


if __name__=="__main__":
    main()
