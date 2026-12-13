param(
    [int]$IntervalMs = 2000,
    [string]$LogDir = "E:\ghost\diagnostics"
)
$ErrorActionPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$log = Join-Path $LogDir ("freeze-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")

function W([string]$m) {
    Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format "HH:mm:ss.fff"), $m)
}

function Get-Snapshot {
    $cpu = @{}
    $rows = foreach ($p in Get-Process) {
        $cpu[$p.Id] = $p.TotalProcessorTime.TotalSeconds
        [pscustomobject]@{ Name = $p.ProcessName; Id = $p.Id; Responding = $p.Responding; Handle = $p.MainWindowHandle; Title = $p.MainWindowTitle }
    }
    [pscustomobject]@{ Cpu = $cpu; Rows = @($rows) }
}

function Top-Cpu($snap, $prevCpu, [double]$secs) {
    if ($null -eq $prevCpu) { return @() }
    $rows = foreach ($p in $snap.Rows) {
        if ($prevCpu.ContainsKey($p.Id)) {
            $d = $snap.Cpu[$p.Id] - $prevCpu[$p.Id]
            if ($d -gt 0.05) {
                [pscustomobject]@{ Name = $p.Name; Id = $p.Id; Pct = [math]::Round(($d / [math]::Max($secs, 0.1)) * 100, 1) }
            }
        }
    }
    return @($rows | Sort-Object Pct -Descending | Select-Object -First 4)
}

W ("MONITOR START interval={0}ms pid={1}" -f $IntervalMs, $PID)
W ("OS build {0}" -f (Get-CimInstance Win32_OperatingSystem).Version)

$lastTick = Get-Date
$prevSnap = Get-Snapshot
$tick = 0
$hot = 0

while ($true) {
    Start-Sleep -Milliseconds $IntervalMs
    $now = Get-Date
    $gap = ($now - $lastTick).TotalMilliseconds
    $secs = $gap / 1000.0
    $lastTick = $now
    $tick++

    $snap = Get-Snapshot
    $top = Top-Cpu $snap $prevSnap.Cpu $secs

    if ($gap -gt ($IntervalMs * 3)) {
        $dq = (Get-Counter "\PhysicalDisk(_Total)\Current Disk Queue Length").CounterSamples.CookedValue
        W ("STALL gap={0:0}ms procs={1} diskQueue={2}" -f $gap, $snap.Rows.Count, $dq)
        foreach ($t in $top) { W ("  stall-top {0} pid={1} cpu={2}%" -f $t.Name, $t.Id, $t.Pct) }
    }

    foreach ($p in $snap.Rows) {
        if ($p.Handle -ne 0 -and $p.Responding -eq $false) {
            W ("NORESP pid={0} {1} title='{2}'" -f $p.Id, $p.Name, $p.Title)
        }
    }

    $heavy = @($top | Where-Object { $_.Pct -ge 60 })
    if ($heavy.Count -gt 0) {
        $hot++
        if ($hot -eq 3) {
            foreach ($t in $heavy) { W ("HOT {0} pid={1} cpu={2}%" -f $t.Name, $t.Id, $t.Pct) }
            $hot = 0
        }
    } else { $hot = 0 }

    if (($tick % 15) -eq 0) {
        try {
            $bat = @(Get-CimInstance Win32_Battery)[0]
            $pct = [int]$bat.EstimatedChargeRemaining
            $wmi = $null
            try { $wmi = Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus } catch {}
            if ($null -ne $wmi) {
                W ("BAT pct={0}% online={1} charging={2} dischg={3}mW rem={4}mWh" -f `
                    $pct, $wmi.PowerOnline, $wmi.Charging, $wmi.DischargeRate, $wmi.RemainingCapacity)
            } else {
                W ("BAT pct={0}% (root\wmi unavailable)" -f $pct)
            }
            if ($pct -le 10) { W "BAT CRITICAL <=10%" }
        } catch {
            W ("BAT-READ-FAIL {0}" -f $_.Exception.Message)
        }
    }

    if (($tick % 150) -eq 0) { W ("ALIVE tick={0}" -f $tick) }
    $prevSnap = $snap
}
