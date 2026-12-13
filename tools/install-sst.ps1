$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\audio-install2.log'
Start-Transcript -Path $log -Force | Out-Null
function Say($m) { Write-Host $m }

Say "=== START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Say "Elevated: $admin"

try {
    Enable-ComputerRestore -Drive 'C:\' -ErrorAction Stop
    Checkpoint-Computer -Description 'PreGhostSSTFix' -RestorePointType 'DEVICE_DRIVER_INSTALL' -ErrorAction Stop
    Say "Restore point: created."
} catch { Say "Restore point: skipped -> $($_.Exception.Message)" }

$inf = 'E:\ghost\tools\audio\sst1024\extract2\IntcOED.inf'
Say ""
Say "=== STEP 1: pnputil add IntcOED.inf /install ==="
if (Test-Path -LiteralPath $inf) {
    pnputil /add-driver "$inf" /install 2>&1 | Write-Host
} else {
    Say "Target INF MISSING at $inf"
}
Start-Sleep -Seconds 3
Say "=== STEP 2: scan-devices ==="
pnputil /scan-devices 2>&1 | Write-Host
Start-Sleep -Seconds 10

$id = 'INTELAUDIO\DSP_CTLR_DEV_34C8&VEN_8086&DEV_0222&SUBSYS_384017AA&REV_0030\4&22FEE311&0&0800'
Say ""
Say "=== DSP STATUS ==="
Get-PnpDevice -InstanceId $id -ErrorAction SilentlyContinue | Format-List Status,Class,FriendlyName,Problem,ProblemDescription | Out-String | Write-Host

Say "=== INTELAUDIO TREE ==="
Get-PnpDevice | Where-Object { $_.InstanceId -like 'INTELAUDIO*' } | Select-Object Status,FriendlyName,InstanceId | Format-Table -AutoSize -Wrap | Out-String | Write-Host

Say "=== MEDIA (Realtek/SST) ==="
Get-PnpDevice -Class MEDIA -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'Realtek|SST|Smart Sound|DSP|High Definition' } | Select-Object Status,FriendlyName,InstanceId | Format-Table -AutoSize -Wrap | Out-String | Write-Host

Say "=== AUDIO ENDPOINTS ==="
Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName | Format-Table -AutoSize | Out-String | Write-Host

Say "=== SOUND DEVICES ==="
Get-CimInstance Win32_SoundDevice -ErrorAction SilentlyContinue | Select-Object Name,Status | Format-Table -AutoSize | Out-String | Write-Host

Say "=== END $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
Stop-Transcript | Out-Null
