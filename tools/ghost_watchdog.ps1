# Ghost Voice Watchdog (v1)
# Presence-only supervisor: restarts the voice daemon if it is DEAD.
# Never kills a live daemon. Every action is logged to E:\ghost\watchdog.log.

$ErrorActionPreference = 'SilentlyContinue'
$root   = 'E:\ghost'
$log    = Join-Path $root 'watchdog.log'
$daemon = Join-Path $root 'GhostVoice.bat'

function WLog([string]$m) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
    Add-Content -LiteralPath $log -Value $line -Encoding UTF8
}

# Is a voice.py daemon already running?
$alive = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'voice\.py' }
if ($alive) { return }

# Daemon is not running: bring it back.
WLog "Daemon not running. Launching GhostVoice.bat..."
try {
    Start-Process -FilePath $daemon -WindowStyle Minimized -ErrorAction Stop
} catch {
    WLog ("Launch error: " + $_.Exception.Message)
    return
}

Start-Sleep -Seconds 3
$now = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'voice\.py' }
if ($now) {
    WLog ("Restart OK. PID(s): " + (($now | ForEach-Object { $_.ProcessId }) -join ','))
} else {
    WLog "Restart FAILED - no voice.py process after launch."
}
