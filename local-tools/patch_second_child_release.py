"""Local patch (2026-12-03): with GU_LOCAL_SECOND_TARGET_BUS the wrapper's final driver-graph
comparison ignores the second card: every edge on its PCI handle, and every edge of the
agent that owned it BY_DRIVER before release (its own firmware GOP driver, which the second
child disconnects). Everything else stays exact. Backup: full-release.c.bak-presecond."""
import sys
from pathlib import Path

p = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\internal-boot\boot\full-release.c")
s = p.read_text(encoding="utf-8")
if "GU_LOCAL_SECOND_TARGET_BUS" in s:
    sys.exit("already patched")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor count {s.count(old)}: {old[:70]!r}")
    s = s.replace(old, new)


# 1) Remember the second card's PCI handle during the read-only pre-release peek.
rep("""static const UINT32 ColdOffsets[]={""", """#ifdef GU_LOCAL_SECOND_TARGET_BUS
#if GU_LOCAL_SECOND_TARGET_BUS == GU_TARGET_BUS || GU_LOCAL_SECOND_TARGET_BUS < 1 || GU_LOCAL_SECOND_TARGET_BUS > 255
#error GU_LOCAL_SECOND_TARGET_BUS must be another nonzero bus
#endif
static EFI_HANDLE SecondPci;
#endif
static const UINT32 ColdOffsets[]={""")
rep("""    if(io->GetLocation(io,&seg,&bus,&dev,&fun)!=EFI_SUCCESS || seg!=GU_TARGET_SEGMENT || bus!=GU_TARGET_BUS || dev || fun)continue;
    if(io->Pci.Read(io,EfiPciIoWidthUint32,0,16,cfg)!=EFI_SUCCESS)continue;""",
    """    if(io->GetLocation(io,&seg,&bus,&dev,&fun)!=EFI_SUCCESS)continue;
#ifdef GU_LOCAL_SECOND_TARGET_BUS
    if(seg==GU_TARGET_SEGMENT && bus==GU_LOCAL_SECOND_TARGET_BUS && !dev && !fun)SecondPci=handles[i];
#endif
    if(seg!=GU_TARGET_SEGMENT || bus!=GU_TARGET_BUS || dev || fun)continue;
    if(io->Pci.Read(io,EfiPciIoWidthUint32,0,16,cfg)!=EFI_SUCCESS)continue;""")

# 2) Edge filter used by the non-aggregate final comparison.
rep("""static BOOLEAN FullExpected(const GRAPH *g,UINTN stage) {""", """#if defined(GU_LOCAL_SECOND_TARGET_BUS) && !(defined(GU_HEADLESS_RESEARCH) && GU_CONSOLE_AGGREGATE)
static BOOLEAN SecondEdge(const EDGE *e) {
  if(!SecondPci)return FALSE;
  if(e->Handle==SecondPci)return TRUE;
  for(UINTN i=0;i<PreparedGraph->Count;i++) {
    const EDGE *o=&PreparedGraph->Edges[i];
    if(o->Handle==SecondPci && o->Attributes==EFI_OPEN_PROTOCOL_BY_DRIVER && GuGuidEqual(&o->Protocol,&PciGuid) &&
       o->Agent && o->Agent==e->Agent)return TRUE;
  }
  return FALSE;
}
#define GU_SECOND_EDGE(e) SecondEdge(e)
#else
#define GU_SECOND_EDGE(e) FALSE
#endif
static BOOLEAN FullExpected(const GRAPH *g,UINTN stage) {""")
rep("""       e->Attributes==EFI_OPEN_PROTOCOL_EXCLUSIVE && e->Count==1 && GuGuidEqual(&e->Protocol,&PciGuid))own++;
    else if(GU_USB_EDGE(g,e))usb++;
  }""", """       e->Attributes==EFI_OPEN_PROTOCOL_EXCLUSIVE && e->Count==1 && GuGuidEqual(&e->Protocol,&PciGuid))own++;
    else if(GU_USB_EDGE(g,e))usb++;
    else if(GU_SECOND_EDGE(e))usb++;
  }""")
rep("""    if(GU_USB_EDGE(g,e))continue;
    if(Removed(&PreparedPlan,e,2))continue;""", """    if(GU_USB_EDGE(g,e))continue;
    if(GU_SECOND_EDGE(e))continue;
    if(Removed(&PreparedPlan,e,2))continue;""")

p.with_suffix(".c.bak-presecond").write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
p.write_text(s, encoding="utf-8", newline="")
print("patched full-release.c")
