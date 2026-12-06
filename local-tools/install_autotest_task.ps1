# Uzregistruoja "GPU unlock autotest" uzduoti (prisijungus, be Explorer laukimo, su admin
# teisemis) ir isima senaji Startup nuoroda. Paleisti su admin teisemis.
# Isimti: Unregister-ScheduledTask -TaskName 'GPU unlock autotest' -Confirm:$false
$log = Join-Path $PSScriptRoot 'install_autotest_task.log'
Start-Transcript -Path $log -Force | Out-Null
try {
    $user = "$env:USERDOMAIN\$env:USERNAME"
    $act = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
        -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\AI\gpu-unlock\unlock_autotest.ps1"' `
        -WorkingDirectory 'C:\AI\gpu-unlock'
    $trg = New-ScheduledTaskTrigger -AtLogOn -User $user
    $pri = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -StartWhenAvailable
    Register-ScheduledTask -TaskName 'GPU unlock autotest' -Action $act -Trigger $trg -Principal $pri `
        -Settings $set -Description 'Po GPU unlock paleidimo: selektoriai + tensor bench i C:\AI\gpu-unlock\autotest-*.txt' -Force |
        Select-Object TaskName, State
    $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'GPU unlock autotest.lnk'
    if (Test-Path $lnk) { Remove-Item $lnk; "removed startup shortcut" }
    'RESULT OK'
} catch { "RESULT FAIL: $_" }
Stop-Transcript | Out-Null
