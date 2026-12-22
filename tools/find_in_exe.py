# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Find compiled functions, or Borland's library code, in an exe.

usage: python3 -I tools/find_in_exe.py program.exe my.obj [more.obj ...]
       python3 -I tools/find_in_exe.py program.exe C:/BC5/LIB/CW32MT.LIB [more.lib ...]
       python3 -I tools/find_in_exe.py program.exe --names names.json LIB/C0X32.OBJ LIB/CW32.LIB

For an OBJ: one line per function: its address when its bytes stand in the exe exactly once (addresses inside the code
are ignored), else "not found" or "n places". For a LIB: how many of its modules stand in the exe, and the address range
they cover. The library with the most modules found is the one that was linked; do not write source for that range.
For an OBJ it also says where the object's own data (_DATA, _BSS) lies in the exe, worked out from the functions it found.

--names FILE writes the name and address of everything the found modules define or use, functions and variables, and of the
imported Windows functions: {"_printf": "0x4043ac", ...}. relink.py needs this file. Give the startup object (C0X32.OBJ for a
console program, C0W32.OBJ for a windowed one) too: it is what names _main or _WinMain.

EXACT here means: same bytes apart from the addresses the linker fills in. Functions with fewer than 6 fixed bytes are "too short".
In an object made by bcc32 5.3 or later (the free 5.5.1) the list also has the inline functions, and the static ones as one block without a name.
Standard library only."""
import collections, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B
MIN = 6
# where the startup object says the tables of static constructors and destructors begin and end; relink.py uses these four
TABLES = {'_INIT_': '*init', '_INITEND_': '*initend', '_EXIT_': '*exit', '_EXITEND_': '*exitend'}

def search(pe, code, mask, least=MIN):
    """[address] of every place in the exe's code sections where `code` stands, bytes in `mask` ignored."""
    fixed, best, start = [i not in mask for i in range(len(code))], (0, 0), None
    for i, f in enumerate(fixed + [False]):
        if f and start is None: start = i
        if not f and start is not None: best = max(best, (i - start, start)); start = None
    if sum(fixed) < least: return None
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
    for name, seg, a, b in o.own_functions():
        m = {i - a for i in o.mask.get(seg, ()) if a <= i < b}; code = bytes(o.data[seg][a:b])
        n = max(len(B.strip_pad(code)), max(m, default=-1) + 1); out.append((name, n, search(pe, code[:n], m)))
    return out

def targets(pe, o, seg, off, at, length):
    """What the fixups of o's bytes [off, off+length) in SEG point to, when those bytes stand at address AT in the exe:
    [(kind 'ext' or 'seg', symbol or segment, address)]"""
    out = []
    for s, x, rel, kind, tgt, add in o.fixups:
        if s != seg or not off <= x < off + length or kind not in ('ext', 'seg'): continue
        v = pe.u32(at + x - off)
        if v is None: continue
        if rel: v += at + x - off + 4
        out.append((kind, tgt, (v - add) & 0xffffffff))
    return out

def data_agrees(pe, o, at):
    """With _TEXT at AT, do the object's own data (strings, tables) also stand where its code looks for them?"""
    for kind, seg, a in targets(pe, o, '_TEXT', 0, at, len(o.data.get('_TEXT', b''))):
        if kind != 'seg' or seg == '_TEXT' or seg not in o.data: continue
        m = o.mask.get(seg, ()); b = pe.read(a, len(o.data[seg]))
        if len(b) != len(o.data[seg]) or any(x != y for i, (x, y) in enumerate(zip(o.data[seg], b)) if i not in m): return False
    return True

def module_names(pe, o, at):
    """[(name, address)] of a whole object whose _TEXT stands at AT: its publics and everything its code uses"""
    n = len(o.data.get('_TEXT', b'')); t = targets(pe, o, '_TEXT', 0, at, n)
    base = {k: a for kind, k, a in t if kind == 'seg'}; base['_TEXT'] = at
    for s in base:                                                       # the object's own data points to things too
        if s != '_TEXT' and pe.base <= base[s]: t += targets(pe, o, s, 0, base[s], len(o.data.get(s, b'')))
    return [(k, a) for kind, k, a in t if kind == 'ext'] + [(k, base[s] + off) for k, (s, off) in o.publics.items() if s in base] + [(TABLES[k], a) for kind, k, a in t if kind == 'seg' and k in TABLES]

def import_thunks(pe):
    """{name: address} of the `jmp [import]` stubs that the linker makes for imported functions"""
    out = {}
    for slot, name in pe.imports().items():
        h = [x for x in search_all(pe, b'\xff\x25' + struct.pack('<I', slot)) if x + 2 in pe.relocs()]
        if len(h) == 1: out[name] = h[0]
    return out

def search_all(pe, pat):
    for s in pe.sections:
        if not s[5] & 0x20: continue
        raw = pe.read(s[1], s[4]); p = raw.find(pat)
        while p >= 0: yield s[1] + p; p = raw.find(pat, p + 1)

