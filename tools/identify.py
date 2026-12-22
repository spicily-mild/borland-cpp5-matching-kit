# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Which Borland compiler and linker made this exe?   usage: python3 -I tools/identify.py program.exe

Prints the header fields and strings that tell the releases apart and what they point to
(the reasons are in TOOLCHAIN_IDENTIFICATION.md, sections 1 to 3). Standard library only.
A field is a hint, not proof: proof is a function you compile yourself that comes out byte-identical."""
import re, struct, sys
if len(sys.argv) != 2: sys.exit(__doc__)
try: d = open(sys.argv[1], 'rb').read()
except OSError as e: sys.exit('cannot read %s: %s' % (sys.argv[1], e.strerror))
if d[:2] != b'MZ': sys.exit('not an exe (no MZ)')
pe = struct.unpack_from('<I', d, 0x3c)[0]
if d[pe:pe + 4] != b'PE\0\0' or struct.unpack_from('<H', d, pe + 4)[0] != 0x14c: sys.exit('not a 32-bit x86 Windows exe')
n, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
secs = []
for i in range(n):
    o = pe + 24 + opt + 40 * i
    secs.append((d[o:o + 8].rstrip(b'\0').decode('latin1'), struct.unpack_from('<I', d, o + 36)[0]))
names = [s[0] for s in secs]; flags = dict(secs)
tls = struct.unpack_from('<I', d, pe + 24 + 96 + 9 * 8 + 4)[0]
print('linker version   %d.%d' % (d[pe + 26], d[pe + 27]))
print('sections         ' + ' '.join(names))
print('.idata writable  ' + ('no .idata' if '.idata' not in flags else 'yes' if flags['.idata'] & 0x80000000 else 'no'))
print('TLS directory    %d bytes' % tls)
rich = b'Rich' in d[0x40:pe]; print('Rich header      ' + ('yes (a Microsoft linker)' if rich else 'no'))
ban = sorted({m.group().decode('latin1') for m in re.finditer(rb'Borland C\+\+ - Copyright \d{4}[ -~]{0,30}', d)})
print('RTL banner       ' + ('; '.join(ban) or 'not found')); print('**BCCxh1 marker  ' + ('yes' if b'**BCCxh1' in d else 'no'))
if rich and not ban: sys.exit('=> not a Borland link')
il = ['.text' in names, '.idata' in flags and not flags['.idata'] & 0x80000000, tls == 24]
tl = ['CODE' in names, '.idata' in flags and bool(flags['.idata'] & 0x80000000), tls == 16]
print('=> linker: ILINK32 fits %d of 3 signs, TLINK32 fits %d of 3' % (sum(il), sum(tl)))
rel = {'1995': 'Borland C++ 5.0 (bcc32 5.0)', '1996': 'Borland C++ 5.02 (bcc32 5.2); 5.01 is not measured', '1998': 'C++Builder 3 (bcc32 5.3)', '1999': 'C++Builder 5, or the free command-line tools 5.5.1'}
for y in re.findall(r'Copyright (\d{4})', ' '.join(ban)): print('=> run-time library of %s: %s' % (y, rel.get(y, 'year not in our table')))
