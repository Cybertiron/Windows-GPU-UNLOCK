"""Tik skaitymas: GPU atrakinimo selektoriai SS0/SS1 (ir FEAT_PLM) Windows aplinkoje.

Per non-Overclock WinRing0 tvarkyklę (tools\\WinRing0x64.sys) perskaito:
  - PCI config: vendor/device ir BAR0 adresą;
  - BAR0+0x823804 (FEAT_PLM), BAR0+0x82381C (SS0), BAR0+0x823820 (SS1).
Atrakinta: SS0=0x88888888, SS1=0x8 (upstream registers.h). Niekas neįrašoma.
Reikia administratoriaus teisių. Rezultatas -> selectors-windows.txt šalia skripto.
"""
import ctypes
import datetime
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\AI\non-overclock")
import smu_client  # noqa: E402  (WinRing0: PCI config ir fizinės atminties skaitymas)

REGS = [("FEAT_PLM", 0x823804), ("SS0", 0x82381C), ("SS1", 0x823820)]
OUT = os.path.join(HERE, "selectors-windows.txt")
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def inpout_read(addr):
    """Atsarginis kelias: WinRing0 1.2 neleidžia skaityti fizinės atminties, inpoutx64 (ryzenadj) leidžia."""
    try:
        d = ctypes.WinDLL(r"C:\AI\non-overclock\tools\inpoutx64.dll")
        d.GetPhysLong.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        d.GetPhysLong.restype = ctypes.c_int
        v = ctypes.c_uint32(0)
        return v.value if d.IsInpOutDriverOpen() and d.GetPhysLong(addr, ctypes.byref(v)) else None
    except OSError:
        return None


def gpu_bus():
    # Dvi kortos (2026-12-03): magistralė nurodoma argumentu, pvz. "read_selectors.py 0c" (FE).
    if len(sys.argv) > 1:
        return int(sys.argv[1], 16)
    out = subprocess.run(["nvidia-smi", "--query-gpu=pci.bus_id", "--format=csv,noheader"],
                         capture_output=True, text=True).stdout.strip().splitlines()
    if len(out) != 1:
        raise SystemExit("Tikėtasi vienos NVIDIA kortos, rasta: %r" % out)
    return int(out[0].split(":")[1], 16)


def main():
    say("Laikas: %s" % datetime.datetime.now().isoformat(timespec="seconds"))
    if not ctypes.windll.shell32.IsUserAnAdmin():
        say("KLAIDA: paleisk kaip administratorius (WinRing0 tvarkyklei reikia admin teisių).")
        return 2
    bus = gpu_bus()
    c = smu_client.SmuClient(logger=say)
    if not c.ensure_driver():
        say("KLAIDA: WinRing0 tvarkyklė neužsikrovė (gal ją blokuoja Windows saugumas).")
        return 3
    try:
        ids = c.pci_read(bus, 0, 0, 0x00)
        bar = c.pci_read(bus, 0, 0, 0x10)
        say("PCI %02x:00.0 id=%s BAR0(raw)=%s" % (bus, ids and "%08x" % ids, bar and "%08x" % bar))
        if ids != 0x220410DE or bar is None or bar & 0x1:
            say("KLAIDA: ne RTX 3090 arba BAR0 nėra atminties BAR - nieko neskaitau.")
            return 4
        base = bar & 0xFFFFFFF0
        say("BAR0 = 0x%08x" % base)
        vals = {}
        for name, off in REGS:
            b = c.read_memory(base + off, 4)
            vals[name] = int.from_bytes(b, "little") if b and len(b) == 4 else inpout_read(base + off)
            say("%-8s BAR0+0x%06x = %s" % (name, off, "0x%08x" % vals[name] if vals[name] is not None
                                          else "neperskaityta (tvarkyklė neleido skaityti atminties)"))
        ss0, ss1 = vals["SS0"], vals["SS1"]
        say()
        if ss0 is None or ss1 is None:
            say("IŠVADA: registrų perskaityti nepavyko.")
        elif ss0 == 0xFFFFFFFF:
            say("IŠVADA: 0xffffffff - korta tuo metu nepasiekiama (miega?). Paleisk dar kartą, kai korta apkrauta.")
        elif ss0 == 0x88888888 and (ss1 & 0xF) == 0x8:
            say("IŠVADA: selektoriai ATRAKINTI (0x88888888 / 0x8) - būsena Windows aplinkoje išliko.")
        else:
            say("IŠVADA: selektoriai NE atrakinti (tikėtasi 0x88888888 / 0x8) - būsena prarasta arba atrakinimas "
                "nebuvo daromas šio paleidimo metu.")
    finally:
        c.close()
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    sys.exit(rc)
