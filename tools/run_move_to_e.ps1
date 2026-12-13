$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\move_result.txt'
$before = (Get-PSDrive C).Free
"START $(Get-Date -Format o)" | Out-File -Encoding utf8 $log
"FreeBeforeGB $([math]::Round($before/1GB,2))" | Out-File -Append -Encoding utf8 $log

function Relocate($src, $dst) {
    if (-not (Test-Path -LiteralPath $src)) { "SKIP missing $src" | Out-File -Append -Encoding utf8 $log; return }
    if (Test-Path -LiteralPath $dst) { "SKIP dst-exists $dst" | Out-File -Append -Encoding utf8 $log; return }
    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
    & robocopy $src $dst /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    $code = $LASTEXITCODE
    if ($code -ge 8) { Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction SilentlyContinue; "FAIL copy $src code=$code" | Out-File -Append -Encoding utf8 $log; return }
    $sc = (Get-ChildItem -LiteralPath $src -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object).Count
    $dc = (Get-ChildItem -LiteralPath $dst -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object).Count
    if ($dc -lt $sc) { Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction SilentlyContinue; "FAIL count $src src=$sc dst=$dc" | Out-File -Append -Encoding utf8 $log; return }
    $leaf = Split-Path $src -Leaf
    $old = Join-Path (Split-Path $src -Parent) ($leaf + '.__old')
    try { Rename-Item -LiteralPath $src -NewName ($leaf + '.__old') -ErrorAction Stop }
    catch { Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction SilentlyContinue; "FAIL rename-locked $src : $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log; return }
    try { New-Item -ItemType Junction -Path $src -Target $dst -ErrorAction Stop | Out-Null }
    catch { Rename-Item -LiteralPath $old -NewName $leaf -ErrorAction SilentlyContinue; Remove-Item -LiteralPath $dst -Recurse -Force -ErrorAction SilentlyContinue; "FAIL junction $src" | Out-File -Append -Encoding utf8 $log; return }
    Remove-Item -LiteralPath $old -Recurse -Force -ErrorAction SilentlyContinue
    "OK $src -> $dst (files=$sc)" | Out-File -Append -Encoding utf8 $log
}

# --- Stage A: app-data relocations (apps not running) ---
Relocate 'C:\Users\USER\AppData\Local\CapCut'          'E:\UserData\CapCut'
Relocate 'C:\Users\USER\AppData\Local\app.concat.editor' 'E:\UserData\app.concat.editor'
Relocate 'C:\Users\USER\.insightface'                   'E:\UserData\.insightface'
Relocate 'C:\Users\USER\AppData\Local\Discord'          'E:\UserData\Discord'
Relocate 'C:\Users\USER\AppData\Local\proton_mail'      'E:\UserData\proton_mail'

# --- Stage A2: media (plain move) ---
New-Item -ItemType Directory -Force -Path 'E:\Media' | Out-Null
if (Test-Path -LiteralPath 'C:\Users\USER\Desktop\YITBE') { & robocopy 'C:\Users\USER\Desktop\YITBE' 'E:\Media\YITBE' /E /MOVE /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null; "MEDIA YITBE code=$LASTEXITCODE" | Out-File -Append -Encoding utf8 $log }
if (Test-Path -LiteralPath 'C:\Users\USER\Movies') { & robocopy 'C:\Users\USER\Movies' 'E:\Media\Movies' /E /MOVE /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null; "MEDIA Movies code=$LASTEXITCODE" | Out-File -Append -Encoding utf8 $log }

# --- Stage B: Ollama (stop, relocate, restart) ---
$ollama = 'C:\Users\USER\AppData\Local\Programs\Ollama'
if (Test-Path -LiteralPath $ollama) {
    Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -like 'ollama*' } | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    Relocate $ollama 'E:\Apps\Ollama'
    $appExe = Join-Path $ollama 'ollama app.exe'
    if (Test-Path -LiteralPath $appExe) { Start-Process -FilePath $appExe -ErrorAction SilentlyContinue; "OLLAMA restart attempted" | Out-File -Append -Encoding utf8 $log }
    else { "OLLAMA restart SKIPPED (exe not found at $appExe)" | Out-File -Append -Encoding utf8 $log }
}

$after = (Get-PSDrive C).Free
"FreeAfterGB $([math]::Round($after/1GB,2))" | Out-File -Append -Encoding utf8 $log
"FreedGB $([math]::Round(($after-$before)/1GB,2))" | Out-File -Append -Encoding utf8 $log
"END $(Get-Date -Format o)" | Out-File -Append -Encoding utf8 $log
