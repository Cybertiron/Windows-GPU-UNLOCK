# Nukopijuoja unlock paketa is rakto G: i vidini skaidini U: ir sukuria UEFI boot irasa
# "GPU Unlock" (U:\EFI\BOOT\BOOTX64.EFI) paleidimo tvarkos GALE - Windows lieka pirmas.
# Paleisti su admin teisemis. Ataukti: bcdedit /delete <id> (id - zurnale).
$log = Join-Path $PSScriptRoot 'install_internal_unlock.log'
Start-Transcript -Path $log -Force | Out-Null
try {
    $u = Get-Partition -DriveLetter U
    if ([guid]$u.Guid -ne [guid]'0942502b-7c13-4bfb-a340-1c3fca31bb11') { throw "U: is not the GPUUNLOCK partition ($($u.Guid))" }
    $files = @('EFI\BOOT\BOOTX64.EFI', 'EFI\WindowsGPUUnlock\UNLOCK-HEADLESS.EFI') +
        (Get-ChildItem 'G:\RTX3090-UNLOCK\ASSETS' -File | ForEach-Object { "RTX3090-UNLOCK\ASSETS\$($_.Name)" })
    foreach ($f in $files) {
        $dst = Join-Path 'U:\' $f; New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
        Copy-Item (Join-Path 'G:\' $f) $dst -Force
        $h1 = (Get-FileHash (Join-Path 'G:\' $f)).Hash; $h2 = (Get-FileHash $dst).Hash
        if ($h1 -ne $h2) { throw "hash mismatch: $f" }
        "copied $f $($h2.Substring(0,16))"
    }
    $existing = (bcdedit /enum firmware) -join "`n"
    if ($existing -match 'description\s+GPU Unlock') { throw 'A "GPU Unlock" firmware entry already exists' }
    $out = bcdedit /copy '{bootmgr}' /d 'GPU Unlock'
    if ($LASTEXITCODE -ne 0) { throw "bcdedit /copy failed: $out" }
    $id = [regex]::Match(($out -join ' '), '\{[0-9a-fA-F-]{36}\}').Value
    if (-not $id) { throw "no id in: $out" }
    "entry id: $id"
    bcdedit /set $id device partition=U: | Out-Null; if ($LASTEXITCODE -ne 0) { throw 'set device failed' }
    bcdedit /set $id path '\EFI\BOOT\BOOTX64.EFI' | Out-Null; if ($LASTEXITCODE -ne 0) { throw 'set path failed' }
    bcdedit /set '{fwbootmgr}' displayorder $id /addlast | Out-Null; if ($LASTEXITCODE -ne 0) { throw 'add to displayorder failed' }
    '-- entry:'; bcdedit /enum $id
    '-- firmware order:'; bcdedit /enum '{fwbootmgr}'
    'RESULT OK'
} catch { "RESULT FAIL: $_" }
Stop-Transcript | Out-Null