def modules(lib):
    """OMF modules of a .lib (page-aligned THEADR ... MODEND)."""
    d = B.read_file(lib)
    if d[:1] != b'\xf0': sys.exit('%s is not a Borland library%s' % (lib, ' (a Microsoft .lib)' if d[:7] == b'!<arch>' else ''))
    page = struct.unpack_from('<H', d, 1)[0] + 3; pos = page
    while pos < len(d) and d[pos] in (0x80, 0x82):
        s = pos
        while True:
            t = d[pos]; pos += 3 + struct.unpack_from('<H', d, pos + 1)[0]
            if t in (0x8A, 0x8B): break
        yield d[s:pos]; pos = (pos + page - 1) // page * page

def main(a):
    names = None
    if '--names' in a:
        k = a.index('--names')
        if k + 1 >= len(a): sys.exit('--names needs a file name')
        names = a[k + 1]; del a[k:k + 2]
        if not names.lower().endswith('.json'): sys.exit('--names needs the name of a .json file to write, not %s' % names)
    if len(a) < 2: sys.exit(__doc__)
    pe = B.PE(a[0]); votes = collections.defaultdict(collections.Counter)
    for f in a[1:]:
        if not f.lower().endswith('.lib'):
            o = B.Obj(f); r = find_functions(pe, f); print('%s: %d of %d functions found once' % (f, sum(1 for x in r if x[2] and len(x[2]) == 1), len(r)))
            seg = collections.defaultdict(collections.Counter); at = {n: (s, x) for n, s, x, e in o.own_functions()}
            for name, n, h in r:
                print('  %-10s %4d B  %s' % ('too short' if h is None else 'not found' if not h else '0x%x' % h[0] if len(h) == 1 else '%d places' % len(h), n, name))
                if not h or len(h) != 1: continue
                if name != B.STATICS: votes[name][h[0]] += 1
                for kind, t, v in targets(pe, o, *at[name], h[0], n):
                    if kind == 'ext' or t in at: votes[t][v] += 1
                    elif t != '_TEXT': seg[t][v] += 1
            for t, c in sorted(seg.items()):
                if not all(pe.base <= x < pe.base + pe.size_of_image for x in c): continue
                print('  its %s is at %s' % (t, '0x%x-0x%x' % (list(c)[0], list(c)[0] + o.seglen.get(t, o.communals.get(t, 0))) if len(c) == 1 else 'different places (%s): one of the functions found is a look-alike' % ', '.join('0x%x' % x for x in c)))
                if len(c) == 1:
                    for n, (s, off) in o.publics.items():
                        if s == t: votes[n][list(c)[0] + off] += 1
                    for kind, n, v in targets(pe, o, t, 0, list(c)[0], len(o.data.get(t, b''))):
                        if kind == 'ext': votes[n][v] += 1
                        elif n in TABLES and o.publics.get('__acrtused'): votes[TABLES[n]][v] += 1
            continue
        tot = found = many = bad = 0; span = []; weak = []
        for m in modules(f):
            try: o = B.Obj(f, m)
            except Exception: bad += 1; continue
            code = bytes(o.data.get('_TEXT', b'')); mask = o.mask.get('_TEXT', set())
            if not code: continue
            h = search(pe, code, mask)
            if h is None:                                               # only a few fixed bytes: not counted, but perhaps worth a name
                h = search(pe, code, mask, 3)
                if h: weak.append((o, h, len(code)))
                continue
            tot += 1
            if h: found += 1; many += len(h) > 1
            if len(h) == 1: span.append((h[0], h[0] + len(code)))
            if len(h) == 1 and len(code) - len(mask) >= 12:
                for n, v in module_names(pe, o, h[0]): votes[n][v] += 1
            elif h: weak.append((o, h, len(code)))                       # short code can stand elsewhere by chance
        solid = [(x, y) for x, y in span if y - x >= 24]
        for o, h, n in weak:                                             # of its places take the one that fits what is known already
            good = []
            for x in h:
                if x % 4 or any(a < x + n and x < b for a, b in solid): continue
                t = [(v, votes[k]) for k, v in module_names(pe, o, x) if k in votes and k not in o.publics]
                if all(v in c for v, c in t) and data_agrees(pe, o, x): good.append((len(t), x))
            if good and (len(good) == 1 or max(good)[0] > sorted(good)[-2][0]) and max(good)[0]:
                for k, v in module_names(pe, o, max(good)[1]):
                    if k not in votes: votes[k][v] += 1
        print('%s: %d of %d code modules found (%d of them in several places)%s%s' % (f, found, tot, many,
              ', 0x%x-0x%x' % (min(a for a, b in span), max(b for a, b in span)) if span else '', '; %d modules could not be read' % bad if bad else ''))
    if not names: return 0
    for n, v in import_thunks(pe).items(): votes[n] = collections.Counter({v: 1})
    out, lo, hi = {}, pe.base, pe.base + pe.size_of_image
    for n, c in sorted(votes.items()):
        c = collections.Counter({v: k for v, k in c.items() if lo <= v < hi})
        best = c.most_common(2)
        if not best: continue
        if len(best) == 1 or best[0][1] > best[1][1]: out[n] = hex(best[0][0])
        if len(best) > 1: print('%s: seen at %s; %s' % (n, ', '.join('0x%x (%d times)' % x for x in best), 'took the first' if n in out else 'left out'))
    json.dump(out, open(names, 'w'), indent=1, sort_keys=True); print('%d names -> %s' % (len(out), names)); return 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
