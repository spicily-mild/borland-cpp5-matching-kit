# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Writes OMF objects in the record forms bcc32 5.02 uses (module only; delink.py and relink.py use it). Standard library only.

encode(type, body) adds length and checksum; theadr, lnames, segdef, grpdef, extdef, pubdef, ledata, fixupp32 and modend build the
records. drop_communals takes inline functions, vtables and type data out of an object. Fixups are explicit, never threaded; the addend is in the data bytes. A record must stay below 32,768 bytes (ILINK32)."""
import struct, sys, collections

def records(d):
    out = []; pos = 0
    while pos < len(d):
        t = d[pos]; ln = struct.unpack_from('<H', d, pos + 1)[0]
        out.append((t, d[pos + 3: pos + 3 + ln - 1], d[pos + 3 + ln - 1])); pos += 3 + ln
    return out

def encode(t, body):
    ln = len(body) + 1
    raw = bytes([t]) + struct.pack('<H', ln) + body
    return raw + bytes([(-sum(raw)) & 0xff])

def name(s):
    b = s.encode('latin1'); assert len(b) < 256; return bytes([len(b)]) + b
def index(i): return bytes([i]) if i < 128 else bytes([0x80 | (i >> 8), i & 0xff])

def theadr(s): return encode(0x80, name(s))
def lnames(l): return encode(0x96, b''.join(name(x) for x in l))
def segdef(attr, length, seg, cls, ovl, extra=b'', big=True):
    return encode(0x99 if big else 0x98, bytes([attr]) + extra + struct.pack('<I' if big else '<H', length) + index(seg) + index(cls) + index(ovl))
segdef32 = segdef
def extdef(l): return encode(0x8C, b''.join(name(n) + index(t) for n, t in l))
def pubdef(group, seg, l, base_frame=0, big=True):
    b = index(group) + index(seg) + (struct.pack('<H', base_frame) if seg == 0 else b'')
    return encode(0x91 if big else 0x90, b + b''.join(name(n) + struct.pack('<I' if big else '<H', o) + index(t) for n, o, t in l))
pubdef32 = pubdef
def ledata(seg, off, data, big=True): return encode(0xA1 if big else 0xA0, index(seg) + struct.pack('<I' if big else '<H', off) + data)
ledata32 = ledata
def grpdef(nameidx, comps): return encode(0x9A, index(nameidx) + b''.join(bytes([0xFF]) + index(c) for c in comps))
def fixupp32(fx):
    """fx: list of (seg_rel(M bit: 1 = segment-relative), loc_type, data_offset, frame_method, frame_datum or None,
    target_method, target_datum, displacement or None); explicit (non-threaded) fixups only."""
    b = b''
    for m, lt, dofs, fm, fd, tm, td, disp in fx:
        b += bytes([0x80 | (m << 6) | (lt << 2) | ((dofs >> 8) & 3), dofs & 0xff])
        p = 1 if disp is None else 0
        b += bytes([(fm << 4) | (p << 2) | (tm & 3)])
        if fm < 3: b += index(fd)
        b += index(td)
        if not p: b += struct.pack('<I', disp)
    return encode(0x9D, b)

def fixupp_items(body, big=True):
    """Split a FIXUPP body into ('thread', raw bytes) and ('fix', (m, lt, dofs, fm, fd, tm, td, disp, f_thread, t_thread)) items."""
    i = 0; out = []
    def idx():
        nonlocal i
        k = 2 if body[i] & 0x80 else 1; v = int.from_bytes(body[i:i + k], 'big') & (0x7fff if k == 2 else 0x7f); i += k; return v
    while i < len(body):
        b0 = body[i]
        if not b0 & 0x80:                                     # THREAD subrecord
            st = i; i += 1; frame = (b0 >> 6) & 1; meth = (b0 >> 2) & 7
            if (not frame) or meth < 3: idx()
            out.append(('thread', body[st:i])); continue
        loc = (b0 << 8) | body[i + 1]; i += 2
        fd = body[i]; i += 1
        f_thr = bool(fd & 0x80); t_thr = bool(fd & 0x08); fm = (fd >> 4) & 7; tm = fd & 3; p = (fd >> 2) & 1
        frame_d = None if f_thr or fm >= 3 else idx()
        targ_d = None if t_thr else idx()
        disp = None
        if not p: disp = int.from_bytes(body[i:i + (4 if big else 2)], 'little'); i += 4 if big else 2
        out.append(('fix', ((loc >> 14) & 1, (loc >> 10) & 0xf, loc & 0x3ff, fd, frame_d, targ_d, disp)))
    return out

def fixupp_encode(items, big=True):
    b = b''
    for kind, v in items:
        if kind == 'thread': b += v; continue
        m, lt, dofs, fd, frame_d, targ_d, disp = v
        loc = 0x8000 | (m << 14) | (lt << 10) | dofs
        b += struct.pack('>H', loc) + bytes([fd])
        if frame_d is not None: b += index(frame_d)
        if targ_d is not None: b += index(targ_d)
        if disp is not None: b += struct.pack('<I' if big else '<H', disp)
    return encode(0x9D if big else 0x9C, b)

def drop_communals(data, names):
    """The object without its own copies of the communals in NAMES (inline functions, template members, vtables, type data); what used them
    uses the external name instead. For an object linked beside another one that already holds these bytes.

    The entries are taken out and every index is renumbered; the real names become new externals behind the last one. (Leaving entries of
    length 0 in place is simpler, but ILINK32 then gave no room to a communal that was kept.)"""
    idx = lambda b, k: (b[k], k + 1) if b[k] < 128 else (((b[k] & 0x7f) << 8) | b[k + 1], k + 2)
    def comdefs(b):                                                        # -> [(name, raw entry)]
        out, k = [], 0
        while k < len(b):
            st = k; n = b[k]; nm = b[k + 1:k + 1 + n].decode('latin-1'); _, k = idx(b, k + 1 + n); dt = b[k]; k += 1
            for _ in range(2 if dt == 0x61 else 1):
                x = b[k]; k += 1 + ({0x81: 2, 0x84: 3, 0x88: 4}[x] if x > 0x80 else 0)
            out.append((nm, b[st:k]))
        return out
    recs = records(data); virt, count = {}, 0
    for t, b, _ in recs:
        if t == 0x8C:
            k = 0
            while k < len(b): _, k = idx(b, k + 1 + b[k]); count += 1
        elif t == 0xB0:
            for nm, raw in comdefs(b): count += 1; virt[count] = nm     # its segment is numbered 0x4000 + its external index
    gone = sorted(n for n, nm in virt.items() if nm in names)
    if not gone: return data
    kept = [n for n in range(1, count + 1) if n not in gone]; new = {n: k + 1 for k, n in enumerate(kept + gone)}; gone = set(gone)
    def target(method, i):
        """(method, index) of a fixup target after the change; method 0 = segment, 2 = external"""
        if method == 0 and i > 0x4000: return (2, new[i - 0x4000]) if i - 0x4000 in gone else (0, 0x4000 + new[i - 0x4000])
        return (2, new[i]) if method == 2 else (method, i)
    last = max(k for k, (t, b, _) in enumerate(recs) if t in (0x8C, 0xB0)); out, dropping = [], False
    for k, (t, b, _) in enumerate(recs):
        if t == 0xB0:
            b = b''.join(raw for nm, raw in comdefs(b) if nm not in names)
        elif t in (0xA0, 0xA1, 0xA2, 0xA3):
            i, at = idx(b, 0); dropping = i - 0x4000 in gone
            if dropping: continue
            if i > 0x4000: b = index(0x4000 + new[i - 0x4000]) + b[at:]
        elif t in (0x9C, 0x9D):
            items = []
            for kind, v in fixupp_items(b, t == 0x9D):
                if kind == 'thread':
                    if v[0] & 0x40: items.append((kind, v)); continue        # a frame thread
                    m, i = target((v[0] >> 2) & 3, idx(v, 1)[0]); items.append((kind, bytes([v[0] & ~0x0c | m << 2]) + index(i))); continue
                if dropping: continue
                m, lt, dofs, fd, frame, targ, disp = v
                if frame is not None:                                          # the frame of a communal: take the target's
                    if (fd >> 4) & 7 == 0 and frame > 0x4000 or (fd >> 4) & 7 == 2: fd = fd & ~0x70 | 5 << 4; frame = None
                if targ is not None: tm, targ = target(fd & 3, targ); fd = fd & ~3 | tm
                items.append((kind, (m, lt, dofs, fd, frame, targ, disp)))
            if items: out.append(fixupp_encode(items, t == 0x9D))
            continue
        if t != 0xB0 or b: out.append(encode(t, b))
        if k == last: g = sorted(gone); out += [extdef([(virt[n], 0) for n in g[i:i + 40]]) for i in range(0, len(g), 40)]
    return b''.join(out)
