# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
# adapted from a private project; paths are arguments
"""Minimal reader for Borland C++ 5.0x (bcc32) OMF objects and Win32 PE images. Standard library only.

Adapted from a private project; paths are arguments. Module only: no command line (import it).

Object model (what bcc32 5.02 writes, as measured in that project):
  - 16-bit record forms 0x98 SEGDEF / 0x90 PUBDEF / 0xA0 LEDATA with 32-bit fixups (0x9D); the 32-bit forms are read too.
  - Segments _TEXT (class CODE), _DATA, _BSS, plus Borland "virtual segments": every COMDEF (0xB0) entry is a communal
    (inline function, template member, vtable, type descriptor) whose bytes come in LEDATA records with segment index
    0x4000 + n (n = the entry's external index: COMDEF and EXTDEF names are counted together; bcc32 writes the COMDEFs first).
  - bcc32 5.3 and later (measured with 5.5.1) write EVERY function that way, so _TEXT holds only the static functions, and those have no name.
    An object of theirs does not say which functions were inline. obj.virtual tells the two kinds of object apart, by the compiler's name in
    the object (comment record, class 0); own_functions() reads both.
  - The addend lives in the data bytes. The reader skips a fixup displacement without applying it; the bcc32 5.02
    objects we read had none (measured on our objects only).
  - LIDATA (0xA2 with 16-bit, 0xA3 with 32-bit repeat counts; nested blocks) is expanded, and a FIXUPP that follows it is
    applied to every expanded copy of the fixed-up bytes (tested on TASM32 5.2 objects; the BC5.02 libraries test the expansion only: see TOOLS.md).
Not handled: 16-bit segment groups beyond reading GRPDEF indices, COMDAT (0xC2/0xC3, Microsoft-style; bcc32 5.02 did not
emit it in our objects), library (.lib) dictionaries. A .lib is a sequence of OMF modules: split it first if you need one.

API:
  obj = Obj(path)
    obj.segnames   [None, name1, ...]      segment names by SEGDEF index (duplicates keep their index in seg keys)
    obj.data       {seg: bytearray}        seg = segment name, or communal name for a virtual segment
    obj.mask       {seg: set(offsets)}     bytes covered by a fixup
    obj.fixups     [(seg, off, self_rel, kind, target, addend)]   kind 'ext' (target = symbol) or 'seg' (target = seg key)
    obj.publics    {name: (seg, off)}
    obj.communals  {name: declared length}; obj.communal_seg {name: the segment the linker puts it in}
    obj.translator, obj.virtual            the compiler's name; True when it is bcc32 5.3 or later
    obj.own_functions() -> [(name, seg, off, end)]     the functions of the source file, for either kind of object
    obj.functions(seg='_TEXT') -> [(name, off, end)]   publics of a segment in order; extent runs to the next public
  pe = PE(path)
    pe.base, pe.size_of_image, pe.sections [(name, va, vsize, rawptr, rawsize, characteristics)]
    pe.read(va, n) -> bytes (b'' outside raw data); pe.relocs(), pe.imports(), pe.entry
  strip_pad(b) -> b without trailing 0xCC / 0x90 / 0x00 (Borland pads functions to a dword)
"""
import re, struct, sys
STATICS = '(static functions, without names)'

def read_file(path):
    """The bytes of a file, or an exit with a plain message."""
    try: return open(path, 'rb').read()
    except OSError as e: sys.exit('cannot read %s: %s' % (path, e.strerror))

def read_exe(path):
    """The bytes of a 32-bit Windows exe or dll, or an exit that says what the file is instead."""
    d = read_file(path); pe = struct.unpack_from('<I', d, 0x3c)[0] if d[:2] == b'MZ' and len(d) > 0x40 else 0
    if d[:2] != b'MZ': sys.exit('%s is not an exe (it does not start with MZ)' % path)
    if d[pe:pe + 4] != b'PE\0\0' or struct.unpack_from('<H', d, pe + 4)[0] != 0x14c: sys.exit('%s is not a 32-bit x86 Windows exe (a DOS or 16-bit program?)' % path)
    return d

def check_obj(d, path):
    if d[:1] in (b'\x80', b'\x82'): return
    what = 'a library: only find_in_exe.py reads those' if d[:1] == b'\xf0' else 'a COFF object, made by a Microsoft or GNU compiler' if d[:2] == b'\x4c\x01' else 'an exe' if d[:2] == b'MZ' else 'empty' if not d else 'not an object file'
    sys.exit('%s is no Borland object (OMF); it is %s' % (path, what))

