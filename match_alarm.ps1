Add-Type -AssemblyName System.Windows.Forms

$message = "Manchester United vs Coventry City`nOld Trafford - Premier League`nKick-off 16:00 local (15:00 GMT)"

for ($i = 0; $i -lt 8; $i++) {
    [console]::beep(1200, 350)
    Start-Sleep -Milliseconds 150
}

try {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
    if ($python) {
        & $python "E:\ghost\ghost_voice.py" "Boss, Manchester United versus Coventry City kicks off in five minutes at Old Trafford. Get in front of the screen." 2>$null
    }
} catch {
}

[System.Windows.Forms.MessageBox]::Show(
    $message,
    "Ghost Match Alarm",
    [System.Windows.Forms.MessageBoxButtons]::OK,
    [System.Windows.Forms.MessageBoxIcon]::Information
) | Out-Null
