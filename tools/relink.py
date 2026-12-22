# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Rebuild a whole exe from the source files you have, with everything else cut out of the original exe.

usage: python3 -I tools/relink.py project.json --ilink tools/wine/ilink32 [--out relink_out]

project.json (file names are relative to it; the ranges are [start, end), the end is the first byte after it):
  {"exe":       "program.exe",
   "names":     "names.json",                       made by find_in_exe.py --names
   "startup":   "c0x32.obj",                        c0x32 for a console program, c0w32 for a windowed one
   "libs":      "import32.lib cw32.lib",
   "libdir":    "C:\\\\BC5\\\\LIB",
   "resources": "from-exe",                         or the name of a .res file; leave it out when the exe has none
   "objects": [
     {"name": "main",   "code": ["0x401108", "0x401198"], "data": ["0x40a0f4", "0x40a150"]},
     {"name": "shapes", "code": ["0x401198", "0x401258"], "data": ["0x40a150", "0x40a164"], "bss": [...], "obj": "mine/shapes.obj"}]}
An object with "obj" is yours; one without is cut out of the exe. So begin with ONE object for all of the program's own code, get
IDENTICAL, then split it at function starts and give the pieces an "obj" one by one. Optional: "not_code": [[start, end], ..] for tables
and constants between the functions, "link_flags" (default "-c -m -M -s -Tpe -ap"; "-aa" instead of "-ap" for a windowed program).

You do not have to name anything: names come from names.json and from your objects, and the rest gets a name like _at_401200. The records
of static constructors and destructors go to the object they belong to. Then ILINK32 links and the exe is compared with the
original. When it differs, the last lines say which function moved first. Work on that one: what follows it moved because of it.

