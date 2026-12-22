# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Writes OMF objects in the record forms bcc32 5.02 uses (module only; delink.py uses it). Standard library only.

encode(type, body) adds length and checksum; theadr, lnames, segdef, grpdef, extdef, pubdef, ledata, fixupp32 and modend build the
records. Fixups are explicit, never threaded; the addend is in the data bytes. A record must stay below 32,768 bytes (ILINK32)."""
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
