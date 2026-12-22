#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
# adapted from a private project; paths are arguments
"""Compiled vs target-exe disassembly of one function, aligned, printing only the hunks that differ (with context).

Adapted from a private project; paths are arguments. Needs capstone (pip install capstone); otherwise standard library only.

usage: python3 -I funcdiff.py OBJ SYMBOL-SUBSTRING EXE ADDR [SIZE] [-C N] [-s|-S] [--slots]
  OBJ      a bcc32 OMF object; SYMBOL-SUBSTRING picks one public of _TEXT (an exact mangled name wins over substrings),
           or a communal (virtual segment: inline function, template member) by name
  EXE      the target PE; ADDR its virtual address of the function (hex); SIZE its extent in bytes (default: the compiled
           length; give the real extent when you know it, or a longer target function reads as a prefix match)
  Trailing 0xCC/0x90/0x00 are stripped on both sides (functions are dword-padded).
  Alignment is on normalised text: fixup bytes zeroed on the compiled side; on the target side immediates and displacements
  that fall inside the image (base .. base+SizeOfImage) are replaced; branch and call targets are not compared. So relocation
  and layout do not show as differences, and neither does a WRONG call or data target: a link checks those. When the text is
  equal, the bytes outside addresses are compared too, so a jump to another place in the function is found.
  A switch jump table (the dwords after `jmp [reg*4+table]`) is one line `jumptable N entries abc..`: each letter is the
  position of that case's code among the distinct targets, so a different pattern means the cases are in another source order.
  A sparse switch has a table of single bytes before it, shown as one line `bytetable`.
  -C N     lines of context around each hunk (default 2)
  -s       structural: also ignore which stack slot a local is in (`[ebp - N]`, `[esp + N]`, the frame size)
  -S       as -s, and ignore which general register is used (ebp included)
  --slots  no diff: the table of stack slots, compiled vs target, from the instructions that are equal under -s
           (bcc32 assigns slots by declaration order; a slot that moves by 4 or 12 marks where a local was added or swapped)
  First line: sizes, instruction counts and `similarity N%` (difflib ratio over normalised instructions).
  Exit 0 and the line `identical after normalisation` when nothing differs; exit 1 when different (or, with --slots,
  when the -s view differs). -h/--help prints this text and exits 0.
A match under -s or -S is NOT a byte match: judge spellings with the strict form (no flag)."""
import difflib, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as bo
try:
    import capstone
except ImportError:
    sys.exit('funcdiff.py needs capstone (pip install capstone)')

SLOT = re.compile(r'\[(ebp|esp)(?: ([-+]) (0x[0-9a-f]+|\d+))?\]')

def slot_list(ops):
    """stack slots named in an operand string: locals [ebp - N] and anything esp-relative (not [ebp + N]: arguments)"""
    return [(m.group(1), -int(m.group(3), 0) if m.group(2) == '-' else int(m.group(3) or '0', 0))
            for m in SLOT.finditer(ops) if not (m.group(1) == 'ebp' and m.group(2) != '-')]

def disasm(md, b, base, fixups=(), rawb=None, fbase=0):
    """-> [(address, mnemonic, operands, fixup kind)]; rawb: compiled bytes before masking (jump-table entries are fixups);
    fbase: offset of the function inside its segment (compiled jump-table entries hold segment offsets)"""
    out, o = [], 0
    while o < len(b):
        got = list(md.disasm(b[o:o + 16], base + o, 1))
        if not got: out.append((base + o, '(bad)', 'db %#x' % b[o], False)); o += 1; continue
        i = got[0]; o += i.size
        fx = [x - (i.address - base) for x in fixups if i.address - base <= x < i.address - base + i.size]
        if fx:                                    # which part the fixup covers: displacement, immediate, or both
            kind = set()
            try:
                dend = i.imm_offset if i.imm_offset > i.disp_offset else i.disp_offset + 4
                if i.disp_offset and any(i.disp_offset <= x < dend for x in fx): kind.add('disp')
                if i.imm_offset and any(i.imm_offset <= x < i.imm_offset + 4 for x in fx): kind.add('imm')
            except Exception: pass
            fx = kind or True
        out.append((i.address, i.mnemonic, i.op_str, fx or False))
        if i.mnemonic == 'jmp' and re.search(r'\[e..\*4', i.op_str):          # switch: the table follows the jmp
            n, tg = 0, []
            src = b if rawb is None else rawb; at = i.address - base + i.disp_offset
            skip = int.from_bytes(src[at:at + 4], 'little') - (base if rawb is None else fbase) - o if i.disp_offset else 0
            if 0 < skip <= 256 and o + skip < len(b):                         # a sparse switch: one byte per value comes first, then the addresses
                out.append((base + o, 'bytetable', bytes(src[o:o + skip]).hex(' '), False)); o += skip
            while o + 4 * n + 4 <= len(b):
                k = o + 4 * n
                if rawb is not None:
                    if not all(x in fixups for x in range(k, k + 4)): break
                    tg.append(int.from_bytes(rawb[k:k + 4], 'little') - fbase)
                else:
                    v = int.from_bytes(b[k:k + 4], 'little')
                    if not base <= v < base + len(b): break
                    tg.append(v - base)
                n += 1
            if n:
                order = {v: r for r, v in enumerate(sorted(set(tg)))}
                out.append((base + o, 'jumptable', '%d entries %s' % (n, ''.join(chr(97 + order[v] % 26) for v in tg)), False))
                o += 4 * n
    return out

