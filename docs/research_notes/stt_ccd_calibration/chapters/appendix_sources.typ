#import "../template.typ": *
#set heading(numbering: none)
#heading(numbering: none)[付録A　資料対応と確認範囲]
本資料の記述は既存資料の要約と研究設計であり、原文転記ではない。内部資料は以下のIDと参考文献から追跡する。既存ノートと一次論文を同一の確認段階にせず、一次確認の範囲を記録する。パスはリポジトリルートからの相対位置である。

#figure(tbl((0.5fr, 1.8fr, 2.7fr),
  [ID], [資料], [利用先・確認した内容],
  [S1], [2026-12-04 草野さん提案・CCD補正ロードマップ @mtg], [第1・3・8・10章。会議の提案、構成の未決定、校正後の予測、研究範囲を確認。],
  [S2], [2026-12-07 STT–CCD先行研究と実現可能性（12-08更新）@survey], [第2〜8章。6文献比較、本文確認と未調査の境界、観測モデル候補を確認。],
  [S3], [2026-12-04 熱起因LOS誤差の定式化 @formulation], [第4・6・9章。光学／機械基準、符号、投影、Tx/Rx、コードとの対応を確認。],
  [S4], [2026-12-02 熱LOS予測式（12-08追記含む）@threeaxis], [第7章。3ケースfit、ケース除外、21ケース、内部構造の応答差と励起不足を確認。],
  [S5], [ICSO英文本文 @icso], [第1・2・7・9章。21ケース・固定16係数・14ケースPAT・残差Fourierの限界を本文ソースで確認。],
  [S6], [ICSO日本語発表資料], [第1・7・9章。背景・地上モデルと運用・符号・未計算事項・古い時間値との差をスライド本文で確認。],
  [S7], [2026-08-13 熱モデルと真値のずれ @mismatch], [第1・9章。同一解析系統内での評価と実機差、モデル誤差の導入を確認。],
  [S8], [2026-08-08 適応2層b更新ノート], [第7・9章。静的残差と熱係数の更新を分ける過去検討を確認。],
  [S9], [SUNFACEモデル説明・実装、PAT実装], [第7・9章。発熱ゲート、係数の対象、検出円、点列、成功条件付き時間を確認。]),
  kind: table, caption: [内部資料と本資料の対応。発表資料の速報表現より、本文の条件付き数値と12月の定式化を優先した。])

== 主要な原資料へのリンク
#set par(first-line-indent: 0pt, justify: false)
- #link("../261204_草野さん提案_CCD補正_ロードマップ.md")[S1：提案・MTG記録]
- #link("../261207_STT_CCD星観測による熱ひずみ適応補正_先行研究と実現可能性.md")[S2：先行研究・実現可能性]
- #link("../261204_初期捕捉における熱起因LOS誤差の定式化.md")[S3：熱起因LOS定式化]
- #link("../261202_熱LOS予測式.md")[S4：3軸温度差等の検討]
- #link("../../../papers/icso/main_en.typ")[S5：ICSO本文ソース]
- #link("../../../papers/icso/slides/jp_ICSO2026_slides_takamoto.pptx")[S6：ICSO日本語スライド（全45スライドの本文を抽出確認）]
- #link("../260813_thermal_model_mismatch.md")[S7：モデル不一致の検討]
- #link("../260808_adaptive_two_layer_b_update.md")[S8：二層の残差更新]
- #link("../../../src/pat_acquisition/models/sunface_deltaT_bcase_los/model.py")[S9a：SUNFACE実装]、#link("../../../src/pat_acquisition/pat_acquisition_simulator.py")[S9b：PAT実装]
- #link("../../../results/femap_deformation/comparisons/stt_px_face_pair/coefficients.csv")[S9c：PX配置・3軸温度差係数のCSV]
- 補助資料：#link("../261201_光学系内部の熱ひずみと初期捕捉.md")[12月1日の内部光路・初回検出の整理]、#link("../260815_coarse_acquisition_scan_geometry.md")[粗捕捉スキャン幾何]、#link("../femap_stt_lct_los_definition.md")[Femap LOS定義]。初回検出と精追尾の区分、旧い走査条件との差、構造線傾きと遠方LOSの区別を照合した。

