$ErrorActionPreference = 'Stop'
$previewDirectory = $PSScriptRoot
$previewPath = Join-Path $previewDirectory 'merged_model_preview.pptx'
$previewApp = New-Object -ComObject PowerPoint.Application
$previewDeck = $null
try {
    $previewDeck = $previewApp.Presentations.Open($previewPath, -1, 0, 0)
    $previewSlide = $previewDeck.Slides.Item(1)
    $previewSlide.Export((Join-Path $previewDirectory 'merged_model_page6.png'), 'PNG', 1600, 900)
    foreach ($previewShape in $previewSlide.Shapes) {
        if ($previewShape.HasTextFrame -and $previewShape.TextFrame.HasText) {
            $textHeight = $previewShape.TextFrame2.TextRange.BoundHeight
            $usableHeight = $previewShape.Height - $previewShape.TextFrame2.MarginTop - $previewShape.TextFrame2.MarginBottom
            if ($textHeight -gt ($usableHeight + 3)) {
                'HEIGHT CHECK: ' + $previewShape.Name + ' (' + [math]::Round($textHeight,1) + '/' + [math]::Round($usableHeight,1) + ')'
            }
        }
    }
    'Merged model slide rendered.'
} finally {
    if ($null -ne $previewDeck) { $previewDeck.Close() }
}
