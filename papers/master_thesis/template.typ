// 体裁の参照先は docs/dessertion_of_masters/ の修士論文2編。
// 章番号は目次・本文・相互参照で同じ番号を使う。
#let chapter-figure-numbering(chapter) = n => numbering("1.1", chapter, n)

#let reset-figure-counters() = {
  counter(figure.where(kind: image)).update(0)
  counter(figure.where(kind: table)).update(0)
}

#let thesis(
  title: [],
  author: "",
  student-id: "",
  advisor: "",
  academic-year: "",
  submission-date: "",
  abstract: [],
  keywords: [],
  body,
) = {
  set document(title: title, author: author)
  set page(paper: "a4", margin: (x: 25mm, top: 27mm, bottom: 24mm))
  set text(font: ("Libertinus Serif", "Yu Mincho", "MS Mincho"), lang: "ja", size: 11pt)
  set par(justify: true, first-line-indent: 1em, leading: 0.9em, spacing: 0.9em)
  set heading(numbering: "1.1")
  set math.equation(numbering: "(1)")
  set figure(gap: 6pt)
  set figure.caption(separator: [#h(0.6em)])
  show figure.caption: set text(size: 10pt)
  show figure.caption: set par(justify: false, first-line-indent: 0pt, leading: 0.65em)
  show figure.where(kind: table): set figure.caption(position: top)
  show table: set text(size: 10pt)
  show table: set par(justify: false, first-line-indent: 0pt, leading: 0.65em)

  show heading.where(level: 1): it => {
    if it.numbering != none {
      pagebreak(weak: true)
      block(above: 0pt, below: 19pt, sticky: true)[
        #text(size: 18pt, weight: "bold")[
          第#context counter(heading).display("1")章 #h(0.5em)#it.body
        ]
      ]
    } else {
      block(above: 0pt, below: 16pt, sticky: true)[
        #text(size: 17pt, weight: "bold")[#it.body]
      ]
    }
  }
  show heading.where(level: 2): set text(size: 13pt)
  show heading.where(level: 3): set text(size: 11pt)
  show outline.entry: set text(size: 10pt)
  show outline.entry: set par(first-line-indent: 0pt, leading: 0.65em)

  align(center)[
    #set par(first-line-indent: 0pt, justify: false, leading: 1em)
    #v(19mm)
    #text(size: 13pt)[東京大学大学院 工学系研究科 航空宇宙工学専攻]
    #v(4mm)
    #text(size: 14pt)[#academic-year 年度 修士論文]
    #v(22mm)
    #text(size: 18pt, weight: "bold")[#title]
    #v(26mm)
    #text(size: 13pt)[#student-id #h(1em)#author]
    #v(4mm)
    #text(size: 12pt)[指導教員 #h(0.7em)#advisor]
    #v(15mm)
    #text(size: 12pt)[#submission-date 提出]
  ]

  set page(numbering: "i", number-align: center + bottom)
  counter(page).update(1)
  align(center, heading(numbering: none)[概要])
  abstract
  block[キーワード #h(0.7em)#keywords]

  pagebreak()
  outline(title: [目次], depth: 3, indent: auto)
  pagebreak()
  outline(title: [図目次], target: figure.where(kind: image))
  pagebreak()
  outline(title: [表目次], target: figure.where(kind: table))

  set page(numbering: "1")
  counter(page).update(1)
  body
}
