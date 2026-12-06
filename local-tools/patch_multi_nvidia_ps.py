"""Local patch (2026-12-03): build-probe.ps1 / probe-manifest.ps1 accept GU_PROBE_MULTI_NVIDIA
when env GU_LOCAL_MULTI_NVIDIA=1 and an explicit -TargetBus is given."""
import sys
from pathlib import Path

d = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\research\profile")


def patch(name, old, new):
    p = d / name
    s = p.read_text(encoding="utf-8-sig")
    if "GU_PROBE_MULTI_NVIDIA" in s:
        sys.exit(f"already patched: {name}")
    if s.count(old) != 1:
        sys.exit(f"{name}: anchor count {s.count(old)}")
    p.with_suffix(p.suffix + ".bak-premulti").write_bytes(p.read_bytes())
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    out = s.replace(old, new)
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + out.encode("utf-8"))
    print("patched", name)


patch("build-probe.ps1",
      """ } else {$defines+='-DGU_PROBE_AUTO_BUS'}
""",
      """ } else {$defines+='-DGU_PROBE_AUTO_BUS'}
 # Local two-card board: other NVIDIA controllers are ignored by the probe (explicit bus only).
 $multi=($env:GU_LOCAL_MULTI_NVIDIA -eq '1')
 if($multi){if($busMode -ne 'explicit'){throw 'GU_LOCAL_MULTI_NVIDIA needs -TargetBus'};$defines+='-DGU_PROBE_MULTI_NVIDIA'}
""")
patch("build-probe.ps1".replace("build-probe", "build-probe"), "", "") if False else None

p = d / "build-probe.ps1"
s = p.read_text(encoding="utf-8-sig")
old = """  ProbeBusMode=$busMode;TargetBus=$(if($busMode -eq 'explicit'){$TargetBus}else{$null})
"""
if s.count(old) != 1:
    sys.exit("build-probe.ps1 manifest anchor")
s = s.replace(old, """  ProbeBusMode=$busMode;TargetBus=$(if($busMode -eq 'explicit'){$TargetBus}else{$null});MultiNvidia=$multi
""")
raw = p.read_bytes()
p.write_bytes((b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + s.encode("utf-8"))
print("patched build-probe.ps1 manifest")

patch("probe-manifest.ps1",
      """ }else{throw 'Generic probe bus metadata is invalid'}
""",
      """ }else{throw 'Generic probe bus metadata is invalid'}
 if($Manifest.MultiNvidia -eq $true){
  if($Manifest.ProbeBusMode -cne 'explicit'){throw 'GU_PROBE_MULTI_NVIDIA needs an explicit bus'}
  $defines+='-DGU_PROBE_MULTI_NVIDIA'
 }
""")
