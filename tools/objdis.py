#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
# adapted from a private project; paths are arguments
"""Disassemble the public functions of a Borland OMF object (objdump cannot read them). Fixup targets are named.

Adapted from a private project; paths are arguments. Needs capstone (pip install capstone).

usage: python3 -I objdis.py OBJ [SYMBOL-SUBSTRING] [--head N] [--communals]
  no SYMBOL: one line per public function of _TEXT (offset, size, first instructions): a quick look at a scratch compile.
  SYMBOL: the full listing of every function whose name contains it, each fixup shown as `; -> target`
          (an external, a communal, or segment+offset / the public at that offset of the object's own segments).
  --head N: only the first N instructions of each function (default: all with a symbol, 3 in the listing)
  --communals: also list the virtual segments (inline functions, template members, vtables, type descriptors)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as bo
try:
    import capstone
except ImportError:
    sys.exit('objdis.py needs capstone (pip install capstone)')

def main(argv):
    if not argv or argv[0] in ('-h', '--help'): print(__doc__); return 0
    head = None; comm = '--communals' in argv
    argv = [a for a in argv if a != '--communals']
    if '--head' in argv: k = argv.index('--head'); head = int(argv[k + 1]); del argv[k:k + 2]
    if not argv: sys.exit(__doc__)
    obj = bo.Obj(argv[0]); want = argv[1] if len(argv) > 1 else None
    by_off = {(s, o): n for n, (s, o) in obj.publics.items()}
    tgt = {}
    for seg, off, rel, kind, name, add in obj.fixups:
        if kind == 'ext': t = name
        else: t = by_off.get((name, add), '%s+%#x' % (name, add) if add else name)
        tgt[(seg, off)] = t
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    units = []
    for seg in obj.data:
        if seg.split('#')[0] == '_TEXT': units += [(n, seg, o, e) for n, o, e in obj.functions(seg)] or [(bo.STATICS, seg, 0, len(obj.data[seg]))] * (obj.virtual and len(obj.data[seg]) > 0)
        elif (comm or obj.is_own(seg)) and seg in obj.communals: units.append((seg, seg, 0, len(obj.data[seg])))
    for nm, seg, off, end in units:
        if want and want not in nm: continue
        ins = list(md.disasm(bytes(obj.data[seg][off:end]), off))
        if not want:
            print('%6x %5d B  %-60s %s' % (off, end - off, nm[:60], ' | '.join(i.mnemonic + ' ' + i.op_str for i in ins[:head or 3])))
            continue
        print('%s  (%d B%s)' % (nm, end - off, ', communal' if seg in obj.communals and not obj.is_own(seg) else ''))
        for i in ins[:head]:
            t = [tgt[(seg, x)] for x in range(i.address, i.address + i.size) if (seg, x) in tgt]
            print('  %5x  %s %s%s' % (i.address, i.mnemonic, i.op_str, '   ; -> ' + t[0][:70] if t else ''))

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
