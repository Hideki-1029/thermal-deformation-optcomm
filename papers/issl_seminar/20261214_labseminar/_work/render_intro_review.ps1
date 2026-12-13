$ErrorActionPreference = 'Stop'
$renderDir = $PSScriptRoot
$sourcePath = Join-Path $renderDir 'intro_review.pptx'
$renderApp = New-Object -ComObject PowerPoint.Application
$renderDeck = $null
try {
    $renderDeck = $renderApp.Presentations.Open($sourcePath, -1, 0, 0)
    foreach ($index in 3..6) {
        $page = $index
        $renderSlide = $renderDeck.Slides.Item($index)
        $renderSlide.Export((Join-Path $renderDir ('intro_review_page_' + $page + '.png')), 'PNG', 1600, 900)
        foreach ($shape in $renderSlide.Shapes) {
            if ($shape.HasTextFrame -and $shape.TextFrame.HasText) {
                $actualHeight = $shape.TextFrame2.TextRange.BoundHeight
                $usableHeight = $shape.Height - $shape.TextFrame2.MarginTop - $shape.TextFrame2.MarginBottom
                if ($actualHeight -gt ($usableHeight + 3)) {
                    'HEIGHT CHECK p.' + $page + ': ' + $shape.Name + ' (' + [math]::Round($actualHeight,1) + '/' + [math]::Round($usableHeight,1) + ')'
                }
            }
        }
    }
    'Four pages rendered.'
} finally {
    if ($null -ne $renderDeck) { $renderDeck.Close() }
}
