"""Local patch (2026-12-03): with GU_LOCAL_CHILD_RELEASE (set only by a child-only local profile,
for a second card whose own firmware GOP driver holds PciIo BY_DRIVER with no children), the
automatic child uses the existing single-driver release path that the manual build has:
GuFindReleaseOwner -> recheck -> DisconnectController -> exclusive claim -> full revalidation.
Backup: app.c.bak-prechildrelease."""
import sys
from pathlib import Path

p = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\internal-boot\unlock\app.c")
s = p.read_text(encoding="utf-8")
if "GU_LOCAL_CHILD_RELEASE" in s:
    sys.exit("already patched")


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"anchor count {s.count(old)}: {old[:70]!r}")
    s = s.replace(old, new)


rep("""  if(!Gu.owned || !Gu.prom_verified || PendingOwner.agent)return EFI_ACCESS_DENIED;
  if(!Table->ConIn || !Table->ConIn->Reset""", """#ifdef GU_LOCAL_CHILD_RELEASE
  /* Either already exclusive, or exactly one pending firmware driver to release. */
  if(Gu.owned==(PendingOwner.agent!=NULL) || !Gu.prom_verified)return EFI_ACCESS_DENIED;
#else
  if(!Gu.owned || !Gu.prom_verified || PendingOwner.agent)return EFI_ACCESS_DENIED;
#endif
  if(!Table->ConIn || !Table->ConIn->Reset""")
rep("""  return GuLogReady() && Gu.profile_verified && Gu.owned && Gu.prom_verified && Gu.display_ok && !Gu.fault && !PendingOwner.agent?EFI_SUCCESS:EFI_ACCESS_DENIED;""",
    """#ifdef GU_LOCAL_CHILD_RELEASE
  return GuLogReady() && Gu.profile_verified && Gu.owned!=(PendingOwner.agent!=NULL) && Gu.prom_verified && Gu.display_ok && !Gu.fault?EFI_SUCCESS:EFI_ACCESS_DENIED;
#else
  return GuLogReady() && Gu.profile_verified && Gu.owned && Gu.prom_verified && Gu.display_ok && !Gu.fault && !PendingOwner.agent?EFI_SUCCESS:EFI_ACCESS_DENIED;
#endif""")
rep("""  Stage="ownership";status=GuClaimController();
#ifndef GU_AUTOMATIC_BOOT""", """  Stage="ownership";status=GuClaimController();
#if !defined(GU_AUTOMATIC_BOOT) || defined(GU_LOCAL_CHILD_RELEASE)""")

p.with_suffix(".c.bak-prechildrelease").write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
p.write_text(s, encoding="utf-8", newline="")
print("patched app.c")
