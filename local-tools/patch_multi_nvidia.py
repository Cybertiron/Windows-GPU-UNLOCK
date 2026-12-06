"""Local patch (2026-12-03): two NVIDIA cards on one board.
probe.c: with GU_PROBE_MULTI_NVIDIA and an explicit GU_PROBE_BUS, NVIDIA display controllers on
other buses are ignored (not inventoried, not captured), so the capture is complete for the target.
make-profile.py: with env GU_LOCAL_MULTI_NVIDIA=1 the graph may hold other NVIDIA controllers;
the target is the one at the probe-target bus.
Idempotent: refuses if already applied."""
import sys
from pathlib import Path

repo = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK")


def patch(path, pairs):
    p = repo / path
    s = p.read_text(encoding="utf-8")
    if "GU_PROBE_MULTI_NVIDIA" in s or "GU_LOCAL_MULTI_NVIDIA" in s:
        sys.exit(f"already patched: {path}")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{path}: anchor count {s.count(old)}: {old[:70]!r}")
        s = s.replace(old, new)
    p.with_suffix(p.suffix + ".bak-premulti").write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", path)


patch("internal-boot/boot/probe.c", [
    ("""#error GU_PROBE_GENERIC is a read-only diagnostic build only
#endif""",
     """#error GU_PROBE_GENERIC is a read-only diagnostic build only
#endif
#if defined(GU_PROBE_MULTI_NVIDIA) && defined(GU_PROBE_AUTO_BUS)
#error GU_PROBE_MULTI_NVIDIA needs an explicit GU_PROBE_BUS
#endif"""),
    # inventory pass: skip NVIDIA displays on other buses before counting them
    ("""    if((cls>>24)!=3)continue;
    candidates++;
#ifdef GU_PROBE_GENERIC
    UINTN seg=0,bus=0,dev=0,fun=0;""",
     """    if((cls>>24)!=3)continue;
#ifdef GU_PROBE_MULTI_NVIDIA
    {UINTN s2=0,b2=0,d2=0,f2=0;
     if(!io->GetLocation || io->GetLocation(io,&s2,&b2,&d2,&f2)!=EFI_SUCCESS){inventoryOk=FALSE;continue;}
     if(b2!=GU_PROBE_BUS)continue;}
#endif
    candidates++;
#ifdef GU_PROBE_GENERIC
    UINTN seg=0,bus=0,dev=0,fun=0;"""),
    # capture pass: other NVIDIA displays are not probe targets
    ("""    if(!ProbeTarget(io,id))continue;
    found++;""",
     """    if(!ProbeTarget(io,id))continue;
#ifdef GU_PROBE_MULTI_NVIDIA
    {UINTN s2=0,b2=0,d2=0,f2=0;
     if(io->GetLocation(io,&s2,&b2,&d2,&f2)!=EFI_SUCCESS || b2!=GU_PROBE_BUS)continue;}
#endif
    found++;"""),
])

patch("research/profile/make-profile.py", [
    ("import json\nimport re\n", "import json\nimport os\nimport re\n"),
    ("""    nvidia = [h for h, b in blocks.items() if (c := pci_config(b['raw'])) and c[0] & 0xffff == 0x10de and c[2] >> 24 == 3]
    if len(nvidia) != 1 or pci_config(blocks[nvidia[0]]['raw'])[0] != board:""",
     """    nvidia = [h for h, b in blocks.items() if (c := pci_config(b['raw'])) and c[0] & 0xffff == 0x10de and c[2] >> 24 == 3]
    if os.environ.get('GU_LOCAL_MULTI_NVIDIA') == '1':
        # Local two-card board: keep only the controller at the probe-target bus.
        def _bus(h):
            m = re.search(r'^pci location-status=0x0+ segment=0x[0-9a-f]+ bus=0x([0-9a-f]+) ', blocks[h]['raw'], re.M)
            return int(m.group(1), 16) if m else None
        nvidia = [h for h in nvidia if _bus(h) == target_bus]
    if len(nvidia) != 1 or pci_config(blocks[nvidia[0]]['raw'])[0] != board:"""),
])
