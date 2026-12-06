"""Local patch (2026-12-03): host tests for GU_LOCAL_CHILD_RELEASE (automatic child releases the
card's single firmware driver). Without that define the tests are unchanged.
- test_app.c disconnect mock: in the automatic child-release build there is no U key/prompt;
  still exactly one disconnect, at TPL_APPLICATION, after input reset, before exclusive open.
- test_automatic.c mode 10 (driver-owned card): released once, then the full stock transaction."""
import sys
from pathlib import Path

base = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK\internal-boot\unlock\tests")


def patch(name, pairs):
    p = base / name
    s = p.read_text(encoding="utf-8")
    if "GU_LOCAL_CHILD_RELEASE" in s:
        print("already patched", name)
        return
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{name}: anchor count {s.count(old)}: {old[:70]!r}")
        s = s.replace(old, new)
    p.with_name(p.name + ".bak-prechildrelease").write_text(p.read_text(encoding="utf-8"), encoding="utf-8", newline="")
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", name)


patch("test_app.c", [(
    """  CHECK(current_tpl==TPL_APPLICATION && key_sent && prompt && key_reset && !disconnect_calls && !exclusive);""",
    """#if defined(GU_LOCAL_CHILD_RELEASE) && defined(GU_AUTOMATIC_BOOT)
  CHECK(current_tpl==TPL_APPLICATION && key_reset && !disconnect_calls && !exclusive);
#else
  CHECK(current_tpl==TPL_APPLICATION && key_sent && prompt && key_reset && !disconnect_calls && !exclusive);
#endif""")])

patch("test_automatic.c", [(
    """    if(!mode) {
      CHECK(result==EFI_SUCCESS && AutoReads==30 && !key_sent && key_reset);""",
    """#ifdef GU_LOCAL_CHILD_RELEASE
    if(mode==10) {
      CHECK(result==EFI_SUCCESS && AutoReads==30 && !key_sent && key_reset && disconnect_calls==1);
      CHECK(fake.flrs==1 && registers[SS0/4]==0x88888888 && registers[SS1/4]==8);
      CHECK(Gu.quiesced && !halted && !Gu.allocations && !fake.pool_live);
      dispose_host_fixture();continue;
    }
#endif
    if(!mode) {
      CHECK(result==EFI_SUCCESS && AutoReads==30 && !key_sent && key_reset);""")])
