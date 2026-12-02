# What can you recover from a damaged ZIP?

We simulated the loss of 512 bytes from a copy of a U.S. population workbook. Of 233 numeric cells after the gap, 209 admitted more than one integer with the same checksum and worksheet markup. In a separate test on software packages, a reader certified 3,210 complete lines of Python source after the missing sectors. The article explains which bytes an examiner can take as evidence and includes a reader you can try on a damaged archive. [Read the study](erasure/README.md) · [Paper and data on Zenodo](https://doi.org/10.5281/zenodo.24745596) · [日本語](erasure/README.ja.md)

## Can a ZIP file correct two bit errors without growing?

**A Word document can stop opening because just two bits in its ZIP directory changed.** In our 38,116-byte DOCX example, preparing the intact file for recovery changed 22 unused bits and added zero bytes. After we damaged two directory signatures, Python could no longer open the file. The recovery tool restored the prepared document byte for byte, and both 7-Zip and Info-ZIP verified it. [Replay the DOCX experiment](validation/representation-demo.json) [DOI 10.5281/zenodo.24725090](https://doi.org/10.5281/zenodo.24725090)

## Try it on your own ZIP

[Download protected-zip.pyz](https://raw.githubusercontent.com/Crazykimwipe/deflate-exact-recovery/main/downloads/protected-zip.pyz). With Python 3.10 or later, run the first command while your ZIP is intact. If enrollment succeeds, keep the resulting file. After at most two bit flips, run the second command on the damaged copy. Use new output filenames.

~~~sh
python protected-zip.pyz enroll input.zip protected.zip --whole-file
python protected-zip.pyz correct damaged.zip repaired.zip --whole-file
~~~

Use this when you control how an archive is written and want to recover it after any two bit flips, even in its directory. The receiver must know the protection profile and the file length. For an **already damaged, ordinary ZIP**, the project also checks whether the evidence identifies one possible original or admits several. [Prepare an archive](validation/REPRESENTATION.md) · [Check an existing entry](validation/PHASE.md)

[Research paper (PDF)](paper/paper.pdf) · [Corpus results and reproduction](validation/PHASE.md) · [日本語](README.ja.md)

A cooperating writer can sometimes protect every physical bit of a ZIP at its existing byte length. It sets only unused bits in the final bytes of DEFLATE members. The receiver can then correct any two bit flips before reading the archive directory. The whole-file profile worked for all four pilot packages and 22 of 24 further releases. Both tail-only failures have independently checked certificates. Equal-width copy choices then protected those two files at the same size. [Writer, correction CLI and data](validation/REPRESENTATION.md)

Python's ordinary ZIP writer compressed 77,324 bytes of Dickens into a 30,720-byte payload. Two different one-bit repairs of the same damaged entry pass the original size and CRC-32 checks. A conventional repair tool returned the alternate text. The two texts differ in just 12 of 77,324 bytes, including the change from “winter-time, ships” to “winter-ngs ofships”. [Independent replay](validation/phase-forensic.json)

On an archived 323,175-byte multiblock PDF payload, **720 different outputs** pass the ZIP checks at exactly two flips. The retained original is one of them. 516 candidates also passed pdfinfo, qpdf and pdftotext without diagnostics. All 515 non-originals in that subset triggered warnings during full-page rendering. The entire list can be checked on the received ZIP. [720 witnesses](validation/pdf-witnesses.csv) · [Offline verifier](validation/pdf_replay.py)

Across 55 Canterbury and Silesia entries, complete searches classified every clean entry and every randomly one-bit-damaged entry as unique at radius one. For **33 of the 55 original encodings**, two other facts settle their worst-case guarantee: no different plaintext lies one bit away, and one lies exactly two bits away. Each therefore has some one-bit observation for which the original cannot be identified. Six smaller encodings guarantee recovery after any single flip and have an ambiguous two-bit observation. The classification of a particular received file depends on its actual bits. [Per-source bounds](validation/phase-radius.csv)

Given one unencrypted method-8 ZIP entry with intact boundaries, sizes and original CRC-32, this tool determines whether **all repairs within two unknown payload bit flips give the same plaintext**. It can start from a stream that fails to inflate. It takes no original, external hash or compressor settings.

~~~sh
python certify.py validation/witnesses/dickens-received.zip --radius 1
~~~

The two returned bit indices are 127076 and 222054, relative to the compressed payload. The second recovers the historical bytes. A full one-bit traversal supports multiple blocks and received data that expands to a different size. At two bits the large-entry finder can prove ambiguity with two witnesses while whole-ball searches may time out. At five seconds per observation, 206 of 880 uniform two-bit cases were unique, 175 ambiguous and 499 unresolved. At least 175/290 length-preserving observations were ambiguous, versus at most 59/170 syntax errors. The bounds describe the pooled draws. [Matched deadlines and document checks](validation/review-summary.json)

Further decisions on the same 880 cases bound the equal-file ambiguity difference between length-preserving damage and syntax errors at **+2.11 to +64.21 percentage points** across the 11 files with both states. Equal weighting of the individual compressed encodings and an independent run on 14 Calgary files leave the sign unresolved. [Audit and unresolved cases](validation/matched-audit.json) · [Independent replication](validation/calgary-matched.json)

All 175 certified archival ambiguities and all seven from Calgary require a different plaintext's encoding to be four bits from the clean source. Exact-writer recompression rejected 273 of 320 disclosed archival alternatives, but admitted 692 of 719 for the PDF. [Proof and replay](PROOF.md) · [Writer checks](validation/writer-witnesses/summary.json)

A [179-byte ZIP made by the standard Python writer](validation/witnesses/stock-dynamic-a.zip) passes the ordinary CRC check. Even if exactly one bit changed and the writer is known, three different originals remain. The [expanded study and reproduction instructions](validation/README.md) include all three repairs, a 117-byte seven-plaintext example, an independent bit-serial enumerator, and 567 measured method/archive runs. Under a two-second limit the classifier finished 46 of 81 cases, versus 19 by unpruned search.

~~~sh
python certify.py packers/cases/7zip-lean.zip --extract recovered.lean
python certify.py bench/cases/ambiguity.zip
~~~

On the first input, the indexed search uniquely recovered a 3,572-byte Lean file produced with 7-Zip in 2.15 seconds. The second input is a 174-byte archive with two different, independently replayable plaintexts. The other possible outcomes are an empty candidate set and an incomplete search. A deadline can leave one known witness without settling uniqueness.

## What the experiments establish

With the unmodified one-shot default ZIP writer, a [3,858-byte archive](validation/witnesses/default-swaps.zip) admits at least 14,399 distinct originals at exactly two flips. The [certificate](validation/swap-certificate.csv) contains the bit pairs; the [independent checker](validation/verify_swap_certificate.py) inflates each edit with libdeflate and reproduces the entire edited ZIP through the specified writer.

Computing trusted check bits before or after compression leads to different zero-error guarantees. For 32,769-byte plaintexts in the constructed family, arbitrary legal encodings require at least 10,891 additional plaintext-derived bits beyond the ordinary CRC, whereas 19 compressed-payload check bits suffice for any single flip at the same length. With a specified restartable zlib writer, a [2,790-byte ZIP](validation/witnesses/restart-list.zip) has at least 4,561 compatible originals within two flips. [Proof and assumptions](paper/side-information.tex) · [Re-encoding results and no-flush control](validation/restart_records.json)

In the supplementary eight-second benchmark, the classifier completed 20 of 21 primary cases within eight seconds on one CPU process. Unpruned enumeration completed ten. On a uniformly corrupted 1,214-byte payload the two methods established uniqueness in 0.2165 and 90.3433 seconds. A different 2,134-byte payload remained unresolved after 60 seconds. The corpus and document experiments above report the multiblock results. [Eight-second measurements](bench/comparison.csv) · [Full evaluation](RESULTS.md)

CRC-assisted list decoding and DEFLATE repair both have precedents. The specific research question here is complete classification at a compressed-bit radius using a checksum of the expanded bytes. The method combines a suffix-length index with a CRC correction for interactions through LZ copies. In the [22-byte regression example](examples/copy-interaction.zip), omitting the interaction would discard the unique answer. The literature search and the comparison with the pinned upstream repair tool support this narrower claim. [Coverage argument](PROOF.md) · [Prior-art assessment](background/prior-art/assessment.md) · [Bibliography](background/prior-art/bibliography.md)

## Reproduce the checks

Use 64-bit Python 3.10+ on Windows or Linux x86-64. To rebuild on Linux, install a C++17 compiler and zlib development headers.

~~~sh
make -B zipcert.so
python3 check.py --deep --fuzz 150
python3 check_archive.py
~~~

The downloadable ZIP preserves the original tested kit. Its checksum is recorded in [downloads](downloads/SHA256SUMS.txt). Compile the [manuscript source](paper/paper.tex) twice with pdfLaTeX. Cite this work using [CITATION.cff](CITATION.cff).
