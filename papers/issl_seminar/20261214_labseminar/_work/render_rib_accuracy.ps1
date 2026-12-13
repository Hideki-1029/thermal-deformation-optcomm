$ErrorActionPreference = 'Stop'
$renderDir = $PSScriptRoot
$sourcePath = Join-Path $renderDir 'rib_accuracy.pptx'
$renderApp = New-Object -ComObject PowerPoint.Application
$renderDeck = $null
try {
    $renderDeck = $renderApp.Presentations.Open($sourcePath, -1, 0, 0)
    foreach ($index in @(13)) {
        $page = $index
        $renderSlide = $renderDeck.Slides.Item($index)
        $renderSlide.Export((Join-Path $renderDir ('rib_accuracy_page_' + $page + '.png')), 'PNG', 1600, 900)
        foreach ($shape in $renderSlide.Shapes) {
            if ($shape.HasTextFrame -and $shape.TextFrame.HasText) {
                $actualHeight = $shape.TextFrame2.TextRange.BoundHeight
                $usableHeight = $shape.Height - $shape.TextFrame2.MarginTop - $shape.TextFrame2.MarginBottom
                if ($actualHeight -gt ($usableHeight + 3)) {
                    'HEIGHT CHECK p.' + $page + ': ' + $shape.Id + ' (' + [math]::Round($actualHeight,1) + '/' + [math]::Round($usableHeight,1) + ')'
                }
            }
        }
    }
    'Page 13 rendered.'
} finally {
    if ($null -ne $renderDeck) { $renderDeck.Close() }
}

