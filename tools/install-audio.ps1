$ErrorActionPreference = 'Continue'
$log = 'E:\ghost\tools\audio-install.log'
Start-Transcript -Path $log -Force | Out-Null
function Say($m) { Write-Host $m }

Say "=== START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Say "Elevated: $admin"

$exe = 'E:\ghost\tools\audio\wplr060fnt7q0db0.exe'
$innoLog = 'E:\ghost\tools\audio\inno-setup.log'

Say "Running official Lenovo audio installer silently (NORESTART)..."
try {
    $p = Start-Process -FilePath $exe -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',("/LOG=" + $innoLog) -PassThru -Wait
    Say "Installer exit code: $($p.ExitCode)"
} catch {
    Say "Installer launch failed: $($_.Exception.Message)"
}

Start-Sleep -Seconds 8

$id = 'INTELAUDIO\DSP_CTLR_DEV_34C8&VEN_8086&DEV_0222&SUBSYS_384017AA&REV_0030\4&22FEE311&0&0800'
Say ""
Say "=== DSP STATUS ==="
Get-PnpDevice -InstanceId $id -ErrorAction SilentlyContinue | Format-List Status,Class,FriendlyName,Problem,ProblemDescription | Out-String | Write-Host

Say "=== ANY PRESENT ERROR DEVICES (audio-ish) ==="
Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Error' -and ($_.Class -in @('MEDIA','System','AudioEndpoint') -or $_.FriendlyName -match 'audio|sound|DSP|Realtek|SST') } | Select-Object Status,Class,FriendlyName,InstanceId | Format-Table -AutoSize | Out-String | Write-Host

Say "=== AUDIO ENDPOINTS ==="
Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Select-Object Status,FriendlyName | Format-Table -AutoSize | Out-String | Write-Host

Say "=== MEDIA (SST/Realtek) ==="
Get-PnpDevice -Class MEDIA -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'Realtek|SST|Smart Sound|DSP|High Definition' } | Select-Object Status,FriendlyName | Format-Table -AutoSize | Out-String | Write-Host

Say "=== SOUND DEVICES ==="
Get-CimInstance Win32_SoundDevice -ErrorAction SilentlyContinue | Select-Object Name,Status | Format-Table -AutoSize | Out-String | Write-Host

Say "=== END $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
Stop-Transcript | Out-Null
