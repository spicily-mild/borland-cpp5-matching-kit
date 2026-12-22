# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Try many spellings of one function and rank them. For the case where the code is right but registers or stack places are not.

usage: python3 -I tools/try_many.py marked.cpp SYMBOL program.exe 0xADDRESS SIZE --bcc tools/wine/bcc32 --flags "-5 -O2 -k-"
           [-I DIR] [--max 200] [--out try_many_out]

Mark the places in a COPY of your source; every combination is compiled and compared:
  {{ a ||| b ||| c }}      one of these texts (leave one empty to try without it)
  {{* a ||| b ||| c }}     all of them, in every order
Example:
  {{* int low = v[0]; ||| int high = v[0]; }}
  for (int i = 1; i < n; i++) { {{ if (v[i] < low) ||| if (low > v[i]) }} low = v[i]; ... }

The table shows the best first: SAME-SHAPE (see try_func.py), else how equal it is, and which choice was made at each mark. The best source is
written to the output folder. Good marks: the order of declarations, a named temporary or not, `a < b` or `b > a`, `x = x + 1` or `x++`,
`if (p)` or `if (p != 0)`, a loop as `for` or `while`. Use 2 to 5 marks; more combinations rarely help. Read what won: a spelling that no
programmer would write is an accident, even when it matches. Exit code 0 = a SAME-SHAPE was found. Needs capstone and the compiler."""
import argparse, itertools, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B, funcdiff, try_func

def parse(text):
    """-> (fixed pieces, [choices at each mark]); a choice is (label, text)"""
    parts = re.split(r'\{\{(.*?)\}\}', text, flags=re.S)
    if '{{' in ''.join(parts[0::2]) or '}}' in ''.join(parts[0::2]): sys.exit('a {{ or }} has no partner')
    marks = []
    for m in parts[1::2]:
        every = m.startswith('*'); alt = [x.strip() for x in m[every:].split('|||')]
        if len(alt) < 2: sys.exit('only one choice in {{%s}}: put ||| between the choices' % m)
        if every and len(alt) > 5: sys.exit('{{* }} with %d parts gives too many orders; use 5 at most' % len(alt))
        ch = 'abcdefghijklmnopqrstuvwxyz'
        marks.append([(''.join(ch[i] for i in o), '\n'.join(alt[i] for i in o)) for o in itertools.permutations(range(len(alt)))] if every else list(zip(ch, alt)))
    return parts[0::2], marks

def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for x in ('src', 'symbol', 'exe', 'address', 'size'): ap.add_argument(x)
    ap.add_argument('--bcc', default=os.environ.get('BCC32', 'bcc32')); ap.add_argument('--flags', default=os.environ.get('BCC_FLAGS', try_func.DEFAULT_FLAGS))
    ap.add_argument('-I', action='append', default=[]); ap.add_argument('--max', type=int, default=200); ap.add_argument('--out', default='try_many_out')
    if '--flags' in argv[:-1]: k = argv.index('--flags'); argv = argv[:k] + ['--flags=' + argv[k + 1]] + argv[k + 2:]      # its value begins with a dash
    a = ap.parse_args(argv); fixed, marks = parse(B.read_file(a.src).decode('latin-1')); total = 1
    if not marks: sys.exit('no {{ a ||| b }} mark in %s' % a.src)
    for m in marks: total *= len(m)
    if total > a.max: sys.exit('%d combinations; the limit is %d (use fewer marks, or --max)' % (total, a.max))
    try: at, size = int(a.address, 16), int(a.size, 0)
    except ValueError: sys.exit('the address or the size is not a number')
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True); name = os.path.basename(a.src); src = os.path.join(out, name); rows, first, seen = [], '', {}
    inc = [os.path.dirname(os.path.abspath(a.src))] + a.I
    for pick in itertools.product(*marks):
        text = fixed[0] + ''.join(p[1] + f for p, f in zip(pick, fixed[1:])); label = ' '.join(p[0] for p in pick)
        open(src, 'w', encoding='latin-1', newline='').write(text); obj, log = try_func.compile_one(src, out, a.bcc, a.flags, inc, False)
        if not obj: first = first or log; continue
        o = B.Obj(obj); c = o.find(a.symbol)
        if len(c) != 1: sys.exit('%s: %d symbols fit. The object has: %s' % (a.symbol, len(c), ', '.join(x[0] for x in o.own_functions())))
        code = bytes(o.data[c[0][1]][c[0][2]:c[0][3]])
        if code not in seen: _, same, sim = funcdiff.compare(obj, a.symbol, a.exe, at, size); seen[code] = (same, sim, len(B.strip_pad(code)), len(seen) + 1)
        rows.append(seen[code] + (label, text))
    if not rows: sys.exit('nothing compiled. The first messages:\n' + '\n'.join([l for l in first.splitlines() if re.search('Error|Fatal', l)][:6] or [first[:600]]))
    rows.sort(key=lambda r: (not r[0], -r[1], abs(r[2] - size)))
    print('%d combinations, %d compiled, %d different results\nverdict      bytes  result  choice at each mark' % (total, len(rows), len(seen)))
    for same, sim, n, k, label, _ in rows[:20]: print('%-11s  %5d  #%-5d  %s' % ('SAME-SHAPE' if same else '%.1f%%' % sim, n, k, label))
    best = os.path.join(out, 'best_' + name); open(best, 'w', encoding='latin-1', newline='').write(rows[0][5]); os.remove(src); print('best source: ' + best)
    return 0 if rows[0][0] else 1

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
