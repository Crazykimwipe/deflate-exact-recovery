"""Figures for the paper, drawn only from committed measurement files.

usage: python experiments/figures/make_figs.py   (writes paper/fig-*.pdf and .png)
"""
import collections
import gzip
import json
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "paper")
BLUE, ORANGE, GRAY, INK, INK2 = "#257de0", "#f47230", "#8a8a8a", "#1f1f1f", "#6b6b6b"

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": "#e6e6e6",
    "grid.linewidth": 0.5, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 1.5, "savefig.bbox": "tight", "font.family": "DejaVu Sans",
})


def rows(path):
    p = os.path.join(ROOT, path)
    if os.path.exists(p):
        f = open(p)
    elif os.path.exists(p + ".gz"):  # large corpus files are committed gzipped
        f = gzip.open(p + ".gz", "rt")
    else:
        return []
    with f:
        return [r for r in (json.loads(l) for l in f) if "error" not in r]


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"fig-{name}.{ext}"), dpi=200)
    plt.close(fig)


def dmin_rows():
    r = rows("experiments/dmin/sweep-final.jsonl") or rows("experiments/dmin/sweep.jsonl")
    return [x for x in r if x.get("compressed")]


def fig_dmin():
    data = dmin_rows()
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    shown = set()
    for x in data:
        lo, up, c = x["lower"], x["upper"], x["compressed"]
        exact = up is not None and lo == up
        lab = "exact" if exact else "bounds"
        kw = dict(label=lab if lab not in shown else None)
        shown.add(lab)
        if exact:
            ax.plot([c], [lo], "o", ms=4, color=BLUE, mec="white", mew=0.6, **kw)
        else:
            top = up if up is not None else 4.6
            ax.plot([c, c], [lo, top], "-", color=GRAY, lw=1.2, **kw)
            ax.plot([c], [lo], "_", color=GRAY, ms=5)
    # smallest natural witness found in the corpus survey
    ax.plot([580], [2], "D", ms=4.5, color=ORANGE, mec="white", mew=0.6, label="corpus witness (l7xlmss.fd)")
    ax.set_xscale("log")
    ax.set_yticks([1, 2, 3, 4])
    ax.set_ylim(1.5, 4.7)
    ax.set_xlabel("compressed size (bytes, zlib level 6)")
    ax.set_ylabel("d_min (compressed bits)")
    ax.set_title("Minimum undetectable error weight vs. size")
    ax.legend(loc="lower left", frameon=False)
    save(fig, "dmin")


def fig_corpus():
    data = rows("experiments/collide/texlive-tex-L6.jsonl")
    bins = collections.defaultdict(lambda: [0.0, 0, 0])
    for r in data:
        b = int(math.log2(max(r["compressed"], 1)))
        bins[b][0] += r["expected_complex_pairs"]
        bins[b][1] += r["observed_undetected_pairs"] - r["observed_by_kind"].get("simple+simple", 0)
        bins[b][2] += r["observed_by_kind"].get("simple+simple", 0)
    xs = [b for b in sorted(bins) if bins[b][0] > 0.01 or bins[b][1]]
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.plot([2 ** (b + 0.5) for b in xs], [bins[b][0] for b in xs], "-", color=GRAY, label="predicted (random-CRC model)")
    pos = [b for b in xs if bins[b][1] > 0]
    zero = [b for b in xs if bins[b][1] == 0]
    ax.plot([2 ** (b + 0.5) for b in pos], [bins[b][1] for b in pos], "o", ms=4, color=BLUE,
            mec="white", mew=0.6, label="observed, replayed")
    if zero:
        ax.plot([2 ** (b + 0.5) for b in zero], [0.03] * len(zero), "o", ms=4, mfc="none", color=BLUE,
                label="observed 0")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("compressed size bin (bytes)")
    ax.set_ylabel("undetectable 2-bit errors")
    ax.set_ylim(0.02, None)
    ax.text(0.99, 0.02, "excludes pairs of two single-byte\nchanges (exact discrete-log count)", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=6, color=INK2)
    n = len(data)
    ax.set_title(f"TeX Live corpus, {n:,} files")
    ax.legend(loc="upper left", frameon=False)
    save(fig, "corpus")


