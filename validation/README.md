# Reproducing the expanded study

The [standard-corpus study](PHASE.md) covers source-specific correction radii, shifted-length multiblock search, all one-bit spectra, blind two-bit trials and the Dickens witness. The procedures below reproduce the previous expanded study and its regression controls.

Run from the repository root on Linux. The native solver needs a C++17 compiler and zlib headers. The independent library comparison uses libdeflate (measured with Ubuntu package libdeflate0 1.10-2). The recorded environment used CPython 3.10.12 and zlib 1.2.11. Plotting also needs Matplotlib. The 81-archive timing experiment runs one process at a time.

## A default ZIP writer with three possible originals

[Download the 179-byte archive](witnesses/stock-dynamic-a.zip). It opens normally. Under exactly one payload-bit substitution, the three plaintexts accepted by the same deterministic ZIP writer can be exported separately.

~~~sh
make -B zipcert.so
python3 certify.py validation/witnesses/stock-dynamic-a.zip --radius 1
python3 certify.py validation/witnesses/stock-dynamic-a.zip --replay 187 --extract bit187.bin
python3 certify.py validation/witnesses/stock-dynamic-a.zip --replay 188 --extract bit188.bin
python3 certify.py validation/witnesses/stock-dynamic-a.zip --replay 189 --extract bit189.bin
python3 validation/standard_witness.py
~~~

The normal classifier reports the first two distinct witnesses. The last program checks every radius-one mask, includes the clean mask, recompresses each surviving output through Python's ZIP writer, and prints the exact lists and counts. Its fixed timestamp makes the archives byte-reproducible on the indicated stack. [Full results](standard.json)

## Correctness checks

~~~sh
python3 check.py --deep --fuzz 150
python3 check_archive.py
python3 validation/clean_collision.py
python3 validation/amplification.py
python3 validation/restart_records.py
python3 validation/ordinary_swaps.py
python3 validation/verify_swap_certificate.py
python3 validation/confusability.py
python3 validation/corpus_control.py
python3 validation/mixed.py
python3 validation/interactions.py
python3 validation/third_decoder.py
python3 validation/interruption.py
~~~

The Python programs print JSON or a brief test result. The witness generators also regenerate the files under `validation/witnesses`. An existing result file can be compared with a fresh run by redirecting output to a temporary file. The search tests compile their instrumented binaries in temporary directories.

| Result | Question |
|---|---|
| [Mixed registration](mixed.json) | Which full plaintext sets survived, and did omitting each mixed orientation actually lose an output? |
| [Set sizes and fingerprints](set-digests.jsonl) | For each stream and CRC target, what count and fingerprint can an independent enumerator reproduce? The comparison itself uses exact bytes. |
| [CRC-pair audit](interactions.json) | How many individual predictions disagreed under each mutation? |
| [Third inflater](third.json) | Which precise masks and dynamic table counts explain different interpretations? |
| [Compact witness](collision.json) | Which masks are accepted in each full Hamming ball? |
| [Growing lists](amplification.json) | How many distinct plaintexts are realized by the designated flips in one block? The [64-cell archive](witnesses/large-list.zip) has at least 2,081 at radius two. |
| [Known restartable writer](restart_records.json) | Which alternatives re-encode under one fixed writer? The [32-record archive](witnesses/restart-list.zip) has at least 4,561 possible originals at radius two. A no-flush control checks the same alternatives. |
| [One-shot default writer](ordinary_swaps.json) | A [3,858-byte ordinary ZIP](witnesses/default-swaps.zip) has at least 14,399 distinct writer-compatible originals at exactly two flips. [All witness masks](swap-certificate.csv) and [libdeflate verification](swap-verification.json) allow replay without the generator's record construction. |
| [Placement of check bits](confusability.json) | Can every pair of distinct triplet strings explain the same observation at exactly one flip? The test covers all 2,016 pairs for six triplets and directed tests at the window limit. |
| [Six-file control](corpus_control.json) | How often did a mask of the clean corpus yield changed plaintext with the same CRC? Zero in 102,480 one-bit masks and 3,137,516 two-bit masks (exhaustive up to 512 compressed bytes and sampled above). |

## Timings, figures and manuscript

Build Weinberg's [zip-repair at the pinned revision](https://github.com/arnon-weinberg/zip-repair/tree/cbe5e70944a089947921e79c57a105298cb8c7e6). Retain the `zip-repair` script and its C library together. The matrix driver authenticates the script before measuring it.

~~~sh
python3 validation/matrix.py /absolute/path/to/zip-repair
python3 validation/figures.py
cd paper
pdflatex -halt-on-error paper.tex
pdflatex -halt-on-error paper.tex
~~~

The matrix run writes [per-case timings and memory](matrix.jsonl), [seeds, masks and archive hashes](matrix-manifest.json), and [environment](matrix-env.json). An exact method's external timeout is an unresolved decision. The comparator's candidate, partial, failure and timeout have distinct meanings. Recorded comparator measurements use an isolated run directory for each archive after a rerun to eliminate resume-state carryover. The classifier timings were preserved. Four vector figures and both generated tables use the recorded rows. The test fixtures, rank argument, and correctness checks have no timing dependence.

For the hardware question, `python3 validation/cpu_probe.py` runs three one-second cooperative deadlines for each engine and archive. On the 323,175-byte multiblock PDF the fast path recorded 43,546–43,559 verifier calls per run and returned incomplete in all three. Its unpruned radius-two ball contains 3,342,147,872,701 masks. Prefixes can prune whole subtrees and inflation costs vary. These measurements characterize the first second of CPU work and supply no GPU speed estimate. [Raw diagnostics](cpu_probe.json)

The [original four-page version](https://github.com/Crazykimwipe/deflate-exact-recovery/tree/843fcd2868bc2b59bfb1a60023dff0a91c3e1fa3) retains the earlier 21-case benchmark and separate longer runs.
