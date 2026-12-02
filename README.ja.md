# 壊れたZIPから、どこまで元のデータを取り出せるか

米国の人口表のコピーで512バイトの読み取り不能を再現しました。欠損後の数値セル233個のうち209個では、元と違う整数でも、表の構造とZIPの検査値が一致しました。別の実験では、壊れたソフトウェア配布物からPythonのソースを3,210行、前後の改行まで原文どおりに取り出せました。どこまで証拠として使えるか、ご自身のファイルでも確かめられます。[日本語記事と使い方](erasure/README.ja.md) · [Zenodoの論文とデータ](https://doi.org/10.5281/zenodo.24745596)

## ZIPのサイズを増やさずに、任意の2ビット破損を訂正できるか

**Word文書は、中身が無傷でも、ZIPの目次が2ビット壊れただけで開けなくなることがあります。** 実験では、38,116バイトのDOCXを保存するときに、使われていない22ビットを書き替えました。ファイルサイズはそのままです。その後、目次と終端を示す印を1ビットずつ壊すと、Pythonは文書をZIPとして開けなくなりました。訂正ツールは保護時の文書を全バイト一致で取り戻し、7-ZipとInfo-ZIPの検査にも通りました。[実演記録](validation/representation-demo.json) [DOI 10.5281/zenodo.24725090](https://doi.org/10.5281/zenodo.24725090)

## 手元のZIPで試す

[protected-zip.pyz をダウンロード](https://raw.githubusercontent.com/Crazykimwipe/deflate-exact-recovery/main/downloads/protected-zip.pyz)し、Python 3.10以上で使います。1行目は破損前に実行し、成功したら protected.zip を保存してください。2行目はそのファイルが高々2ビット破損したときの訂正です。出力先には新しい名前を指定します。

~~~sh
python protected-zip.pyz enroll input.zip protected.zip --whole-file
python protected-zip.pyz correct damaged.zip repaired.zip --whole-file
~~~

文書やソフトウェアの配布前に保護処理を施せる場合、受け手はファイルの長さと方式を知っていれば、どの位置の2ビットが反転しても直せます。すでに壊れた普通のZIPについては、別のツールで「検算に通る原文が一つに決まるか」を調べられます。[保護と復元の手順](validation/REPRESENTATION.md)

各エントリのDEFLATE終端で読み飛ばされるビットだけを書き替え、ファイル全体を2ビット訂正符号にできる場合がある。成立したZIPは、中央ディレクトリやCRC欄が壊れても、ZIPを開く前に訂正できる。配布物4件の予備実験と、別に固定した24件中22件で成立した。不成立2件には、そのファイルの末尾ビットをどう選んでも目標に届かないことの証明書がある。この2件も、同じ幅で同じバイトをコピーできる別の参照先を許すと保護できた。[論文PDF](paper/paper.pdf) · [再現手順と全行](validation/REPRESENTATION.md)

標準コーパス13ファイルから、zlibと7-Zipで55個のZIPエントリを作った。健全な55件と、各ZIPから一様に1ビットを壊した55件は、半径1の完全探索ですべて一意だった。一方、33個の元ZIPには、圧縮ペイロードがちょうど2ビットだけ違い、展開サイズとCRC-32が同じ別原文が実在した。それぞれの中間にある受信列では、どちらも正当な1ビット修復になる。この33件の最悪ケース保証半径は厳密に0。別の6件は、あらゆる1ビット破損を一意に直せて、曖昧になる2ビット破損があるため、保証半径は厳密に1だった。[論文PDF](paper/paper.pdf) · [55件ごとの上下界](validation/phase-radius.csv)

Dickensの原文77,324バイトを普通にZIP化した例は、手元でも検証できる。次のコマンドが返す二つの修復位置は127076と222054で、後者が実際の原文に戻る。どちらの展開結果もCRC-32は `158302b5`。同じ受信ZIPを既存のzip-repairに与えた実験では、前者の別原文が出力された。[採点と再現手順](validation/PHASE.md)

~~~sh
python certify.py validation/witnesses/dickens-received.zip --radius 1
~~~

無作為に2ビットを壊した880件を各0.5秒で調べると、一意133件、曖昧94件、未判定653件だった。同じ880件を各5秒で再測定すると、一意206、曖昧175、未判定499。展開長を保った290件中少なくとも175件が曖昧で、構文エラー170件で曖昧になり得るのは最大59件だった。[全測定行](validation/phase-five.jsonl)

さらに同じ880件を調べ、両方の壊れ方がある11ファイルを等重みにすると、展開長保存型の曖昧率が構文エラー型を **2.11〜64.21パーセントポイント**上回った。圧縮列を等重みにした比較と、別のCalgary 14ファイルでの224件の追試では符号が未確定だった。[独立集計と未判定例](validation/matched-audit.json) · [Calgary追試](validation/calgary-matched.json)

曖昧と確定した既存175件とCalgaryの7件すべてで、受信列に届く別原文は健全な圧縮列から最短4ビット離れていた。元のライターで再圧縮すると既存側の別原文320件中273件が落ちたが、PDFの別原文719件中692件は通った。[証明](PROOF.md) · [再圧縮の全実測と証人](validation/writer-witnesses/summary.json)

圧縮323,175バイトの20ブロックPDFでは、ちょうど2ビットの修復でZIPの検査を通る異なる出力を720通り確認した。720件中516件は pdfinfo、qpdf、pdftotext の全検査を診断出力なしで通り、原本以外が515件含まれる。8ページをすべて描画すると、その515件ではすべて診断が出て、原本だけが列挙した候補中で4種類の検査を診断なしで通った。[再検証できる720組](validation/pdf-witnesses.csv)

Python標準のZIPライターで一括圧縮した[3,858バイトのZIP](validation/witnesses/default-swaps.zip)には、ちょうど2ビットの破損で説明できる異なる原文が少なくとも14,399通りある。[反転位置の全リスト](validation/swap-certificate.csv)から各候補をlibdeflateで展開し、元の設定で再圧縮すると対応する修復ZIP全体に一致することを確認した。[検証結果](validation/swap-verification.json)

[論文 PDF](paper/paper.pdf) · [実験コードと全測定行](validation/README.md) · [179バイトの反例 ZIP](validation/witnesses/stock-dynamic-a.zip)

この反例は Python 標準の ZIP ライターで作成でき、普通に展開できて CRC も通る。使用した圧縮器と設定が既知で、破損がちょうど1ビットだったと限定しても、原文が3通りある。ペイロードのビット187、188、189のどれを直すかで、それぞれ異なる514バイトの原文が得られる。3通りとも同じ設定で再圧縮すると対応する修復ZIPに完全一致する。

通常の ZIP に含まれる、暗号化されていない method 8 の1ファイルを対象にする。必要な情報は ZIP 自身が持つエントリ境界、圧縮サイズ、展開サイズ、元の CRC-32 である。破損した位置も、作成したソフトも設定も与えずに実行できる。高々2ビットの破損を仮定したときに原文が一つに決まる場合は、そのバイト列を書き出せる。

## 自分の ZIP で使う

Windows x64 の同梱 DLL は64ビット Python 3.10 以降で動作する。Linux x86-64 用共有ライブラリも同梱した。展開したフォルダで実行する。入力 ZIP は読み取り専用で開き、出力は新しいファイルに作成する。

~~~powershell
python certify.py damaged.zip "path/inside/archive.csv" --seconds 60 --extract recovered.csv
~~~

ZIP 内にファイルが1個ならエントリ名は省略できる。最後に JSON で判定と証人を表示する。各証人は圧縮ペイロード先頭からの0始まりのビット位置で、各バイト内は下位ビットから数える。

| status | 利用できる結果 |
|---|---|
| unique | 全候補が同じ原文になる。--extract で出力できる |
| ambiguous | 異なる原文になる2つの修復マスク。各々を --replay で確認できる |
| none | 指定半径にサイズ・CRC・DEFLATE 終端条件を満たす修復がない |
| incomplete | 予算内で結論に達していない。途中で見つけた証人があれば表示する |

全長・終端・コピー距離のいずれかが成立しない修復は、その矛盾が確定した時点でまとめて除く。局所的に復号が合流する修復には、LZ コピーを通じて2変更が互いに影響する分まで含めて CRC を計算する。この2方式で扱えない組は残りの探索で調べる。すべてを覆い終わったときだけ unique または none が出る。[完全性の説明](PROOF.md)

壊れる前の圧縮列を一つに特定する必要はない。たとえば終端の未使用ビットだけが異なる修復は同じ原文になる。状況から2ビット破損を除外できる場合は --radius 1 も指定できる。既定は --radius 2、--seconds 30、--limit-mib 16。サイズ上限は圧縮・展開サイズの双方に適用され、64 MiB まで指定できる。時間は検索中の協調的な上限で、I/O・起動・結果の確認を含む厳密な壁時計上限が必要な場合は比較ドライバーのように外側から制限する。壊れたディレクトリ、境界の矛盾、暗号化、指定メンバーの重複は入力エラーになる。

## 同梱データで試す

~~~powershell
python certify.py bench/cases/lean-uniform.zip --extract recovered.lean
python certify.py bench/cases/ambiguity.zip
python certify.py bench/cases/ambiguity.zip --replay 2 10 --extract alternative-a.bin
python certify.py bench/cases/ambiguity.zip --replay 2 34 --extract alternative-b.bin
python certify.py bench/cases/none.zip
python certify.py bench/cases/sensor-clean.zip --seconds 0
~~~

2行目の ZIP はアーカイブ全体が174バイト、圧縮ペイロードが74バイトで、受信状態では展開不能である。上の2つのマスクは、それぞれ105バイト、CRC-32 cfec2b9b の異なる内容を与える。--replay は1個の証人を検査するコマンドで、一意性の探索は行わない。通常の解凍ソフトで開ける修復済みの2個も同梱した。[修復 A](examples/ambiguity-a.zip)・[修復 B](examples/ambiguity-b.zip)

## 検証と再ビルド

~~~sh
python check.py --deep
python check_archive.py
python certify.py bench/cases/ambiguity.zip --engine oracle
~~~

oracle は各ビットマスクごとに新しいデコーダで最初から展開する、Python 標準ライブラリだけの独立全列挙器である。brute は C++ での無枝刈り全列挙、fast は既定の索引付き探索である。3方式とも原本・採点ハッシュを受け取る引数はない。C++17 と zlib 開発ヘッダーのある Linux では make -B で再ビルドできる。macOS では下記コマンド、MinGW では make -B zipcert.dll CXX=x86_64-w64-mingw32-g++ を使用する。macOS での実行は今回未測定。

~~~sh
c++ -O3 -std=c++17 -dynamiclib zipcert.cpp -lz -o zipcert.dylib
~~~

Windows の配布 DLL は MinGW-w64 GCC 10.3.0 と Ubuntu jammy の libz-mingw-w64 1.2.11 から作成し、ランタイムを静的にリンクした。Linux は Ubuntu 22.04 x86-64、GCC 11.4、zlib 1.2.11 でビルドした。ビルド済みファイル用の第三者通知は notices にある。

## 評価を再現する

比較は Linux の wait4 を使う。bench/cases は3方式へ同じまま渡した ZIP、bench/originals と manifest.json は採点側の正解である。bench/results.jsonl には1実行につき1行の結果、*.env.json には環境と比較先ハッシュを保存した。ZIP を再生成する必要はない。調査時の zip-repair 固定版を上流の手順でビルドし、次を実行する。

~~~sh
git clone https://github.com/arnon-weinberg/zip-repair.git /tmp/zip-repair-baseline
git -C /tmp/zip-repair-baseline checkout --detach cbe5e70944a089947921e79c57a105298cb8c7e6
cc -O2 -fPIC -shared -o /tmp/zip-repair-baseline/zip-repair.so /tmp/zip-repair-baseline/zip-repair.c -lz
python3 benchmark.py --budget 8 --competitor /tmp/zip-repair-baseline/zip-repair --output /tmp/paired.jsonl
python3 benchmark.py --packers --budget 8 --competitor /tmp/zip-repair-baseline/zip-repair --output /tmp/packers.jsonl
python3 benchmark.py --survey --generate --budget 4 --engines fast --output /tmp/survey.jsonl
python3 benchmark.py --survey --engines fast --budget 20 --retry-incomplete /tmp/survey.jsonl --output /tmp/retry.jsonl
~~~

配布 ZIP の background に、174バイト例の生成原理を再現するスクリプトと、先行研究の書誌・調査時点の評価も収録した。確定した実測は RESULTS.md にある。

比較結果と資源上の限界、数学的な被覆の説明は別ファイルで読める。[比較データと実測](RESULTS.md)・[完全性の説明](PROOF.md)・[比較に使った zip-repair](https://github.com/arnon-weinberg/zip-repair/tree/cbe5e70944a089947921e79c57a105298cb8c7e6)
