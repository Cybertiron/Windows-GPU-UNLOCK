"""Local patch (2026-12-03): child-only local profile for a second card without a display.
make-profile.py: env GU_LOCAL_CHILD_ONLY=<wrapper profile-local.h>. The card itself passes every
card check (identity, chip/memory envelope, cold power-on state, PROM, FWSEC). Instead of the
console/GOP analysis it requires: no GOP under the card, exactly one BY_DRIVER PciIo opener and
no child/other active opens on its PCI handle. Wrapper-only defines (console, nvgop, path) are
copied from the wrapper's header; the header is marked GU_LOCAL_CHILD_ONLY / GU_LOCAL_CHILD_RELEASE.
test-profile.ps1 / local-profile.ps1: a child-only profile runs only the child (unlock) jobs.
build-usb.ps1: child-only builds the child only; a wrapper build can pin a second child
(env GU_LOCAL_SECOND_CHILD=<efi>, GU_LOCAL_SECOND_BUS=<n>)."""
import sys
from pathlib import Path

repo = Path(r"C:\AI\gpu-unlock\Windows-GPU-UNLOCK")


def patch(rel, pairs, marker):
    p = repo / rel
    raw = p.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    s = raw.decode("utf-8-sig")
    if marker in s:
        print(f"already patched: {rel}")
        return
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: anchor count {s.count(old)}: {old[:70]!r}")
        s = s.replace(old, new)
    p.with_name(p.name + ".bak-prechildonly").write_bytes(raw)
    p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + s.encode("utf-8"))
    print("patched", rel)


