// 体裁の基準: papers/master_thesis/template.typ と master_seminar_spring/template.typ。
// 外部パッケージを使わず、図もTypst標準要素で構成する。
#let ink = rgb("25475c")
#let pale = rgb("eff6fa")
#let panel(title, body, fill: pale) = block(width: 100%, inset: 9pt,
  fill: fill, stroke: 0.5pt + rgb("9bb3c0"), radius: 2pt, breakable: false)[
  #set par(first-line-indent: 0pt, justify: false, leading: 0.6em)
  #text(weight: "bold", fill: ink)[#title]
  #v(4pt)
  #body
]
#let purpose(body) = panel[本章の検討目的][#body]
#let closing(done, open) = block(breakable: false)[
  == 現時点の結論と未解決事項
  *現時点の結論：* #done

  *未解決事項：* #open
]
#let node(body, fill: pale) = rect(width: 100%, inset: 7pt, radius: 2pt,
  fill: fill, stroke: 0.5pt + rgb("7b9bad"))[
  #set text(size: 9.2pt)
  #set par(justify: false, first-line-indent: 0pt, leading: 0.5em)
  #align(center)[#body]
]
#let flow(a, b, c) = grid(columns: (1fr, auto, 1fr, auto, 1fr),
  gutter: 5pt, align: horizon + center, node(a), [→], node(b), [→], node(c))
#let tbl(columns, ..cells) = {
  set text(size: 9.1pt)
  set par(justify: false, first-line-indent: 0pt, leading: 0.55em)
  table(columns: columns, align: left + top, inset: 6pt, stroke: 0.4pt + rgb("afbdc4"),
    fill: (x, y) => if y == 0 { pale } else { none }, ..cells)
}
#let contents() = context {
  for el in query(heading).filter(el => el.outlined and el.level <= 2) {
    let counts = counter(heading).at(el.location())
    let prefix = if el.numbering == none { [] } else { numbering(el.numbering, ..counts) }
    block(above: 2pt, below: 2pt,
      inset: (left: if el.level > 1 { 10pt } else { 0pt }))[
      #set text(size: 9.5pt)
      #set text(weight: if el.level == 1 { "bold" } else { "regular" })
      #set par(first-line-indent: 0pt, justify: false, leading: 0.3em, spacing: 0pt)
      #link(el.location(), grid(columns: (auto, 1fr, auto), column-gutter: 5pt,
        prefix, el.body, str(counter(page).at(el.location()).first())))
    ]
    parbreak()
    v(4pt)
  }
}
#let research(body) = {
  set document(title: "STT–CCD星観測による熱ひずみ適応補正", author: "高本英熙")
  set page(paper: "a4", margin: (x: 25mm, top: 25mm, bottom: 23mm),
    numbering: "1", number-align: center + bottom,
    header: align(right)[#text(size: 8pt, fill: gray)[STT–CCD適応補正　研究資料 / 2026-12-10]])
  set text(font: ("Libertinus Serif", "Yu Mincho", "MS Mincho"), size: 10.5pt, lang: "ja")
  set par(justify: true, first-line-indent: 1em, leading: 0.75em, spacing: 0.7em)
  set heading(numbering: "1.1")
  set math.equation(numbering: "(1)")
  set figure(gap: 6pt)
  set figure.caption(separator: [　])
  show figure.caption: set text(size: 9pt)
  show figure.caption: set par(first-line-indent: 0pt, justify: false, leading: 0.55em)
  show figure.where(kind: table): set figure.caption(position: top)
  show heading.where(level: 1): it => {
    pagebreak(weak: true)
    block(above: 0pt, below: 15pt, sticky: true)[
      #text(size: 17pt, weight: "bold")[
        #if it.numbering != none [第#context counter(heading).display("1")章　]
        #it.body
      ]
    ]
  }
  show heading.where(level: 2): set text(size: 12pt)
  show heading.where(level: 3): set text(size: 10.5pt)
  show outline.entry: set par(first-line-indent: 0pt, leading: 0.5em)
  body
}
