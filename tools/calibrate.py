# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Find the compiler switches: compile a source with many switch sets and count the functions that stand in the exe.

usage: python3 -I tools/calibrate.py program.exe source.cpp [more.cpp] --bcc tools/wine/bcc32 [--base "-5 -O2 ..."] [--sets FILE] [-I DIR]

Use source you trust: a library that was compiled into the program, or a function you have already matched.
Without --sets a built-in list is tried on top of nothing; with --base each entry is added to that base. --sets FILE: one
switch set per line. The best line is the starting point; ties mean these functions cannot tell the switches apart.
Standard library only."""
import argparse, os, subprocess, sys, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B, find_in_exe as F
SETS = ['', '-Od', '-O1', '-O2', '-O2 -k-', '-3 -O2 -k-', '-4 -O2 -k-', '-5 -O2 -k-', '-6 -O2 -k-', '-5 -O2 -k- -x-', '-5 -O2 -k- -pr', '-5 -O2 -k- -x- -pr', '-5 -O2 -k- -x- -a4', '-5 -O1 -k- -x-', '-5 -k- -x-']
EXTRA = ['', '-k', '-k-', '-O1', '-Od', '-O-i', '-x', '-x-', '-a1', '-a4', '-a8', '-pr', '-p', '-3', '-4', '-5', '-6', '-v', '-vi']
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('exe'); ap.add_argument('src', nargs='+'); ap.add_argument('--bcc', default=os.environ.get('BCC32', 'bcc32'))
ap.add_argument('--base'); ap.add_argument('--sets'); ap.add_argument('-I', action='append', default=[])
if '--base' in sys.argv[:-1]: k = sys.argv.index('--base'); sys.argv[k:k + 2] = ['--base=' + sys.argv[k + 1]]
a = ap.parse_args(); pe = B.PE(a.exe)
sets = [l.strip() for l in open(a.sets) if l.strip()] if a.sets else [(a.base + ' ' + e).strip() for e in EXTRA] if a.base else SETS
bcc = os.path.abspath(a.bcc) if os.path.exists(a.bcc) else a.bcc; rows = []; why = ''; compiled = short = 0
for s in sets:
    ok = tot = size = 0; err = ''
    for src in a.src:
        t = tempfile.mkdtemp()
        try:
            name = os.path.basename(src)
            inc = ['-I' + os.path.abspath(i) for i in [os.path.dirname(src) or '.'] + a.I]
            if not os.path.exists(src): sys.exit('no such source file: ' + src)
            shutil.copy(src, t)
            try: r = subprocess.run([bcc, '-c', *s.split(), *inc, name], cwd=t, capture_output=True)
            except OSError as e: sys.exit('cannot run the compiler %s: %s (give it with --bcc)' % (bcc, e.strerror))
            obj = [f for f in os.listdir(t) if f.lower().endswith('.obj')]
            if not obj: err = ' (did not compile)'; why = r.stdout.decode('latin-1')[-300:]; continue
            compiled += 1
            for n, ln, h in F.find_functions(pe, os.path.join(t, obj[0])):
                if h is None: short += 1; continue
                tot += 1
                if h: ok += 1; size += ln
        finally: shutil.rmtree(t)
    rows.append((ok, size, tot, s or '(no switches)', err))
print('found  bytes  switches')
for ok, size, tot, s, err in sorted(rows, key=lambda r: (-r[0], -r[1])): print('%2d/%-3d %5d  %s%s' % (ok, tot, size, s, err))
if compiled and not any(r[2] for r in rows): sys.exit('it compiled, but the object has no function that can be looked for' + (': they are all too short' if short else '. Is the code only in a header, or commented out?'))
if not compiled: sys.exit('nothing compiled with any set. The last message:\n' + why)
