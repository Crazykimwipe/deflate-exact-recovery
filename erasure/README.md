# Which numbers survive a missing ZIP sector?

We took a copy of a U.S. Census Bureau population workbook and erased 512 bytes. One placement left 233 numeric cells downstream. **At 209 of those addresses, at least two different integers fit the surviving file.** The alternatives have the same ZIP checksum, the same cell addresses, and the same worksheet bytes outside the integer digits. [Paper (PDF)](paper.pdf) · [日本語](README.ja.md) · [Original Census workbook](https://www2.census.gov/programs-surveys/popest/tables/2020-2023/state/totals/NST-EST2023-POP.xlsx)

The Census Bureau has the intact table. An examiner working from the damaged copy faces a different question. Which values does that copy establish on its own? Each of the 209 cells has a witness for another integer. Changes at different addresses can be linked.

We repeated the experiment at all seven eligible sector positions, erasing one sector at a time. The colored bars count cells for which we verified a second integer. The gray remainder is unresolved. The reader certified zero complete numeric cells after the gap in each of these worksheet trials. [Worksheet results](data/worksheet.csv)

![Seven separate erasures in one worksheet. Counts admitting a second integer, out of downstream cells, were 0/283, 209/233, 91/180, 40/124, 5/69, 8/15 and 0/0.](worksheet.png)

## Recovering complete lines of source code

ZIP compression can encode text by copying bytes from earlier in the file. The end of the compressed stream and the original expanded length constrain where each possible restart lands. Sometimes a copy instruction points back across the gap into known bytes. The reader reports a byte at its original offset when every legal way to fill the gap gives it the same value.

A fixed selection from software distributions yielded 75 members with one missing sector each. Among the 35 Python members, **3,210 of 11,630 nonblank lines after the gap were recoverable with both bounding newlines intact**. [Entry-level counts](data/entries.csv) · [Validation results](data/validation.json)

| Post-gap bytes in the 75 members | Bytes | Share |
| --- | ---: | ---: |
| Same value in every legal completion | 308,960 | 63.09% |
| At least two values demonstrated | 38,940 | 7.95% |
| Still unresolved | 141,779 | 28.95% |

The denominator is 489,679 post-gap bytes. All 75 selected members still had a readable final-block Huffman table at the start of the gap. A separate development set of 11 members yielded 17.07% certified coverage. The file's block structure matters when applying these figures to another archive.

## Use the reader

The input is an unencrypted ZIP method 8 member with a known missing interval, intact member boundaries, and trustworthy original sizes and CRC. The example uses a copy in which the unreadable sector still occupies its original 512 bytes. Run these commands from this directory with Python 3.12 or later.

~~~console
python mask_zip.py damaged.xlsx xl/worksheets/sheet1.xml --archive-offset 4096 --length 512 -o observation.json
python recover.py observation.json -o certificate.json
python read_span.py observation.json certificate.json
~~~

The last command verifies the certificate and lists half-open byte ranges. Add `--offset START --length N -o part.bin` to extract a range. A range containing an unknown byte produces an error.

To replay a measured case, obtain the exact source archive from the [release manifest](data/releases.json). The example below uses the Requests 2.31.0 wheel.

~~~console
python replay_case.py p20-3 requests-2.31.0-py3-none-any.whl
python verify_results.py
~~~

The first command certifies 7,114 of 16,799 post-gap bytes in `requests/adapters.py` and compares them with the intact distribution. The second recomputes the published totals from the exported rows. Only the scorer sees the original plaintext. The recovery algorithm receives the two intact compressed pieces, the gap length, the expanded size and the historical CRC.

Naoki Yoshida · Preprint v1.0.0 · 2 December 2026. [Cite this version on Zenodo](https://doi.org/10.5281/zenodo.24745596) · [ORCID](https://orcid.org/0009-0004-1743-1701)
