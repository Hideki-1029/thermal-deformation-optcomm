#import "../template.typ": *
#block(width: 100%, height: 54mm)[
  #set text(size: 8.5pt)
  #set par(first-line-indent: 0pt, justify: false)
  #place(top + left, dx: 0mm, dy: 15mm)[#rect(width: 39mm, height: 28mm, fill: pale, stroke: 0.6pt + ink,
    inset: 5pt)[バス / 支持基準F\ 温度計・姿勢制御]]
  #place(top + left, dx: 4mm, dy: 3mm)[#rect(width: 24mm, height: 9mm, inset: 3pt, fill: white, stroke: 0.6pt + ink)[STT：So / Sm]]
  #place(top + left, dx: 16mm, dy: 12mm)[#line(end: (0mm, 3mm), stroke: 1.5pt + ink)]
  #place(top + left, dx: 39mm, dy: 32mm)[#line(end: (11mm, 0mm), stroke: 2pt + ink)]
  #place(top + left, dx: 44mm, dy: 35mm)[支持]
  #place(top + left, dx: 50mm, dy: 14mm)[#rect(width: 103mm, height: 31mm, fill: none,
    stroke: 0.7pt + ink, inset: 4pt)[端末支持部：Lm / CPA採用時は公称機構角を含む]]
  #place(top + left, dx: 53mm, dy: 22mm)[#rect(width: 22mm, height: 10mm, inset: 3pt,
    fill: pale, stroke: 0.6pt + ink)[外付けCCD\ 光学基準C]]
  #place(top + left, dx: 64mm, dy: 5mm)[#line(end: (0mm, 17mm), stroke: 0.8pt + rgb("387d83"))]
  #place(top + left, dx: 58mm, dy: 0mm)[星 / 光源]
  #place(top + left, dx: 83mm, dy: 22mm)[#rect(width: 65mm, height: 19mm, inset: 4pt,
    fill: pale, stroke: 0.6pt + ink)[LCT光学系\ 受信 → FPM・分岐 → QD / Rx\ Tx → 送信光学系 → 外向きT]]
  #place(top + left, dx: 116mm, dy: 4mm)[#line(end: (0mm, 18mm), stroke: 0.8pt + rgb("a46b39"))]
  #place(top + left, dx: 105mm, dy: 0mm)[送受信の外部光路]
  #place(top + left, dx: 0mm, dy: 47mm)[太線：機械支持　細線：独立した外部光路（位置・寸法は模式）]
]
#node[機械支持：バス → STT取付面 / LCT支持面 → CCD支持部・端末光学系\ 光学経路：CCDと通信望遠鏡は独立開口を仮置き。FPM・分岐の順序は実機の光路図で確定する。]
#v(5pt)
#flow[星校正時\ CCDが恒星領域を観測\ STTも有効な慣性姿勢を供給][姿勢・機構の変更\ 公称運動学を除去\ 温度履歴を保持][通信時\ CCDは相手機光を捕捉\ 検出後は光学追尾へ]
