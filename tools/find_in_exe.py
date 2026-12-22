# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Find compiled functions, or Borland's library code, in an exe.

usage: python3 -I tools/find_in_exe.py program.exe my.obj [more.obj ...]
       python3 -I tools/find_in_exe.py program.exe C:/BC5/LIB/CW32MT.LIB [more.lib ...]

For an OBJ: one line per function: its address when its bytes stand in the exe exactly once (addresses inside the code
are ignored), else "not found" or "n places". For a LIB: how many of its modules stand in the exe, and the address range
they cover. The library with the most modules found is the one that was linked; do not write source for that range.

EXACT here means: same bytes apart from the addresses the linker fills in. Functions with fewer than 6 fixed bytes are "too short".
Standard library only."""
import os, re, struct, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B
MIN = 6

def search(pe, code, mask):
    """[address] of every place in the exe's code sections where `code` stands, bytes in `mask` ignored."""
    fixed, best, start = [i not in mask for i in range(len(code))], (0, 0), None
    for i, f in enumerate(fixed + [False]):
        if f and start is None: start = i
        if not f and start is not None: best = max(best, (i - start, start)); start = None
    if sum(fixed) < MIN: return None
    ln, at = best; anchor, hits = bytes(code[at:at + ln]), []
    for s in pe.sections:
        if not s[5] & 0x20: continue                                    # code sections only
        raw = pe.read(s[1], min(s[2], s[4]) if s[2] else s[4]); p = raw.find(anchor)
        while p >= 0:
            q = p - at
            if q >= 0 and q + len(code) <= len(raw) and all(raw[q + i] == code[i] for i in range(len(code)) if fixed[i]): hits.append(s[1] + q)
            p = raw.find(anchor, p + 1)
    return hits

def find_functions(pe, objpath):
    """[(name, length, hits)]: hits = None (too short) or a list of addresses."""
    o = B.Obj(objpath); out = []
    for name, a, b in o.functions():
        m = {i - a for i in o.mask.get('_TEXT', ()) if a <= i < b}; code = bytes(o.data['_TEXT'][a:b])
        n = max(len(B.strip_pad(code)), max(m, default=-1) + 1); out.append((name, n, search(pe, code[:n], m)))
    return out

def modules(lib):
    """OMF modules of a .lib (page-aligned THEADR ... MODEND)."""
    d = open(lib, 'rb').read()
    if d[0] != 0xF0: sys.exit('%s: not an OMF library' % lib)
    page = struct.unpack_from('<H', d, 1)[0] + 3; pos = page
    while pos < len(d) and d[pos] in (0x80, 0x82):
        s = pos
        while True:
            t = d[pos]; pos += 3 + struct.unpack_from('<H', d, pos + 1)[0]
            if t in (0x8A, 0x8B): break
        yield d[s:pos]; pos = (pos + page - 1) // page * page

if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    pe = B.PE(sys.argv[1])
    for f in sys.argv[2:]:
        if not f.lower().endswith('.lib'):
            r = find_functions(pe, f); print('%s: %d of %d functions found once' % (f, sum(1 for x in r if x[2] and len(x[2]) == 1), len(r)))
            for name, n, h in r:
                print('  %-10s %4d B  %s' % ('too short' if h is None else 'not found' if not h else '0x%x' % h[0] if len(h) == 1 else '%d places' % len(h), n, name))
            continue
        tot = found = many = bad = 0; span = []
        for m in modules(f):
            fd, p = tempfile.mkstemp('.obj'); os.write(fd, m); os.close(fd)
            try: o = B.Obj(p)
            except Exception: bad += 1; continue
            finally: os.unlink(p)
            code = bytes(o.data.get('_TEXT', b''))
            if not code: continue
            h = search(pe, code, o.mask.get('_TEXT', set()))
            if h is None: continue
            tot += 1
            if h: found += 1; many += len(h) > 1
            if len(h) == 1: span.append((h[0], h[0] + len(code)))
        print('%s: %d of %d code modules found (%d of them in several places)%s%s' % (f, found, tot, many,
              ', 0x%x-0x%x' % (min(a for a, b in span), max(b for a, b in span)) if span else '', '; %d modules could not be read' % bad if bad else ''))
