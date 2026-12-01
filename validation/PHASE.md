# Reproducing the source-radius study

The corpus contains eleven whole Canterbury files under two writers, five additional 160-byte Canterbury prefixes under zlib, and seven nested prefixes of each of two Silesia files under both writers. The 55 entries originate from 13 files. Raw payloads range from 6 to 512,000 bytes. Each generator uses the unmodified source bytes. All candidate encodings are admitted during recovery.

| Artifact | Contents |
|---|---|
| [Input manifest](phase-inputs.json) | Producer versions, byte counts, CRC and SHA-256 for the source and raw payload of every entry |
| [Per-source bounds](phase-radius.csv) | Effective edit counts, guaranteed-radius intervals and certified lower counts for uniformly located two-bit errors |
| [Complete single-edit spectra and joins](phase-spectrum.jsonl) | Exact counts and all 4,240 verified silent masks, with every failed equal-syndrome hypothesis counted |
| [Literal-root and small-shell study](phase-geometry.jsonl) | Actual block boundaries, cross-block bytes, 966 midpoint certificates, exact small second shells and sampled third shells |
| [One-bit](phase-one.jsonl) and [two-bit](phase-two.jsonl) observations | Per-observation bit masks, parser state, budget, elapsed time and solver decisions |
| [Supplementary exhaustive bounds](phase-bounds.json) | Eleven radius-two decisions under a longer budget and the four-shell bit-serial census |
| [Independent replay](phase-verification.json) and [differential audit](phase-audit.json) | ZIP and strict independent-inflater witness verification, exhaustive tiny plaintext sets and per-bit syndromes |
| [PDF follow-up](phase-pdf.json) and [720 masks and plaintext hashes](pdf-witnesses.csv) | The earlier 20-block PDF case, exact replay of distinct outputs at two flips |
| [Cross-block interaction](cross-block.json) | Controlled pair tests with an earlier stored literal and a later overlapping copy |
| [Ablation](phase-ablations.jsonl) and [scaling](phase-scaling.jsonl) | Fresh-process memory, times, counters and complete or censored outcomes |
| [Comparator runs](phase-comparators.jsonl) and [forensic replay](phase-forensic.json) | Separate outcomes for a candidate-returning ZIP tool and the published SquashFS repair program |
| [Summary](phase-summary.json) | Aggregated decisions, source bounds, corpus-cluster sensitivity and third-shell estimates |

## Inputs and build

The recorded run used Ubuntu 22.04 on WSL2, a 12th Gen Intel Core i5-12400, g++ 11.4, Python 3.10.12, zlib 1.2.11, p7zip 16.02 and libdeflate 1.10. The Python experiment scripts also use NumPy and Matplotlib. Info-ZIP UnZip 6.00 checks the representative archives. Checksums and plaintext equality are used by the scorer. Neither the original source nor its SHA-256 participates in classifier decisions.

Run from the repository root. Choose a scratch directory with room for both writers' input and output files. The input generator checks the Canterbury download and both Silesia member digests. Compare its per-source manifest to the archived one on a different producer build.

~~~sh
cache="$PWD/../deflate-corpus-scratch"
mkdir -p "$cache"
curl -fL https://corpus.canterbury.ac.nz/resources/cantrbry.tar.gz -o "$cache/cantrbry.tar.gz"
curl -fL https://sun.aei.polsl.pl/~sdeor/corpus/dickens.bz2 -o "$cache/dickens.bz2"
curl -fL https://sun.aei.polsl.pl/~sdeor/corpus/sao.bz2 -o "$cache/sao.bz2"
python3 validation/phase_inputs.py "$cache"
make -B zipcert.so
g++ -O3 -std=c++17 validation/root_trace.cpp -lz -o "$cache/root_trace"
g++ -O3 -std=c++17 validation/single_spectrum.cpp -lz -o "$cache/single_spectrum"
~~~

