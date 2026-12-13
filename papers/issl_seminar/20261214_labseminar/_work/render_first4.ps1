$ErrorActionPreference = 'Stop'
$renderDir = $PSScriptRoot
$candidatePath = Join-Path $renderDir 'first4_preview.pptx'
$powerpointApp = New-Object -ComObject PowerPoint.Application
$renderDeck = $null
try {
    $renderDeck = $powerpointApp.Presentations.Open($candidatePath, -1, 0, 0)
    foreach ($renderIndex in 1..4) {
        $renderSlide = $renderDeck.Slides.Item($renderIndex)
        $renderSlide.Export((Join-Path $renderDir ('first4_slide_' + $renderIndex + '.png')), 'PNG', 1600, 900)
        foreach ($renderShape in $renderSlide.Shapes) {
            if ($renderShape.HasTextFrame -and $renderShape.TextFrame.HasText) {
                $textHeight = $renderShape.TextFrame2.TextRange.BoundHeight
                $availableHeight = $renderShape.Height - $renderShape.TextFrame2.MarginTop - $renderShape.TextFrame2.MarginBottom
                if ($textHeight -gt ($availableHeight + 3)) {
                    'HEIGHT CHECK slide ' + $renderIndex + ': ' + $renderShape.Name + ' (' + [math]::Round($textHeight, 1) + ' / ' + [math]::Round($availableHeight, 1) + ')'
                }
            }
        }
    }
    'Rendered 4 full slides.'
} finally {
    if ($null -ne $renderDeck) { $renderDeck.Close() }
}
