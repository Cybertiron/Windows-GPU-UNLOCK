"""Local patch (2026-12-03): with GU_LOCAL_CHILD_RELEASE the headless policy tolerates, while the
child does not yet own the card, exactly one pending firmware driver edge on the card itself
(PciIo BY_DRIVER, controller = the card, count 1, agent not this image). That edge is never part of
the baseline graph, so after the driver release the comparison stays exact. Any other edge on the
card, a second driver edge, or a driver edge after the exclusive claim still fails.
Backup: headless-policy.h.bak-prepending."""
import sys
from pathlib import Path

p = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\internal-boot\unlock\headless-policy.h")
s = p.read_text(encoding="utf-8")
if "GU_LOCAL_CHILD_RELEASE" in s:
    sys.exit("already patched")
old = """  UINTN own=0;
  for(UINTN i=0;i<current.count;i++) {
    const GU_HEADLESS_EDGE *e=&current.edges[i];
    if(GuHeadlessOwn(e)){own++;continue;}
    if(e->handle==Gu.handle)return FALSE; /* No driver/child may remain on GPU. */"""
new = """  UINTN own=0;
#ifdef GU_LOCAL_CHILD_RELEASE
  /* Local two-card board: the second card's own firmware GOP driver (no children) is released
     by this child itself; until then exactly that one edge may remain on the card. */
  UINTN pending=0;EFI_GUID pciIo=EFI_PCI_IO_PROTOCOL_GUID;
  for(UINTN i=0;i<current.count;i++) {
    GU_HEADLESS_EDGE *e=&current.edges[i];
    if(e->handle==Gu.handle && !Gu.owned && e->attributes==EFI_OPEN_PROTOCOL_BY_DRIVER && e->controller==Gu.handle &&
       e->count==1 && e->agent && e->agent!=Gu.image && GuHeadlessGuid(&e->protocol,&pciIo)) {
      pending++;current.edges[i]=current.edges[--current.count];i--;
    }
  }
  if(pending>1)return FALSE;
#endif
  for(UINTN i=0;i<current.count;i++) {
    const GU_HEADLESS_EDGE *e=&current.edges[i];
    if(GuHeadlessOwn(e)){own++;continue;}
    if(e->handle==Gu.handle)return FALSE; /* No driver/child may remain on GPU. */"""
if s.count(old) != 1:
    sys.exit(f"anchor count {s.count(old)}")
p.with_name(p.name + ".bak-prepending").write_text(s, encoding="utf-8", newline="")
p.write_text(s.replace(old, new), encoding="utf-8", newline="")
print("patched headless-policy.h")