# ---------------- make-profile.py ----------------
CHILD_FN = '''
WRAPPER_DEFINES = ('GU_NO_EDID_DRIVER', 'GU_LOCAL_CONSOLE_AGGREGATE', 'GU_LOCAL_CHILD_COUNT',
                   'GU_ROOT_PORT_DEVICE', 'GU_ROOT_PORT_FUNCTION', 'GU_RTX_PATH_BYTES',
                   'GU_CONSOLE_TEXT_SIZE', 'GU_CONSOLE_TEXT_STOP', 'GU_CONSOLE_TEXT_VERSION',
                   'GU_CONSOLE_GFX_SIZE', 'GU_CONSOLE_GFX_STOP', 'GU_CONSOLE_GFX_VERSION',
                   'GU_EDID_IMAGE_SIZE', 'GU_EDID_STOP', 'GU_NVGOP_VERSION', 'GU_NVGOP_IMAGE_SIZE', 'GU_NVGOP_STOP',
                   'GU_EDID_TEXT_BYTES', 'GU_EDID_TEXT_SHA256', 'GU_NVGOP_TEXT_BYTES', 'GU_NVGOP_TEXT_SHA256')


def wrapper_defines(path):
    """Local two-card board: wrapper-only defines from the display card's generated header."""
    text = Path(path).read_text().replace('\\\\\\n', '')
    if not re.search(r'^#define GU_LOCAL_PROFILE_GENERATOR [0-9]+$', text, re.M) or 'GU_LOCAL_CHILD_ONLY' in text:
        fail('GU_LOCAL_CHILD_ONLY must name a generated display-card profile-local.h')
    found = dict(re.findall(r'^#define (GU_[A-Z0-9_]+) (.+)$', text, re.M))
    out = [(k, found[k].strip()) for k in WRAPPER_DEFINES if k in found]
    for k in ('GU_NO_EDID_DRIVER', 'GU_LOCAL_CONSOLE_AGGREGATE', 'GU_LOCAL_CHILD_COUNT', 'GU_RTX_PATH_BYTES', 'GU_NVGOP_TEXT_SHA256'):
        if k not in found:
            fail(f'display-card profile has no {k}')
    if found['GU_LOCAL_CONSOLE_AGGREGATE'] != '0':
        fail('child-only profiles support a non-aggregate display card only')
    return [(k, ('\\\\\\n  ' + v) if k == 'GU_RTX_PATH_BYTES' else v) for k, v in out]


def child_only_result(diag, raw, text, blocks, rtx_pci, igpu, words, board, subsystem, segment, target_bus,
                      bar0, memory, chip, prom, plm, g1, g2, g3, wpr2, ss0, ss1):
    """Second card with no display: its own firmware GOP driver may hold PciIo BY_DRIVER, nothing else."""
    pci_path = path_of(blocks[rtx_pci]['raw'])
    if not pci_path:
        fail('RTX PCI handle has no device path')
    pci_path = pci_path[:-4]
    if [h for h, b in blocks.items() if GOP in b['protocols'] and (path_of(b['raw']) or b'').startswith(pci_path)]:
        fail('child-only: the card must have no GOP (it is not a display device)')
    active = [(p, a, c, attrs, n) for p, a, c, attrs, n in blocks[rtx_pci]['edges'] if attrs not in (1, 2, 4)]
    if len(active) != 1 or active[0][0] != PCI_IO or active[0][3] != BY_DRIVER or active[0][2] != rtx_pci or active[0][4] != 1:
        fail('child-only: expected exactly one BY_DRIVER PciIo opener and no other active opens on the card')
    wrapper = wrapper_defines(os.environ['GU_LOCAL_CHILD_ONLY'])
    w = dict(wrapper)
    defines = [
        ('GU_BOARD_ID', f'0x{board:08x}U'),
        ('GU_BOARD_SUBSYSTEM', f'0x{subsystem:08x}U'),
        ('GU_TARGET_SEGMENT', f'0x{segment:x}U'),
        ('GU_TARGET_BUS', f'0x{target_bus:x}U'),
        ('GU_NO_EDID_DRIVER', w['GU_NO_EDID_DRIVER']),
        ('GU_LOCAL_CONSOLE_AGGREGATE', '0'),
        ('GU_LOCAL_CHILD_COUNT', w['GU_LOCAL_CHILD_COUNT']),
        ('GU_LOCAL_CHILD_ONLY', '1'),
        ('GU_LOCAL_CHILD_RELEASE', '1'),
        ('GU_BAR0_BASE', f'0x{bar0:08x}ULL'),
        ('GU_BAR0_END', f'0x{bar0 + 0xffffff:08x}ULL'),
        ('GU_DEVICE_MEMORY_SIZE', f'0x{memory:x}U'),
        ('GU_CHIP_ID', f'0x{chip:08x}U'),
        ('GU_PROM_SHA256', f'"{prom[1]}"'),
    ] + [(k, v) for k, v in wrapper if k not in ('GU_NO_EDID_DRIVER', 'GU_LOCAL_CONSOLE_AGGREGATE', 'GU_LOCAL_CHILD_COUNT')]
    return {
        'capture': diag.name, 'capture_sha256': hashlib.sha256(raw).hexdigest(),
        'config': words, 'prom_sha256': prom[1], 'igpu_id': None if igpu is None else f'{igpu:08x}', 'rtx_fb': '0x0',
        'no_edid_driver': w['GU_NO_EDID_DRIVER'] == '1', 'segment': segment,
        'aggregate': False, 'child_count': int(w['GU_LOCAL_CHILD_COUNT']), 'child_paths': [],
        'cold_line': f'cold state: chip={gu_hex(chip)} plm={gu_hex(plm)} gfw={gu_hex(g1)}/{gu_hex(g2)}/{gu_hex(g3)} '
                     f'WPR2_HI={gu_hex(wpr2)} SS0={gu_hex(ss0)} SS1={gu_hex(ss1)}',
        'observed_line': f'cold observed: chip={gu_hex(chip)} memory={gu_hex(memory)} SS0={gu_hex(ss0)} SS1={gu_hex(ss1)}',
        'defines': defines, 'code': None, 'child_only': True,
    }


def locate_fwsec('''

patch("research/profile/make-profile.py", [
    ("\n\ndef locate_fwsec(", CHILD_FN),
    ("""    igpu = pci_config(blocks[other[0]]['raw'])[0] if other else None
""", """    igpu = pci_config(blocks[other[0]]['raw'])[0] if other else None
    if os.environ.get('GU_LOCAL_CHILD_ONLY'):
        return child_only_result(diag, raw, text, blocks, rtx_pci, igpu, words, board, subsystem, segment, target_bus,
                                 bar0, memory, chip, prom, plm, g1, g2, g3, wpr2, ss0, ss1)
"""),
    ("""        'Fwsec': fw, 'Code': latest['code'], 'HardwareTested': False,""",
     """        'Fwsec': fw, 'Code': latest['code'], 'HardwareTested': False, 'ChildOnly': bool(latest.get('child_only')),"""),
], "GU_LOCAL_CHILD_ONLY")

