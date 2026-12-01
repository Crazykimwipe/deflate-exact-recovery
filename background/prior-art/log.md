# 探索記録

2026-12-01追補。二系統で、圧縮列の最小距離・CRCシンドロームの用語と、Brown・ZipRec・Canterburyを起点に引用・公開実装を探索した。両系統がBarralら（2022）に到達した。本文、付録、実装、データ取得条件を照合し、実装を取得して10件で再現した。Wangら、Arnold・Bell、Barralらの題名・著者・巻頁はDOI登録情報と照合した。出版社側の前方引用一覧の全件、非公開実装、元ダンプにおける再実験は調査範囲外。世界初の主張は置かない。詳細は[比較評価](assessment.md)に追記した。

## 0周目

- 論文の用語から “DEFLATE corrupted file recovery”, “CRC syndrome multiple bit correction”, “CRC aided variable length list decoding” を検索。Brown 2011/2013、Boussard 2020、Hedayat–Nosratinia 2005、Malinowski et al. 2007 を起点とした。
- 現存実装から “ZIP DEFLATE corrupt bit repair”, “gzip bit-flip CRC repair”, “DEFLATE meet in the middle repair” を検索。Weinberg、ZipRec、gzrt、Info-ZIP に加え、PNG 側の Chunklate が見つかった。
- 公開公報を “recover damaged ZIP compressed file”, “recovering data from corrupted archives”, “CRC correcting compressed data” で検索。ZIP と Huffman の直接先行、コンテナ復旧、再入ポイント型を確認した。

## 1周目

- Brown 2013 §3 と参考文献を後ろへたどり、Brown 2011、Park et al.、Cohen、Renn を確認。Brown DOI の OpenAlex 被引用9件から、Force Open と pugz の公開原文を取得。pugz と rapidgzip の系統を確認した。
- Weinberg の著者記事をコードと突き合わせ、各反復の候補単位と完全解の早期終了を確認。Git リモートの HEAD で参照した実装版を固定し、zlib の `inflateCopy` と同系列の説明を確認。Chunklate の README と PNG 仕様で CRC が掛かる層を確認した。
- Boussard の機関リポジトリから訂正表付き著者版を取得。線形符号の文献から Canteaut–Chabaud で Stern のリスト照合と syndrome decoding の接続を確認。Hedayat–Nosratinia と Malinowski らから、VLC における CRC と長さの制約を追跡した。
- CN112667583B の中国語・英訳と US7603390B2、US7224840B2 の本文・請求項を照合。CN112667583B の関連公開は CN112667583A、被引用には WinRAR5 系がある。

## 停止理由と取得上の限界

問いの各要素に、検証に必要な規格、先行実装または研究論文の原文が付いた。Brown の参考文献と被引用をたどり、実装では別系統として近い PNG 方式まで確認した。特定の既存方式の不在や公開優先権を証明する調査ではない。

- Park 2008 は Korea University の書誌・抄録まで。Cohen 2007 は出版社の抄録が検索経由で確認できた。ローカル取得は HTTP 403。Stern 1989 は出版社書誌と後続論文の説明まで。
- Jung et al. 2017 は KCI ページ保存済み。KoreaScience の全文はウェブ検索に取得された節まで確認できたが、端末からの PDF/HTML 取得はタイムアウト。
- Roussev–Quates 2013 は著者公開 PDF をウェブで確認。端末からの著者サイトへの接続で証明書検証に失敗したため DFRWS の紹介を保存した。
- `fetch.py` の PDF/HTML 取得を優先。テキスト仕様・Git ソース、証明書ストアの相違で失敗した ENS 文献は固定 URL を curl で取得し、PDF を pdftotext で可読化した。通常のサンドボックスでは DNS が使えず、公開原文の保存とコミット確認のみ承認済みのネットワーク経路を使用した。
- 圧縮・展開長、CRC と反転半径を固定しても一意とならない構成はこの作業で導出。別途、親側の小規模 k=2 実証を判断文書へ加えた。先行発表との一致は未確認。
