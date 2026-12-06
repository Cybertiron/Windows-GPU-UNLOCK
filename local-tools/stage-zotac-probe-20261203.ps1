# Waits for the Kingston stick (G:), archives the FE captures, stages the Zotac (bus 0x04) probe.
$ErrorActionPreference = 'Stop'
$log = 'C:\AI\gpu-unlock\stage-zotac-probe-20261203.log'
for ($i = 0; $i -lt 300 -and -not (Test-Path 'G:\EFI\BOOT\BOOTX64.EFI'); $i++) { Start-Sleep 2 }
if (-not (Test-Path 'G:\EFI\BOOT\BOOTX64.EFI')) { "stick not found" | Tee-Object $log; exit 1 }
Start-Sleep 3
$arch = 'G:\RTX3090-UNLOCK\fe-two-card-20261203'
New-Item -ItemType Directory $arch -Force | Out-Null
$moved = Get-ChildItem 'G:\RTX3090-UNLOCK' -File | Where-Object { $_.Name -match '^(DIAG\d+\.TXT|IMG\d+\.BIN|PROM\.BIN)$' }
$moved | Move-Item -Destination $arch
$src = 'C:\AI\gpu-unlock\zotac-probe-bus04-20261203\BOOTX64.EFI'
Copy-Item $src 'G:\EFI\BOOT\BOOTX64.EFI' -Force
$h = (Get-FileHash 'G:\EFI\BOOT\BOOTX64.EFI').Hash.Substring(0, 12)
$left = @(Get-ChildItem 'G:\RTX3090-UNLOCK' -File -Filter 'DIAG*').Count
"archived $($moved.Count) files to $arch; probe sha $h; DIAG left on root: $left" | Tee-Object $log
