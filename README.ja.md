# ZIP のチェックサムは何ビットの誤りまで保証できるか

[論文 (PDF)](paper/paper.pdf) · [English](README.md) · [実測](RESULTS.md)

ZIP と gzip は、DEFLATE で圧縮したデータを**展開後**のバイト列の CRC-32 で検査する。CRC-32 についてよく引用される保証は、展開後のバイトに起きた誤りについてのもので、圧縮データ側のビット誤りについてのものではない。このリポジトリでは、圧縮ビットの誤りに対して CRC-32 が実際に何を保証するかを測り、その理由を説明し、検査と修復のツールを提供する。

## 698バイトの ZIP が誤った内容を正しいと報告する

[`examples/undetected/`](examples/undetected/) の `l7xlmss-2287-4554-original.zip` には、TeX Live 収録の Latin Modern パッケージのフォント定義 `l7xlmss.fd`（1,671バイト）が、Python の `zipfile` の既定設定で入っている。圧縮ペイロードのビット 2287 と 4554 を反転すると、出力の45バイトが変わり、すべての `\Declare` が `\.n5lare` になる。それでもサイズと CRC-32 は一致したままになる。Info-ZIP の `unzip -t`、`python -m zipfile -t`、同じストリームを gzip に入れた場合の GNU `gzip -t`、Windows の `tar.exe`（bsdtar 3.8.9）は、どれも警告を出さずにこれを受け入れる（[実行記録](examples/undetected/l7xlmss-2287-4554.tools.txt)）。改変したファイルを元の名前のまま再配布することはライセンス上できないため、反転済みアーカイブは手元で生成する。

~~~sh
python3 examples/undetected/make.py l7xlmss-2287-4554 experiments/dmin/inputs/l7xlmss.fd 2287 4554
sh examples/undetected/check_tools.sh l7xlmss-2287-4554
~~~

## 分かったこと

- **1ビット反転の多くは、デコーダでは検出されない。** 1ビット反転の41〜99%は、ちょうど正しい長さに展開できるストリームになる。その場合、誤りに気づけるのは CRC だけである。それでも、有効な1ビット反転9億9千万件超のうち、CRC をすり抜けたものは0件だった。
- **1KB未満でも3ビットで CRC-32 をすり抜けられる。** CRC が見逃す最小の反転数は、試した3種の自然ファイルでは、圧縮815〜7,415バイトのすべての先頭部分でちょうど3、23.5KB以上では2だった。上の例は580バイトで2ビットに当たった幸運な例である。比較として、CRC-32 は平文側ではハミング距離4を91,607ビットまで保つ（Koopman）。
- **簡単な法則で件数を予測できる。** 1バイトだけを変える反転どうしの組は、原始多項式の性質により、互いに145,212バイト以上離れていないと打ち消し合わない。それ以外の組の CRC はランダムとみなせる。TeX Live の30,871ファイルで、この組を除いて実際に再生できた見逃し2ビット誤りは90,068件、予測は90,796件だった（比0.992）。4KB未満では予測90.1件に対し70件（2.1σ 少ない）だったが、小さいファイル43,106ストリームの追加探索では予測118.1件に対し109件で、小さいファイルで本当に少ないのかはまだ決められない。
- **CRC が一致する修復が正しいとは限らない。** 1〜2ビットの誤りの後、半径2以内で CRC を戻す修復がちょうど1つに決まる確率は、調整パラメータなしで e^(−E₂) に従った。4KB未満ではほぼ1、18KBで0.6、49KBでは0になる。323KBの PDF では、どの破損例にも CRC が一致する誤った修復が701〜805個あった。
- **Adler-32 はずっと弱い。** zlib や PNG の IDAT が使う Adler-32 は、同じストリームで圧縮188バイトから2ビットの誤りを見逃した。ただし PNG では、チャンク CRC が圧縮後のバイトを覆うため、こうした誤りも検出される。

## ツール

~~~sh
python recover.py archive.zip --audit         # 無傷のエントリ: q、E2〜E4 の予測、見逃される2ビット誤りの一覧
python recover.py damaged.zip --extract out/  # 破損エントリ: unique / ambiguous（全候補）/ none / incomplete
~~~

`flipscan`（C++）は、全1ビット反転をビットの役割ごとに分類し、有効な反転それぞれの CRC-32（`--adler` を付けると Adler-32）を求める。214本の検証ストリームのすべての反転で、両チェックサムとも zlib と一致した。100MB の TeX Live データ（圧縮後180Mbit）の全反転を、12スレッドの CPU で44秒で走査できる。

## 以前の成果: 半径2の完全判定器 certify.py

通常の ZIP に含まれる、暗号化されていない method 8 の1ファイルを対象にする。必要な情報は ZIP 自身が持つエントリ境界、圧縮サイズ、展開サイズ、元の CRC-32 である。破損した位置も、作成したソフトも設定も与えずに実行できる。高々2ビットの破損を仮定したときに原文が一つに決まる場合は、そのバイト列を書き出せる。

### 自分の ZIP で使う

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

### 同梱データで試す

~~~powershell
python certify.py bench/cases/lean-uniform.zip --extract recovered.lean
python certify.py bench/cases/ambiguity.zip
python certify.py bench/cases/ambiguity.zip --replay 2 10 --extract alternative-a.bin
python certify.py bench/cases/ambiguity.zip --replay 2 34 --extract alternative-b.bin
python certify.py bench/cases/none.zip
python certify.py bench/cases/sensor-clean.zip --seconds 0
~~~

2行目の ZIP はアーカイブ全体が174バイト、圧縮ペイロードが74バイトで、受信状態では展開不能である。上の2つのマスクは、それぞれ105バイト、CRC-32 cfec2b9b の異なる内容を与える。--replay は1個の証人を検査するコマンドで、一意性の探索は行わない。通常の解凍ソフトで開ける修復済みの2個も同梱した。[修復 A](examples/ambiguity-a.zip)・[修復 B](examples/ambiguity-b.zip)

### 検証と再ビルド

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

### 評価を再現する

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
