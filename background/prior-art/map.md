# 調査地図

| 追跡した問い | 原典 |
|---|---|
| 実際のDEFLATE破損で候補が複数になった先例 | [Barralらの付録Bと本文](https://arxiv.org/html/2210.00856v1#A2) |
| 既存方式をどのデータで比較できるか | [著者の探索コード](https://github.com/enssec/squashfs_bitflip_repair/blob/9a67366516a377f70402050c1684a0e2d30de8cb/repairchunk/repairchunk.cpp) |
| 通常の圧縮コーパス | [Canterbury](https://corpus.canterbury.ac.nz/descriptions/) · [Silesia](https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia) |

元データ・外部ダイジェストなしで、位置未知の複数ビット反転を受け、DEFLATE 構文が無効になった ZIP エントリについて、いつ元データの完全復元・曖昧性を証明できるか。

## 要る主張

- [x] 参照先となる研究・実装の場。Brown 2013 pp. S21–S29、`sources/brown-2013-improved.txt:35` “Digital Investigation”。[DFRWS](https://dfrws.org/presentation/file-fragment-encoding-classification-an-empirical-approach/) · [IEEE Access](https://doi.org/10.1109/ACCESS.2020.2998950)
- [x] ZIP/DEFLATE の既存復旧で、無効入力と複数ビットのどこまでを扱うか。Brown 2013 §4・§8、`sources/brown-2013-improved.txt:213,456` “recovery after corruption”, “Table 2”。Weinberg C、`sources/weinberg-zip-repair.c.txt:3,532,538` “Brute-force search over single bit-flips”。
- [x] CRC の全候補列挙・援用復号はどのモデルで成り立つか。`sources/boussard-2020-crc.txt:1158,1160` “the whole list of error patterns”, “the output list contains a single element”。`sources/hedayat-2005-list.txt:24` “a nonbinary outer CRC code”。`sources/couvreur-2007-vlc.txt:32` “Trellis decoding”。
- [x] 圧縮データの CRC join と ZIP の展開 CRC の差。`sources/chunklate-readme.md:273–277` “the stored original `IDAT` CRC”；`sources/png-3-spec.md:1450–1512` §5.3 CRC；`sources/pkware-appnote.txt` §4.4.7；Weinberg C `sources/weinberg-zip-repair.c.txt:229–232,532–538` stored/deflated の分岐。
- [x] 無効 ZIP の復元候補を一意／曖昧とする条件の根拠。`sources/rfc1951-deflate.txt:512–533,655–669` “Compression with fixed Huffman codes (BTYPE=01)” と予約 BTYPE。[候補集合の定義と導出](assessment.md#完全性と一意性)
- [x] 特許の対象と表現範囲。`sources/cn112667583b-zh.md` 权利要求1 “前移一个比特位”；`sources/us7603390b2.md` claim 1 と Figs. 3A/3B, 4, 5；`sources/us7224840b2.md` claim 1 “reentry data sets”。

## 用語

- compressed data recovery / resynchronization / co-indexed unknown bytes / history window — [Brown 2011/2013](bibliography.md)
- syntax-constrained decoding / variable-length code / bit-symbol trellis / CRC-aided list decoding — [Malinowski et al.](https://arxiv.org/abs/cs/0612059v1) · [Hedayat–Nosratinia](https://doi.org/10.1155/ASP.2005.954)
- syndrome decoding / low-weight words / meet in the middle — [Boussard et al.](https://doi.org/10.1109/ACCESS.2020.2998950) · [Stern](https://doi.org/10.1007/BFb0019850) · [Canteaut–Chabaud](https://doi.org/10.1109/18.651067)
- speculative DEFLATE decoding / placeholder/marker / cached suffix — [pugz](https://arxiv.org/abs/1905.07224) · [rapidgzip](https://arxiv.org/abs/2308.08955)

## 人

- Ralf D. Brown（CMU）— [論文一覧](https://www.cs.cmu.edu/~ralf/pub-files/WWW/papers.html)
- Arnon Weinberg — [著者記録](https://www.research-lab.ca/2026/08/repair-corrupted-zip-files/)
- Vivien Boussard、Stéphane Coulombe、François-Xavier Coudoux、Patrick Corlay — [ÉTS](https://espace2.etsmtl.ca/id/eprint/20937/)

## 場

- DFRWS / Digital Investigation — フォレンジック研究・実装報告。
- GitHub / 個人研究ページ — ソース・固定版・著者の使用例。
- IEEE Access、IEEE Transactions on Information Theory、EURASIP、arXiv — 線形 syndrome と可変長復号。
- RFC Editor、PKWARE、W3C — パーサ・CRC 対象の仕様。
- Google Patents — 公開公報・優先日・請求項と引用連鎖。

## 原文

原文は [sources](sources/) に保存。刊行ページ、DOI、公開 URL、実装コミットは [引用用書誌](bibliography.md)。保存ファイル名の `couvreur-2007-vlc` は取得時の仮名で、著者は Malinowski、Jégou、Guillemot。

| 原文 | 取得経路 |
|---|---|
| 〔論文〕`brown-2011-reconstructing.pdf`、`brown-2013-improved.pdf` | DFRWS 刊行 PDF。2013 の参考文献から 2011・Park・Cohen・Renn を追跡 |
| 〔論文〕`wust-2017-force-open.pdf`、`kerbiriou-2019-pugz.pdf`、`knespel-2023-rapidgzip.pdf` | Brown 2013 DOI の被引用から Force Open と pugz、さらに rapidgzip |
| 〔論文〕`boussard-2020-crc.pdf`、`hedayat-2005-list.pdf`、`couvreur-2007-vlc.pdf`、`koopman-2002-crc.pdf`、`canteaut-1995-syndrome.pdf` | CRC/VLC の用語から DOI、著者 PDF・機関リポジトリ、引用 |
| 〔公式〕`rfc1951-deflate.txt`、`pkware-appnote.txt`、`png-3-spec.md` | 仕様原文 |
| 〔本人〕`weinberg-zip-repair.txt`、`weinberg-zip-repair.c.txt`、`weinberg-2026-article.md`、`chunklate-readme.md`、`chunklate-architecture.md` | 実装探索から Git SHA、C 探索核と著者記事 |
| 〔本人〕`infozip-zip30-man.txt`、`gzrt-readme.md`、`scirra-readme.md`、`veraqis-readme.md`、`tgz-recover-readme.md`、`preflate-readme.md`、`zlib-manual.md` | 固定版ソース、README、man |
| 〔公式〕`cn112667583b-zh.md`、`cn112667583b.md`、`us7603390b2.md`、`us7224840b2.md` | 公開公報の本文と請求項 |

## 次の手がかり

- 小規模の k=2 構成について、固定 Huffman の置換パターンと CRC の衝突を既発表の結果に照合する。
- 既存実装の収録版を同一フィクスチャと同じ探索制約で測る場合は、実行時間だけでなく全候補の網羅条件を記録する。