def norm(m, ops, fx, structural, lo, hi):
    if m in ('jumptable', 'bytetable'): return m + ' ' + ops
    if m.startswith('j') or m == 'call': return m + ' L'
    if structural:
        ops = SLOT.sub(lambda x: x.group() if x.group(1) == 'ebp' and x.group(2) != '-' else '[SLOT]', ops)
        if m in ('add', 'sub') and ops.startswith('esp,'): ops = 'esp, FRAME'
    if structural > 1:
        ops = re.sub(r'\be(?:[abcd]x|[sd]i|bp)\b', 'R', ops); ops = re.sub(r'\b[abcd][lh]\b', 'r8', ops)
        ops = re.sub(r'\b(?:[abcd]x|[sd]i)\b', 'r16', ops)
    if fx:                                        # compiled side: the constant under the fixup is an address (zeroed)
        if isinstance(fx, set) and fx == {'disp'}:
            def _d(b_):
                t_ = re.sub(r'(?<!\*)\b(0x[0-9a-f]+|\d+)\b(?!\s*\*)', 'A', b_.group())
                return t_ if 'A' in t_ else t_[:-1] + ' + A]'
            return m + ' ' + re.sub(r'\[[^\]]*\]', _d, ops)
        if isinstance(fx, set) and fx == {'imm'}:
            parts = re.split(r'(\[[^\]]*\])', ops)
            return m + ' ' + ''.join(p_ if p_.startswith('[') else re.sub(r'\b(0x[0-9a-f]+|\d+)\b(?!\s*\*)', 'A', p_) for p_ in parts)
        return m + ' ' + re.sub(r'\b(0x[0-9a-f]+|\d+)\b(?!\s*\*)', 'A', ops)
    # target side (and compiled constants without fixup): a constant inside the image is an address
    return m + ' ' + re.sub(r'0x[0-9a-f]{5,}', lambda x: 'A' if lo <= int(x.group(), 16) < hi else x.group(), ops)