def fig_checksums():
    data = rows("experiments/checksums/compare.jsonl")
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    for key, color, lab in (("crc32", BLUE, "CRC-32 (ZIP, gzip)"), ("adler32", ORANGE, "Adler-32 (zlib, PNG)")):
        pts = sorted((r["compressed"], r[key]["undetected_verified"]) for r in data)
        ax.plot([p[0] for p in pts], [max(p[1], 0.5) for p in pts], "o", ms=3.5, color=color, mec="white",
                mew=0.5, label=lab)
    pts = sorted((r["compressed"], r["crc32"]["uniform_expectation"]) for r in data)
    ax.plot([p[0] for p in pts], [p[1] for p in pts], "-", color=GRAY, lw=1, label="uniform 32-bit expectation")
    ax.axhline(0.5, color=INK2, lw=0.5, ls=":")
    ax.text(150, 0.38, "none found", color=INK2, fontsize=6.5, va="top")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylim(1e-5, 2e3)
    ax.set_xlabel("compressed size (bytes)")
    ax.set_ylabel("undetectable 2-bit errors")
    ax.set_title("Same DEFLATE stream, two checksums")
    ax.legend(loc="lower right", frameon=False)
    save(fig, "checksums")


def fig_ambiguity():
    data = rows("experiments/ambiguity/sweep.jsonl")
    if not data:
        return
    g = collections.defaultdict(list)
    for r in data:
        g[r["compressed"]].append(r)
    xs = sorted(g)
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.plot(xs, [sum(r["E2"] for r in g[c]) / len(g[c]) for c in xs], "-", color=GRAY, label="E_2 (random-CRC model)")
    pos = [c for c in xs if sum(r["wrong_candidates"] for r in g[c])]
    ax.plot(pos, [sum(r["wrong_candidates"] for r in g[c]) / len(g[c]) for c in pos], "o", ms=4,
            color=BLUE, mec="white", mew=0.6, label="mean wrong candidates, measured")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("compressed size (bytes)")
    ax.set_ylabel("wrong CRC-valid repairs within 2 flips")
    ax.set_title("Wrong repairs per corrupted stream")
    ax.legend(loc="upper left", frameon=False)
    save(fig, "wrong")

    # S-curve: probability that the radius-2 candidate set is the truth alone
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.plot(xs, [sum(math.exp(-r["E2"]) for r in g[c]) / len(g[c]) for c in xs], "-", color=GRAY,
            label="predicted exp(-E_2), per stream")
    ax.plot(xs, [sum(1 for r in g[c] if r["truth_found"] and r["wrong_candidates"] == 0) / len(g[c]) for c in xs],
            "o", ms=4, color=BLUE, mec="white", mew=0.6, label="measured")
    ax.set_xscale("log")
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel("compressed size (bytes)")
    ax.set_ylabel("P(repair is unique)")
    ax.set_title("Unique radius-2 repair after a 1- or 2-bit error")
    ax.legend(loc="lower left", frameon=False)
    save(fig, "scurve")