def records(d):
    """-> [(type, body)] (checksum dropped)"""
    out, pos = [], 0
    while pos + 3 <= len(d):
        t = d[pos]; ln = struct.unpack_from('<H', d, pos + 1)[0]
        out.append((t, d[pos + 3:pos + 3 + ln - 1])); pos += 3 + ln
    return out

def _idx(b, k):
    """OMF index field -> (value, next position)"""
    return (b[k], k + 1) if b[k] < 0x80 else (((b[k] & 0x7f) << 8) | b[k + 1], k + 2)

def _names(b):
    out, k = [], 0
    while k < len(b):
        n = b[k]; out.append(b[k + 1:k + 1 + n].decode('latin-1')); k += 1 + n
    return out

def _comdefs(b):
    """Borland COMDEF entries -> [(name, data_type, length)]"""
    out, k = [], 0
    def ln():
        nonlocal k
        x = b[k]; k += 1
        if x <= 0x80: return x
        n = {0x81: 2, 0x84: 3, 0x88: 4}[x]; v = int.from_bytes(b[k:k + n], 'little'); k += n; return v
    while k < len(b):
        n = b[k]; nm = b[k + 1:k + 1 + n].decode('latin-1'); k += 1 + n
        _, k = _idx(b, k)                                   # type index
        dt = b[k]; k += 1
        L = ln() * ln() if dt == 0x61 else ln()
        out.append((nm, dt, L))
    return out

# width in bytes of a fixup by OMF location type
_LOCW = {0: 1, 1: 2, 2: 2, 3: 4, 4: 1, 5: 2, 9: 4, 11: 6, 13: 4}

