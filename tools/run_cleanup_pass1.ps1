$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\cleanup_result.txt'
$before = (Get-PSDrive C).Free
"START $(Get-Date -Format o)" | Out-File -Encoding utf8 $log
"FreeBeforeGB $([math]::Round($before/1GB,2))" | Out-File -Append -Encoding utf8 $log

# 1) Windows Update download cache
try {
    Stop-Service wuauserv,bits,dosvc -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    Get-ChildItem 'C:\Windows\SoftwareDistribution\Download' -Force -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Start-Service wuauserv -ErrorAction SilentlyContinue
    Start-Service bits -ErrorAction SilentlyContinue
    Start-Service dosvc -ErrorAction SilentlyContinue
    "OK SoftwareDistribution\Download cleared" | Out-File -Append -Encoding utf8 $log
} catch { "ERR WU cache: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 2) Delivery Optimization cache
try {
    Delete-DeliveryOptimizationCache -Force -ErrorAction SilentlyContinue
    "OK DeliveryOptimization cache" | Out-File -Append -Encoding utf8 $log
} catch { "ERR DO: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 3) Windows Temp
try {
    Get-ChildItem 'C:\Windows\Temp' -Force -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    "OK Windows\Temp" | Out-File -Append -Encoding utf8 $log
} catch { "ERR WinTemp: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

# 4) Recycle Bin
try {
    Clear-RecycleBin -DriveLetter C -Force -ErrorAction SilentlyContinue
    "OK Recycle Bin" | Out-File -Append -Encoding utf8 $log
} catch { "ERR Recycle: $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log }

$after = (Get-PSDrive C).Free
"FreeAfterGB $([math]::Round($after/1GB,2))" | Out-File -Append -Encoding utf8 $log
"FreedGB $([math]::Round(($after-$before)/1GB,2))" | Out-File -Append -Encoding utf8 $log
"END $(Get-Date -Format o)" | Out-File -Append -Encoding utf8 $log
