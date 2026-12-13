$ErrorActionPreference = 'Stop'
$reviewDirectory = $PSScriptRoot
$reviewPath = Join-Path $reviewDirectory 'slides5_8_preview.pptx'
$reviewPowerPoint = New-Object -ComObject PowerPoint.Application
$reviewPresentation = $null
try {
    $reviewPresentation = $reviewPowerPoint.Presentations.Open($reviewPath, -1, 0, 0)
    foreach ($localSlideIndex in 1..4) {
        $slideNumber = $localSlideIndex + 4
        $reviewSlide = $reviewPresentation.Slides.Item($localSlideIndex)
        $reviewSlide.Export((Join-Path $reviewDirectory ('slide_' + $slideNumber + '.png')), 'PNG', 1600, 900)
        foreach ($reviewShape in $reviewSlide.Shapes) {
            if ($reviewShape.HasTextFrame -and $reviewShape.TextFrame.HasText) {
                $boundHeight = $reviewShape.TextFrame2.TextRange.BoundHeight
                $usableHeight = $reviewShape.Height - $reviewShape.TextFrame2.MarginTop - $reviewShape.TextFrame2.MarginBottom
                if ($boundHeight -gt ($usableHeight + 3)) {
                    'HEIGHT CHECK slide ' + $slideNumber + ': ' + $reviewShape.Name + ' (' + [math]::Round($boundHeight,1) + ' / ' + [math]::Round($usableHeight,1) + ')'
                }
            }
        }
    }
    'Rendered slides 5–8.'
} finally {
    if ($null -ne $reviewPresentation) { $reviewPresentation.Close() }
}