#heading(numbering: none)[付録B　一次資料の閲覧と統合上の判断]
== PDF・HTMLの確認範囲
PDFはページ数を確認し、各対象ページでテキスト抽出を試みた後、ページ全体を描画して上下端まで確認した。埋込み図の抽出をページ全体の確認の代わりには使っていない。Cui・Swarm・Hu・JANUSは全ページを描画確認した。TBIRDは今回根拠にする冒頭2ページを確認し、残るページの詳細性能を新たな主張へ使っていない。ICSOはPDFの転記ではなくTypst本文を利用した。

#figure(tbl((1.1fr, 0.7fr, 1.8fr, 1.9fr),
  [一次資料], [全頁数], [今回確認した範囲], [根拠の用途],
  [Cui 2021 @cui], [11], [PDF全頁。配信表紙1頁＋本文10頁。], [自己・相互校正、幾何、光行差、指標の区別。],
  [Swarm 2017 @swarm], [9], [PDF全頁、特に§2・式(8)〜(10)、Table 3、§3.2。], [温度入力、地上バッチ、期間外適用、平滑化RMS、過補償。],
  [Hu 2022 @hu], [5], [PDF全頁、特に式(4)、§II-C、Table I。], [前日同定・翌日補正、Fourierと温度係数の違い。],
  [JANUS 2021 @janus], [6], [PDF全頁。試験の仮定、壁面温度差、式(8)・(9)。], [温度差モデル、校正状態との差、主要構造回転の境界。],
  [TBIRD 2023 @tbird], [9], [PDF pp. 1–2のみ。], [Body pointing、STT/gyro、quad cellの役割。],
  [Li / Wang / Jiang], [HTML], [出版社HTMLのモデル・校正手順の該当節。2026-12-10再確認。], [入力と推定対象の区別。実機星検出性能には転用しない。]),
  kind: table, caption: [一次資料の確認範囲。抽出テキストは補助として使い、PDFの判断は全ページ画像と照合した。])

PDF原資料は #link("../../literature/On_Orbit_Caliblation_techniques.pdf")[Cui]、#link("../../literature/SWARM_STT.pdf")[Swarm]、#link("../../literature/On-Board_Thermal_Motion_Compensation_Method_for_Pointing_Errors_of_the_Remote_Sensor_Aboard_a_Three-Axis_Stabilized_Geostationary_Satellite.pdf")[Hu]、#link("../../literature/JANUS_Optical_Head_Line_of_Sight_Temperature_dependence_Characterization_and_Validation_by_on_ground_test.pdf")[JANUS]、#link("../../literature/On-orbit results of pointing, acquisition, and tracking for the.pdf")[TBIRD]。描画・抽出の再現手順は同梱のverificationフォルダにある。

== 統合時に採用した判断
- *既存成果の基準：* ICSOの時間値は標準14ケースの現行本文を用い、旧資料の異なる走査条件やケース集合の値は混ぜない。
- *定義の基準：* 符号・光学／機械境界は12月4日ノートを優先する。古い説明中の代表点間距離による構造線傾きと遠方LOSを区別する。
- *進捗の基準：* 3軸温度差は実施済みの試行として記載する。3ケースへのfitやケース除外を、軌道上適応の検証済み結果にしない。
- *先行研究の基準：* Swarmの温度係数同定を明確な先行例とする。バッチ同定と逐次適応を分け、未確認を不存在と解釈しない。
- *構成と仕様：* 会議情報は会議情報として保持する。カメラ完全型番、帯域、機械支持、内部光学熱誤差が未確定の箇所は未検証とする。
- *新しく追加した設計：* 観測式の画素残差符号、事前拘束付き推定、部分更新、運用遷移、共分散、比較手法と評価出力、差動項が事前FFとの分離を消す感度条件を提案として示す。原資料の実施済み成果には含めない。境界値は未計算である。

== 文書の再利用
本資料は既存のMarkdown・論文・解析・MTG記録を変更しない新規資料である。日本語修論テンプレートのA4・明朝・章階層・数式番号・表上キャプションを基準に、既存研究発表の淡青色の矩形と矢印による作図を用いた。図はTypstソースで編集できる。章は目的と結論・未解決事項を持ち、成果の追加時にも根拠を保ったまま置き換えられる。
