$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\cleanup_pass2.txt'
$before = (Get-PSDrive C).Free
"START $(Get-Date -Format o)" | Out-File -Encoding utf8 $log
"FreeBeforeGB $([math]::Round($before/1GB,2))" | Out-File -Append -Encoding utf8 $log

# 1) Brave leftover installer caches
try {
    Get-ChildItem 'C:\Users\USER\AppData\Local\BraveSoftware\Brave-Browser\Application' -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { $inst = Join-Path $_.FullName 'Installer'; if (Test-Path $inst) { Remove-Item $inst -Recurse -Force -ErrorAction SilentlyContinue } }
    "OK brave installer caches" | Out-File -Append -Encoding utf8 $log
} catch { "ERR brave: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 2) Google updater crx_cache
try {
    $g = 'C:\Program Files (x86)\Google\GoogleUpdater\crx_cache'
    if (Test-Path $g) { Get-ChildItem $g -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue }
    "OK google crx_cache" | Out-File -Append -Encoding utf8 $log
} catch { "ERR google: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 3) Browser caches (skip in-use files)
try {
    foreach ($c in @('C:\Users\USER\AppData\Local\Microsoft\Edge\User Data\Default\Cache','C:\Users\USER\AppData\Local\BraveSoftware\Brave-Browser\User Data\Default\Cache')) {
        if (Test-Path $c) { Get-ChildItem $c -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue }
    }
    "OK browser caches" | Out-File -Append -Encoding utf8 $log
} catch { "ERR browser: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 4) System Restore / VSS shadow storage report
"--- VSS shadowstorage ---" | Out-File -Append -Encoding utf8 $log
(vssadmin list shadowstorage 2>&1) | Out-File -Append -Encoding utf8 $log

# 5) WinSxS component cleanup (safe, removes superseded components)
"--- DISM StartComponentCleanup begin $(Get-Date -Format o) ---" | Out-File -Append -Encoding utf8 $log
$d = & Dism.exe /Online /Cleanup-Image /StartComponentCleanup /Quiet 2>&1
"--- DISM end $(Get-Date -Format o) exit=$LASTEXITCODE ---" | Out-File -Append -Encoding utf8 $log
$d | Out-File -Append -Encoding utf8 $log

$after = (Get-PSDrive C).Free
"FreeAfterGB $([math]::Round($after/1GB,2))" | Out-File -Append -Encoding utf8 $log
"FreedGB $([math]::Round(($after-$before)/1GB,2))" | Out-File -Append -Encoding utf8 $log
"END $(Get-Date -Format o)" | Out-File -Append -Encoding utf8 $log
