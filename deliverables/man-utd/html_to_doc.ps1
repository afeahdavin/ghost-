param(
    [Parameter(Mandatory = $true)][string]$Html,
    [Parameter(Mandatory = $true)][string]$Doc
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Html)) {
    throw "HTML source not found: $Html"
}

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0

try {
    $document = $word.Documents.Open($Html, $false, $true)
    # wdFormatDocument = 0 -> Word 97-2003 binary .doc
    $document.SaveAs2($Doc, 0)
    $document.Close($false)
    Write-Output "Converted: $Doc"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
