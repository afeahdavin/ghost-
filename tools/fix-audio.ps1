$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\fix-audio.log'
Start-Transcript -Path $log -Force | Out-Null

function Say($m) { Write-Host $m }

Say "=== START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Say "Elevated: $admin"

$dspId = 'INTELAUDIO\DSP_CTLR_DEV_34C8&VEN_8086&DEV_0222&SUBSYS_384017AA&REV_0030\4&22FEE311&0&0800'
$infOed = 'C:\Windows\System32\DriverStore\FileRepository\intcoed.inf_amd64_1333b9a4006e3e93\IntcOED.inf'
$infBus = 'C:\Windows\System32\DriverStore\FileRepository\intcaudiobus.inf_amd64_50b3ecaedf7aa6b8\IntcAudioBus.inf'

try {
    Enable-ComputerRestore -Drive 'C:\' -ErrorAction Stop
    Checkpoint-Computer -Description 'PreGhostAudioFix' -RestorePointType 'DEVICE_DRIVER_INSTALL' -ErrorAction Stop
    Say "Restore point: created."
} catch {
    Say "Restore point: skipped -> $($_.Exception.Message)"
}

Say ""
Say "=== BEFORE (DSP) ==="
Get-PnpDevice -InstanceId $dspId -ErrorAction SilentlyContinue | Format-List Status,Class,FriendlyName,Problem,ProblemDescription | Out-String | Write-Host

Say "=== STEP 1: pnputil /add-driver IntcOED.inf /install ==="
if (Test-Path -LiteralPath $infOed) {
    pnputil /add-driver "$infOed" /install 2>&1 | Write-Host
} else {
    Say "IntcOED.inf NOT FOUND at $infOed"
}
Start-Sleep -Seconds 5

$dev = Get-PnpDevice -InstanceId $dspId -ErrorAction SilentlyContinue
Say "Status after step1: $($dev.Status) / Problem $($dev.Problem)"

if ($dev.Status -ne 'OK') {
    Say ""
    Say "=== STEP 2: re-add audio bus + remove failed node + rescan ==="
    if (Test-Path -LiteralPath $infBus) { pnputil /add-driver "$infBus" /install 2>&1 | Write-Host }
    pnputil /remove-device "$dspId" 2>&1 | Write-Host
    Start-Sleep -Seconds 3
    pnputil /scan-devices 2>&1 | Write-Host
    Start-Sleep -Seconds 8
}

Say ""
Say "=== AFTER (DSP) ==="
$dev2 = Get-PnpDevice -InstanceId $dspId -ErrorAction SilentlyContinue
$dev2 | Format-List Status,Class,FriendlyName,DriverVersion,Problem,ProblemDescription | Out-String | Write-Host

Say "=== AUDIO ENDPOINTS ==="
Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName | Format-Table -AutoSize | Out-String | Write-Host
Say "=== SOUND DEVICES ==="
Get-CimInstance Win32_SoundDevice -ErrorAction SilentlyContinue | Select-Object Name,Status | Format-Table -AutoSize | Out-String | Write-Host
Say "=== MEDIA DEVICES ==="
Get-PnpDevice -Class MEDIA -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName | Format-Table -AutoSize | Out-String | Write-Host

Say "=== END $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
Stop-Transcript | Out-Null
