# Within-file ZIP ambiguity study

## Frozen inputs

Start point checked 2026-12-01 at 23:54 JST. Branch `expanded-validation`, HEAD `ce01e0380ed6c24206a6c5f160079b33f2b40337`. The initial index and working tree were clean. Local `main` at `843fcd2868bc2b59bfb1a60023dff0a91c3e1fa3` was the merge base and five commits behind HEAD (136 files changed, 52,388 insertions, 156 deletions). This is a local research baseline.

| Initial artifact | SHA-256 of workspace bytes |
|---|---|
| `README.md` | `70c7e1dc9a380fe8a8041262676bc34ad6c022467737e431b43f5b7b8672d3a9` |
| `PROOF.md` | `109610bd4519371cf545fe14e59f054bde058fbba74d338c742090e2cb3b1757` |
| `RESULTS.md` | `4f13436176c71e682457b5d6488691b8a1fbfbdc1acffb6c54f0e17234fa15d7` |
| `paper/paper.tex` | `1147878e504f65aa9f0ecf775469f1cb20566e4af32ab75f66a53dff980b2fd0` |
| `paper/paper.pdf` | `773f1af4b95d34160d3b4d2897420931c86333f66ae7bad6034ec29d10c0134d` |
| `validation/PHASE.md` | `971b80db71d86c711b5ce35b050e4cb5eef0b6c60b141f7e0cb55b21f797b3ff` |
| `validation/phase-two.jsonl` | `eed0ab8db7be0b1b4f70b27d05f054c917c87ad0ae2208fa51739c404419196d` |
| `validation/phase-five.jsonl` | `f9fa01fcf1693ed31f5e8657b683829c2cf0b8d6d6671574d677d0c4c5b5e793` |
| `validation/phase-inputs.json` | `f5550c653a5257d891ec6cb63053e98e4e71d077480a81402580c1e767ae57bf` |
| `validation/review-summary.json` | `c023fc70a4f121a5326702835153755f3d3e77f6a6778611f79de272ad0cfd02` |
| `validation/document-checks.json` | `a64fd847177f750e32eb67b17bde2124662c7debec6115501daecf9d5a6a4396` |
| `validation/page-checks.json` | `9cc9849f2ac5e3da1145ad192010ac39043d21f5247574cafe52e2d142e37dbd` |
| `validation/phase-spectrum.jsonl` | `40c8c444f5828297b5b15257862dcb664de10360c0ffcdfdf70f24f5246ed437` |

## Observation and estimand

One unencrypted method-8 entry, with known payload boundaries, compressed size, expanded size and CRC-32. The experiment flips exactly two distinct physical, little-endian payload bit positions uniformly per draw. Recovery admits zero, one or two edits and all legal DEFLATE encodings. A fresh stock-zlib raw inflate classifies the observation before recovery, using the archived cap of `max(8 MiB, 4 * original_size)`. A reported zlib data error is syntax-error. A complete stream consuming all input at the trusted length is size-preserving, regardless of CRC. A complete stream of another length is wrong-length. Missing final EOB and trailing whole bytes give framing-error, and exceeding the cap gives output-cap. These are operational received-state categories. Recovery uses the strict decoder, including the existing extended HDIST handling.

The primary statistic in each cohort is the equal-file mean of the difference between the size-preserving and syntax-error ambiguity proportions, using the files with both states observed. Every drawn row counts in the run accounting. Every draw in a matched cell contributes to that cell's denominator, including incomplete. Rows of other states and files without both states are reported as such. Distinct `(archive key, trial)` identify draws, including repeated masks if present. The pooled comparison and equal-encoding comparison among archive encodings with both states are sensitivity results. No causal or population-level inference is planned. These are finite-draw, worst-case outer bounds using outcome-wise completions. A positive lower bound establishes the sign for the specified finite comparison.

## A. Further decisions on the frozen cohort

Retain all 880 observations, generated before this study from 55 Canterbury and Silesia encodings of 13 files. The two time budgets already recorded are 0.5 s and 5 s. Independently reconstruct the 5 s outcomes, the 11 matched file counts, the endpoints as rational numbers, and every unresolved observation's effect on interval width. Re-run the existing fast classifier on all 122 unresolved rows in the two target strata from these 11 files. Rank by effect on width, then file name, archive key and trial number. Four CPU worker processes, 10 s solver wall time per row. Record each worker's process CPU time and solver wall time. No early termination of the cohort on a sign change. The 377 other 5 s unresolved rows remain unresolved in the full accounting. A new completed decision supersedes the old incomplete value. Scoring checks all returned masks against an independent bit-serial inflater and all singleton outputs against the historical bytes.

## B. Independent-file replication

Use all 14 Calgary Corpus files from the maintainers' archive, independent of the Canterbury and Silesia file names and byte sources. Use the prefix of each file of length `min(32768, file_size)` and one default-level raw zlib stream, the method-8 payload produced by a default Python writer for these single-write inputs. Record the source archive and payload manifest and the exact zlib version. For each entry take 16 draws, with replacement across draws and without replacement within a pair, via `random.Random("calgary-matched-v1/122701/" + file_name).sample(range(8 * compressed_size), 2)`; sort the bit indices for serialization. This fixes the denominator at 224. Two CPU worker processes, 4 s solver wall time each. Use the same decision and scoring rules as A. Files with an empty target cell are ineligible for the primary mean. No pooling of the two cohorts. [Calgary Corpus maintainers](https://corpus.canterbury.ac.nz/descriptions/)

## C. Verification and mechanistic analysis

Compare complete small-input plaintext sets using a bit-serial reader, all zero-, one- and two-position masks, and bitwise CRC. Cover a capped layout index with only the first or only the second flip indexed, stored/dynamic/fixed block boundaries, and history-dependent overlapping copies. Verify that disabling each mixed-index route removes at least one independently verified plaintext. Verify observed candidates by their masks and actual bytes. A unique or empty result must exhaust the allowed masks via the applicable coverage argument. Report the union of exactly two-flip observations implied by independently revalidated clean endpoints through distance two in the archived spectra. This is an offline source-side lower bound, with no endpoint or source-derived hints passed to the recovery workers. The set identity for distances three and four is tested by full enumeration in small binary cubes. The one- and two-edit witness analysis cannot by itself claim a full-shell rate. Any later targeted run will have its own budget and entry rule.
