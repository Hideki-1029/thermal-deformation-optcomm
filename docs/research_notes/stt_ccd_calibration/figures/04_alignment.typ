#import "../template.typ": *
#block(width: 100%, height: 42mm)[
  #set text(size: 9pt)
  #set par(first-line-indent: 0pt, justify: false)
  #place(top + left, dx: 0mm, dy: 1mm)[公称軸を共通基準へ変換した比較（角度は誇張）]
  #place(top + left, dx: 8mm, dy: 29mm)[#circle(radius: 1.3mm, fill: ink, stroke: none)]
  #place(top + left, dx: 9mm, dy: 30mm)[#line(end: (132mm, 0mm), stroke: (paint: gray, thickness: 0.6pt, dash: "dashed"))]
  #place(top + left, dx: 9mm, dy: 30mm)[#line(end: (130mm, -20mm), stroke: 1pt + ink)]
  #place(top + left, dx: 9mm, dy: 30mm)[#line(end: (130mm, -9mm), stroke: 1pt + rgb("387d83"))]
  #place(top + left, dx: 9mm, dy: 30mm)[#line(end: (130mm, 7mm), stroke: 1pt + rgb("a46b39"))]
  #place(top + left, dx: 143mm, dy: 8mm)[So]
  #place(top + left, dx: 143mm, dy: 19mm)[C]
  #place(top + left, dx: 143mm, dy: 34mm)[T]
  #place(top + left, dx: 61mm, dy: 9mm)[STT–CCDの相対角]
  #place(top + left, dx: 88mm, dy: 25mm)[CCD–Txの差動角]
  #place(top + left, dx: 9mm, dy: 36mm)[灰破線：基準熱状態からの公称方向]
]
#v(6pt)
#flow[STT光学 So\ ↔ STT機械 Sm\ STT内部の変動][Sm ↔ LCT機械 Lm\ バスを介した\ 相対取付回転][Lm ↔ C / T / QD\ 支持部・内部光路の\ 差動変動]
#v(5pt)
#node[角度は共通基準Fで比較し、各外向きLOSに垂直な平面へ投影する。\ 代表点を結ぶ構造線の傾きと、遠方の光軸方向は別の量である。]
