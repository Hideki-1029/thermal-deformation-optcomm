#import "template.typ": *
#show: research

#align(center)[
  #v(8mm)
  #text(size: 13pt)[Research Design Note / 研究設計・根拠整理]
  #v(8mm)
  #text(size: 21pt, weight: "bold")[STT–CCD星観測による\ 熱ひずみ適応補正]
  #v(5mm)
  #text(size: 12pt)[観測可能性・成立性・モデル更新・光通信PAT評価]
  #v(7mm)
  高本英熙　/　2026年12月10日　/　研究資料 第1版
]
#v(6mm)
#panel[Executive Summary][
  *中心の問い：* 熱構造解析に基づく事前モデルに不一致があるとき、粗捕捉カメラの限定的な星観測で温度–アライメントモデルを更新し、星観測終了後の通信指向でも、事前FFや最終観測値の保持より小さい残差を維持できるか。

  *提案：* STT姿勢とカメラ星像から相対光学アライメントを観測し、温度・温度差に対する有効係数を事前拘束付きで更新する。通信時には温度入力からFeedforward（FF）補正する。CCD–Tx/Rxの差動変動は別の残留項とする。

  *到達点：* ICSOの熱構造解析・固定係数FF・簡略PAT評価、3軸温度差の試行、先行研究調査が存在する。本方式の星検出、短時間係数同定、軌道上運用の成立性は未検証である。差動項が事前FFとの差を消す比較条件は定義し、その境界値は未計算である。

  *位置づけ：* Swarmには星姿勢と温度による係数のバッチ同定がある。新規性の候補は外付け捕捉カメラ、短時間の事前係数更新、観測後FFとPAT評価の組合せであり、新規性は未確定である。
]
#v(3mm)
#figure(include "figures/01_strategy.typ",
  caption: [研究全体の方針マップ（提案・模式図）。構成と観測の成立を確認してから係数更新と通信性能を評価する。各段階は本文の章に対応する。]) <fig-strategy>

#pagebreak()
#heading(numbering: none)[Abstract・資料の読み方]
衛星光通信では初回の相手機光検出前に熱起因の相対アライメント誤差が残り、走査中心がずれる。本資料は、2026年12月4日の草野さんとの議論を起点に、STTと粗捕捉カメラの恒星基準を結び、事前熱LOS予測モデルを軌道上観測へ適応させる研究を設計する。機械基準と光学基準を分けて観測方程式を導き、星検出と角度推定を別々に評価し、温度励起・観測幾何・残留光学誤差の条件を整理する。数値結果を追加するための評価仕様までを対象とし、新規の大規模解析や推定アルゴリズムの実装は行っていない。

#figure(tbl((1fr, 3.4fr),
  [区分], [本資料での意味],
  [既存確認], [リポジトリの本文・解析結果・コードで確認できた事実。軌道上実証とは区別する。],
  [文献確認], [一次資料に記載された方法・結果。装置固有の報告値を今回の機器性能へ転用しない。],
  [考察], [既存資料・文献から本研究への含意を整理したもの。],
  [提案], [本資料でまとめたモデル・手順・評価仕様。実装・検証済みを意味しない。],
  [仮定], [成立条件として暫定的に置くもの。採用構成の確定事項とは分ける。],
  [未検証], [入力不足、未調査、未実施のため結論を留保しているもの。]),
  kind: table, caption: [根拠と進捗の表記。数値を伴わない模式図も解析結果とは区別する。])

「CCD」はMTG記録に従う粗捕捉カメラの呼称であり、採用する素子がCCDかCMOSかは未確定である。「Rx」は第4章の初期捕捉式では粗捕捉CCDを指し、通信受信器はRxファイバと明記する。LOSはLine of Sight、LCTはLaser Communication Terminal、STTはStar Tracker、PATはPointing, Acquisition and Trackingである。

本研究の主軸は、特定の構成における観測と補正の成立性・設計・評価である。構造や配置を横断する熱構造モデルの一般化は関連する別の研究軸とし、本資料の完成条件に含めない。既存資料の要約と新しい研究設計を併記しており、原文の逐語転記ではない。資料対応・閲覧範囲は付録に示す。

#pagebreak()
#heading(numbering: none, outlined: false)[目次]
#contents()
#pagebreak()
#outline(title: [図目次], target: figure.where(kind: image))
#pagebreak()
#outline(title: [表目次], target: figure.where(kind: table))

#include "chapters/01_background.typ"
#include "chapters/02_related_work.typ"
#include "chapters/03_system.typ"
#include "chapters/04_formulation.typ"
#include "chapters/05_stellar_feasibility.typ"
#include "chapters/06_error_budget.typ"
#include "chapters/07_adaptation.typ"
#include "chapters/08_operations.typ"
#include "chapters/09_evaluation.typ"
#include "chapters/10_roadmap.typ"
#include "chapters/appendix_sources.typ"
#pagebreak()
#bibliography("references.bib", title: [参考文献], style: "ieee")
