# Local two-card build (2026-12-03): Zotac child-only profile -> host tests -> Zotac child,
# then FE profile -> host tests -> FE child + wrapper pinning the Zotac child.
# Profiles/evidence are swapped in research/profile/local from the saved copies:
#   FE:    C:\AI\gpu-unlock\fe-profile-bus0b-20261225\{profile-local.h,local\}
#   Zotac: C:\AI\gpu-unlock\zotac-child-bus0c-20261225\{profile-local.h,local\}
# Builds files only; -Install copies wrapper + both children to U: (old files to U:\RTX3090-UNLOCK\backup).
param([switch]$Install)
$ErrorActionPreference = 'Stop'
$repo = 'C:\AI\gpu-unlock\Windows-GPU-UNLOCK'
$fe = 'C:\AI\gpu-unlock\fe-profile-bus0b-20261225'
$zo = 'C:\AI\gpu-unlock\zotac-child-bus0c-20261225'
$tools = @{ Clang = 'C:\tools\LLVM20\bin\clang.exe'; LldLink = 'C:\tools\LLVM20\bin\lld-link.exe'; Python = 'C:\Python311\python.exe' }
$esp = '8da35b62-1d71-4b36-884b-0c35e765b3d3'
$childRel = 'internal-boot\unlock\build\experimental\entryLatchedSs1Full\internal\automatic\headless-research\usb'
$childName = 'RTX3090-EXPERIMENTAL-entryLatchedSs1Full-INTERNAL-AUTO-HEADLESS-RESEARCH-USB.EFI'
$env:GU_LOCAL_MULTI_NVIDIA = '1'
Remove-Item Env:GU_LOCAL_CHILD_ONLY, Env:GU_LOCAL_SECOND_CHILD, Env:GU_LOCAL_SECOND_BUS -ErrorAction SilentlyContinue

function Use-Profile([string]$from) {
    $local = Join-Path $repo 'research\profile\local'
    if (Test-Path $local) { Remove-Item $local -Recurse -Force }
    robocopy (Join-Path $from 'local') $local /E /NFL /NDL /NJH /NJS | Out-Null
    Copy-Item (Join-Path $from 'profile-local.h') (Join-Path $repo 'internal-boot\unlock\profile-local.h') -Force
    Remove-Item (Join-Path $local 'test-results.json') -ErrorAction SilentlyContinue
}
function Save-Evidence([string]$to) {
    Copy-Item (Join-Path $repo 'research\profile\local\test-results.json') (Join-Path $to 'local\test-results.json') -Force
}
function Test-Profile([string]$label) {
    & (Join-Path $repo 'research\profile\test-profile.ps1') -Assets C:\AI\gpu-unlock\assets -Clang $tools.Clang -Python $tools.Python *>&1 |
        Tee-Object "C:\AI\gpu-unlock\test-profile-$label.log" | Select-String 'exit=|matched' | ForEach-Object Line
    if (-not (Test-Path (Join-Path $repo 'research\profile\local\test-results.json'))) { throw "$label host tests failed" }
}
function Build-Usb([string]$label) {
    & (Join-Path $repo 'research\headless\build-usb.ps1') -WindowsEspGuid $esp -HardwareProfile local @tools *>&1 |
        Tee-Object "C:\AI\gpu-unlock\build-usb-$label.log" | Select-Object -Last 3
}

Push-Location $repo
try {
    "== Zotac (child-only, bus 0x0C)"
    Use-Profile $zo; Test-Profile 'Zotac'; Save-Evidence $zo; Build-Usb 'Zotac'
    Copy-Item (Join-Path $repo "$childRel\*") $zo -Recurse -Force
    $zChild = Join-Path $zo $childName
    $zHash = (Get-FileHash $zChild).Hash.ToLower()
    "Zotac child $zHash"

    "== FE (display card, bus 0x0B) + wrapper pinning the Zotac child"
    Use-Profile $fe; Test-Profile 'FE'; Save-Evidence $fe
    $env:GU_LOCAL_SECOND_CHILD = $zChild; $env:GU_LOCAL_SECOND_BUS = '12'
    Build-Usb 'FE-second'
    Remove-Item Env:GU_LOCAL_SECOND_CHILD, Env:GU_LOCAL_SECOND_BUS
    $wrapper = Join-Path $repo 'internal-boot\boot\build\headless\HEADLESS.EFI'
    $feChild = Join-Path $repo "$childRel\$childName"
    $m = Get-Content (Join-Path $repo 'internal-boot\boot\build\headless\usb-manifest.json') -Raw | ConvertFrom-Json
    if ($m.SecondChildSha256 -ne $zHash) { throw 'wrapper does not pin this Zotac child' }
    "wrapper $($m.EfiSha256)  FE child $($m.ChildSha256)  Zotac child $($m.SecondChildSha256)"
} finally { Pop-Location }

if ($Install) {
    $bk = 'U:\RTX3090-UNLOCK\backup'
    $targets = @(@($wrapper, 'U:\EFI\BOOT\BOOTX64.EFI', 'BOOTX64'),
                 @($feChild, 'U:\EFI\WindowsGPUUnlock\UNLOCK-HEADLESS.EFI', 'UNLOCK-HEADLESS'),
                 @($zChild, 'U:\EFI\WindowsGPUUnlock\UNLOCK-HEADLESS-2.EFI', 'UNLOCK-HEADLESS-2'))
    foreach ($t in $targets) {
        if (Test-Path $t[1]) {
            $h = (Get-FileHash $t[1]).Hash.Substring(0, 12).ToLower()
            $b = Join-Path $bk "$($t[2])-$h.EFI"
            if (-not (Test-Path $b)) { Copy-Item $t[1] $b }
        }
        Copy-Item $t[0] $t[1] -Force
        "{0}  {1}" -f (Get-FileHash $t[1]).Hash.Substring(0, 12), $t[1]
    }
}