# ---------------- local-profile.ps1 ----------------
patch("internal-boot/unlock/local-profile.ps1", [
    ("""  ConsoleAggregate=$consoleAggregate;ChildCount=$childCount;LegacyTopology=$legacyTopology
 }""", """  ConsoleAggregate=$consoleAggregate;ChildCount=$childCount;LegacyTopology=$legacyTopology
  ChildOnly=($text -match '(?m)^#define GU_LOCAL_CHILD_ONLY 1$')
 }"""),
    ("""function Get-LocalExpectedJobs([bool]$NoEdidDriver=$false,[bool]$ConsoleAggregate=$false) {""",
     """function Get-LocalExpectedJobs([bool]$NoEdidDriver=$false,[bool]$ConsoleAggregate=$false,[bool]$ChildOnly=$false) {"""),
    (""" else {$jobs['release replay, EDID driver (real graph)']=0}
 return $jobs""", """ else {$jobs['release replay, EDID driver (real graph)']=0}
 # Local child-only profile (second card, no display): wrapper/console jobs do not apply.
 if($ChildOnly){foreach($k in @($jobs.Keys)){if($k -like 'r2 *' -or $k -like 'release replay*' -or $k -in @('cold pre-check (read-only)','full flow gates','research input policy')){$jobs.Remove($k)}}}
 return $jobs"""),
    (""" $jobs=Get-LocalExpectedJobs $hw.NoEdidDriver $hw.ConsoleAggregate
 Assert-LocalKeys $e.Results""", """ $jobs=Get-LocalExpectedJobs $hw.NoEdidDriver $hw.ConsoleAggregate $hw.ChildOnly
 Assert-LocalKeys $e.Results"""),
], "ChildOnly")

# ---------------- test-profile.ps1 ----------------
patch("research/profile/test-profile.ps1", [
    ("""& $Python -I (Join-Path $PSScriptRoot 'test_make_profile.py') (Join-Path $local 'capture') (Build-GuFwsecLocate $repo $Clang)
if($LASTEXITCODE -ne 0){throw 'Generator refusal tests failed'};$results['generator refusals']=[ordered]@{Exit=0;Expected=0}""",
     """if($hw.ChildOnly){$results['generator refusals']=[ordered]@{Exit=0;Expected=0;Skipped='child-only profile: display-card refusal cases do not apply'}}
else {
& $Python -I (Join-Path $PSScriptRoot 'test_make_profile.py') (Join-Path $local 'capture') (Build-GuFwsecLocate $repo $Clang)
if($LASTEXITCODE -ne 0){throw 'Generator refusal tests failed'};$results['generator refusals']=[ordered]@{Exit=0;Expected=0}
}"""),
    ("""$boot=Join-Path $repo 'internal-boot/boot'
Push-Location -LiteralPath $boot
try {""", """$boot=Join-Path $repo 'internal-boot/boot'
if(!$hw.ChildOnly){
Push-Location -LiteralPath $boot
try {"""),
    ("""  Run-Job $releaseName ($w+$profile+$releaseExtra+@('-DGU_HEADLESS_RESEARCH','-DGU_SINGLE_RTX_CONSOLE','-DGU_FULL_UNLOCK','-DGU_AUTOMATIC_BOOT',$releaseSource,'console-flow.c','../unlock/checks.c','../unlock/sha256.c','-o','build/release/test-release-local.exe')) $releaseArgs
} finally {Pop-Location}""", """  Run-Job $releaseName ($w+$profile+$releaseExtra+@('-DGU_HEADLESS_RESEARCH','-DGU_SINGLE_RTX_CONSOLE','-DGU_FULL_UNLOCK','-DGU_AUTOMATIC_BOOT',$releaseSource,'console-flow.c','../unlock/checks.c','../unlock/sha256.c','-o','build/release/test-release-local.exe')) $releaseArgs
} finally {Pop-Location}
}"""),
    ("""$expectedJobs=Get-LocalExpectedJobs $hw.NoEdidDriver $hw.ConsoleAggregate""",
     """$expectedJobs=Get-LocalExpectedJobs $hw.NoEdidDriver $hw.ConsoleAggregate $hw.ChildOnly"""),
], "ChildOnly")