class Obj:
    def __init__(self, path, data=None):                       # data: the object's bytes, when they are not in a file of their own
        d = data if data is not None else read_file(path); check_obj(d, path)
        self.lnames = [None]; self.segnames = [None]; self.seglen = {}
        self.data = {}; self.mask = {}; self.fixups = []; self.publics = {}; self.communals = {}
        self.communal_seg = {}; self.translator = ''; self.virtual = False; self.externs = [None]; tthreads = {}; cur = None; led = b''
        def segkey(i):
            if i >= 0x4000: return self.externs[i - 0x4000] if i - 0x4000 < len(self.externs) else 'vseg#%d' % i
            return self.segnames[i] if i < len(self.segnames) else 'seg#%d' % i
        def put(seg, off, chunk):
            s = self.data.setdefault(seg, bytearray()); self.mask.setdefault(seg, set())
            if len(s) < off + len(chunk): s.extend(b'\0' * (off + len(chunk) - len(s)))
            s[off:off + len(chunk)] = chunk
        for t, b in records(d):
            big = t & 1; tt = t & 0xFE
            if tt == 0x96:
                self.lnames += _names(b)
            elif tt == 0x88 and len(b) > 2 and b[1] == 0:      # COMENT class 0: which compiler
                self.translator = b[3:3 + b[2]].decode('latin-1'); m = re.match(r'Borland C\+\+ (\d+)\.(\d+)', self.translator)
                self.virtual = bool(m) and (int(m.group(1)), int(m.group(2))) >= (5, 3)
            elif tt == 0x98:                                   # SEGDEF
                attr = b[0]; k = 1
                if attr >> 5 == 0: k += 3
                L = struct.unpack_from('<I' if big else '<H', b, k)[0]; k += 4 if big else 2
                ni, k = _idx(b, k); nm = self.lnames[ni]
                if nm in self.segnames: nm = '%s#%d' % (nm, len(self.segnames))
                self.segnames.append(nm); self.seglen[nm] = L
            elif tt == 0x8C:                                   # EXTDEF
                k = 0
                while k < len(b):
                    n = b[k]; self.externs.append(b[k + 1:k + 1 + n].decode('latin-1')); k += 1 + n; _, k = _idx(b, k)
            elif t == 0xB0:                                    # COMDEF (Borland: virtual segments)
                for nm, dt, L in _comdefs(b):
                    self.externs.append(nm); self.communals[nm] = L; self.communal_seg[nm] = segkey(dt)
            elif tt in (0x90, 0xB6):                           # PUBDEF / LPUBDEF
                _, k = _idx(b, 0); si, k = _idx(b, k)
                if si == 0: k += 2
                while k < len(b):
                    n = b[k]; nm = b[k + 1:k + 1 + n].decode('latin-1'); k += 1 + n
                    off = struct.unpack_from('<I' if big else '<H', b, k)[0]; k += 4 if big else 2
                    _, k = _idx(b, k)
                    self.publics[nm] = (segkey(si), off)
            elif tt == 0xA0:                                   # LEDATA
                si, k = _idx(b, 0)
                off = struct.unpack_from('<I' if big else '<H', b, k)[0]; k += 4 if big else 2
                led = b[k:]; cur = (segkey(si), off, None); put(cur[0], off, led)
            elif tt == 0xA2:                                   # LIDATA (A2: 16-bit repeat counts, A3: 32-bit)
                si, k = _idx(b, 0)
                off = struct.unpack_from('<I' if big else '<H', b, k)[0]; k += 4 if big else 2
                d0 = k                                         # fixup offsets count from here
                def block(k):                                  # -> (bytes, record offset of each byte, next k)
                    rep = struct.unpack_from('<I' if big else '<H', b, k)[0]; k += 4 if big else 2
                    cnt = struct.unpack_from('<H', b, k)[0]; k += 2
                    if cnt == 0:                               # block count 0: a counted content string
                        n = b[k]; return rep * bytes(b[k + 1:k + 1 + n]), rep * list(range(k + 1 - d0, k + 1 + n - d0)), k + 1 + n
                    out = b''; src = []
                    for _ in range(cnt):
                        x, y, k = block(k); out += x; src += y
                    return rep * out, rep * src, k
                out = b''; src = []
                while k < len(b):
                    x, y, k = block(k); out += x; src += y
                put(segkey(si), off, out)
                lid = {}                                       # record offset -> every expanded position
                for i, r in enumerate(src): lid.setdefault(r, []).append(i)
                led = out; cur = (segkey(si), off, lid)
            elif tt == 0x9C:                                   # FIXUPP
                k = 0
                while k < len(b):
                    b0 = b[k]
                    if not b0 & 0x80:                          # THREAD subrecord
                        k += 1; is_frame = (b0 >> 6) & 1; meth = (b0 >> 2) & 7; v = 0
                        if not is_frame or meth < 3: v, k = _idx(b, k)
                        if not is_frame: tthreads[b0 & 3] = (meth & 3, v)
                        continue
                    loc = (b0 << 8) | b[k + 1]; k += 2
                    self_rel = not (loc >> 14) & 1; lt = (loc >> 10) & 0xf; dofs = loc & 0x3ff
                    fd = b[k]; k += 1
                    if not fd & 0x80 and (fd >> 4) & 7 < 3: _, k = _idx(b, k)       # explicit frame datum
                    if fd & 0x08: tm, td = tthreads.get(fd & 3, (None, 0))
                    else: tm = fd & 3; td, k = _idx(b, k)
                    if not fd & 0x04: k += 4 if big else 2                         # displacement
                    if cur is None: continue
                    seg, base, lid = cur
                    for p in (lid.get(dofs, []) if lid is not None else [dofs]):   # LIDATA: the fixup repeats with its byte
                        site = base + p
                        for x in range(_LOCW.get(lt, 4)): self.mask[seg].add(site + x)
                        add = struct.unpack_from('<I', led, p)[0] if lt in (9, 13) and p + 4 <= len(led) else 0
                        if tm == 2: self.fixups.append((seg, site, self_rel, 'ext', self.externs[td] if td < len(self.externs) else '?ext%d' % td, add))
                        elif tm == 0: self.fixups.append((seg, site, self_rel, 'seg', segkey(td), add))
                        else: self.fixups.append((seg, site, self_rel, 'other', str(td), add))

    def functions(self, seg='_TEXT'):
        """publics of SEG in offset order -> [(name, off, end)]; a static function without a public is part of the one before it"""
        lst = sorted((o, n) for n, (s, o) in self.publics.items() if s == seg)
        size = len(self.data.get(seg, b''))
        return [(n, o, lst[i + 1][0] if i + 1 < len(lst) else size) for i, (o, n) in enumerate(lst)]

    def own_functions(self):
        """[(name, seg, off, end)] of the functions of the source file, in object order. bcc32 5.2 and older: the publics of _TEXT.
        5.3 and later: the static functions as one block (they have no names), then every function in a virtual segment, inline ones and
        template members too, because the object does not tell them apart. Vtables and type descriptors never count."""
        out = [(n, '_TEXT', o, e) for n, o, e in self.functions()]
        if not self.virtual: return out
        n = min([x[2] for x in out] or [len(self.data.get('_TEXT', b''))])
        if n: out.insert(0, (STATICS, '_TEXT', 0, n))
        return out + [(c, c, 0, len(self.data[c])) for c in self.communals if self.is_own(c)]

    def is_own(self, c):
        """Is the communal C a function of an object whose functions all stand in virtual segments?"""
        return self.virtual and c in self.data and self.communal_seg.get(c, '').split('#')[0] == '_TEXT' and not c.startswith(('@$x', '@_$'))

    def find(self, sym):
        """-> (name, seg, off, end) of the function whose name contains SYM (an exact name wins, then a _TEXT function over
        communals: a substring also hits type descriptors and members of local classes; name a communal by a substring only it
        has, or exactly); also searches communals
        (bcc32 5.3 puts every function in its own virtual segment; 5.02 puts inline functions and template members there)"""
        cand = []
        for seg in self.data:
            if seg in self.communals:
                if sym in seg: cand.append((seg, seg, 0, len(self.data[seg])))
                continue
            for n, o, e in self.functions(seg):
                if sym in n and seg.split('#')[0] == '_TEXT': cand.append((n, seg, o, e))
        exact = [c for c in cand if c[0] == sym]
        code = [c for c in cand if c[1] not in self.communals or self.is_own(c[1])]    # a substring also hits type descriptors and members of local classes
        return exact or code or cand

