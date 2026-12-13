# GHOST Neural Command Center - chromeless launcher.
# Ensures the bridge is running (hidden), then opens the UI as a standalone app window
# (Edge --app mode: no tabs, no address bar). Run via GhostGUI.bat.
$ErrorActionPreference = 'SilentlyContinue'

$Port   = 8788
$Root   = 'E:\ghost'
$Bridge = 'E:\ghost\gui\bridge.py'
$OutLog = 'E:\ghost\gui\bridge.out.log'
$ErrLog = 'E:\ghost\gui\bridge.err.log'
$Url    = "http://127.0.0.1:$Port/"
$PyW    = 'C:\Python314\pythonw.exe'
$Py     = 'C:\Python314\python.exe'
$EdgePaths = @(
    'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    'C:\Program Files\Microsoft\Edge\Application\msedge.exe'
)

function Test-Bridge {
    try {
        $r = Invoke-WebRequest -Uri ($Url + 'api/status') -UseBasicParsing -TimeoutSec 2
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Wait-Bridge {
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 300
        if (Test-Bridge) { return $true }
    }
    return $false
}

if (-not (Test-Bridge)) {
    $exe = if (Test-Path $PyW) { $PyW } else { $Py }
    Start-Process -FilePath $exe -ArgumentList @($Bridge) -WorkingDirectory $Root `
        -WindowStyle Hidden -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog
    if (-not (Wait-Bridge)) {
        # fallback: console python, detached + hidden
        Start-Process -FilePath $Py -ArgumentList @($Bridge) -WorkingDirectory $Root -WindowStyle Hidden
        Wait-Bridge | Out-Null
    }
}

$edge = $EdgePaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($edge) {
    Start-Process -FilePath $edge -ArgumentList @("--app=$Url", '--window-size=1600,940', '--window-position=80,40')
} else {
    # last resort: default browser
    Start-Process $Url
}
