$ErrorActionPreference = 'Continue'
$exe = 'E:\ghost\tools\VirtualBox-7.2.22-175245-Win.exe'
$log = 'E:\ghost\tools\vb_result.txt'
"START $(Get-Date -Format o)" | Out-File -Encoding utf8 $log
try {
    $p = Start-Process -FilePath $exe -ArgumentList '--silent','--logging' -Wait -PassThru
    "EXIT $($p.ExitCode)" | Out-File -Append -Encoding utf8 $log
} catch {
    "ERROR $($_.Exception.Message)" | Out-File -Append -Encoding utf8 $log
}
"VERSION $(& 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe' --version 2>&1)" | Out-File -Append -Encoding utf8 $log
"END $(Get-Date -Format o)" | Out-File -Append -Encoding utf8 $log
