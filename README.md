# Exact plaintext recovery from two bit flips in a ZIP entry

[Read the research manuscript (PDF)](paper/paper.pdf) · [日本語の使い方](README.ja.md) · [Download the tested Windows/Linux kit](downloads/deflate-exact-recovery.zip)

Given one unencrypted method-8 ZIP entry with intact boundaries, sizes and original CRC-32, this tool determines whether **all repairs within two unknown payload bit flips give the same plaintext**. It can start from a stream that fails to inflate. It takes no original, external hash or compressor settings.

A [179-byte ZIP made by the standard Python writer](validation/witnesses/stock-dynamic-a.zip) passes the ordinary CRC check. Even if exactly one bit changed and the writer is known, three different originals remain. The [expanded study and reproduction instructions](validation/README.md) include all three repairs, a 117-byte seven-plaintext example, an independent bit-serial enumerator, and 567 measured method/archive runs. Under a two-second limit the classifier finished 46 of 81 cases, versus 19 by unpruned search.

~~~sh
python certify.py packers/cases/7zip-lean.zip --extract recovered.lean
python certify.py bench/cases/ambiguity.zip
~~~

On the first input, the indexed search uniquely recovered a 3,572-byte Lean file produced with 7-Zip in 2.15 seconds. The second input is a 174-byte archive with two different, independently replayable plaintexts. The other possible outcomes are an empty candidate set and an incomplete search. A deadline can leave one known witness without settling uniqueness.

## What the experiments establish

With the unmodified one-shot default ZIP writer, a [3,858-byte archive](validation/witnesses/default-swaps.zip) admits at least 14,399 distinct originals at exactly two flips. The [certificate](validation/swap-certificate.csv) contains the bit pairs; the [independent checker](validation/verify_swap_certificate.py) inflates each edit with libdeflate and reproduces the entire edited ZIP through the specified writer.

Computing trusted check bits before or after compression leads to different zero-error guarantees. For 32,769-byte plaintexts in the constructed family, arbitrary legal encodings require at least 10,891 additional plaintext-derived bits beyond the ordinary CRC, whereas 19 compressed-payload check bits suffice for any single flip at the same length. With a specified restartable zlib writer, a [2,790-byte ZIP](validation/witnesses/restart-list.zip) has at least 4,561 compatible originals within two flips. [Proof and assumptions](paper/side-information.tex) · [Re-encoding results and no-flush control](validation/restart_records.json)

Twenty of 21 primary cases were classified within eight seconds on one CPU process, compared with ten by unpruned enumeration. On a uniformly corrupted 1,214-byte payload, both methods established uniqueness, in 0.2165 and 90.3433 seconds. Results vary with error location. A different 2,134-byte payload remained unresolved after 60 seconds, and a 323,175-byte multiblock PDF remained unresolved after eight seconds. [Per-case measurements](bench/comparison.csv) · [Full evaluation](RESULTS.md)

CRC-assisted list decoding and DEFLATE repair both have precedents. The specific research question here is complete classification at a compressed-bit radius using a checksum of the expanded bytes. The method combines a suffix-length index with a CRC correction for interactions through LZ copies. In the [22-byte regression example](examples/copy-interaction.zip), omitting the interaction would discard the unique answer. The literature search and the comparison with the pinned upstream repair tool support this narrower claim. [Coverage argument](PROOF.md) · [Prior-art assessment](background/prior-art/assessment.md) · [Bibliography](background/prior-art/bibliography.md)

## Reproduce the checks

Use 64-bit Python 3.10+ on Windows or Linux x86-64. To rebuild on Linux, install a C++17 compiler and zlib development headers.

~~~sh
make -B zipcert.so
python3 check.py --deep --fuzz 150
python3 check_archive.py
~~~

The downloadable ZIP preserves the original tested kit. Its checksum is recorded in [downloads](downloads/SHA256SUMS.txt). Compile the [manuscript source](paper/paper.tex) twice with pdfLaTeX. Cite this work using [CITATION.cff](CITATION.cff).
