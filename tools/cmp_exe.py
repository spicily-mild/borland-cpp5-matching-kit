# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Compare two whole exes made by ILINK32.

usage: python3 -I tools/cmp_exe.py target.exe mine.exe [--map mine.map]

--map   the linker map of YOUR exe (link with -m -M): the first difference is then shown with the name of the function it is in.

ILINK32 leaves some bytes of its output unset, so they hold whatever was in memory (time stamp, some header fields, import table
stamps, pad bytes after names); resource folders hold the time of the link. They differ between two links of the same input. They are
skipped and counted; everything else must be equal. Exit code 0 = identical apart from those bytes. When only the ORDER of the entries in
.reloc differs, this is said: it changes nothing in the running program, and it happens while part of the exe is cut out. It is not
counted as identical. Known limit: gaps inside library data are not skipped, so they can show up as differences. Link both exes under the same file name: the name is stored in the exe."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf, delink

def read_map(path):
    """{name: address} from an ILINK32 or TLINK32 map with public names (-m)"""
    t = borland_omf.read_file(path).decode('latin-1')
    base = {n: int(a, 16) for n, a in re.findall(r'^ (\d{4}):([0-9A-F]{8}) [0-9A-F]+H \S+ +\S+', t, re.M)}
    if not base: sys.exit('%s is not a linker map (no segment table found)' % path)
    return {k: base[n] + int(o, 16) for n, o, k in re.findall(r'^ (\d{4}):([0-9A-F]{8}) {3,}(\S.*?)\s*$', t, re.M) if n in base}

def compare(target, mine, names=None, skip=()):
    """Print the verdict; True when identical. names: {name: address} in MINE. skip: [(address, end)] more bytes the linker leaves unset"""
    p = delink.PE(target); a = p.d; b = borland_omf.read_exe(mine); junk = p.uninitialised_fields()
    for lo, hi in skip:
        for nm, va, vs, rp, rs in p.secs:
            if va <= lo < va + rs: junk.update(range(rp + lo - va, rp + hi - va))
    if len(a) != len(b): print('sizes differ: %d and %d bytes' % (len(a), len(b)))
    diff = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]; real = [i for i in diff if i not in junk]
    if len(a) == len(b) and not real: print('IDENTICAL (%d bytes; %d unset linker bytes differ and were skipped)' % (len(a), len(diff))); return True
    q = borland_omf.PE(mine); rel = next(((s[3], s[3] + s[4]) for s in p.secs if s[0] == '.reloc'), (0, 0))
    if len(a) == len(b) and all(rel[0] <= i < rel[1] for i in real) and q.relocs() == set(p.relocs):
        print('EQUAL EXCEPT FOR THE ORDER OF .reloc (%d bytes): the same addresses are listed in another order' % len(real)); return False
    print('DIFFERENT: %d bytes' % len(real))
    for nm, va, vs, rp, rs in p.secs:
        r = [i for i in real if rp <= i < rp + rs]
        if not r: continue
        at = va + r[0] - rp; near = max(((v, k) for k, v in (names or {}).items() if va <= v <= at), default=None)
        print('  %-8s %6d bytes, first at address 0x%x%s' % (nm, len(r), at, ' = %s+0x%x' % (near[1], at - near[0]) if near else ''))
    h = [i for i in real if i < min(s[3] for s in p.secs if s[4])]
    if h: print('  headers  %6d bytes, first at file offset 0x%x' % (len(h), h[0]))
    return False

def main(a):
    m = None
    if '--map' in a and a.index('--map') + 1 < len(a): k = a.index('--map'); m = read_map(a[k + 1]); a = a[:k] + a[k + 2:]
    if len(a) != 2: sys.exit(__doc__)
    return 0 if compare(a[0], a[1], m) else 1

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