The output folder has the exe, the map and link.rsp (the linker's input). Exit code 0 = identical. Needs capstone.
Objects of bcc32 5.3 and later (the free 5.5.1) work too. Their linker leaves out a function that nothing refers to; relink.py says so.
An inline function, vtable or template that a cut-out object already holds is taken out of your object's copy in the output folder.
Limits: the exe needs .reloc. While something is cut out, the entries of .reloc can come in another order. TLS variables are not handled."""
import argparse, bisect, json, os, re, shlex, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B, cmp_exe, delink, exe_to_res, find_in_exe as F, omf_write
KIND = {'code': ('_TEXT', 'CODE'), 'data': ('_DATA', 'DATA'), 'bss': ('_BSS', 'BSS')}

def num(x, what):
    try: return int(x, 0) if isinstance(x, str) else int(x)
    except (ValueError, TypeError): sys.exit('%s: %r is not a number (write addresses as "0x401108")' % (what, x))

def load(path):
    try: j = json.loads(B.read_file(path))
    except ValueError as e: sys.exit('%s is not valid JSON: %s' % (path, e))
    return j

class Object:
    def __init__(self, j, here):
        if 'name' not in j: sys.exit('an object in the project has no "name"')
        self.name, self.range = j['name'], {}
        for k in KIND:
            if not j.get(k): continue
            if len(j[k]) != 2: sys.exit('%s: "%s" must be [start, end]' % (self.name, k))
            lo, hi = (num(x, self.name) for x in j[k])
            if hi < lo: sys.exit('%s: "%s" ends before it starts' % (self.name, k))
            if lo % 4: sys.exit('%s: "%s" starts at 0x%x; Borland puts every object at a multiple of 4' % (self.name, k, lo))
            if hi > lo: self.range[k] = (lo, hi)
        if 'code' not in self.range and 'data' not in self.range and 'bss' not in self.range: sys.exit('%s has no "code", "data" or "bss" range' % self.name)
        self.nodis = [(num(a, self.name), num(b, self.name)) for a, b in j.get('not_code', [])]
        self.path = os.path.join(here, j['obj']) if j.get('obj') else None; self.obj = B.Obj(self.path) if self.path else None
        self.communals = {}                                              # of an object of yours: name -> address in the exe
    def has(self, a): return any(lo <= a < hi for lo, hi in self.range.values())

def place_virtual(pe, o, names, lo, hi):
    """Where the functions of an object of bcc32 5.3 or later stand: the static ones first, then every other one in object order at a multiple
    of 4; one that nothing refers to is left out by the linker. -> (what they use, [(name, length, start, end)] of functions not found)"""
    after, used, wait, lost, r4 = lo, [], [], [], lambda x: (x + 3) // 4 * 4
    for name, seg, a, b in o.obj.own_functions():
        code, m, full = bytes(o.obj.data[seg][a:b]), {i - a for i in o.obj.mask.get(seg, ()) if a <= i < b}, r4(b - a)
        same = lambda v: lo <= v and v + len(code) <= hi and all(x == y for i, (x, y) in enumerate(zip(code, pe.read(v, len(code)))) if i not in m)
        at = next((v for v in (after, after + sum(w[1] for w in wait)) if same(v)), None)
        if at is None and seg != '_TEXT':                                # further on, if there is only one such place
            h = [x for x in F.search(pe, code, m) or [] if after <= x < hi]; at = h[0] if len(h) == 1 else None
        if at is None: wait.append((name, full)); continue
        lost += [(n, k, after, at) for n, k in wait]; wait = []; after = at + full
        if name != B.STATICS: names[name] = at
        used += F.targets(pe, o.obj, seg, a, at, b - a)
    return used, lost + [(n, k, after, hi) for n, k in wait]

def own_names(pe, o, names):
    """Names and addresses that one of your objects gives. -> [(start, end)] pad bytes after its segments"""
    r4 = lambda x: (x + 3) // 4 * 4
    pads, used, base = [], [], {KIND[k][0]: v[0] for k, v in o.range.items()}
    for k, (seg, cls) in KIND.items():
        n = o.obj.seglen.get(seg, 0)
        if n and k not in o.range: sys.exit('%s has %d bytes of %s, but the project gives it no "%s" range (find_in_exe.py prints where it starts)' % (o.path, n, seg, k))
        if k not in o.range: continue
        lo, hi = o.range[k]
        com = sum(r4(o.obj.communals[c]) for c, s in o.obj.communal_seg.items() if s == seg)      # inline functions, vtables, type data
        if com:                                                          # an earlier object may already have some of them
            if not r4(n) <= r4(hi - lo) <= r4(n) + com: print('%s: %s bytes of %s, the range has %d: everything after it will move' % (o.name, 'at most %d' % (r4(n) + com) if o.obj.virtual else '%d to %d' % (r4(n), r4(n) + com), seg, hi - lo))
        elif r4(n) != r4(hi - lo): print('%s: %d bytes of %s, the range has %d: everything after it will move' % (o.name, n, seg, hi - lo))
        else: pads.append((lo + n, lo + (n + 3) // 4 * 4))
    code, mask = bytes(o.obj.data.get('_TEXT', b'')), o.obj.mask.get('_TEXT', set())
    after = base.get('_TEXT', 0)                                         # where the next function must start, going by the last one placed
    lost = []
    if o.obj.virtual and 'code' in o.range:
        t, lost = place_virtual(pe, o, names, *o.range['code'])
        for kind, s, v in t:
            used.append((kind if s not in o.obj.communals else 'seg', s, v))
            if kind == 'ext' and s not in o.obj.communals: names[s] = v
    for name, a, b in o.obj.functions() if not o.obj.virtual else ():
        full = r4(b) - a
        while b > a and code[b - 1] in (0x90, 0) and b - 1 not in mask: b -= 1
        at = base['_TEXT'] + a; m = {i - a for i in mask if a <= i < b}
        same = lambda v: all(x == y for i, (x, y) in enumerate(zip(code[a:b], pe.read(v, b - a))) if i not in m)
        if not same(at):
            h = [x for x in F.search(pe, code[a:b], m) or [] if o.range['code'][0] <= x < o.range['code'][1]]
            if len(h) != 1: print('%s: %s differs from the exe (0x%x)' % (o.name, name, after)); names[name] = after; after += full; continue
            at = h[0]
        names[name] = at; after = at + full
        for kind, t, v in F.targets(pe, o.obj, '_TEXT', a, at, b - a):
            used.append((kind if t not in o.obj.communals else 'seg', t, v))
            if kind == 'ext' and t not in o.obj.communals: names[t] = v
    for name, (seg, off) in o.obj.publics.items():
        if seg in base and seg != '_TEXT': names[name] = base[seg] + off
    if 'data' in o.range:
        for kind, t, v in F.targets(pe, o.obj, '_DATA', 0, base['_DATA'], len(o.obj.data.get('_DATA', b''))):
            used.append(('seg', t, v))
            if kind == 'ext' and t not in o.obj.communals and pe.base <= v < pe.base + pe.size_of_image: names.setdefault(t, v)
    todo, seen = [(s, v) for k, s, v in used if k == 'seg' and s in o.obj.communals], set()
    while todo:                                                          # inline functions, vtables, type data: what they use in turn
        c, v = todo.pop()
        if c in seen: continue
        o.communals[c] = v
        if o.obj.is_own(c) and 'code' in o.range and o.range['code'][0] <= v < o.range['code'][1]: seen.add(c); names.setdefault(c, v); continue
        seen.add(c); names.setdefault(c, v); n = len(o.obj.data.get(c, b''))
        body, cm = bytes(o.obj.data.get(c, b'')), o.obj.mask.get(c, set())
        if any(x != y for i, (x, y) in enumerate(zip(body, pe.read(v, n))) if i not in cm): print('%s: %s differs from the exe' % (o.name, c)); continue
        for kind, t, w in F.targets(pe, o.obj, c, 0, v, n):
            if kind == 'ext' and t not in o.obj.communals: names[t] = w
            elif t in o.obj.communals: todo.append((t, w))
    room = {}
    for name, n, start, end in lost:                                     # functions of a 5.5 object that did not match
        v = o.communals.get(name, room.get(start, start))                # a caller knows its address; else count on from the last one placed
        if name in o.communals and not o.range['code'][0] <= v < o.range['code'][1]: continue      # an inline function that another object holds
        if end - start < 4: print('%s: %s is not in the exe; the linker leaves out a function that nothing refers to' % (o.name, name)); continue
        print('%s: %s differs from the exe (0x%x)' % (o.name, name, v)); room[start] = v + n
        if name != B.STATICS: names[name] = v
    return pads

def tables(pe, names, o):
    """The _INIT_ and _EXIT_ records (static constructors, destructors) of one object that is cut out"""
    out = []
    for seg, cls, a, b in (('_INIT_', 'INITDATA', '*init', '*initend'), ('_EXIT_', 'EXITDATA', '*exit', '*exitend')):
        if a not in names or b not in names: continue
        rec = [(pe.read(x, 2), pe.u32(x + 2)) for x in range(names[a], names[b] - 5, 6)]
        rec = [(t[0], t[1] - (2 if seg == '_EXIT_' else 0), f) for t, f in rec if o.has(f)]      # ILINK32 adds 2 to the priority of _EXIT_ records
        if rec: out.append(delink.Seg(seg, cls, 0x49, 0, 0, records=rec))
    return out

def cut(dpe, pe, o, names, others, made):
    """The bytes of one object cut out of the exe. MADE: addresses that got a made-up name, {address: name}, shared by all objects"""
    segs = [delink.Seg(*KIND[k], 0xA9, lo, hi - lo, bss=k == 'bss', nodis=o.nodis if k == 'code' else ()) for k, (lo, hi) in o.range.items()] + tables(pe, names, o)
    real = {k: v for k, v in names.items() if not k.startswith('*')}
    ext = {v: k for k, v in list(made.items())}; ext = {v: k for k, v in sorted(ext.items())}
    ext.update({v: k for k, v in sorted(real.items(), reverse=True)}); ext = {v: k for v, k in ext.items() if not o.has(v)}
    pubs = sorted((k, v) for k, v in real.items() if o.has(v)) + sorted((k, v) for v, k in made.items() if o.has(v) and v not in real.values())
    miss, warn = [], []
    data = delink.delink_tu(dpe, o.name + '.cpp', segs, ext, pubs, warn, misses=miss)
    return data, [v for s, v, g in miss], dict(delink.delink_tu.unnamed_rel), warn

def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project'); ap.add_argument('--ilink', default=os.environ.get('ILINK32', 'ilink32')); ap.add_argument('--out', default='relink_out')
    a = ap.parse_args(argv); j = load(a.project); here = os.path.dirname(os.path.abspath(a.project)); p = lambda x: os.path.join(here, x)
    for k in ('exe', 'names', 'startup', 'libs', 'objects'):
        if not j.get(k): sys.exit('%s has no "%s" (run without arguments to see the format)' % (a.project, k))
    pe, dpe = B.PE(p(j['exe'])), delink.PE(p(j['exe'])); objs = [Object(x, here) for x in j['objects']]
    if not dpe.relocs: sys.exit('%s has no .reloc section: without it nobody knows which numbers are addresses, and it cannot be cut up' % j['exe'])
    for k in KIND:
        r = sorted((o.range[k], o.name) for o in objs if k in o.range)
        for (x, n), (y, m) in zip(r, r[1:]):
            if y[0] < x[1]: sys.exit('the "%s" ranges of %s and %s overlap' % (k, n, m))
        if [n for x, n in r] != [o.name for o in objs if k in o.range]: sys.exit('the objects are not in the order of their "%s" addresses: %s' % (k, ' '.join(n for x, n in r)))
    names = {k: num(v, k) for k, v in load(p(j['names'])).items()}; pads = []; made = {}
    for o in objs:
        if o.obj: pads += own_names(pe, o, names)
    theirs = [o for o in objs if not o.obj]; known = set(names.values())
    for o in theirs:                                                     # addresses one cut-out object uses in another
        for r in (x for k in ('code', 'data') if k in o.range for x in dpe.relocs_in(*o.range[k])):
            v = pe.u32(r)
            if v not in known and not o.has(v) and any(q.has(v) for q in theirs): made[v] = '_at_%x' % v
    done = {}
    for _ in range(3):
        again = False
        for o in theirs:
            done[o.name] = r = cut(dpe, pe, o, names, theirs, made)
            for v in r[2]:
                if v not in made and any(q.has(v) for q in theirs): made[v] = '_at_%x' % v; again = True
        if not again: break
    bad = False
    for o in theirs:
        for v in sorted(set(done[o.name][1])): print('%s uses address 0x%x, which has no name: add one to %s, or make a range larger' % (o.name, v, j['names'])); bad = True
        for v in sorted(done[o.name][2]):
            q = next((q for q in objs if q.has(v)), None); bad = True
            print('%s calls 0x%x, which has no name%s' % (o.name, v, ': your %s must define a function there (or give data between functions as "not_code")' % q.name if q else
                  ': a library function that was not recognised (add its name to %s), or data read as code (give it as "not_code")' % j['names']))
        for w in done[o.name][3]:
            m = re.match(r'.* at (0x\w+): (0x\w+) is inside/after symbol (\S+) \((\S+)\)', w); t = int(m.group(2), 16) if m else 0
            if m and pe.sections[0][1] <= t < pe.sections[0][1] + pe.sections[0][4]:
                print('note: %s uses 0x%x in library code, linked as %s%s. If a library function starts there, name it in %s' % (o.name, t, m.group(3), m.group(4), j['names']))
    if bad: sys.exit('not linked')
    os.makedirs(a.out, exist_ok=True); exe = os.path.basename(j['exe']); mapname = os.path.splitext(exe)[0] + '.map'
    if os.path.abspath(os.path.join(a.out, exe)) == os.path.abspath(p(j['exe'])): sys.exit('the output folder is the folder of the original exe: give another with --out')
    # ILINK32 is incremental: with its state files (.ilc .ild .ilf .ils) from a link a moment ago it takes the OLD object without a word
    for f in [exe, mapname] + [os.path.splitext(exe)[0] + x for x in ('.ilc', '.ild', '.ilf', '.ils', '.tds')]:
        if os.path.exists(os.path.join(a.out, f)): os.remove(os.path.join(a.out, f))
    for o in objs:
        if o.obj:                                                        # a copy that a cut-out object already holds must not come twice
            twice = {c for c, v in o.communals.items() if any(q.has(v) for q in theirs)}
            open(os.path.join(a.out, o.name + '.obj'), 'wb').write(omf_write.drop_communals(B.read_file(o.path), twice))
        else: open(os.path.join(a.out, o.name + '.obj'), 'wb').write(done[o.name][0])
    res = j.get('resources')
    if res == 'from-exe': exe_to_res.write_res(exe_to_res.read_resources(pe), os.path.join(a.out, 'program.res'))
    elif res: shutil.copyfile(p(res), os.path.join(a.out, 'program.res'))
    lines = ['-L%s %s %s+' % (j.get('libdir', 'C:\\BC5\\LIB'), j.get('link_flags', '-c -m -M -s -Tpe -ap'), j['startup'])]
    lines += [o.name + '.obj+' for o in objs[:-1]] + [objs[-1].name + '.obj', exe, mapname, j['libs'], ''] + (['program.res'] if res else [])
    open(os.path.join(a.out, 'link.rsp'), 'w', newline='').write('\r\n'.join(lines) + '\r\n')
    cmd = [os.path.abspath(a.ilink)] if os.path.exists(a.ilink) else shlex.split(a.ilink, posix=os.name != 'nt')
    try: r = subprocess.run(cmd + ['@link.rsp'], cwd=a.out, capture_output=True, text=True, errors='replace')
    except OSError as e: sys.exit('cannot run the linker %s: %s' % (a.ilink, e.strerror))
    log = r.stdout + r.stderr; msg = [l for l in log.splitlines() if re.search(r'error|warning|fatal|not found', l, re.I)]
    for l in msg[:12]: print(l)
    new = os.path.join(a.out, exe)
    if any(re.search(r'error|fatal', l, re.I) for l in msg): sys.exit('the link failed; nothing was compared')
    if not os.path.exists(new): sys.exit('the linker made no exe' + ('' if msg else ':\n' + log[-600:]))
    now = cmp_exe.read_map(os.path.join(a.out, mapname)); print('linked %s: %d objects of yours, %d cut out' % (new, len(objs) - len(theirs), len(theirs)))
    ok = cmp_exe.compare(p(j['exe']), new, now, pads)
    if not ok:
        moved = sorted((v, k, now[k]) for k, v in names.items() if k in now and now[k] != v and not k.startswith('*'))
        if moved: v, k, w = moved[0]; print('first name that moved: %s, 0x%x in the original, 0x%x now (%+d bytes). The cause is just before it' % (k, v, w, w - v))
    return 0 if ok else 1

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
