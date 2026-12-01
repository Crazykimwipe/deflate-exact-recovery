# ZIP の半径制限付き復元と先行研究

2026-12-01 JST。現行の [論文](../paper/paper.tex)、[距離の定理](../paper/source-radius.tex)、[先行研究調査](prior-art/assessment.md) に対する追補。

## 仕様と隣接研究

| 一次資料 | 本研究への関係 |
| --- | --- |
| PKWARE APPNOTE 6.3.10、§§4.1.5・4.4.5・4.4.7–9 | method 8 は DEFLATE。CRC-32 と圧縮・展開のサイズが別々の欄にある。今回の実験では境界を含むこれらの値を固定する。[ZIP 仕様](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT) |
| Deutsch、RFC 1951、§§2・3.2.3–3.2.7 | Huffman 表はブロックごとに独立する。LZ77 の参照は最大 32,768 バイト遡り、ブロック境界を越え、同じコピーの直前に出力されたバイトも読める。[DEFLATE 仕様](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2.3) |
| Barral ほか、2022、§§5–6・付録 A–B | 実機の SquashFS の zlib 断片を対象とし、展開、Adler-32、128 KiB の上限、inode のサイズ情報で候補を絞る。破損 204 断片のうち、1 ビット探索で候補 1 件が 172、0 件が 29、複数が 3。0 件の 29 断片に二反転の全組合せを試し、複数の展開候補に残る不一致を報告した。少数の圧縮ビット反転の列挙と複数原文の実証には直接の先行がある。[原著 §§5–6](https://arxiv.org/html/2210.00856v1#S5)・[著者実装](https://github.com/enssec/squashfs_bitflip_repair) |
| Brown、2013、§§4–6・8 | 破損区間後の再同期で健全な部分を回収し、履歴を再整列して未知値を言語モデルで補う。元との不一致バイト数を評価している。[原著](https://www.sciencedirect.com/science/article/pii/S1742287613000492) |
| Knespel と Brunst、2023、§§2.2–3 | 健全な gzip の並列展開で、候補ブロックの構文を先に処理し、後から履歴を代入する。ブロック境界の誤検出は前段を展開せずには排除できないと説明する。履歴と構文の処理を分ける考えには先行がある。[原著](https://arxiv.org/html/2308.08955v1) |
| Weinberg、2026 | ZIP CRC と展開サイズを使った局所修復。著者の手順は位置が離れた複数の反転を段階修正する。修復を返す比較器として位置づけられる。[著者の説明](https://www.research-lab.ca/2026/08/repair-corrupted-zip-files/)・[実装](https://github.com/arnon-weinberg/zip-repair/blob/master/zip-repair.c) |
| Boussard ほか、2020、Koopman、2002 | 前者は CRC が直接覆う入力で指定重み以下の誤りを完全列挙し、1 候補なら訂正する。後者が評価する距離は CRC が直接覆うデータと検査語の距離。ZIP における一つの圧縮ビットは展開後に多数のビットへ影響し得る。二編集でトークン境界や参照先が変わる場合は固定の単独シンドロームを合成する根拠が別途必要になる。[Boussard ほかの訂正版](https://espace2.etsmtl.ca/id/eprint/20937/)・[Koopman の著者原稿](https://users.ece.cmu.edu/~koopman/networks/dsn02/dsn02_koopman.pdf) |
| VERAQIS、2026、§ Result 1 | 異なる原文の CRC を一致させ、標準検査を通したという作成者報告。表の ZIP は stored member、gzip は stored block。圧縮距離の評価は示されていない。一般的な「同じ CRC を持つアーカイブは既存ツールを通る」という主張はここにもある。[実験報告](https://veraqis.tech/research/crc32-collisions-that-pass-gzip-t/) |

Barral ほかの本文には gzip という呼び方があるが、実験条件の記述に従って zlib 断片と記す。zlib 形式は Adler-32、gzip メンバーは CRC-32 と展開長の下位 32 ビットを持つ。[RFC 1950 §2.2](https://www.rfc-editor.org/rfc/rfc1950.html#section-2.2)・[RFC 1952 §2.3.1](https://www.rfc-editor.org/rfc/rfc1952.html#section-2.3.1)

## 今回の問いに結びつく結果

- 健全な圧縮列から、同じメタデータを満たす異原文への最短距離を \(d\) とすると、全ての受信列に対する一意復元の保証は \(2k<d\) で成立する。異なる圧縮表現が同じ原文を指す場合をまとめ、異原文への距離を取るのが ZIP への適用。球の交差による半距離の議論は標準的な符号理論に属する。[Guruswami による誤り訂正の講義ノート](https://www.cs.cmu.edu/~venkatg/teaching/codingtheory/notes/notes1.pdf)・[論文の定理](../paper/source-radius.tex)
- ちょうど二反転した受信列のマスクを \(E\)、異原文へ至る健全列との差の台を \(T\) とする。もう一つの候補の受信列からの距離は \(2+|T|-2|E\cap T|\)。一つの異原文候補が曖昧と証明する観測は、\(|T|=1,2,3,4\) の順に \(B-1,2B-3,3,6\) 個。\(|T|>4\) の候補の寄与はゼロ。同じ観測は候補間で重複し得る。距離 1–2 の台の和集合と、そこに接しない距離 3–4 の台に含まれる二点集合を一度ずつ数えれば、既知候補に由来する下界になる。距離 4 以下の異原文候補を網羅した場合は、それが二反転全体での正確な曖昧数になる。[既存の頂点による下界](../paper/source-radius.tex)・[既存の測定コード](../validation/phase_geometry.py)
- 有限標本のファイル等重みの差は、未判定の二値結果を 0 または 1 と置いた最小・最大で囲める。ファイル数を \(m\)、セル内の観測数を \(n\) とすると、そのセルで 1 件が未判定であることによる幅は \(1/(mn)\)。極端な埋め方が観測記録と両立する場合に端点を達成できる。これは観測行に関する識別区間で、ファイル外への標本誤差は別に扱う。二値未知結果の最悪値を用いる考え方は部分識別の標準的な手法に対応する。[Manski, 1990](https://ipcid.org/evaluation/outros_temas/Manski%20-%20Nonparametric%20Bounds.pdf)

今回の独自性の候補は、標準 ZIP method 8 の正確な展開サイズと CRC を固定したときの同一ファイル内の曖昧率の比較、検証できる二原文の証人を用いた未判定の縮小、残る幅を観測単位まで追跡する設計にある。確認した一次資料には同じ条件と評価対象の組合せは見当たらなかった。優先権の判断は保留する。

## 圧縮器を特定できる場合の候補削減

2026-12-02 JST 追補。健全な DEFLATE のビット単位の再生成には複数の先行実装がある。

- **Google Archive Patcher** は更新先の健全なペイロードを展開し、Java `Deflater` の level、strategy、wrap mode を順に試す。`MatchingOutputStream` で圧縮バイトを全照合し、入力と出力の終端も一致した最初の設定を記録する。一致する設定のないエントリは圧縮されたまま扱う。適用側の互換性を固定コーパスの圧縮出力の指紋で検査するため、実装や版を含む適用範囲が明示されている。[設計文書](https://github.com/google/archive-patcher#problem-2-correctness-when-generating-patches)・[固定版の照合コード](https://android.googlesource.com/platform/external/archive-patcher/%2B/081f449d77e1ec07fa6e7902c412f3d310dfcdcd/generator/src/main/java/com/google/archivepatcher/generator/DefaultDeflateCompressionDiviner.java)
- **Microsoft preflate-rs** は健全なストリームをトークン化し、圧縮器の特徴を推定して各トークンを予測する。元ストリームとの差分を別に記録し、原文・推定パラメータ・差分からビット単位で元を再生成する。候補に合わせて差分を新たに作ると、その候補の可逆性は確認できる。事前に指定した圧縮器が差分なしでその候補を出力できることを示すには、実際の圧縮器による照合を使う。[実装の設計説明](https://github.com/microsoft/preflate-rs#how-it-works)・[関連実装の preflate](https://github.com/deus-libri/preflate)
- **Jin ほか（IEEE INFOCOM 2024）** は、Huawei AppGallery の 200 アプリでは APK バイトの平均 24% が Archive Patcher の zlib による完全展開後の同一再圧縮の対象外だったと報告した。DEFLATE として読める範囲と、指定した圧縮器が元ビット列を再生成できる範囲を個別に測る根拠になる。著者の MDiffPatch は復元用メタデータをパッチに載せる。[原著 序論・§§III–V](https://suntong30.github.io/assets/pdf/INFOCOM24_MDiffPatch.pdf)
- **破損データと既知の変換の照合**では、Lewis が既知の JPEG 展開器を逆算し、展開結果と両立するビット列を探すことで画素の改変箇所を検出している。ZIP に近い Barral ほかと Weinberg は CRC または Adler-32、展開と長さで試行修復を検査する。今回読んだ研究に、事前に指定した ZIP method 8 の圧縮器の出力範囲で半径内の CRC 一致原文を絞り、自然ファイルにおける効果を報告した例は確認できなかった。[Lewis 技術報告 第4章](https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-813.pdf#page=44)・[Barral ほか §5](https://arxiv.org/html/2210.00856v1#S5)・[Weinberg の手順](https://www.research-lab.ca/2026/08/repair-corrupted-zip-files/)

圧縮器の集合 \(W\) は実装と版、設定、入力と flush の方式を事前に指定する。長さと CRC の条件を満たす原文 \(x\) は、少なくとも一つの \(w\in W\) について、出力 \(E_w(x)\) のビット長が \(B\) で受信列との距離が \(k\) 以下なら残る。修復マスクにこの検査を掛ける方法でも、全マスクを覆えば同じ原文集合を得る。既知のマスクだけで打ち切ったときは、同じ原文の別表現も未探索の別原文も残り得る。真の圧縮器が集合に含まれる根拠、元の健全列の再生成率、既知の代替候補の残存率、全探索を終えた受信列の曖昧率を個別に示す。既存原稿には CPython の既定 ZIP writer に対して再圧縮しても残る構成例がある。今回の新しい実証対象は、通常の入力コーパスでどれほど候補が減るかと、圧縮器の推定を外したときの影響である。[既存の構成例](../paper/witness.tex)・[zlib の圧縮設定](https://www.zlib.net/manual.html#Advanced)

## 構文エラー位置の解釈

受信列の先頭 \(f\) ビットだけで取り消せない構文エラーが確定すれば、半径内の全修復はその範囲に少なくとも一つ反転を持ち、正確に二反転の候補マスクは高々 \(\binom B2-\binom{B-f}2\) 個になる。これはその受信列ですでに存在する候補の探索範囲を狭める。異なる受信列を比べると、故障位置と真の曖昧性は原文、圧縮構造、反転箇所に共に依存する。たとえば本文の一つの反転を共有する異原文の対に、ブロック型を壊す独立な反転を重ねると、先頭付近で構文エラーが確定しても両原文が半径二に残る。判定済みの行は、エラー位置と、証人を二つ見つけやすいかにも左右される。同じ受信列に対して接頭辞による枝刈りを有効・無効にした比較で評価できるのは探索量や予算内の完了率への効果である。等重みの曖昧率の差は観測された二層の関連と位置づけ、未判定を含む上下界を付ける。[故障位置の補題と反例](../paper/source-radius.tex)・[枝刈りの手順](../paper/algorithms.tex)
