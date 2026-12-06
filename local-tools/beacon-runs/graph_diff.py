"""Diff UEFI handle/driver graphs from gpu-console-graph-v1 dumps (HLS log vs STOP beacon).
GPL-2.0-only. Prints the expected release changes (first vs last HLS capture) and the
unexpected drift (last HLS capture vs the STOP dump).
Usage: python graph_diff.py HLS000008.TXT STOP000001.TXT"""
import re
import sys
from collections import Counter

GUIDS = {
    '9042a9de-23dc-4a38-96fb-7aded080516a': 'GOP',
    '387477c2-69c7-11d2-8e39-00a0c969723b': 'TextOut',
    '387477c1-69c7-11d2-8e39-00a0c969723b': 'TextIn',
    'dd9e7534-7762-4698-8c14-f58517a625aa': 'TextInEx',
    '09576e91-6d3f-11d2-8e39-00a0c969723b': 'DevicePath',
    '4cf5b200-68b8-4ca5-9eec-b23e3f50029a': 'PciIo',
    '5b1b31a1-9562-11d2-8e3f-00a0c969723b': 'LoadedImage',
    '18a031ab-b443-4d1a-a5c0-0c09261e9f71': 'DriverBinding',
    '1c0c34f6-d380-41fa-a049-8ad06c1a66aa': 'EdidDiscovered',
    'bd8c1056-9f36-44ec-92a8-a6337f817986': 'EdidActive',
    '6b30c738-a391-11d4-9a3b-0090273fc14d': 'PlatformDriverOverride',
    '2b2f68d6-0cd2-44cf-8e8b-bba20b1b5b75': 'UsbIo',
    '3e745226-9818-45b6-a2ac-d7cd0e8ba2bc': 'Usb2Hc',
    'bc62157e-3e33-4fec-9920-2d3b36d750df': 'LoadedImageDevicePath',
    '107a772c-d5e1-11d4-9a46-0090273fc14d': 'ComponentName',
    '6a7a5cff-e8d9-4f70-bada-75ab3025ce14': 'ComponentName2',
    '964e5b22-6459-11d2-8e39-00a0c969723b': 'SimpleFileSystem',
    '964e5b21-6459-11d2-8e39-00a0c969723b': 'BlockIo',
    '31878c87-0b75-11d5-9a4f-0090273fc14d': 'SimplePointer',
    '8d59d32b-c655-4ae9-9b15-f25904992a43': 'AbsolutePointer',
}


def sections(path):
    text = open(path, encoding='utf-8', errors='replace').read().splitlines()
    starts = [i for i, l in enumerate(text) if l.startswith('gpu-console-graph-v1')]
    out = []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(text)
        out.append(text[s:e])
    return out


def parse(lines):
    handles, edges, hp = set(), Counter(), set()
    images = {}
    h = p = None
    for l in lines:
        m = re.match(r'handle id=(0x[0-9a-f]+)', l)
        if m:
            h = m.group(1); handles.add(h); p = None; continue
        m = re.match(r'protocol guid=([0-9a-f-]{36})', l)
        if m and h:
            p = m.group(1); hp.add((h, p)); continue
        m = re.match(r'open agent=(0x[0-9a-f]+) controller=(0x[0-9a-f]+) attributes=(0x[0-9a-f]+)', l)
        if m and h and p:
            edges[(h, p, m.group(1), m.group(2), m.group(3))] += 1; continue
        m = re.match(r'image parent=\S+ device=\S+ base=(0x[0-9a-f]+) size=(0x[0-9a-f]+)', l)
        if m and h:
            images[h] = (m.group(1), m.group(2))
    return handles, hp, edges, images


def name(g):
    return GUIDS.get(g, g)


def show(title, a, b, label_a, label_b):
    ha, hpa, ea, ia = a
    hb, hpb, eb, ib = b
    print(f'===== {title}: {label_a} -> {label_b}')
    print(f'handles {len(ha)} -> {len(hb)}; protocol instances {len(hpa)} -> {len(hpb)}; open edges {sum(ea.values())} -> {sum(eb.values())}')
    for h in sorted(ha - hb):
        prots = sorted(name(p) for (hh, p) in hpa if hh == h)
        print(f'  - handle GONE {h} image={ia.get(h)} protocols={prots}')
    for h in sorted(hb - ha):
        prots = sorted(name(p) for (hh, p) in hpb if hh == h)
        print(f'  + handle NEW  {h} image={ib.get(h)} protocols={prots}')
    for (h, p) in sorted(hpa - hpb):
        if h in hb:
            print(f'  - protocol removed {h} {name(p)}')
    for (h, p) in sorted(hpb - hpa):
        if h in ha:
            print(f'  + protocol added   {h} {name(p)}')
    for e in sorted(set(ea) | set(eb)):
        if ea[e] != eb[e] and e[0] in ha and e[0] in hb:
            h, p, ag, ctl, at = e
            print(f'  {"+" if eb[e] > ea[e] else "-"} open {h} {name(p)} agent={ag}{" (image " + str(ib.get(ag) or ia.get(ag)) + ")" if (ib.get(ag) or ia.get(ag)) else ""} controller={ctl} attr={at} ({ea[e]}->{eb[e]})')


hls, stop = sys.argv[1], sys.argv[2]
hs = sections(hls)
ss = sections(stop)
print(f'{hls}: {len(hs)} graph sections; {stop}: {len(ss)}')
g = [parse(s) for s in hs]
st = parse(ss[-1])
if len(g) >= 2:
    show('expected release changes', g[0], g[1], 'pre-release', 'post-release')
show('UNEXPECTED drift', g[-1], st, 'post-release (HLS)', 'at stop (STOP)')