def compare(obj_path, sym, exe_path, addr, size=None, structural=0, ctx=2, slots=False):
    """-> (lines, identical: bool, similarity: float). Raises SystemExit with a message when SYM is not unique/found."""
    obj = bo.Obj(obj_path)
    cand = obj.find(sym)
    if len(cand) != 1: raise SystemExit('symbol %r: %s' % (sym, [x[0] for x in cand][:20] or 'not found'))
    nm, seg, off, end = cand[0]
    raw = bytes(obj.data[seg][off:end]); fm = obj.mask.get(seg, ())
    n = len(raw)                                  # strip padding, but never a byte under a fixup (`jmp [table]` at the end)
    while n and raw[n - 1] in (0xCC, 0x90, 0x00) and off + n - 1 not in fm: n -= 1
    raw = raw[:n]; t = n
    while t and off + t - 1 in fm: t -= 1
    tbl = n - t if n - t >= 8 else 0              # a trailing table of addresses (>= 2 dwords, all fixups): cut from both sides
    if tbl: raw = raw[:t]
    mask = {x - off for x in fm if off <= x < off + len(raw)}
    cb = bytes(0 if i in mask else v for i, v in enumerate(raw))
    pe = bo.PE(exe_path)
    rsize = size or len(raw)
    if size and tbl and rsize > tbl: rsize -= tbl  # the same table at the target's end
    if (tbl or len(raw) - 1 in mask) and rsize < len(raw) <= rsize + 3: rsize = len(raw)  # a size cut by padding stripping lost the address's 00
    ret = pe.read(addr, rsize); n = len(ret)      # padding off, but not a 00 where the compiled side has a fixup byte
    while n and ret[n - 1] in (0xCC, 0x90, 0x00) and not (ret[n - 1] == 0 and n - 1 in mask and n - 1 < len(raw)): n -= 1
    ret = ret[:n]
    if not ret: raise SystemExit('address %#x is not in a section of %s' % (addr, exe_path))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.detail = True
    A, B = disasm(md, cb, 0, mask, raw, off), disasm(md, ret, addr)
    lo, hi = pe.base, pe.base + pe.size_of_image
    na = [norm(*t[1:4], structural, lo, hi) for t in A]; nb = [norm(*t[1:4], structural, lo, hi) for t in B]
    sm = difflib.SequenceMatcher(None, na, nb, autojunk=False)
    out = ['%s  compiled %d B (%d insns) | target %x, %d B (%d insns)  similarity %.1f%%'
           % (nm, len(cb), len(A), addr, len(ret), len(B), 100 * sm.ratio())]
    if slots:
        pair = collections.OrderedDict()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != 'equal': continue
            for k in range(i2 - i1):
                for sa, sb in zip(slot_list(A[i1 + k][2]), slot_list(B[j1 + k][2])):
                    pair.setdefault(sa, collections.Counter())[sb] += 1
                    pair[sa].setdefault('at', A[i1 + k][0])
        sh = lambda s: '%s%+#x' % s
        out.append('compiled slot    target slot(s) x uses                       delta  first use (compiled offset)')
        for sa in sorted(pair, key=lambda s: (s[0], -s[1])):
            rs = [(sb, n) for sb, n in pair[sa].most_common() if sb != 'at']
            out.append('%s %-13s  %-42s %6s  %#x' % ('!' if len(rs) > 1 else ' ', sh(sa), ', '.join('%s x%d' % (sh(sb), n) for sb, n in rs)[:42],
                                                  '%+d' % (rs[0][0][1] - sa[1]) if rs[0][0][0] == sa[0] else '', pair[sa]['at']))
        return out, na == nb, 100 * sm.ratio()
    groups = list(sm.get_grouped_opcodes(ctx))
    if not groups and not structural:                                 # equal text can still hide another jump target or another encoding
        inner = lambda t, base, n: t[1] == 'call' or t[1].startswith('j') and t[1] != 'jumptable' and t[2].startswith('0x') and not base <= int(t[2], 16) < base + n
        ends = lambda L, base, n: [x[0] - base for x in L[1:]] + [n]
        for x, y, xe, ye in zip(A, B, ends(A, 0, len(cb)), ends(B, addr, len(ret))):
            if x[1].endswith('table') or y[1].endswith('table') or inner(x, 0, len(cb)) or inner(y, addr, len(ret)): continue
            u, v = x[0], y[0] - addr
            if xe - u != ye - v or any(cb[u + k] != ret[v + k] for k in range(xe - u) if u + k not in mask):
                out.append('equal text, but the bytes of this instruction differ (another jump target, or another encoding):')
                out.append('! %5x  %-38s | %5x  %s' % (x[0], x[1] + ' ' + x[2], y[0], y[1] + ' ' + y[2])); return out, False, 99.9
    if not groups:
        out.append('identical after normalisation'); return out, True, 100.0
    fmt = lambda t: ' ' * 45 if not t else '%5x  %-38s' % (t[0], (t[1] + ' ' + t[2])[:38])
    for g in groups:
        out.append('@@')
        for tag, i1, i2, j1, j2 in g:
            mark = ' ' if tag == 'equal' else '!' if tag == 'replace' else '-' if tag == 'delete' else '+'
            for k in range(max(i2 - i1, j2 - j1)):
                a = A[i1 + k] if i1 + k < i2 else None; b = B[j1 + k] if j1 + k < j2 else None
                out.append('%s %s | %s' % (mark, fmt(a), fmt(b).rstrip()))
    return out, False, 100 * sm.ratio()

def main(argv):
    ctx = 2
    structural = 2 if '-S' in argv else 1 if '-s' in argv else 0; slots = '--slots' in argv
    argv = [a for a in argv if a not in ('-s', '-S', '--slots')]
    if slots: structural = max(structural, 1)
    if '-C' in argv: k = argv.index('-C'); ctx = int(argv[k + 1]); del argv[k:k + 2]
    if argv and argv[0] in ('-h', '--help'): print(__doc__); return 0
    if len(argv) < 4: sys.exit(__doc__)
    try: size = int(argv[4], 0) if len(argv) > 4 else None; int(argv[3], 16)
    except ValueError: sys.exit('the address or the size is not a number')
    lines, same, _ = compare(argv[0], argv[1], argv[2], int(argv[3], 16), size, structural, ctx, slots)
    print('\n'.join(lines))
    return 0 if same else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
