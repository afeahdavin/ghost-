# Ghost TTS child - reads text from stdin and speaks it via System.Speech.
# Runs as a separate killable process so a wedged SAPI can never freeze the daemon.
Add-Type -AssemblyName System.Speech
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$text = [Console]::In.ReadToEnd()
if ([string]::IsNullOrWhiteSpace($text)) { exit 0 }
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = 0
$s.Volume = 100
$s.Speak($text.Trim())
