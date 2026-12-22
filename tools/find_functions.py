# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""List the functions of an exe: where each one starts and how long it is. No other program needed.

usage: python3 -I tools/find_functions.py program.exe [--from 0x401000] [--to 0x401258] [--names names.json] [--csv functions.csv] [--only]

--from / --to   only this address range (give the range that find_in_exe.py did NOT mark as library)
--names FILE    names from `find_in_exe.py --names`, shown beside the addresses and used as starts
--only          read no code outside --from/--to. For a program built with a compiler whose licence forbids disassembling its library
                (the free 5.5.1): without it the tool follows calls into the library
--csv FILE      write the list as a table: start,size,how,name

How it works: it starts at the entry point, at every address that is called and at every code address stored in the program (vtables,
callbacks), and follows all jumps from there. What is left between two functions, after the padding, is tried as a function too.
The column "how" says how sure a start is:
  call     something calls it: sure                 name     a name from --names: sure
  pointer  its address is stored or pushed: nearly always a function; sometimes a catch block or a label in assembly code
  gap      only the space between two functions points to it: often a function nobody uses, sometimes data. Look at it yourself.
The size is without padding and includes a jump table that follows the code. Needs .reloc for "pointer". Needs capstone."""
import argparse, bisect, csv, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import borland_omf as B
try: import capstone
except ImportError: sys.exit('find_functions.py needs capstone (pip install capstone)')
PAD = (0x90, 0x00, 0xCC)
RARE = set('in out insb insd outsb outsd arpl bound les lds lcall ljmp daa das aaa aas aam aad into retf popal pushal hlt cli sti salc iretd'.split())    # text or data read as code

class Finder:
    def __init__(self, pe, only=None):
        self.pe, self.rel = pe, pe.relocs(); self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); self.md.detail = True
        self.code = [(s[1], s[1] + min(s[2] or s[4], s[4]), pe.read(s[1], s[4])) for s in pe.sections if s[5] & 0x20]
        self.all = [c[:2] for c in self.code]                                          # a call may go anywhere in these
        if only: self.code = [(max(a, only[0]), min(e, only[1]), b[max(a, only[0]) - a:min(e, only[1]) - a]) for a, e, b in self.code if a < only[1] and e > only[0]]
        self.how, self.cov, self.ptrs, self.datarefs = {}, {}, set(), set(); self.starts, self.ends = [], {}; self.bad = set()
    def sec(self, a): return next((c for c in self.code if c[0] <= a < c[1]), None)
    def ins(self, a):
        s = self.sec(a); return next(self.md.disasm(s[2][a - s[0]:a - s[0] + 16], a, 1), None) if s else None
    def walk(self, start):
        """Follow the code from START. -> ({address: end}, calls, code pointers, data references, clean) without changing anything"""
        seen, calls, ptrs, refs, todo, clean = {}, set(), set(), set(), [start], True
        while todo:
            a = todo.pop()
            while a not in seen:
                if a != start and a in self.how: break                                     # ran into another function
                i = self.ins(a)
                if i is None: clean = False; break
                e = a + i.size; seen[a] = e; m = i.mnemonic; op = i.bytes[0]
                enc = i.encoding
                if m in RARE or i.bytes[:2] == b'\0\0' or any(x in self.rel and x - a not in (enc.imm_offset, enc.disp_offset) for x in range(a, e)): clean = False
                if enc.imm_offset and a + enc.imm_offset in self.rel and self.sec(i.operands[-1].imm & 0xffffffff): ptrs.add(i.operands[-1].imm & 0xffffffff)
                if enc.disp_offset and a + enc.disp_offset in self.rel:
                    t = self.pe.u32(a + enc.disp_offset)
                    if op == 0xFF and m == 'jmp' and '*4' in i.op_str:                     # a switch: its table
                        while t in self.rel and t not in seen:
                            v = self.pe.u32(t)
                            if self.sec(v) is None: break
                            seen[t] = t + 4; todo.append(v); t += 4
                    elif self.sec(t): refs.add(t)
                imm = i.operands[0].imm & 0xffffffff if len(i.operands) == 1 and i.operands[0].type == capstone.x86.X86_OP_IMM else None
                if m == 'call' and imm is not None:
                    if self.sec(imm): calls.add(imm)
                    elif not any(x <= imm < y for x, y in self.all): clean = False
                if m == 'jmp':
                    if imm is not None and op in (0xEB, 0xE9): todo.append(imm)
                    break
                if m.startswith(('j', 'loop')) and imm is not None: todo.append(imm)
                if m.startswith(('ret', 'iret')) or m in ('hlt', 'int3', 'ud2'): break
                a = e
        return seen, calls, ptrs, refs, clean
    def add(self, start, how):
        """Register a function, then everything it calls."""
        todo = [(start, how)]
        while todo:
            a, h = todo.pop()
            if a in self.how or not self.sec(a): continue
            self.how[a] = h; bisect.insort(self.starts, a); seen, calls, ptrs, refs, _ = self.walk(a); self.cov[a] = seen
            self.ptrs |= ptrs; self.datarefs |= refs; todo += [(c, 'call') for c in calls]
    def extents(self):
        """[(start, end)]: the end is the last byte reached from the start, before the next start"""
        st = sorted(self.how); out = []
        for k, a in enumerate(st):
            lim = st[k + 1] if k + 1 < len(st) else self.sec(a)[1]
            out.append((a, max([e for x, e in self.cov[a].items() if a <= x < lim] or [a])))
        return [(a, min(e, st[k + 1]) if k + 1 < len(st) else e) for k, (a, e) in enumerate(out)]
    def inside(self, a):
        """Is A in the middle of a function already found (between its start and the last byte reached from there)?"""
        k = bisect.bisect_right(self.starts, a) - 1
        if k < 0 or self.starts[k] == a: return False
        s = self.starts[k]; lim = self.starts[k + 1] if k + 1 < len(self.starts) else 1 << 32
        if self.ends.get(s, (0, 0))[0] != lim: self.ends[s] = (lim, max([e for x, e in self.cov[s].items() if s <= x < lim] or [s]))
        return a < self.ends[s][1]
    def looks_like_start(self, a):
        """After padding, or directly after a ret or jmp"""
        s = self.sec(a); b = s[2][max(0, a - s[0] - 8):a - s[0]]
        return not b or b[-1] in PAD or b[-1] == 0xC3 or b[-3:-2] == b'\xc2' or b[-2:-1] == b'\xeb' or b[-5:-4] == b'\xe9'
    def run(self, seeds):
        for a, h in seeds: self.add(a, h)
        for _ in range(30):
            before = len(self.how)
            table = {self.pe.u32(r) for r in self.rel if not self.sec(r)}; stored = table | self.ptrs
            for a in sorted(x for x in stored if x and x not in self.how and self.sec(x)):
                if not self.inside(a) and (self.looks_like_start(a) or a % 4 == 0 and a in table) and a not in self.datarefs and a not in self.bad:
                    if self.walk(a)[4]: self.add(a, 'pointer')
                    else: self.bad.add(a)
            if len(self.how) > before: continue
            ext = self.extents()
            for k, (a, e) in enumerate(ext):
                s = self.sec(a); nxt = ext[k + 1][0] if k + 1 < len(ext) and ext[k + 1][0] < s[1] else s[1]
                while e < nxt and self.pe.read(e, 1) and self.pe.read(e, 1)[0] in PAD: e += 1
                if e >= nxt or e in self.datarefs or e in self.rel or e in self.bad: continue
                seen, _, _, _, clean = self.walk(e)
                if clean and max(seen.values()) <= nxt and min(seen) >= e: self.add(e, 'gap')
                else: self.bad.add(e)
            if len(self.how) == before: break
        return self.extents()

def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    num = lambda x: int(x, 0)
    ap.add_argument('exe'); ap.add_argument('--from', dest='lo', type=num, default=0); ap.add_argument('--to', type=num, default=1 << 32)
    ap.add_argument('--names'); ap.add_argument('--csv'); ap.add_argument('--only', action='store_true'); a = ap.parse_args(argv)
    pe = B.PE(a.exe); names = {}
    if a.names:
        try: names = {int(v, 16): k for k, v in json.loads(B.read_file(a.names)).items()}
        except (ValueError, AttributeError): sys.exit('%s is not a names file made by find_in_exe.py --names' % a.names)
    if not pe.relocs(): print('warning: no .reloc section: functions that are only used through a pointer will be missing')
    if a.only and not (a.lo and a.to < 1 << 32): sys.exit('--only needs --from and --to')
    f = Finder(pe, (a.lo, a.to) if a.only else None); exports = []
    if pe.dirs and pe.dirs[0][0]:
        d = pe.base + pe.dirs[0][0]; t = pe.base + pe.u32(d + 28); exports = [pe.base + v for v in (pe.u32(t + 4 * k) for k in range(pe.u32(d + 20))) if v]
    ext = f.run([(pe.entry, 'call')] + [(x, 'call') for x in exports if f.sec(x)] + [(x, 'name') for x in names if f.sec(x)])
    rows = [(s, e - s, f.how[s], names.get(s, '')) for s, e in ext if a.lo <= s < a.to]
    if a.csv:
        with open(a.csv, 'w', newline='') as h: w = csv.writer(h); w.writerow(('start', 'size', 'how', 'name')); w.writerows((hex(s), n, x, y) for s, n, x, y in rows)
    else:
        for s, n, x, y in rows: print('0x%x %6d B  %-8s %s' % (s, n, x, y))
    c = [r[2] for r in rows]; print('%d functions, %d bytes: %s' % (len(rows), sum(r[1] for r in rows), ', '.join('%d %s' % (c.count(k), k) for k in ('call', 'name', 'pointer', 'gap'))))
    return 0

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
