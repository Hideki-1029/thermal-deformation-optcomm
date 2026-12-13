$ErrorActionPreference = 'Stop'
$reviewDir = $PSScriptRoot
$reviewFile = Join-Path $reviewDir 'model3_preview.pptx'
$reviewApp = New-Object -ComObject PowerPoint.Application
$reviewDeck = $null
try {
    $reviewDeck = $reviewApp.Presentations.Open($reviewFile, -1, 0, 0)
    foreach ($localIndex in 1..3) {
        $pageIndex = $localIndex + 4
        $reviewSlide = $reviewDeck.Slides.Item($localIndex)
        $reviewSlide.Export((Join-Path $reviewDir ('model3_page_' + $pageIndex + '.png')), 'PNG', 1600, 900)
        foreach ($reviewShape in $reviewSlide.Shapes) {
            if ($reviewShape.HasTextFrame -and $reviewShape.TextFrame.HasText) {
                $actualHeight = $reviewShape.TextFrame2.TextRange.BoundHeight
                $availableHeight = $reviewShape.Height - $reviewShape.TextFrame2.MarginTop - $reviewShape.TextFrame2.MarginBottom
                if ($actualHeight -gt ($availableHeight + 3)) {
                    'HEIGHT CHECK p.' + $pageIndex + ': ' + $reviewShape.Name + ' (' + [math]::Round($actualHeight,1) + '/' + [math]::Round($availableHeight,1) + ')'
                }
            }
        }
    }
    'Rendered three model slides.'
} finally {
    if ($null -ne $reviewDeck) { $reviewDeck.Close() }
}
