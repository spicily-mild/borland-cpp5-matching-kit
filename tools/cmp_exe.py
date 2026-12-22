# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Compare two whole exes made by ILINK32.   usage: python3 -I tools/cmp_exe.py target.exe mine.exe

ILINK32 leaves some bytes of its output unset, so they hold whatever was in memory (time stamp, some header fields, import table
stamps, pad bytes after names). They differ between two links of the same input. They are skipped and counted; everything else must
be equal. Exit code 0 = identical apart from those bytes. Known limit: resource time stamps and gaps inside library data are not
skipped, so they show up as differences. Link both exes under the same file name: the name is stored in the exe."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import delink
if len(sys.argv) != 3: sys.exit(__doc__)
p = delink.PE(sys.argv[1]); a = p.d; b = open(sys.argv[2], 'rb').read(); junk = p.uninitialised_fields()
if len(a) != len(b): print('sizes differ: %d and %d bytes' % (len(a), len(b)))
diff = [i for i in range(min(len(a), len(b))) if a[i] != b[i]]; real = [i for i in diff if i not in junk]
if len(a) == len(b) and not real: print('IDENTICAL (%d bytes; %d unset linker bytes differ and were skipped)' % (len(a), len(diff))); sys.exit(0)
print('DIFFERENT: %d bytes' % len(real))
for nm, va, vs, rp, rs in p.secs:
    r = [i for i in real if rp <= i < rp + rs]
    if r: print('  %-8s %6d bytes, first at address 0x%x' % (nm, len(r), va + r[0] - rp))
h = [i for i in real if i < min(s[3] for s in p.secs if s[4])]
if h: print('  headers  %6d bytes, first at file offset 0x%x' % (len(h), h[0]))
sys.exit(1)
