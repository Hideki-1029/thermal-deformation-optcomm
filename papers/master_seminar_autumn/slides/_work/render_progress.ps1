$ErrorActionPreference = 'Stop'
$deckPath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../ja_ICSO2026_slides_takamoto.pptx'))
$previewDir = Join-Path $PSScriptRoot 'preview_progress'
[IO.Directory]::CreateDirectory($previewDir) | Out-Null
$app = New-Object -ComObject PowerPoint.Application
$deck = $null
try {
    $deck = $app.Presentations.Open($deckPath, -1, 0, 0)
    foreach ($index in @(23,24,25)) {
        $slide = $deck.Slides.Item($index)
        $slide.Export((Join-Path $previewDir ('slide_' + $index + '.png')), 'PNG', 1920, 1080)
        foreach ($shape in $slide.Shapes) {
            if ($shape.HasTextFrame -eq -1 -and $shape.TextFrame.HasText -eq -1) {
                $boundHeight = $shape.TextFrame2.TextRange.BoundHeight
                if ($boundHeight -gt ($shape.Height + 3)) {
                    Write-Output ('TEXT OVERFLOW slide ' + $index + ' shape ' + $shape.Name + ' height=' + $shape.Height + ' bound=' + $boundHeight)
                }
            }
        }
    }
    Write-Output ('Rendered 3 slides to ' + $previewDir)
} finally {
    if ($null -ne $deck) { $deck.Close() }
    $app.Quit()
    [Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
