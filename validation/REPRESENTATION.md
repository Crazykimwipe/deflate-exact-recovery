# Write-time correction at the existing ZIP size

The whole-file profile corrects up to two bit substitutions anywhere in an enrolled ZIP of known length. The writer alters only bits after the final DEFLATE block of existing members. Headers, directory records, entry CRCs, expanded bytes and the total byte count keep their original values at enrollment. The resulting physical file generally has a different hash. A receiver who knows the profile corrects the enrolled bytes before opening the ZIP. Signed distributions requiring bytewise identity would have to be enrolled before signing, with the final signature bytes also accounted for in the coding design; the measured method provides no general signing procedure.

## Use the CLI

From the repository root with Python 3.10 or newer, use fresh output filenames. The first command uses the system zlib shared library to read final bit counts. On Windows, supply its path with `--zlib` if it is outside the DLL search path. The second command requires only Python.

```sh
python protected_zip.py enroll input.zip protected.zip --whole-file --tails-only
python protected_zip.py correct damaged.zip repaired.zip --whole-file
```

Enrollment returns status 2 when this tail family cannot reach zero. The decoder may fail or return another codeword outside its specified error budget. A successful correction is evidence about the historical bytes under known enrollment and the two-substitution model. There is no in-band enrollment marker. The physical file boundary and length are supplied by the transport or storage layer. This experimental CLI validates ordinary unencrypted, Python-readable ZIP contents after correction.

If tail-only enrollment fails, omit `--tails-only` to allow same-width copy choices and stored-block alignment at enrollment. The decoding command is identical.

For the single-entry profile, select the central-directory ordinal with `--member 0` in both commands, omitting `--whole-file`. Omitting both options selects all unencrypted non-directory method-8 payloads in directory order and protects their concatenation. These latter profiles use intact ZIP metadata for locating the protected data. The default writer can switch equivalent copies and ignored alignment bits. `--tails-only` restricts enrollment to the unused high bits of the last physical byte of each selected entry.

## Public code convention

Number the physical bits from zero, least significant bit first in each byte. For B bits use m = max(3, bit_length(B)). In polynomial-basis GF(2^m), the residue of x is primitive. Use the least monic degree-m binary polynomial, in integer coefficient order, for which x has multiplicative order 2^m−1. The syndrome column for bit i is (x^i, x^(3i)); the serialized integer places the second field element in the upper m bits. The agreed target is zero. The whole-file profile includes every byte, including signatures and the end record. Existing ZIP metadata and the switch list are needed only to enroll. Each result row stores the primitive polynomial and input syndrome.

For each failed whole-file enrollment, `dual_obstruction` is a binary row. Its dot product with every allowed tail column is zero and its dot product with the starting syndrome is one. The two equations prove that no assignment to **any** of those tails reaches the target. A successful row gives all changed positions. The original source hash and resulting file hash are scorer checks. The receiver uses neither.

## Reproduce the measurements

Use the 55 source files from the existing Phase study. The `CORPUS` directory contains `entries/*.raw` and their matched plaintexts. Choose a scratch directory `CACHE` for downloaded public upstream packages. Both downloads use official release metadata. Names, URLs and SHA-256 digests are fixed in [pilot sources](representation-sources.json) and [confirmation sources](representation-releases.json). Third-party payloads need not be redistributed.

```sh
python validation/representation_sources.py CACHE
python validation/representation_releases.py CACHE/confirm
python validation/representation_checks.py
python validation/representation_study.py CORPUS CACHE entry-rows.jsonl
python validation/representation_study.py CORPUS CACHE padding-rows.jsonl --padding-only
python validation/representation_tails.py CACHE pooled-tails.jsonl
python validation/representation_container.py CACHE whole-file.jsonl
python validation/representation_container.py CACHE fallback.jsonl --fallback
python validation/representation_demo.py CACHE
```

The last four commands accept `--zlib`. The demo also accepts `--seven` and `--unzip` for 7-Zip and Info-ZIP. Timing fields vary by machine. All coding decisions, masks and digests are deterministic. The source-acquisition scripts issue public HTTPS requests. Validation and correction run offline.

| Cohort / protected physical word | Accepted | Raw record |
| --- | ---: | --- |
| Existing 55 streams, one stream at a time | 47/55 | [entry study](representation-study.jsonl) |
| Four pilot packages, selected members individually | 68/180 | [same rows](representation-study.jsonl) |
| Four pilot packages, all method-8 payloads pooled, only alignment and tail bits writable | 4/4 | [padding ablation](representation-padding.jsonl) |
| Four pilot packages, entire physical ZIP, final tails only | 4/4 | [whole-file rows](representation-container.jsonl) |
| 24 later releases, all method-8 payloads pooled, final tails only | 21/24 | [pooled rows](representation-tails.jsonl) |
| Same 24 releases, entire physical ZIP, final tails only | 22/24 | [whole-file rows](representation-container.jsonl) |

On the whole-file target, six and apiguardian-api have verifiable negative certificates for the tail-only family. A post hoc retry of exactly these two allowed the original equal-width copy switches. Both reached full rank (34/34 and 32/32) and passed whole-file verification. This yields same-length encodings for all 24 named releases under the wider rule. [Targeted fallback rows](representation-fallback.jsonl) Certifi and slf4j-nop succeed below full rank. The same observed releases were used for the two protected domains. They are paired comparisons. The software packages and Office templates are available versioned fixtures, without a random sampling frame for all ZIPs.

The full [study design](REPRESENTATION-PLAN.md), [small independent checks](representation-checks.json), [CLI damage replay](representation-demo.json) and [prior literature](../background/representation-coding.md) accompany the paper. In the DOCX demonstration the two flipped bits corrupt directory signatures, so the stock ZIP reader cannot open the damaged file.
