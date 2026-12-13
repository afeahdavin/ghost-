Add-Type -AssemblyName System.Windows.Forms
$wav = "C:\Windows\Media\Alarm01.wav"
$sp = $null
try { $sp = New-Object -ComObject SAPI.SpVoice; $sp.Volume = 100 } catch {}
$msg = "Boss. It is 2 AM. Time to wake up. Wake up, sir."
$end = (Get-Date).AddSeconds(180)
while ((Get-Date) -lt $end) {
    try { (New-Object System.Media.SoundPlayer $wav).PlaySync() } catch {}
    if ($sp) { try { $sp.Speak($msg) | Out-Null } catch {} }
    try { [System.Media.SystemSounds]::Exclamation.Play() } catch {}
}
