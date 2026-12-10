# How many bit errors can a ZIP checksum certify?

[Manuscript (PDF)](paper/paper.pdf) · [日本語](README.ja.md) · [Measurements](RESULTS.md) · [Earlier radius-2 decider](PROOF.md)

ZIP and gzip check a DEFLATE entry with a CRC-32 of the **decompressed** bytes. The guarantees usually quoted for CRC-32 apply to errors in those bytes, not to bit errors in the compressed data. This repository measures what CRC-32 actually guarantees for compressed-bit errors, explains the result, and provides tools to audit and repair entries.

## A 698-byte ZIP that lies

[`examples/undetected/l7xlmss-2287-4554-original.zip`](examples/undetected/) holds `l7xlmss.fd`, a 1,671-byte font definition file from the Latin Modern package in TeX Live. It was written by Python's `zipfile` with default settings. Flipping payload bits 2287 and 4554 changes 45 bytes of the output: every `\Declare` becomes `\.n5lare`. Size and CRC-32 still match. Info-ZIP `unzip -t`, `python -m zipfile -t`, GNU `gzip -t` (on the same stream in a gzip member) and Windows `tar.exe` (bsdtar 3.8.9) all accept the damaged file without a warning ([transcript](examples/undetected/l7xlmss-2287-4554.tools.txt)). The flipped archive is regenerated locally, since the license does not allow redistributing a modified file under the original name:

~~~sh
python3 examples/undetected/make.py l7xlmss-2287-4554 experiments/dmin/inputs/l7xlmss.fd 2287 4554
sh examples/undetected/check_tools.sh l7xlmss-2287-4554
~~~

A second example, CPython's `_pydecimal.py` (48,650 bytes compressed), is distributed with its flipped archives. In it, "Undefined result of division" becomes "Undefined divide-intdivision".

## What the measurements show

- **Single flips are rarely caught by the decoder.** Between 41% and 99% of single-bit flips leave a stream that decompresses to exactly the right length. For those flips the CRC is the only check. No single flip defeated the CRC among 997 million valid flips.
- **Three flips defeat CRC-32 in sub-kilobyte files.** The minimum number of compressed-bit flips that the CRC misses is exactly 3 for every tested prefix from 815 to 7,415 compressed bytes. It is 2 from 23.5 KB on. The 1,671-byte file above is a lucky case at 580 bytes. For comparison, Koopman's tables give CRC-32 distance 4 on the plaintext up to 91,607 bits.
- **A simple law predicts the counts.** Model the CRC of each valid flip as random, except for pairs of single-byte changes. Those can only cancel at distances of 145,212 bytes or more, an exact consequence of the primitive polynomial. Over 30,871 TeX Live files, 90,068 replayed undetectable 2-bit errors outside that class compare with 90,796 predicted (ratio 0.992). Below 4 KB we see 70 against 90.1 predicted (2.1σ); a second search over 43,106 small level-1/9 streams gives 109 against 118.1, so whether small files really fall short is still open.
- **CRC-matched repair is often wrong.** After a 1- or 2-bit error, the chance that exactly one repair within two flips restores the CRC follows e^(−E₂) with no fitted parameter. It is near 1 below 4 KB, 0.6 at 18 KB and 0 at 49 KB. On a 323 KB PDF every damaged copy had 701–805 CRC-valid wrong repairs.
- **Adler-32 is much weaker.** zlib streams and PNG IDAT data use Adler-32. On the same streams, Adler-32 misses 2-bit errors from 188 compressed bytes on. PNG is protected anyway, because its chunk CRC covers the compressed bytes.

[Figures and numbers](RESULTS.md) · [Prior-art assessment](background/prior-art/assessment.md)

## Tools

**`recover.py`** audits or repairs every entry of a ZIP file or a gzip member:

~~~sh
python recover.py archive.zip --audit        # intact entries: q, expected E2..E4, every undetectable 2-bit error
python recover.py damaged.zip --extract out/ # damaged entries: unique / ambiguous (all candidates) / none / incomplete
~~~

Radius 1 is searched exhaustively for any size and block layout. Radius 2 is decided completely for single-block payloads up to 128 KiB. Larger payloads get candidate lists that can prove ambiguity but never uniqueness. Candidate ranking is labelled as heuristic.

**`flipscan`** (C++) classifies every single-bit flip of a DEFLATE stream by bit role and computes the CRC-32 (or `--adler` Adler-32) of every valid result from copy-forest weights. It matches zlib on every flip of 214 test streams for both checksums. It scans 180 Mbit (100 MB of TeX Live data) in 44 s on a 12-thread CPU.

~~~sh
g++ -O3 -march=native -std=c++17 -pthread flipscan/flipscan.cpp -lz -o flipscan/flipscan   # Linux
python3 flipscan/verify_brute.py            # differential test against zlib
~~~

A Windows build (`flipscan/flipscan.exe`, cross-compiled with MinGW-w64) is picked up automatically by the Python scripts.

## Reproduce

Every figure is drawn from committed data by `experiments/figures/make_figs.py`. Each experiment directory has its own script: `experiments/collide` (corpus), `experiments/dmin`, `experiments/ambiguity`, `experiments/checksums` and `experiments/theory`. Regression tests for the earlier radius-2 decider:

~~~sh
python3 check.py --deep --fuzz 150
python3 check_archive.py
~~~

Build the manuscript with `latexmk -pdf paper/paper.tex`. Cite with [CITATION.cff](CITATION.cff).
