# 引用用書誌

- H. Barral, G.-A. Jaloyan, F. Thomas-Brans, M. Regnery, R. Géraud-Stewart, T. Heckmann, T. Souvignet, D. Naccache (2022). “A forensic analysis of the Google Home: repairing compressed data without error correction.” *Forensic Science International: Digital Investigation* 42–43, 301437. [DOI](https://doi.org/10.1016/j.fsidi.2022.301437)
- G. Wang, H. Peng, Y. Tang (2019). “Repair and Restoration of Corrupted LZSS Files.” *IEEE Access* 7, 9558–9565. 符号化時の自由度を使ったLZSS修復。 [DOI](https://doi.org/10.1109/ACCESS.2019.2891764)
- R. Arnold and T. Bell (1997). “A corpus for the evaluation of lossless compression algorithms.” *Data Compression Conference*, 201–210. [DOI](https://doi.org/10.1109/DCC.1997.582019)
- S. Deorowicz (2003). *Silesia Compression Corpus*. DickensとSAOの公表サイズ・MD5を含むデータ配布元。 [一次資料](https://sun.aei.polsl.pl/~sdeor/index.php?page=silesia)

取得・版照合日 2026-12-01 JST。PDF のページは刊行版の刷りページ。ローカルの行位置は [調査地図](map.md) を参照。

## 文献・仕様

| 著者・書誌 | 根拠箇所 | 原文 |
|---|---|---|
| Ralf D. Brown. 2011. “Reconstructing corrupt DEFLATEd files.” *Digital Investigation* 8, S125–S131. DOI 10.1016/j.diin.2011.05.015 | S125 抄録、S126–S128 §§3–5、S129–S131 評価・限界 | [DOI](https://doi.org/10.1016/j.diin.2011.05.015) · [DFRWS PDF](https://dfrws.org/sites/default/files/session-files/2011_USA_paper-reconstructing_corrupt_deflated_files.pdf) |
| Ralf D. Brown. 2013. “Improved recovery and reconstruction of DEFLATEd files.” *Digital Investigation* 10, S21–S29. DOI 10.1016/j.diin.2013.06.003 | S21 抄録、S22–S24 §§3–4、S24–S26 §§5–6、S27–S28 §8 Table 2、S28 §9 | [DOI](https://doi.org/10.1016/j.diin.2013.06.003) · [DFRWS PDF](https://dfrws.org/sites/default/files/session-files/2013_USA_paper-improved_recovery_and_reconstruction_of_deflated_files.pdf) |
| Bora Park et al. 2008. “Determinant Whether the Data Fragment in Unallocated Space is Compressed or Not and Decompressing of Compressed Data Fragment.” *Journal of the Korea Institute of Information Security & Cryptology* 18(4). UCI G704-001221.2008.18.4.002, KCI ART001274395 | 大学抄録。fixed-Huffman ブロックの条件は Brown 2013 §3 | [Korea University](https://dcollection.korea.ac.kr/srch/srchDetail/000000208838) |
| M. I. Cohen. 2007. “Advanced carving techniques.” *Digital Investigation* 4(3–4), 119–128. DOI 10.1016/j.diin.2007.10.001 | 出版社抄録。ZIP 関連の位置づけは Brown 2013 §3 | [出版社](https://www.sciencedirect.com/science/article/abs/pii/S1742287607000813) |
| Vassil Roussev and Candice Quates. 2013. “File fragment encoding classification—An empirical approach.” *Digital Investigation* 10, S69–S77. DOI 10.1016/j.diin.2013.06.008 | 抄録、DEFLATE 断片の解析 | [著者 PDF](https://roussev.net/pubs/2013-DFRWS--zsniff.pdf) · [DFRWS](https://dfrws.org/presentation/file-fragment-encoding-classification-an-empirical-approach/) |
| Byungjoon Jung, Jaehyeok Han, and Sang-jin Lee. 2017. “A Method of Recovery for Damaged ZIP Files.” *Journal of the Korea Institute of Information Security & Cryptology* 27(5), 1107–1115. DOI 10.13089/JKIISC.2017.27.5.1107 | 抄録、§III ZIP 構造 | [KoreaScience](https://www.koreascience.or.kr/article/JAKO201732663238886.do) · [KCI](https://www.kci.go.kr/kciportal/landing/article.kci?arti_id=ART002276535) |
| Karl Wüst, Petar Tsankov, Saša Radomirović, and Mohammad Torabi Dashti. 2017. “Force Open: Lightweight black box file repair.” *Digital Investigation* 20, S75–S82. DOI 10.1016/j.diin.2017.01.009 | S75 Introduction、Brown 2件の引用と一般のファイル救出 | [DFRWS PDF](https://dfrws.org/sites/default/files/session-files/2017_EU_paper_force_open_-_lightweight_black_box_file_repair.pdf) |
| Vivien Boussard, Stéphane Coulombe, François-Xavier Coudoux, and Patrick Corlay. 2020. “Table-Free Multiple Bit-Error Correction Using the CRC Syndrome.” *IEEE Access* 8, 102357–102372. DOI 10.1109/ACCESS.2020.2998950 | 102357 抄録、§III 全リスト、§V BLE 評価。訂正表と訂正版を含む機関 PDF | [DOI](https://doi.org/10.1109/ACCESS.2020.2998950) · [ÉTS 訂正版 PDF](https://espace2.etsmtl.ca/id/eprint/20937/7/Coulombe-S-2020-20937-corrections.pdf) |
| Ahmadreza Hedayat and Aria Nosratinia. 2005. “Iterative List Decoding of Concatenated Source-Channel Codes.” *EURASIP Journal on Applied Signal Processing* 2005(6), 954–960. DOI 10.1155/ASP.2005.954 | 954 抄録、955 Figure 1、956–957 §§3.2–3.3 | [出版社](https://link.springer.com/article/10.1155/ASP.2005.954) · [著者 PDF](https://personal.utdallas.edu/~aria/papers/EURASIP04.pdf) |
| Simon Malinowski, Hervé Jégou, and Christine Guillemot. 2007. “Synchronization Recovery and State Model Reduction for Soft Decoding of Variable Length Codes.” *IEEE Transactions on Information Theory* 53(1), 368–377. DOI 10.1109/TIT.2006.887512 | 抄録、§II bit/symbol trellis、§V state reduction。取得版 arXiv:cs/0612059v1, 2006-12-11 | [DOI](https://doi.org/10.1109/TIT.2006.887512) · [arXiv v1](https://arxiv.org/abs/cs/0612059v1) |
| Jacques Stern. 1989. “A method for finding codewords of small weight.” *Coding Theory and Applications*, LNCS 388, 106–113. DOI 10.1007/BFb0019850 | Canteaut–Chabaud の Stern/低重み探索/復号の解説と参考文献。会議1988、巻刊行1989 | [出版社](https://doi.org/10.1007/BFb0019850) |
| Anne Canteaut and Florent Chabaud. 1998. “A New Algorithm for Finding Minimum-Weight Words in a Linear Code: Application to McEliece's Cryptosystem and to Narrow-Sense BCH Codes of Length 511.” *IEEE Transactions on Information Theory* 44(1), 367–378. DOI 10.1109/18.651067 | 取得版は ENS technical report LIENS-95-21。Stern と syndrome decoding の関係 | [DOI](https://doi.org/10.1109/18.651067) · [著者所属 PDF](https://www.di.ens.fr/reports/1995/liens-95-21.A4.pdf) |
| Philip Koopman. 2002. “32-Bit Cyclic Redundancy Codes for Internet Applications.” *DSN 2002*, 459–468. DOI 10.1109/DSN.2002.1028931 | §2 CRC のモデル、IEEE 802.3 CRC の距離と長さ。取得版は CMU 著者プレプリント | [DOI](https://doi.org/10.1109/DSN.2002.1028931) · [著者 PDF](https://users.ece.cmu.edu/~koopman/networks/dsn02/dsn02_koopman.pdf) |
| Maël Kerbiriou and Rayan Chikhi. 2019. “Parallel Decompression of Gzip-Compressed Files and Random Access to DNA Sequences.” *IEEE IPDPSW*, DOI 10.1109/IPDPSW.2019.00042 | 二段階復号、未知履歴、Brown 2013 の引用。取得版 arXiv:1905.07224 | [DOI](https://doi.org/10.1109/IPDPSW.2019.00042) · [arXiv](https://arxiv.org/abs/1905.07224) |
| Maximilian Knespel and Holger Brunst. 2023. “Rapidgzip: Parallel Decompression and Seeking in Gzip Files Using Cache Prefetching.” *HPDC 2023*. DOI 10.1145/3588195.3592992 | §§1.2, 2.2, 3、二段復号とキャッシュ。取得版 arXiv:2308.08955 | [DOI](https://doi.org/10.1145/3588195.3592992) · [arXiv](https://arxiv.org/abs/2308.08955) |
| Phil Deutsch. 1996. *DEFLATE Compressed Data Format Specification version 1.3*. RFC 1951. DOI 10.17487/RFC1951 | §§3.1.1, 3.2.3, 3.2.5–3.2.7, 3.3 | [RFC Editor](https://www.rfc-editor.org/rfc/rfc1951.html) |
| PKWARE. 2022-11-01. *APPNOTE.TXT – .ZIP File Format Specification*, 6.3.10 final | §§4.1.5, 4.3.7–4.3.9, 4.3.12, 4.4.5, 4.4.7–4.4.9 | [APPNOTE](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) |
| W3C. *Portable Network Graphics (PNG) Specification (Third Edition)* | §§5.3, 10, 11.2.3。chunk CRC と zlib 内チェックの対象 | [W3C Recommendation](https://www.w3.org/TR/png-3/) |

## 実装

| 実装 | 照合した版 | 原文 |
|---|---|---|
| Ralf Brown, ZipRec | 論文版 0.9 / 1.0、現存リポジトリ HEAD `6efdd1181c2454cb9b48af1aab8f17a709e4ce76`。リポジトリ HEAD と論文版は同一と仮定しない | [固定コミット](https://github.com/ralfbrown/ziprec/tree/6efdd1181c2454cb9b48af1aab8f17a709e4ce76) |
| Arnon Weinberg, zip-repair | `cbe5e70944a089947921e79c57a105298cb8c7e6`。Python ドライバと C 探索核 | [固定コミット](https://github.com/arnon-weinberg/zip-repair/tree/cbe5e70944a089947921e79c57a105298cb8c7e6) · [著者記事 2026-08-11、更新08-23](https://www.research-lab.ca/2026/08/repair-corrupted-zip-files/) |
| Chunklate, HermesProbe | `419faf9d95f0a474e0de8aa5a7f716fa11559490`、README §“IDAT Salvage And Brute Force” と architecture | [固定コミット](https://github.com/on4r4p/Chunklate/tree/419faf9d95f0a474e0de8aa5a7f716fa11559490) |
| Info-ZIP, Zip | 3.0 (2008-07-05)、ミラー `f6cfe48f6bc5bf2d505a0e0eb265ce4cb238db89`、man の `-F/-FF` | [固定版 man](https://github.com/LuaDist/zip/blob/f6cfe48f6bc5bf2d505a0e0eb265ce4cb238db89/man/zip.1) |
| Aaron M. Renn, gzrt | `97b3f9c8c1f61cb1f655595bb1dbdfb293439000`、README | [固定コミット](https://github.com/arenn/gzrt/tree/97b3f9c8c1f61cb1f655595bb1dbdfb293439000) |
| Ashley Scirra, ZipRecoveryTool | `3dde4266cbb1ad50d11cfafd287ecc41b3c1b328`、README | [固定コミット](https://github.com/AshleyScirra/ZipRecoveryTool/tree/3dde4266cbb1ad50d11cfafd287ecc41b3c1b328) |
| Veraqis, veraqis-recover | `3a6bc7f02eb0dc1258d72edd700e5a5bcca65ed5`、README | [固定コミット](https://github.com/yurlith/veraqis-recover/tree/3a6bc7f02eb0dc1258d72edd700e5a5bcca65ed5) |
| tgz-recover | `41563493a79b212c3237e92eb988738ebbe71593`、README | [固定コミット](https://github.com/johnnybgoode/tgz-recover/tree/41563493a79b212c3237e92eb988738ebbe71593) |
| Roelofs, Adler et al., zlib | `a28e8d5acad59823917e4e556a87584a803ac15e`、zlib.h の inflateCopy / inflateSync | [固定版ヘッダ](https://github.com/madler/zlib/blob/a28e8d5acad59823917e4e556a87584a803ac15e/zlib.h) |
| Microsoft, preflate-rs | `4c1c8332eac4dd2b19fbd083907cab080cb017de`、README、原文と圧縮ビットの区別 | [固定コミット](https://github.com/microsoft/preflate-rs/tree/4c1c8332eac4dd2b19fbd083907cab080cb017de) |
| Knespel and Brunst, rapidgzip | 論文実験 0.5.0、調査時点 HEAD `0c895cbe67a44436d785307a6125ef0eb6d2e3e4` | [固定コミット](https://github.com/mxmlnkn/rapidgzip/tree/0c895cbe67a44436d785307a6125ef0eb6d2e3e4) |

## 公開特許

| 公報 | 根拠 | 原文 |
|---|---|---|
| 梁效宁・朱星海・陆宇轩（Xly Salvationdata Technology Inc.） “一种恢复被损坏的zip压缩文件的方法.” CN112667583A 公開 2021-04-16、CN112667583B 公開 2022-11-04 | claim 1 steps S600–SC00、claim 7 | [中国語原文](https://patents.google.com/patent/CN112667583B/zh) · [英訳](https://patents.google.com/patent/CN112667583B/en) |
| US7603390B2. “Methods and systems for recovering data from corrupted archives.” 公開 2009-10-13 | Figs. 3A–3B, 4, 5、claims 1–4。構造照合、部分解凍、再計算 | [公報](https://patents.google.com/patent/US7603390B2/en) |
| US7224840B2. “Method, system, and program for error recovery while decoding compressed data.” 公開 2007-05-29 | abstract、claim 1、reentry point | [公報](https://patents.google.com/patent/US7224840B2/en) |
