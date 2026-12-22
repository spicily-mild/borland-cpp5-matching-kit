# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Delink: cut one object file back out of a finished exe, so that it can be linked again beside your own code.

usage: python3 -I tools/delink.py program.exe spec.json out.obj

spec.json says what the object contains (numbers may be "0x401108" or plain):
  {"name": "main.cpp",
   "segments":  [{"name": "_TEXT", "class": "CODE", "start": "0x401108", "length": 143, "data": [["0x401190", "0x401197"]]},
                 {"name": "_DATA", "class": "DATA", "start": "0x40b0e8", "length": 104},
                 {"name": "_BSS",  "class": "BSS",  "start": "0x40c000", "length": 16}],
   "externals": {"_printf": "0x4043ac"},          names and addresses of things OUTSIDE this object that it uses
   "publics":   {"_main": "0x401108"}}            names in this object that other objects use
"data" (optional) lists ranges inside a code segment that are not instructions: jump tables, constants, type descriptors.

How it works: the bytes are copied; every absolute address (the exe's .reloc section lists them all) and every call or jump
that leaves the object becomes a fixup again, so the linker can fill in new addresses. An address with no name in the spec stops
the run and is printed. The exe must still have its .reloc section. Needs capstone (pip install capstone).
Limit: one object at a time; startup/exit tables (_INIT_, _EXIT_) and communals are not cut out by this command line."""
import sys, os, struct, collections, json, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omf_write as omf, borland_omf

class Seg:
    def __init__(self, name, cls, attr, start, length, bss=False, nodis=(), records=None, sweep=None):
        # records: synthetic segment made of 6-byte startup-table records [(type, priority, function address)], no byte range in the exe
        # sweep: [(start, end)] ranges to disassemble (function by function); default: the whole segment minus nodis
        # nodis: [(start, end)] data inside a code segment (Borland puts type descriptors `__tpdsc__` after the code): not disassembled
        self.name, self.cls, self.attr, self.start, self.length, self.bss, self.nodis = name, cls, attr, start, length, bss, list(nodis)
        self.records = records; self.sweep = sweep
        if records is not None: self.length = 6 * len(records)
    @property
    def end(self): return self.start + self.length
    @property
    def synthetic(self): return self.records is not None
    @property
    def is_code(self): return self.cls == 'CODE'

class PE:
    def __init__(self, path):
        self.d = borland_omf.read_exe(path); d = self.d
        pe = struct.unpack_from('<I', d, 0x3c)[0]; n = struct.unpack_from('<H', d, pe + 6)[0]; opt = struct.unpack_from('<H', d, pe + 20)[0]
        self.base = struct.unpack_from('<I', d, pe + 52)[0]; self.pe = pe
        self.secs = []
        for i in range(n):
            o = pe + 24 + opt + 40 * i; nm = d[o:o + 8].rstrip(b'\0').decode()
            vs, va, rs, rp = struct.unpack_from('<IIII', d, o + 8); self.secs.append((nm, self.base + va, vs, rp, rs))
        ra, rsz = struct.unpack_from('<II', d, pe + 24 + 96 + 5 * 8)
        rp = next((s[3] for s in self.secs if s[0] == '.reloc'), 0); self.relocs = []; pos = rp
        while rp and pos < rp + rsz:
            pg, bs = struct.unpack_from('<II', d, pos)
            if bs < 8: break
            for k in range((bs - 8) // 2):
                e = struct.unpack_from('<H', d, pos + 8 + 2 * k)[0]
                if e >> 12 == 3: self.relocs.append(self.base + pg + (e & 0xfff))
            pos += bs
        # .reloc keeps the order in which the linker processed the fixups (page by page): that order is what a delinked object must
        # reproduce, so remember it before sorting for range queries
        self.reloc_order = {a: k for k, a in enumerate(self.relocs)}
        self.relocs.sort()
    def relocs_in(self, lo, hi):
        """Relocation addresses in [lo, hi) in .reloc table order."""
        a, b = bisect.bisect_left(self.relocs, lo), bisect.bisect_left(self.relocs, hi)
        return sorted(self.relocs[a:b], key=self.reloc_order.__getitem__)
    def read(self, va, n):
        for nm, b, vs, rp, rs in self.secs:
            if b <= va < b + vs:
                have = max(0, min(n, rs - (va - b))) if va - b < rs else 0
                return self.d[rp + va - b: rp + va - b + have] + b'\0' * (n - have)
        raise ValueError('address %#x not in the image' % va)
    def u32(self, va): return struct.unpack('<I', self.read(va, 4))[0]
    def uninitialised_fields(self):
        """File offsets of the bytes ILINK32 leaves uninitialised (leaked linker memory; they differ between links of the same
        objects whenever the objects' other content differs): the PE timestamp, the relocation/line-number pointer fields of every
        section header (12 bytes each), TimeDateStamp + ForwarderChain of every import descriptor (8 bytes each), and the pad byte after
        every odd-length DLL / import name. Also the time stamp in every resource folder (the time of the link)."""
        d, pe = self.d, self.pe; n = struct.unpack_from('<H', d, pe + 6)[0]; opt = struct.unpack_from('<H', d, pe + 20)[0]
        m = set(range(pe + 8, pe + 12))
        for i in range(n):
            o = pe + 24 + opt + 40 * i; m.update(range(o + 0x18, o + 0x24))
        a, sz = struct.unpack_from('<II', d, pe + 24 + 96 + 8)
        def off(r):
            for nm, b, vs, rp, rs in self.secs:
                if b - self.base <= r < b - self.base + max(vs, rs): return rp + r - (b - self.base)
        if a:
            o = off(a)
            while struct.unpack_from('<I', d, o + 12)[0]:
                m.update(range(o + 4, o + 12))                               # TimeDateStamp, ForwarderChain
                e = off(struct.unpack_from('<I', d, o + 12)[0]); n = d.index(b'\0', e)
                if (n - e + 1) % 2: m.add(n + 1)                             # pad byte after an odd-length DLL name
                k = 0; fo = off(struct.unpack_from('<I', d, o)[0] or struct.unpack_from('<I', d, o + 16)[0])
                while struct.unpack_from('<I', d, fo + 4 * k)[0]:
                    v = struct.unpack_from('<I', d, fo + 4 * k)[0]
                    if not v & 0x80000000:
                        e = off(v); n = d.index(b'\0', e + 2)
                        if (n - e - 2 + 1) % 2: m.add(n + 1)                 # pad byte after an odd-length import name
                    k += 1
                o += 20
        ra = struct.unpack_from('<I', d, pe + 24 + 96 + 16)[0]                # resource folders: the time of the link
        root = off(ra) if ra else None; todo = [root] if ra else []
        while todo:
            o = todo.pop(); m.update(range(o + 4, o + 8))
            for i in range(sum(struct.unpack_from('<HH', d, o + 12))):
                e = struct.unpack_from('<I', d, o + 20 + 8 * i)[0]
                if e & 0x80000000: todo.append(root + (e & 0x7fffffff))
        return m
    def section(self, name): return next(s for s in self.secs if s[0] == name)

def delink_tu(pe, name, segments, ext_syms, publics, warnings=None, exports=(), misses=None):
    warnings = warnings if warnings is not None else []
    misses = misses if misses is not None else []
    segs = segments
    def seg_of(a):
        for i, s in enumerate(segs):
            if not s.synthetic and s.start <= a < s.end: return i
        return None
    data = {}
    for i, s0 in enumerate(segs):
        if s0.bss: continue
        if s0.synthetic: data[i] = bytearray(b''.join(bytes([t, p_, 0, 0, 0, 0]) for t, p_, f in s0.records))
        else: data[i] = bytearray(pe.read(s0.start, s0.length))
    # a synthetic segment has no address range: its fixups (the function pointer of each record) are given directly
    synth_fix = {i: [(6 * k + 2, f) for k, (t, p_, f) in enumerate(s0.records)] for i, s0 in enumerate(segs) if s0.synthetic}
    syms_sorted = sorted(ext_syms)
    def ext_for(addr, what):
        """(name, addend): exact symbol, else the nearest symbol below within 64 KB (an offset into it)."""
        if addr in ext_syms: return ext_syms[addr], 0
        k = bisect.bisect_right(syms_sorted, addr) - 1
        if k >= 0 and addr - syms_sorted[k] < 0x10000:
            warnings.append('%s: %#x is inside/after symbol %s (+%#x)' % (what, addr, ext_syms[syms_sorted[k]], addr - syms_sorted[k]))
            return ext_syms[syms_sorted[k]], addr - syms_sorted[k]
        raise KeyError('no symbol for %#x (%s)' % (addr, what))
    externs = []; ext_idx = {}
    def ext(nm):
        if nm not in ext_idx: externs.append(nm); ext_idx[nm] = len(externs)
        return ext_idx[nm]
    unnamed_rel = collections.Counter(); rel_taken = collections.defaultdict(set)
    fix = collections.defaultdict(list)       # seg index -> [(offset, m, tm, tdatum_or_name)]  (resolved to indices at emit time)
    covered = collections.defaultdict(set)    # seg index -> operand byte offsets covered by decoded instructions
    # 1. absolute relocations inside segments
    jobs = []                                              # (segment index, offset, value) absolute pointers
    for i0, s0 in enumerate(segs):
        if s0.bss: continue
        if s0.synthetic: jobs += [(i0, off, f) for off, f in synth_fix[i0]]; continue
        for r in pe.relocs_in(s0.start, s0.end): jobs.append((i0, r - s0.start, pe.u32(r)))
    for i, off, v in jobs:
        t = seg_of(v)
        if t is not None:
            fix[i].append((off, 1, 0, t)); struct.pack_into('<I', data[i], off, v - segs[t].start)
        else:
            try: nm, add = ext_for(v, 'abs reloc at %#x' % (segs[i].start + off))
            except KeyError as e:
                misses.append((segs[i].start + off if not segs[i].synthetic else -1, v, segs[i].name)); continue
            fix[i].append((off, 1, 2, nm)); struct.pack_into('<I', data[i], off, add)
    abs_locs = {segs[i].start + off + k for i, off, v in jobs if not segs[i].synthetic for k in range(4)}
    # 2. rel32 calls/jumps leaving the TU, from a linear sweep of the code segments
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.detail = True
    for i, s in enumerate(segs):
        if not s.is_code: continue
        pieces = list(s.sweep) if s.sweep else [(s.start, s.end)]
        for a0, b0 in sorted(s.nodis):
            nxt = []
            for p0, p1 in pieces:
                if b0 <= p0 or a0 >= p1: nxt.append((p0, p1)); continue
                if p0 < a0: nxt.append((p0, a0))
                if b0 < p1: nxt.append((b0, p1))
            pieces = nxt
        relset = {r - s.start for r in pe.relocs_in(s.start, s.end) if not any(a0 <= r < b0 for a0, b0 in s.nodis)}
        def sweep_piece(p0, p1):
            """Linear sweep that resynchronises: capstone's disasm stops at the first undecodable byte, so skip one byte and go on."""
            code = bytes(pe.read(p0, p1 - p0)); o = 0
            while o < len(code):
                n = 0
                for ins in md.disasm(code[o:], p0 + o):
                    n += ins.size; yield ins
                o += n
                if o < len(code): o += 1                          # skip the undecodable byte and resynchronise
        for p0, p1 in pieces:
            for ins in sweep_piece(p0, p1):
                op = ins.bytes[0]
                off = ins.address - s.start
                rel_at = None
                if op in (0xE8, 0xE9) and ins.size == 5: rel_at = 1
                elif op == 0x0F and 0x80 <= ins.bytes[1] <= 0x8F and ins.size == 6: rel_at = 2
                enc = ins.encoding
                if enc.imm_offset: covered[i].update(range(off + enc.imm_offset, off + enc.imm_offset + enc.imm_size))
                if enc.disp_offset: covered[i].update(range(off + enc.disp_offset, off + enc.disp_offset + enc.disp_size))
                if rel_at is None: continue
                disp = struct.unpack_from('<i', ins.bytes, rel_at)[0]; target = (ins.address + ins.size + disp) & 0xffffffff
                if seg_of(target) is not None: continue      # stays inside the TU: relative bytes are preserved by contiguity
                if target not in ext_syms:                       # not a known symbol: data decoded as code, or an unnamed target
                    unnamed_rel[target] += 1; continue
                if any(off + rel_at + k in rel_taken[i] or (s.start + off + rel_at + k) in abs_locs for k in range(4)): continue
                rel_taken[i].update(range(off + rel_at, off + rel_at + 4))
                fix[i].append((off + rel_at, 0, 2, ext_syms[target])); struct.pack_into('<I', data[i], off + rel_at, 0)
        stray = [o for o in relset if o not in covered[i]]
        if stray: warnings.append('%s: %d .reloc entries not on a decoded operand (data in code or sweep drift), first at %#x'
                                  % (s.name, len(stray), s.start + min(stray)))
    if unnamed_rel: warnings.append('rel32 targets outside the TU with no symbol (data decoded as code, or unnamed): %d distinct, %d sites' % (len(unnamed_rel), sum(unnamed_rel.values())))
    delink_tu.unnamed_rel = unnamed_rel
    # 3. object records
    big = any(s.length >= 0x10000 for s in segs)
    # LNAMES in bcc32's order: first segment name and class, then '' (the overlay name), then each further segment's name and class,
    # with DGROUP right after the first DATA-class segment
    ordered = []
    for s in segs:
        for x in (s.name, s.cls):
            if x not in ordered: ordered.append(x)
        if '' not in ordered: ordered.append('')
        if s.cls == 'DATA' and 'DGROUP' not in ordered: ordered.append('DGROUP')
    if 'DGROUP' not in ordered and any(s.cls == 'BSS' for s in segs): ordered.append('DGROUP')
    ln = lambda x: ordered.index(x) + 1
    o = omf.theadr(name) + omf.lnames(ordered)
    for s in segs: o += omf.segdef(s.attr, s.length, ln(s.name), ln(s.cls), ln(''), big=big)
    dg = [k + 1 for k, s in enumerate(segs) if s.cls in ('DATA', 'BSS')]
    if dg: o += omf.grpdef(ln('DGROUP'), sorted(dg, key=lambda k: segs[k - 1].cls != 'BSS'))   # bcc32: _BSS first, then _DATA
    ext_pending = len(o)
    # EXTDEF must come before the fixups that use it: collect names first (deterministic order of first use, by segment then offset)
    for i in sorted(fix):
        for off, m, tm, tgt in sorted(fix[i]):
            if tm == 2: ext(tgt)
    # one EXTDEF record per 1000 bytes of names: ILINK32 stops on a record of 32,768 bytes or more
    ex_, sz_ = [], 0
    for n in externs:
        if ex_ and sz_ + len(n) + 2 > 1000: o += omf.extdef(ex_); ex_, sz_ = [], 0
        ex_.append((n, 0)); sz_ += len(n) + 2
    if ex_: o += omf.extdef(ex_)
    pubs = {}
    for nm, a in publics:
        i = seg_of(a)
        if i is None: raise ValueError('public %s at %#x is outside the TU' % (nm, a))
        pubs.setdefault(i, []).append((nm, a - segs[i].start, 0))
    for i in sorted(pubs):                                               # PUBDEF records split the same way (same limit)
        pb_, sz_ = [], 0
        for e_ in pubs[i]:
            if pb_ and sz_ + len(e_[0]) + 6 > 1000: o += omf.pubdef(0, i + 1, pb_, big=big); pb_, sz_ = [], 0
            pb_.append(e_); sz_ += len(e_[0]) + 6
        if pb_: o += omf.pubdef(0, i + 1, pb_, big=big)
    for nm in exports: o += omf.encode(0x88, bytes([0x40, 0xA0, 0x02, 0x00, len(nm)]) + nm.encode('latin1') + b'\0')
    for i, s in enumerate(segs):
        if s.bss: continue
        fl = list(fix.get(i, []))                           # insertion order = .reloc table order (absolute), then rel32
        starts = sorted(x[0] for x in fl); c0 = 0
        while c0 < s.length:
            c1 = min(c0 + 1024, s.length)
            for x in starts:                                # never split the 4 bytes of a fixup over two records
                if x < c1 < x + 4: c1 = x
            o += omf.ledata(i + 1, c0, bytes(data[i][c0:c1]), big=big)
            fx = [(m, 9, off - c0, 5, None, tm, (tgt + 1) if tm == 0 else ext_idx[tgt], None) for off, m, tm, tgt in fl if c0 <= off < c1]
            if fx: o += omf.fixupp32(fx)
            c0 = c1
    o += omf.encode(0x8B, bytes([0]))
    return o

def main(a):
    if len(a) != 3: sys.exit(__doc__)
    num = lambda x: int(x, 0) if isinstance(x, str) else x
    pe = PE(a[0])
    if not pe.relocs: sys.exit('%s has no .reloc section: without it nobody knows which numbers are addresses, and it cannot be delinked' % a[0])
    try: j = json.loads(borland_omf.read_file(a[1]))
    except ValueError as e: sys.exit('%s is not valid JSON: %s' % (a[1], e))
    segs = [Seg(s['name'], s['class'], 0xA9, num(s['start']), num(s['length']), bss=s['class'] == 'BSS',
                nodis=[(num(x), num(y)) for x, y in s.get('data', [])]) for s in j['segments']]
    warn, miss = [], []
    o = delink_tu(pe, j['name'], segs, {num(v): k for k, v in j.get('externals', {}).items()}, [(k, num(v)) for k, v in j.get('publics', {}).items()], warn, misses=miss)
    for w in warn: print('warning: ' + w)
    for site, v, seg in miss: print('no name for address 0x%x (used at 0x%x in %s)' % (v, site, seg))
    for t, n in sorted(delink_tu.unnamed_rel.items()): print('no name for call/jump target 0x%x (%d uses)' % (t, n))
    if miss or delink_tu.unnamed_rel: sys.exit('not written: add these to "externals" (or mark data inside code with "data")')
    open(a[2], 'wb').write(o); print('wrote %s, %d bytes' % (a[2], len(o)))

if __name__ == '__main__': main(sys.argv[1:])
