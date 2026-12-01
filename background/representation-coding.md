# 同じサイズの DEFLATE 表現を使う二反転訂正

2026-12-02 JST。既存 ZIP の復元とは別に、書き込み時に同じ原文と同じ圧縮サイズを持つ表現を選び、圧縮ビット上に訂正制約を課す場合の調査。

## 近い先行研究

| 一次資料 | 得られている結果と今回の範囲 |
| --- | --- |
| Atallah と Lonardi、SAC 2003 | LZ77 の最長一致を指す複数のポインタから選び、同じ原文を出力する圧縮表現に認証情報を持たせる。`gzipS` を使った Calgary の実験もあり、通常 gzip に対する圧縮サイズ増加は平均 1～2% 程度。等価な LZ ポインタを選ぶ発想と圧縮形式の互換性には直接の先行がある。[著者原稿 §§2・5、表2](https://www.cerias.purdue.edu/assets/pdf/bibtex_archive/2003-14.pdf#page=2)・[DOI](https://doi.org/10.1145/952532.952591) |
| Lonardi、Szpankowski、Ward、IEEE TIT 2007 | LZS’77 は同じ最長一致を出す \(M\) 種のポインタから \(\lfloor\log_2 M\rfloor\) ビットを持たせる。LZRS’77 は後続の圧縮ブロックに対する Reed–Solomon の検査記号を直前ブロックのポインタに埋め込む。§II-B では互換性を維持する場合は先頭ブロックを保護せず、先頭も保護する場合は検査記号をファイル先頭に置く。§II-C の `gzipS`（gzip 1.2.4 の改変）は通常 gzip で展開でき、試験した Calgary では圧縮サイズが平均 1～2% 増えた。別に Python の LZRS’77 試作で訂正を測っている。[著者原稿 §§II-A–C](https://escholarship.org/content/qt63g98585/qt63g98585.pdf)・[DOI](https://doi.org/10.1109/TIT.2007.894689) |
| Korošec と Tomažič、2008、Wang、Peng、Tang、IEEE Access 2019 | 前者は LZRS’77 のブロックごとの検査量を適応させる。後者は LZSS の等価ポインタを利用した Reed–Solomon 保護を実装し、先頭パケット用の検査記号を別に保存する。圧縮時の等価表現で誤り訂正情報を持たせる発想は確立している。[Korošec と Tomažič](https://arxiv.org/abs/0804.2950)・[Wang ほか §§II–III](https://doi.org/10.1109/ACCESS.2019.2891764) |
| Kuznetsov と Tsybakov、1974、Heegard、1983 | 欠陥セルの位置と値を符号化側が知り、その制約を満たす符号語を選ぶ。Heegard の分割線形ブロック符号は既知の固定値の制約と、読み出し時の未知の加法誤りの訂正を併せて扱う。書込み側だけが許される変更を知る状況での符号化には直接の先行がある。[Kuznetsov と Tsybakov](https://www.mathnet.ru/eng/ppi1029)・[Heegard](https://doi.org/10.1109/TIT.1983.1056763) |
| Fridrich、Goljan、Lisoněk、Soukal、IEEE TSP 2005 | *Writing on Wet Paper* は変更可能な座標を送り手だけが知るとき、許された座標の列を抜き出した行列で目標シンドロームへの線形方程式を解く。変更箇所を受け手に送る必要がない。等価な DEFLATE トークンの切替えでは、1座標の列を複数ビットからなる差分ベクトルのシンドロームに置き換える。方程式を解く原理は同じで、DEFLATE 全体の合法性と物理反転の訂正は別に証明する。[著者原稿 §§II–III](https://ws2.binghamton.edu/fridrich/Research/WPC_TransactionsJournal1.pdf)・[DOI](https://doi.org/10.1109/TSP.2005.855393) |
| Bose と Ray-Chaudhuri、1960、Peterson、1960、Massey、1965 | 原始二元 BCH の構成、誤り位置をシンドロームから求める方法、その後の逐次復号。下記の二反転の式は二元 BCH の特殊化。[Bose と Ray-Chaudhuri](https://doi.org/10.1016/S0019-9958(60)90287-4)・[Peterson](https://doi.org/10.1109/TIT.1960.1057586)・[Massey 著者原稿](https://www.isiweb.ee.ethz.ch/archive/massey_pub/pdf/BI407.pdf) |

## ZIP method 8 で成り立つ条件

- 基準ペイロードを \(s\)、原文を変えない独立な局所切替えを \(v_j\) とする。切替えの各選択で同じ物理幅のビットを消費し、同じバイトを出力し、次の復号状態を保つことを示せば、独立な箇所の任意の組合せが合法になる。LZ77 の重なりコピーは出力を順に比較する。DEFLATE の stored block をバイト境界にそろえるためのビットは RFC が読み飛ばすと定めている。[RFC 1951 §§3.2.3–3.2.5](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2.3)
- 線形な BCH シンドロームを \(H\) とすると、元の圧縮サイズのまま目標 \(h\) にできる必要十分条件は、この切替え族の範囲で \(h+H(s)\in\operatorname{span}\{H(v_j)\}\) となること。列が \(H\) の像を張れば全到達可能シンドロームを実現できる。特定の目標はそれより低い階数でも実現し得る。解が見つからなかった場合、採用した切替え族の外も含めた不可能性は未証明。
- ペイロード長 \(B\le 2^m-1\) に対して、原始元 \(\alpha\) を使い、位置 \(i\) の列を \((\alpha^i,\alpha^{3i})\) とする。使わない座標はゼロに固定する。基準シンドロームを引いた受信シンドロームを \((S_1,S_3)\) とする。\(S_1=0\) なら、重み2以下では誤りなし。\(S_1\ne 0\) なら、誤り位置の元は二次式 \(T^2+S_1T+(S_3+S_1^3)/S_1\) の非ゼロ根である。1反転の場合はもう一方の根が0になり、2反転の場合は使用座標に対応する異なる二根になる。式は \(S_1=x+y\)、\(S_3=x^3+y^3=(x+y)^3+xy(x+y)\) から従う。この計算は圧縮列の構文を読まずにできる。\(m=3,4,5,7\) の有限体で全重み0・1・2の誤りを別実装で走査し、それぞれ29、121、497、8,129個の異なるシンドロームと位置の復元を確認した。
- 訂正保証は対象が既知の符号または既知の剰余類で書かれており、変更がペイロード内の高々2ビットに収まる条件で成立する。ZIP の既存サイズと CRC は訂正後の確認に使える。未保護の既存 ZIP も同じ剰余類に偶然入るため、ZIP 形式だけから保護モードを識別する保証は生じない。

独自性を検討できる範囲は、既存の ZIP method 8 エントリのビット幅・圧縮サイズ・原文を厳密に保存する切替え族を実際に生成し、既知の一つの二元 BCH 剰余類にペイロード全体を置いて、展開前に先頭を含む任意の二つの物理ビットを訂正すること。入力ごとの到達性と失敗も測る。確認した資料から、この条件をすべて満たす先行実証は特定できなかった。LZ の表現選択、訂正情報の埋込み、シンドローム指定の線形代数、BCH の二反転訂正にはそれぞれ一次文献がある。

## 既存の終端ビットだけを使う ZIP 全体の保護

RFC 1951 §3.2.3 では `BFINAL` が最終ブロックを示し、圧縮ブロックの展開は EOB で終わる。zlib 1.3.1 の `inflate` は最終ブロックの後で `BYTEBITS()` を呼び、そのバイトの 0～7 ビットを値の検査なしで捨てる。同じ未使用ビット数は `Z_BLOCK` で最終ブロックを終えたときの `data_type` で取得できる。これは RFC が §3.2.4 で明示する stored block の**先頭の**整列ビットとは別の位置であり、最後の圧縮バイトを越える追加領域は必要ない。[RFC 1951 §§3.2.3–3.2.4](https://www.rfc-editor.org/rfc/rfc1951.html#section-3.2.3)・[zlib 1.3.1 のソース](https://raw.githubusercontent.com/madler/zlib/v1.3.1/inflate.c)・[zlib の `inflate` 文書](https://www.zlib.net/manual.html#Basic)

| 一次資料 | 今回の対象との関係 |
| --- | --- |
| Jung-hoon Kim、JKIISC 2022 | DEFLATE が無視する整列ビットを情報の保持に使い、通常の ZIP ツールで展開できることを示した。対象は挿入したゼロ長 stored block の整列ビット。DEFLATE の未使用ビットを用いる発想には直接の先行がある。この報告の目的は情報の隠蔽の分析で、元から存在する末尾ビットで ZIP 全体を訂正する構成は示されていない。[原著誌の抄録と書誌](https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART002888736) |
| Vuksan、Pericin、Karney、Black Hat Europe 2010、You ほか、USENIX Security 2025 | 前者は ZIP のディレクトリ構造の解釈差を使った隠蔽を、後者は 50 の ZIP パーサー間の解釈差を測った。両者は通常展開に必要な意味を保ったまま訂正用の制約を掛ける今回の方式とは、使う自由度と評価対象が異なる。[講演の一次資料一覧](https://www.blackhat.com/html/bh-eu-10/bh-eu-10-archives.html)・[査読論文の公式ページ](https://www.usenix.org/conference/usenixsecurity25/presentation/you) |
| RAR 5.0 復旧レコードと Parchive PAR 2.0 | RAR はオプションのサービスレコードに Reed–Solomon の復旧情報を追加する。PAR 2.0 は保護する任意のファイルのバイト列から Reed–Solomon の復旧スライスを作り、専用の PAR ファイルに格納する。ZIP 全体をパースに先立って保護する運用は PAR 2.0 でも可能。今回の方式はバイト数を増やさず、同じファイルの既存ビット内だけで小さい置換誤りの訂正を行う。[RARLAB 仕様](https://www.rarlab.com/technote.htm)・[WinRAR の復旧説明](https://www.win-rar.com/recovery-record.html?L=0)・[PAR 2.0 仕様](https://parchive.sourceforge.net/docs/specifications/parity-volume-spec/article-spec.html) |
| Frugal ECC、SC 2015、Stealth ECC、DATE 2022 | Frugal ECC は固定長のメモリブロックを圧縮して空きを作り、そこに検査情報を格納する。Stealth ECC は幅の狭いメモリ値で本来ゼロの上位ビットを検査ビットに使う。出力の意味を保存する空きに ECC を載せる設計は他分野に先行がある。[Frugal ECC 著者原稿](https://lph.ece.utexas.edu/merez/uploads/MattanErez/sc15_frugal.pdf)・[Stealth ECC 著者公開ページ](https://csarch.korea.ac.kr/publication/dram_ecc_date22/) |

今回の狭い主張は、健全な ZIP の既存 method-8 エントリから末尾未使用ビットだけを集め、変えてよい位置をその集合に限定したまま、ローカルヘッダ、中央ディレクトリ、終端レコードも含めた全物理ビットを既知の二元 BCH 剰余類に置く点にある。到達できた場合は破損後の ZIP 構文やエントリ境界を読む前に、同じ長さで高々二反転した書込み後のファイルを訂正できる。到達性は実際にある末尾座標に依存し、末尾座標を全部列挙して得た双対証人はその集合だけで目標に届かないことを証明する。今回調べた資料では同じ組合せの実証を特定できなかった。[実験計画](../validation/REPRESENTATION-PLAN.md)

ここで保存するのは展開内容、ZIP 内の既存メタデータ、および総バイト数である。再書込みしたファイルの同一性をバイト単位で求める外部ハッシュや署名には別の扱いが必要になる。例えば APK Signature Scheme v2 は ZIP エントリを含む先頭領域の圧縮バイト自体をダイジェストに含める。[Android の署名仕様](https://source.android.com/docs/security/features/apksigning/v2#integrity-protected-contents)