class PE:
    def __init__(self, path):
        d = self.d = read_exe(path)
        pe = struct.unpack_from('<I', d, 0x3c)[0]
        n = struct.unpack_from('<H', d, pe + 6)[0]; opt = struct.unpack_from('<H', d, pe + 20)[0]
        self.base = struct.unpack_from('<I', d, pe + 52)[0]
        self.size_of_image = struct.unpack_from('<I', d, pe + 80)[0]
        self.linker_version = (d[pe + 26], d[pe + 27])
        self.timestamp = struct.unpack_from('<I', d, pe + 8)[0]
        self.sections = []
        for i in range(n):
            o = pe + 24 + opt + 40 * i
            name = d[o:o + 8].rstrip(b'\0').decode('latin-1')
            vs, va, rs, rp = struct.unpack_from('<IIII', d, o + 8)
            ch = struct.unpack_from('<I', d, o + 36)[0]
            self.sections.append((name, self.base + va, vs, rp, rs, ch))
        self.entry = self.base + struct.unpack_from('<I', d, pe + 40)[0]
        self.dirs = [struct.unpack_from('<II', d, pe + 24 + 96 + 8 * i) for i in range(struct.unpack_from('<I', d, pe + 24 + 92)[0])]
        self._relocs = None

    def relocs(self):
        """set of the addresses that hold an absolute address, from .reloc (empty when the exe has none)"""
        if self._relocs is None:
            self._relocs = set(); rva, size = self.dirs[5] if len(self.dirs) > 5 else (0, 0); b = self.read(self.base + rva, size) if size else b''; pos = 0
            while pos + 8 <= len(b):
                page, n = struct.unpack_from('<II', b, pos)
                if n < 8: break
                for k in range(pos + 8, min(pos + n, len(b) - 1), 2):
                    e = struct.unpack_from('<H', b, k)[0]
                    if e >> 12 == 3: self._relocs.add(self.base + page + (e & 0xfff))
                pos += n
        return self._relocs

    def u32(self, va):
        b = self.read(va, 4); return struct.unpack('<I', b)[0] if len(b) == 4 else None

    def text(self, va):
        b = self.read(va, 256); return b.split(b'\0')[0].decode('latin-1')

    def imports(self):
        """{address of the import table slot: name} (functions imported by number get no name)"""
        out = {}; rva = self.dirs[1][0] if len(self.dirs) > 1 else 0; o = self.base + rva
        while rva and self.u32(o + 12):
            look = self.base + (self.u32(o) or self.u32(o + 16)); slot = self.base + self.u32(o + 16)
            while self.u32(look):
                v = self.u32(look)
                if not v & 0x80000000: out[slot] = self.text(self.base + v + 2)
                look += 4; slot += 4
            o += 20
        return out

    def read(self, va, n):
        for name, b, vs, rp, rs, ch in self.sections:
            if b <= va < b + min(vs, rs):
                return self.d[rp + va - b: rp + va - b + min(n, b + min(vs, rs) - va)]
        return b''

def strip_pad(b):
    b = bytes(b)
    while b and b[-1] in (0xCC, 0x90, 0x00): b = b[:-1]
    return b
