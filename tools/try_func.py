#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
# adapted from a private project; paths are arguments
"""One-command loop: compile SRC with bcc32 and compare ONE function with the target exe.

Adapted from a private project; paths are arguments. Needs capstone and a bcc32 you can run (under Wine on Linux).

usage: python3 -I try_func.py SRC SYMBOL-SUBSTRING EXE ADDR [SIZE] [-s|-S]
           [--bcc CMD] [--flags "FLAGS"] [-I DIR]... [--out DIR] [--from-parent]
  --bcc CMD     the compiler command (default: $BCC32, else `bcc32`); e.g. a shell wrapper that runs BCC32.EXE under Wine
  --flags       compiler switches (default: $BCC_FLAGS, else the set calibrated in the private project, see below)
  -I DIR        include directory (repeatable; passed relative to the compile folder, ';'-joined)
  --out DIR     where the object and the compiler log go (default: ./try_func_obj)
  --from-parent compile from the parent of SRC's folder, naming the file `<folder>\\<file>.cpp`: __FILE__ strings (asserts) are
                stored in _DATA with the path exactly as given on the command line, so this must be the original build's form
First line is the verdict:
  COMPILE-ERROR   the first errors/warnings follow
  NO-SYMBOL       the symbols the object has follow
  SAME-SHAPE      identical after normalising addresses (call/data targets are NOT checked; a link checks them)
  DIFF <sim>%     first hunks follow (capped at 40 lines)
With -s or -S the compare is LENIENT (-s ignores stack slots, -S also registers), so a match there is never SAME-SHAPE:
the verdict is SLOTS-ONLY or REGISTERS-ONLY with the strict figure (exit 3), and a DIFF line gives both figures.
Judge a round of spellings with the strict form (no flag). Why: in the private project a function printed SAME-SHAPE 100%
under -S, was taken for exact and cost four failed full relinks.
Exit: 0 SAME-SHAPE, 1 compile error / no symbol, 2 DIFF, 3 lenient-only match."""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import funcdiff, borland_omf as bo

# The private project's base switches (BC++ 5.02, release build; which of them were pinned: TOOLCHAIN_IDENTIFICATION.md
# section 4). Calibrate your own: see
# TOOLCHAIN_IDENTIFICATION.md. Add your project's -D defines.
DEFAULT_FLAGS = '-5 -O2 -a4 -f- -ff -k- -x- -pr -Jg -V -P -tWE'

def take(argv, opt, multi=False):
    vals = []
    while opt in argv:
        k = argv.index(opt); vals.append(argv[k + 1]); del argv[k:k + 2]
    return vals if multi else (vals[-1] if vals else None)

def compile_one(src, out, bcc, flags, incs, from_parent):
    """-> (obj path or None, log text)"""
    os.makedirs(out, exist_ok=True)
    stem = os.path.basename(src).rsplit('.', 1)[0]
    obj = os.path.join(out, stem + '.obj')
    if os.path.exists(obj): os.remove(obj)
    if from_parent:
        cwd = os.path.dirname(os.path.dirname(src)); arg = os.path.basename(os.path.dirname(src)) + '\\' + os.path.basename(src)
    else:
        cwd = os.path.dirname(src); arg = os.path.basename(src)
    bcc = [os.path.abspath(bcc)] if os.path.exists(bcc) else bcc.split()   # a path may hold spaces
    cmd = bcc + flags.split()
    if incs: cmd.append('-I' + ';'.join(os.path.relpath(os.path.abspath(p), cwd) for p in incs))
    cmd += ['-c', '-n' + os.path.relpath(out, cwd).replace('/', '\\'), arg]
    try: p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors='replace', timeout=300)
    except OSError as e: sys.exit('cannot run the compiler %s: %s (give it with --bcc)' % (bcc[0], e.strerror))
    if not os.path.exists(obj) and 'Error' not in p.stdout: sys.exit('the compiler did not run properly: %s' % ((p.stdout + p.stderr).strip()[-300:] or 'no output (is Wine installed?)'))
    log = (p.stdout + p.stderr).replace('\r', '')
    open(os.path.join(out, stem + '.log'), 'w').write(log)
    return (obj if os.path.exists(obj) else None), log

def main(argv):
    argv = list(argv)
    if argv and argv[0] in ('-h', '--help'): print(__doc__); return 0
    bcc = take(argv, '--bcc') or os.environ.get('BCC32', 'bcc32')
    if '/' in bcc and os.path.exists(bcc): bcc = os.path.abspath(bcc)      # the compiler runs in the source's folder
    flags = take(argv, '--flags') or os.environ.get('BCC_FLAGS', DEFAULT_FLAGS)
    incs = take(argv, '-I', multi=True); out = os.path.abspath(take(argv, '--out') or 'try_func_obj')
    from_parent = '--from-parent' in argv
    fl = [x for x in argv if x in ('-s', '-S')]
    a = [x for x in argv if x not in ('-s', '-S', '--from-parent')]
    if len(a) < 4: sys.exit(__doc__)
    try: src, sym, exe, addr = os.path.abspath(a[0]), a[1], a[2], int(a[3], 16); size = int(a[4], 0) if len(a) > 4 else None
    except ValueError: sys.exit('the address or the size is not a number')
    if not os.path.exists(src): sys.exit('no such source file: ' + a[0])
    obj, log = compile_one(src, out, bcc, flags, incs, from_parent)
    if not obj:
        print('COMPILE-ERROR'); print('\n'.join([l for l in log.splitlines() if re.search(r'Error|Warning', l)][:8])); return 1
    o = bo.Obj(obj)
    c = o.find(sym)
    if len(c) != 1:
        print('NO-SYMBOL (%d candidates)' % len(c) + (': ' + ', '.join(x[0] for x in c[:20]) if c else ''))
        have = o.own_functions() if o.virtual else [(n, s, a_, e) for s in o.data if s.split('#')[0] == '_TEXT' for n, a_, e in o.functions(s)]
        print('symbols in the object:\n' + '\n'.join('  ' + x[0] for x in have)[:1500]); return 1
    structural = 2 if '-S' in fl else 1 if '-s' in fl else 0
    strict, same_s, sim_s = funcdiff.compare(obj, sym, exe, addr, size, 0, 1)
    if same_s: print('SAME-SHAPE  ' + strict[0]); return 0
    if structural:
        lenient, same_l, sim_l = funcdiff.compare(obj, sym, exe, addr, size, structural, 1)
        if same_l:
            print('%s (%s match; strict %.1f%%: NOT a byte match)  %s' % ('REGISTERS-ONLY' if structural > 1 else 'SLOTS-ONLY',
                  fl[-1], sim_s, lenient[0])); return 3
        print('DIFF %.1f%% under %s (lenient); strict %.1f%%' % (sim_l, fl[-1], sim_s)); print('\n'.join(lenient[:40])); return 2
    print('DIFF %.1f%%' % sim_s); print('\n'.join(strict[:40])); return 2

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
