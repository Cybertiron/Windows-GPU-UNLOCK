"""Print decoded device paths for chosen handles from a gpu-console-graph-v1 dump.
Usage: python handle_paths.py DUMP.TXT section_index handle [handle...]"""
import re
import sys

DP = '09576e91-6d3f-11d2-8e39-00a0c969723b'


def decode(raw):
    b = bytes.fromhex(raw)
    t, s = b[0], b[1]
    if t == 2 and s == 1:
        return f'Acpi(HID={int.from_bytes(b[4:8], "little"):08x},UID={int.from_bytes(b[8:12], "little")})'
    if t == 1 and s == 1:
        return f'Pci(dev={b[5]:x},fn={b[4]:x})'
    if t == 3 and s == 5:
        return f'Usb(port={b[4]},if={b[5]})'
    if t == 3 and s == 0x0f:
        return f'UsbClass(vid={int.from_bytes(b[4:6], "little"):04x},pid={int.from_bytes(b[6:8], "little"):04x},class={b[8]:02x}/{b[9]:02x}/{b[10]:02x})'
    if t == 0x7f:
        return 'End'
    return f'node({t:02x}/{s:02x} {raw})'


lines = open(sys.argv[1], encoding='utf-8', errors='replace').read().splitlines()
starts = [i for i, l in enumerate(lines) if l.startswith('gpu-console-graph-v1')]
k = int(sys.argv[2])
sec = lines[starts[k]:(starts[k + 1] if k + 1 < len(starts) else len(lines))]
want = set(sys.argv[3:])
h = p = None
paths = {}
for l in sec:
    m = re.match(r'handle id=(0x[0-9a-f]+)', l)
    if m:
        h = m.group(1); p = None; continue
    m = re.match(r'protocol guid=([0-9a-f-]{36})', l)
    if m:
        p = m.group(1); continue
    m = re.match(r'path-node raw=([0-9a-f]+)', l)
    if m and h in want and p == DP:
        paths.setdefault(h, []).append(decode(m.group(1)))
for x in sys.argv[3:]:
    print(x, '/'.join(paths.get(x, ['(no device path)'])))
