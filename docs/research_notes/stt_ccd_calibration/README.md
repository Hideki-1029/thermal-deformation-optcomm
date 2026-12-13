# STT–CCD星観測による熱ひずみ適応補正

- [コンパイル済み研究資料](main.pdf)
- [メインTypst](main.typ)
- 構成：全32ページ、10章、図10点、表16点、参考文献14件。
- `chapters/`: 10章と資料対応・確認範囲の付録。
- `figures/`: 方針・拡張・構成・誤差・可観測性・適応・運用・依存関係・評価出力のTypst図。
- `template.typ`: 日本語修論・研究発表の体裁を参照した共通設定と図表部品。
- `references.bib`: 一次論文と内部資料の参考文献。
- `verification/`: ソースPDFの抽出・全頁描画、生成PDFの確認と再現スクリプト。

リポジトリルートからコンパイルする（Typst 0.12.0で確認）：

```powershell
typst compile --root . docs/research_notes/stt_ccd_calibration/main.typ docs/research_notes/stt_ccd_calibration/main.pdf
```

フォントは既存日本語修論と同じLibertinus Serif / Yu Mincho / MS Minchoを指定。外部Typstパッケージは不要。

本資料は研究設計・根拠整理の第1版（2026-12-10）。既存結果、文献、考察、提案、仮定、未検証を区別し、新規適応解析の結果を装わない。カメラ・レンズ・フィルタ等の仕様と残留差動誤差の数値予算は未確定。差動項が事前フィードフォワードとの分離を消す比較条件は第6章に定義し、境界値は未計算である。次の課題は仕様の特定、星検出・角度精度の成立範囲、その感度の横軸への候補振幅の追加である。

原資料への対応、閲覧範囲、統合上の判断はPDFの付録に記載する。既存ファイルは変更しない。

確認画像と抽出テキストの再生成（PyMuPDFとPillowを使用）：

```powershell
python -X utf8 docs/research_notes/stt_ccd_calibration/verification/render_review.py --tag release
python -X utf8 docs/research_notes/stt_ccd_calibration/verification/render_review.py --sources
```

確認画像・抽出テキストは`verification/.gitignore`でGit管理対象から除外している。確認記録は[verification/review.md](verification/review.md)を参照。
