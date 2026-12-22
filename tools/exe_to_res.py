# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Take the resources (icons, dialogs, strings, version) out of an exe as a .res file that ILINK32 can link again.

usage: python3 -I tools/exe_to_res.py program.exe out.res

Without the original .rc file this is how a relinked exe gets its resources. relink.py calls it by itself. The memory flags of the original
.res file are not stored in an exe; a usual value is written, which does not reach the new exe. Standard library only."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B

def read_resources(pe):
    """[(type, name, language, bytes)] in the exe's order; type and name are a number or a text"""
    if len(pe.dirs) < 3 or not pe.dirs[2][0]: return []
    base = pe.base + pe.dirs[2][0]; d = next(pe.d[s[3]:s[3] + s[4]] for s in pe.sections if s[1] == base)
    u16 = lambda o: struct.unpack_from('<H', d, o)[0]; u32 = lambda o: struct.unpack_from('<I', d, o)[0]
    entries = lambda o: [(u32(o + 16 + 8 * i), u32(o + 20 + 8 * i) & 0x7fffffff) for i in range(u16(o + 12) + u16(o + 14))]
    def name(x):
        if not x & 0x80000000: return x
        o = x & 0x7fffffff; return d[o + 2:o + 2 + 2 * u16(o)].decode('utf-16le')
    return [(name(t), name(n), lang, pe.read(pe.base + u32(leaf), u32(leaf + 4)))
            for t, td in entries(0) for n, nd in entries(td) for lang, leaf in entries(nd)]

def write_res(resources, path):
    ident = lambda x: struct.pack('<HH', 0xFFFF, x) if isinstance(x, int) else x.encode('utf-16le') + b'\0\0'
    def entry(typ, nm, lang, data, flags):
        h = ident(typ) + ident(nm); h += b'\0' * (-len(h) % 4) + struct.pack('<IHHII', 0, flags, lang, 0, 0)
        return struct.pack('<II', len(data), 8 + len(h)) + h + data + b'\0' * (-len(data) % 4)
    with open(path, 'wb') as f:
        f.write(entry(0, 0, 0, b'', 0))                                          # every 32-bit .res begins with an empty entry
        for r in resources: f.write(entry(*r, 0x1030))

def main(a):
    if len(a) != 2: sys.exit(__doc__)
    r = read_resources(B.PE(a[0]))
    if not r: sys.exit('%s has no resources; nothing written' % a[0])
    write_res(r, a[1]); print('%d resources, %d bytes -> %s' % (len(r), sum(len(x[3]) for x in r), a[1])); return 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