def numbers():
    """paper/numbers.tex: every number the text quotes from these data files."""
    m = {}

    def put(k, v):
        m[k] = v

    c = rows("experiments/collide/texlive-tex-L6.jsonl")
    if c:
        kinds = collections.Counter()
        for r in c:
            kinds.update(r["observed_by_kind"])
        obs = sum(r["observed_undetected_pairs"] for r in c)
        ss = kinds["simple+simple"]
        exp_c = sum(r["expected_complex_pairs"] for r in c)
        exp_n = sum(r["expected_naive"] for r in c)
        hits = [r for r in c if r["observed_undetected_pairs"]]
        put("CorpusFiles", f"{len(c):,}")
        put("CorpusMB", f"{sum(r['compressed'] for r in c) / 1e6:.0f}")
        put("CorpusObs", f"{obs:,}")
        put("CorpusObsComplex", f"{obs - ss:,}")
        put("CorpusObsSS", f"{ss:,}")
        put("CorpusExpComplex", f"{exp_c:,.0f}")
        put("CorpusExpNaive", f"{exp_n:,.0f}")
        put("CorpusRatio", f"{(obs - ss) / exp_c:.3f}")
        put("CorpusHitFiles", f"{len(hits):,}")
        put("CorpusSingle", f"{sum(r['single_flip_undetected'] for r in c):,}")
        put("CorpusSSFiles", f"{sum(1 for r in c if r['observed_by_kind'].get('simple+simple')):,}")
        put("CorpusSSMinN", f"{min((r['N'] for r in c if r['observed_by_kind'].get('simple+simple')), default=0):,}")
        small = [r for r in c if r["compressed"] < 4096]
        put("SmallExp", f"{sum(r['expected_complex_pairs'] for r in small):.1f}")
        put("SmallObs", f"{sum(r['observed_undetected_pairs'] for r in small)}")
        put("SmallFiles", f"{len(small):,}")
        se = sum(r["expected_complex_pairs"] for r in small)
        so = sum(r["observed_undetected_pairs"] for r in small)
        put("SmallZ", f"{abs(so - se) / math.sqrt(se):.1f}")
    h = rows("experiments/collide/texlive-small-L19.jsonl")
    if h:
        he = sum(r["expected_complex_pairs"] for r in h)
        ho = sum(r["observed_undetected_pairs"] for r in h)
        put("HuntStreams", f"{len(h):,}")
        put("HuntExp", f"{he:.1f}")
        put("HuntObs", f"{ho}")
        put("HuntZ", f"{(ho - he) / math.sqrt(he):+.1f}")
        put("HuntSingle", f"{sum(r['single_flip_undetected'] for r in h)}")
        put("HuntMin", f"{min(r['compressed'] for r in h if r['observed_undetected_pairs']):,}")
    a = rows("experiments/ambiguity/sweep.jsonl")
    if a:
        put("AmbTrials", f"{len(a)}")
        put("AmbTruth", f"{sum(r['truth_found'] for r in a)}")
        put("AmbUnique", f"{sum(1 for r in a if r['truth_found'] and r['wrong_candidates'] == 0)}")
        put("AmbWrongTotal", f"{sum(r['wrong_candidates'] for r in a):,}")
        put("AmbEtotal", f"{sum(r['E2'] for r in a):,.0f}")
    if c:
        e1 = sum((r["A1"] - r["simple_flips"]) / 2 ** 32 for r in c)
        put("CorpusEOne", f"{e1:.2f}")
        put("CorpusFlips", f"{sum(r['A1'] for r in c):,}")
    if a:
        put("AmbMissed", f"{sum(1 for r in a if not r['truth_found'])}")
        put("AmbUniqueWrong", f"{sum(1 for r in a if not r['truth_found'] and r['wrong_candidates'] == 1)}")
    k = rows("experiments/checksums/compare.jsonl")
    if k:
        put("AdlerFirst", f"{min(r['compressed'] for r in k if r['adler32']['undetected_verified']):,}")
        put("CrcFirstCmp", f"{min(r['compressed'] for r in k if r['crc32']['undetected_verified']):,}")
        put("AdlerTotal", f"{sum(r['adler32']['undetected_verified'] for r in k):,}")
        put("CrcTotal", f"{sum(r['crc32']['undetected_verified'] for r in k):,}")
    # thresholds of the random model at q = 0.47 (median of roles.json text inputs)
    for kk, name in ((2, "Two"), (3, "Three"), (4, "Four")):
        qb = (math.factorial(kk) * 2 ** 32) ** (1 / kk)
        put(f"Thr{name}", f"{qb / 0.47 / 8:,.0f}")
    with open(os.path.join(OUT, "numbers.tex"), "w") as f:
        f.write("% generated by experiments/figures/make_figs.py; do not edit\n")
        for k, v in sorted(m.items()):
            f.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")


if __name__ == "__main__":
    numbers()
    fig_dmin()
    fig_corpus()
    fig_checksums()
    fig_ambiguity()
    print("ok")
