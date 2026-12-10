"""Summarize a corpus JSONL from corpus.py: predicted vs observed undetectable
2-bit errors, split by pair kind, with the smallest witnesses.

usage: python3 experiments/collide/summarize.py experiments/collide/texlive-tex-L6.jsonl.gz
"""
import collections
import gzip
import json
import math
import sys

_open = gzip.open if sys.argv[1].endswith(".gz") else open
rows = [r for r in (json.loads(l) for l in _open(sys.argv[1], "rt")) if "error" not in r]
kinds = collections.Counter()
exp_c = exp_n = exp_r = 0.0
obs = single = 0
byN = []
bins = collections.defaultdict(lambda: [0, 0.0, 0])
for r in rows:
    exp_c += r["expected_complex_pairs"]
    exp_n += r["expected_naive"]
    exp_r += r["expected_refined"]
    obs += r["observed_undetected_pairs"]
    single += r["single_flip_undetected"]
    for k, v in r["observed_by_kind"].items():
        kinds[k] += v
    b = int(math.log2(max(r["compressed"], 1)))
    bins[b][0] += 1
    bins[b][1] += r["expected_complex_pairs"]
    bins[b][2] += r["observed_undetected_pairs"]
    if r["observed_undetected_pairs"]:
        byN.append((r["compressed"], r["N"], r["file"], r["observed_undetected_pairs"], r["expected_complex_pairs"]))
print(f"files={len(rows)} compressed_bits={sum(r['B'] for r in rows)}")
print(f"observed undetectable 2-bit pairs = {obs}; single-flip undetectable = {single}")
print(f"expected: naive={exp_n:.1f} refined={exp_r:.1f} complex-only={exp_c:.1f}")
print(f"z(complex-only) = {(obs-exp_c)/math.sqrt(exp_c):.2f}")
print("observed by kind:", dict(kinds))
print("files with >=1 hit:", len(byN))
print("by compressed size (2^b bytes): files expected observed")
for b in sorted(bins):
    n, e, o = bins[b]
    print(f"  2^{b:2d}: {n:6d} {e:10.3f} {o:6d}")
print("smallest witnesses (compressed, N, file, obs, exp):")
for t in sorted(byN)[:10]:
    print("  ", t)