The source names, complete corpus and prefix selection rules come from the dataset maintainers. [Canterbury corpus and downloads](https://corpus.canterbury.ac.nz/descriptions/) · [Silesia files and checksums](https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia)

## Experiments

The geometry and spectrum programs consume the generated inputs. Their counts and bit masks are deterministic for the pinned producers. Time-limited classifications can finish on a different side of a deadline on another host. Use a separate checkout to regenerate the archived measurement files.

~~~sh
python3 validation/phase_geometry.py "$cache" validation/phase-geometry.jsonl
python3 validation/phase_spectrum.py "$cache" validation/phase-spectrum.jsonl
python3 validation/phase_trials.py "$cache" one validation/phase-one.jsonl
python3 validation/phase_trials.py "$cache" two validation/phase-two.jsonl
python3 validation/radius_bounds.py "$cache" > validation/phase-bounds.json
python3 validation/phase_ablation.py "$cache" validation/phase-ablations.jsonl
python3 validation/phase_scaling.py "$cache" validation/phase-scaling.jsonl
python3 validation/phase_audit.py
python3 validation/cross_block.py
python3 validation/pdf_followup.py "$cache" "$cache/pdf-witnesses.csv"
python3 validation/pdf_replay.py
python3 validation/phase_verify.py "$cache" --trials validation/phase-one.jsonl validation/phase-two.jsonl validation/phase-ablations.jsonl validation/phase-scaling.jsonl
~~~

Seeds are 122601 for the literal-root/shell survey, 122602 for the uniform recovery trials, 122604 for ablation order and 122605 for the cluster resampling. Input names namespace the pseudorandom streams. The single-bit spectrum covers all physical positions. The literal survey chooses the first eligible bit per root and then at most 768 roots without replacement. Each uniform two-bit sample uses two different physical positions; successive samples are independent draws from the same shell. The five third-shell controls use 25,000 draws with replacement per source. Their 95% Hoeffding intervals apply to the fixed source's sampler. A missing endpoint from any partial two-bit search leaves the upper distance bound open. Blank upper-bound cells in the CSV denote unresolved bounds.

A selected midpoint or a deliberately reserved first block is a positive control. The denominator for the uniform results is always 880. The six-file control and 81-archive matrix from the earlier manuscript are archived separately. The report generator validates the dimensions of this particular study and regenerates the figures from its data; a different experiment design should have its own report.

## Matched deadlines and document inspection

The five-second experiment reads the 880 original uniform masks from the frozen half-second log. Six workers classify separate observations. Each call uses a five-second solver wall-clock budget. The original half-second series used one worker. Pair the rows by archive key and trial number. Deadlines and CPU contention can affect certification. The scorer replays returned masks and checks every singleton against the historical source.

The document study examines all 720 ZIP-compatible outputs and verifies each digest before parsing. The archived run used Poppler 22.02.0 and qpdf 10.6.3. For each program, the record distinguishes exit status from diagnostics on standard error. The historical document supplies the reference for the eight-page text and raster comparisons. The page test needs Pillow and Poppler's PGM renderer. The Dickens comparison reports maximal contiguous runs of differing bytes at zero-based offsets.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 validation/budget_followup.py "$cache" validation/phase-five.jsonl --workers 6
LC_ALL=C python3 validation/document_followup.py validation/document-checks.json
LC_ALL=C python3 validation/page_followup.py validation/page-checks.json
python3 validation/review_summary.py > validation/review-summary.json
python3 validation/review_summary.py --tex > paper/corpus-deadlines.tex
python3 validation/phase_verify.py "$cache" --trials validation/phase-five.jsonl
~~~

## Published comparators

Barral and colleagues published a SquashFS repair utility using a zlib wrapper and Adler-32. Their release identifies the original flash dump by digest. We ran their program on our ten damaged, wrapped small fragments, and independently enumerated the same wrapper-inclusive masks. ZIP evidence is checked with the separate ZIP comparator. Each execution uses a fresh working directory.

~~~sh
git clone https://github.com/enssec/squashfs_bitflip_repair "$cache/barral"
git -C "$cache/barral" checkout 9a67366516a377f70402050c1684a0e2d30de8cb
make -C "$cache/barral/repairchunk"
git clone https://github.com/arnon-weinberg/zip-repair "$cache/zip-repair"
git -C "$cache/zip-repair" checkout cbe5e70944a089947921e79c57a105298cb8c7e6
cc -O2 -fPIC -shared -o "$cache/zip-repair/zip-repair.so" "$cache/zip-repair/zip-repair.c" -lz
python3 validation/phase_comparators.py "$cache" "$cache/barral/repairchunk/repairchunk" "$cache/zip-repair/zip-repair" validation/phase-comparators.jsonl
python3 validation/forensic_replay.py "$cache/zip-repair/zip-repair"
python3 validation/phase_report.py
(cd paper && pdflatex -halt-on-error paper.tex && pdflatex -halt-on-error paper.tex)
~~~

Build the ZIP comparator's C library as in its pinned README before timing its first run. The 2-second comparison scores each emitted file by exact bytes, CRC and size. The separate 30-second replay checks that the particular alternative equals the already verified endpoint byte for byte. [SquashFS source](https://github.com/enssec/squashfs_bitflip_repair/tree/9a67366516a377f70402050c1684a0e2d30de8cb) · [ZIP comparator source](https://github.com/arnon-weinberg/zip-repair/tree/cbe5e70944a089947921e79c57a105298cb8c7e6)

## Standalone example

The three Dickens archives come from the public-domain literary text in the Silesia corpus. The original prefix has 77,324 bytes. Replaying either returned mask restores the stored CRC and size. The archive containing the alternate has two changed payload bits relative to the source. This example uses the unrestricted decoder model; the original encoding was made by the ordinary writer.

~~~sh
unzip -t validation/witnesses/dickens-source.zip
unzip -t validation/witnesses/dickens-alternate.zip
python3 certify.py validation/witnesses/dickens-received.zip --radius 1
python3 certify.py validation/witnesses/dickens-received.zip --replay 127076
python3 certify.py validation/witnesses/dickens-received.zip --replay 222054
~~~
