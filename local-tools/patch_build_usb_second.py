"""Local patch (2026-12-03) for research/headless/build-usb.ps1:
- a child-only local profile (GU_LOCAL_CHILD_ONLY) builds and verifies the child only, no wrapper;
- env GU_LOCAL_SECOND_CHILD=<child .EFI> + GU_LOCAL_SECOND_BUS=<1..255> pins a second child in the
  wrapper's child contract and builds it with -DGU_LOCAL_SECOND_CHILD -DGU_LOCAL_SECOND_TARGET_BUS=n.
Backup: build-usb.ps1.bak-presecond."""
import sys
from pathlib import Path

p = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\research\headless\build-usb.ps1")
raw = p.read_bytes()
bom = raw.startswith(b"\xef\xbb\xbf")
s = raw.decode("utf-8-sig")
if "GU_LOCAL_SECOND_CHILD" in s:
    sys.exit("already patched")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor count {s.count(old)}: {old[:70]!r}")
    s = s.replace(old, new)


rep("""   $cm.HardwareProfile -ne $hw.Name -or $cm.Defines -notcontains '-DGU_USB_MEDIA'){throw 'Headless USB child contract mismatch'}
""", """   $cm.HardwareProfile -ne $hw.Name -or $cm.Defines -notcontains '-DGU_USB_MEDIA'){throw 'Headless USB child contract mismatch'}
# Local two-card board: a child-only profile (second card, no display) has no wrapper of its own.
if($HardwareProfile -eq 'local' -and $local.ChildOnly){"Child-only profile $($hw.Name): child built ($hash), no wrapper.";return}
# Local two-card board: optional second child pinned into this wrapper.
$second=$env:GU_LOCAL_SECOND_CHILD;$secondDefines=@();$secondContract=@()
if($second){
 if($HardwareProfile -ne 'local'){throw 'GU_LOCAL_SECOND_CHILD is for a local profile build'}
 $secondBus=[int]$env:GU_LOCAL_SECOND_BUS
 if($secondBus -lt 1 -or $secondBus -gt 255){throw 'GU_LOCAL_SECOND_BUS must be 1..255'}
 if(!(Test-Path -LiteralPath $second -PathType Leaf)){throw "Second child not found: $second"}
 $secondHash=Get-GuSha256 $second;$secondBytes=(Get-Item -LiteralPath $second).Length
 $secondDefines=@('-DGU_LOCAL_SECOND_CHILD',"-DGU_LOCAL_SECOND_TARGET_BUS=$($secondBus)U")
 $secondContract=@(('#define GU_UNLOCK2_SHA256 "'+$secondHash+'"'),('#define GU_UNLOCK2_BYTES '+$secondBytes))
}
""")
rep("""('#define GU_UNLOCK_BYTES '+(Get-Item $child).Length)) | Set-Content build/headless/child-contract.h -Encoding ascii""",
    """('#define GU_UNLOCK_BYTES '+(Get-Item $child).Length))+$secondContract | Set-Content build/headless/child-contract.h -Encoding ascii""")
rep("""-DGU_USB_MEDIA @($hw.Defines) -I ../../deps""", """-DGU_USB_MEDIA @($hw.Defines) @secondDefines -I ../../deps""")
rep("""  BuiltUtc=[DateTime]::UtcNow.ToString('o')}
""", """  BuiltUtc=[DateTime]::UtcNow.ToString('o')}
 if($second){$usbManifest.SecondChildSha256=$secondHash;$usbManifest.SecondChildBytes=$secondBytes;$usbManifest.SecondTargetBus=$secondBus}
""")
p.with_name(p.name + ".bak-presecond").write_bytes(raw)
p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + s.encode("utf-8"))
print("patched build-usb.ps1")
