# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 spicily-mild
"""Demangle Borland C++ 5.0x (bcc32 5.0x) mangled names into the form ILINK32 1.0 prints in its map file.

    python3 -I borland_demangle.py NAME [NAME ...]        or one name per line on stdin
    prints  mangled<TAB>demangled ; a form this tool does not know is printed unchanged with a third column '?'
    import: demangle(name) -> str (an unknown form comes back unchanged); demangle_ex(name) -> (str, known)

Forms (each checked against ILINK32's own output, see the gate below):
  @A@B@c$q...             A::B::c(args)            '@' separates classes and namespaces
  @A@$bctr / $bdtr        A::A() / A::~A()         the name is the class text behind its last '::', template arguments
                                                   included: Foo<int>::Foo<int>(), Foo<ns::Bar>::Bar>() (sic)
  @A@$b<op>, @$b<op>      A::operator +(...)       add sub mul div mod and or xor not cmp asg eql neq lss gtr leq geq
                                                   land lor rplu rmin rmul rdiv rmod rand ror rxor rlsh rrsh lsh rsh inc
                                                   dec subs call arow new dele nwa dla (barwm and bcoma: ILINK32 has none)
  @A@$o<type>$q...        A::operator char*()      conversion operator
  $q / $qqr / $qqs / $qqp / $qqc     calling convention: none, __fastcall, __stdcall, __pascal, __cdecl (any other
                                     letter after qq is consumed and prints nothing, as the linker does)
  $x / $w before q        member function const / volatile: "A::f() const __fastcall"
  types: v void, c char, zc signed char, uc unsigned char, s short, us, i int, ui, l long, ul, f float, d double,
         g long double, b wchar_t, e ..., p T*, r T&, x const, w volatile, a<n>$T array, q<cc><args>$<ret> function,
         M<class><T> member pointer, <len><name> class (with @ and %template%), t<1-9a-z> back reference to an
         argument. ILINK32 prints "const" always as a prefix: xpxc -> "const const char*"; a reference to a function
         prints "(*)" like a pointer.
  @%Tpl$ti$iui$4%@f      Tpl<int,4>::f              template arguments: $t<type> or $i<type>$<value>
  @%f$ti%$qi$v            %f$ti%(int)              a global function template: the template part printed as it is,
                                                   the '$<return type>' not at all
  @A@<digits>[$...]       A::                      virtual table and other numbered compiler data
  @$xt$<type>             __tpdsc__[type]          type descriptor; a const type gets " const" after the bracket
  @$vc1$D0$6D$0$          __vc1$thunk__[D,0,6D,0]  virtual call thunk (two forms seen)
  @name (no '@' or '$' after the first), C names, local labels: printed as they are.
ILINK32 1.0 quirks reproduced (all confirmed with generic probes):
  - after a <len><name> type it steps over one more character per '@' inside the name, and those characters are lost:
    @f$qp10ns@Foo@Barici -> f(ns::Foo::Bar*,int), @f$qp6ns@Fooit1 -> f(ns::Foo*,ns::Foo*)
  - so a template argument with an '@' (@%Foo$t6ns@Bar%@Sub@f) loses its closing '%': the template is closed and the
    rest of the class path up to the member name is dropped: Foo<ns::Bar>::f()
  - a '%' where an argument type should start ends the argument list; nothing after it is printed.
Not known (ILINK32 itself prints a cut-off "..." form, or hangs, or prints garbage): j/uj (__int64), o (bool), negative
template values (ILINK32 hangs), const/volatile applied to a back reference, $s member qualifier, other $x<letter>$ records,
function-pointer arguments whose types were cut by the '@' quirk.

gate (linker 1.0 of BC 5.02 as the truth): 10,977 of 10,978 linker-map names equal (the map of a 2,560-object relink,
publics paired with the map by address; 135 more are printed cut off by the linker, 1,737 not paired); 24,038 of 24,044
equal against a relink oracle (every distinct public, communal and external of those objects, 24,174, plus 183 generic
probes, written into an OMF object and linked with a map; 313 more the linker prints cut off: all come back unchanged
here as unknown). The 6 that differ are linker garbage on malformed forms (4 names from the objects, 2 probes).
"""
import sys

_BASIC = {'v': 'void', 'c': 'char', 's': 'short', 'i': 'int', 'l': 'long', 'f': 'float', 'd': 'double',
          'g': 'long double', 'b': 'wchar_t', 'e': '...'}
_UNSIGNED = {'c': 'unsigned char', 's': 'unsigned short', 'i': 'unsigned int', 'l': 'unsigned long'}
_OPS = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/', 'mod': '%', 'and': '&', 'or': '|', 'xor': '^', 'not': '!',
        'cmp': '~', 'asg': '=', 'eql': '==', 'neq': '!=', 'lss': '<', 'gtr': '>', 'leq': '<=', 'geq': '>=',
        'land': '&&', 'lor': '||', 'rplu': '+=', 'rmin': '-=', 'rmul': '*=', 'rdiv': '/=', 'rmod': '%=', 'rand': '&=',
        'ror': '|=', 'rxor': '^=', 'rlsh': '<<=', 'rrsh': '>>=', 'lsh': '<<', 'rsh': '>>', 'inc': '++', 'dec': '--',
        'subs': '[]', 'call': '()', 'arow': '->', 'new': 'new', 'dele': 'delete', 'nwa': 'new[]', 'dla': 'delete[]'}
_CC = {'r': ' __fastcall', 's': ' __stdcall', 'p': ' __pascal', 'c': ' __cdecl'}


class _Fail(Exception):
    pass


class _Func:
    """a function type, rendered only when something points to it"""
    def __init__(self, ret, args, cc):
        self.ret, self.args, self.cc, self.quals, self.cls = ret, args, cc, '', None

    def render(self, star='*'):
        inner = (self.cls + '::' + star) if self.cls else star
        return '%s(%s)(%s)%s%s' % (_str(self.ret), inner, self.args, self.quals, self.cc)


def _str(t):
    return t.render() if isinstance(t, _Func) else t


class _P:
    def __init__(self, s):
        self.s, self.i = s, 0

    def peek(self, k=0):
        return self.s[self.i + k] if self.i + k < len(self.s) else ''

    def take(self, n=1):
        if self.i + n > len(self.s):
            raise _Fail('end')
        r = self.s[self.i:self.i + n]; self.i += n
        return r

    def number(self):
        j = self.i
        while self.peek().isdigit():
            self.i += 1
        if j == self.i:
            raise _Fail('number')
        return int(self.s[j:self.i])

    # ---- names -----------------------------------------------------------------------------------------------
    def component(self, stop='@$', end=None):
        """one name element: identifier or %template$args%; -> (text, broken). A template whose arguments are not
        followed by '%' (ILINK32 skipped it, see type()) is closed there: broken is True."""
        end = len(self.s) if end is None else end
        if self.peek() == '%':
            self.i += 1
            j = self.i
            while self.i < end and self.peek() not in ('$', '%'):
                self.i += 1
            name = self.s[j:self.i]
            args = []
            while self.i < end and self.peek() == '$':
                self.i += 1
                k = self.take()
                if k == 't':
                    args.append(_str(self.type([])))
                elif k == 'i':
                    self.type([])
                    if self.take() != '$':
                        raise _Fail('template value')
                    j = self.i
                    while self.i < end and self.peek() not in ('$', '%'):
                        self.i += 1
                    v = self.s[j:self.i]
                    if not v.isdigit():
                        raise _Fail('template value %r' % v)
                    args.append(v)
                else:
                    raise _Fail('template argument kind %r' % k)
            text = '%s<%s>' % (name, ','.join(args))
            if self.i < end and self.peek() == '%':
                self.i += 1
                return text, False
            if not args:
                raise _Fail('template end')
            return text, True
        j = self.i
        while self.i < end and self.peek() not in stop and self.peek() != '%':
            self.i += 1
        return self.s[j:self.i], False

    def qualified(self, end):
        """A@B@%C$ti% up to position END -> A::B::C<int>; after a broken template the rest is dropped"""
        parts = []
        while self.i < end:
            t, broken = self.component('@', end)
            parts.append(t)
            if broken:
                break
            if self.i < end:
                if self.take() != '@':
                    raise _Fail('qualified')
        if not parts or '' in parts:
            raise _Fail('class name')
        return '::'.join(parts)

    # ---- types -----------------------------------------------------------------------------------------------
    def type(self, args):
        c = self.take()
        if c.isdigit():
            self.i -= 1
            n = self.number()
            start, end = self.i, self.i + n
            if end > len(self.s):
                raise _Fail('length')
            r = self.qualified(end)
            # ILINK32 1.0 steps over one more character per '@' in the name (it counts '::' as two): those are lost
            self.i = min(len(self.s), end + self.s.count('@', start, end))
            return r
        if c in _BASIC:
            return _BASIC[c]
        if c == 'u':
            u = self.take()
            if u not in _UNSIGNED:
                raise _Fail('unsigned %r' % u)
            return _UNSIGNED[u]
        if c == 'z':
            if self.take() != 'c':
                raise _Fail('signed')
            return 'signed char'
        if c in 'xw':
            if self.peek() == 't':
                raise _Fail('const back reference')   # ILINK32 cuts these off ("const ..."): no form to match
            t = self.type(args)
            q = 'const' if c == 'x' else 'volatile'
            if isinstance(t, _Func):
                t.quals += ' ' + q
                return t
            return q + ' ' + t
        if c in 'pr':
            t = self.type(args)
            if isinstance(t, _Func):
                return t.render('*')
            return t + ('*' if c == 'p' else '&')
        if c == 'a':
            n = self.number()
            if self.take() != '$':
                raise _Fail('array')
            t = _str(self.type(args))
            k = t.find('[')
            return t + '[%d]' % n if k < 0 else t[:k] + '[%d]' % n + t[k:]
        if c == 'M':
            if not self.peek().isdigit():
                raise _Fail('member pointer')
            cls = self.type(args)
            t = self.type(args)
            if isinstance(t, _Func):
                t.cls = cls
                return t.render('*')
            return t + ' ' + cls + '::*'
        if c == 'q':
            cc, al = self.arglist()
            if self.take() != '$':
                raise _Fail('function return')
            return _Func(self.type([]), al, cc)
        if c == 't':
            k = self.take()
            n = int(k) if k.isdigit() else ord(k) - ord('a') + 10 if 'a' <= k <= 'z' else 0
            if not 1 <= n <= len(args):
                raise _Fail('back reference %r' % k)
            return args[n - 1]
        raise _Fail('type %r' % c)

    def arglist(self):
        """after 'q': calling convention and arguments up to '$' or the end -> (cc, 'a,b')"""
        cc = ''
        if self.peek() == 'q':
            self.i += 1
            cc = _CC.get(self.take(), '')
        args = []
        while self.peek() not in ('$', '', '%'):  # ILINK32 ends the list at a '%' and prints nothing of the rest
            args.append(_str(self.type(args)))
        if args == ['void']:
            args = []
        return cc, ','.join(args)


def _demangle(name):
    if not name.startswith('@'):
        return name
    p = _P(name[1:])
    if '$' not in p.s and '@' not in p.s:      # @name with no qualifier: printed as it is
        return name
    if p.s.startswith('$vc') and p.s.endswith('$'):  # virtual call thunk: @$vc1$D0$6D$0$ -> __vc1$thunk__[D,0,6D,0]
        f = p.s[1:-1].split('$')
        if len(f) >= 2 and f[1][:1].isalpha():
            return '__%s$thunk__[%s]' % (f[0], ','.join([f[1][0], f[1][1:]] + f[2:]))
        raise _Fail('thunk')
    if p.s.startswith('$xt$'):
        p.i = 4
        t = p.type([])
        if p.i != len(p.s):
            raise _Fail('trailing')
        return '__tpdsc__[%s]%s' % (_str(t), ' const' if p.s[4] == 'x' else '')
    parts = []
    while True:
        if p.peek() == '$':
            break
        if len(parts) > len(p.s):
            raise _Fail('loop')
        start = p.i
        t, broken = p.component()
        parts.append(t)
        if broken:                              # ILINK32 drops the rest of the class path up to the member name
            d = p.s.find('$', p.i)
            d = len(p.s) if d < 0 else d
            a = p.s.rfind('@', 0, d)             # the member name: behind the last '@' before the '$'
            if a > start:
                p.i = a + 1                       # may step back: the skip can run past it
            continue
        if p.peek() == '@':
            p.i += 1
            continue
        break
    if parts and parts[-1].isdigit():           # @A@3, @A@3$vsn: virtual table and other numbered data
        return '::'.join(parts[:-1]) + '::'
    if p.peek() == '':
        if parts and parts[-1].isdigit():
            return '::'.join(parts[:-1]) + '::'
        if not parts or '' in parts:
            raise _Fail('name')
        return '::'.join(parts)
    p.i += 1                                    # '$'
    if p.peek() == '':
        return '::'.join(parts)
    func = None
    if p.peek() == 'q' and p.i >= 2 and p.s[p.i - 2] == '@':
        parts.append('')                          # @A@$q...: an empty member name
    if p.peek() == 'b':
        p.i += 1
        j = p.i
        while p.peek() not in ('$', ''):
            p.i += 1
        op = p.s[j:p.i]
        cls = parts[-1].split('::')[-1] if parts else ''   # ILINK32 names a constructor after the text behind the
        if op in ('ctr', 'dtr') and not cls:              # class's last '::', template arguments included
            raise _Fail('constructor without class')
        if op == 'ctr':
            func = cls
        elif op == 'dtr':
            func = '~' + cls
        elif op in _OPS:
            func = 'operator ' + _OPS[op]
        else:
            raise _Fail('operator %r' % op)
        if p.peek() == '$':
            p.i += 1
    elif p.peek() == 'o' and parts:
        p.i += 1
        func = 'operator ' + _str(p.type([]))
        if p.take() != '$':
            raise _Fail('conversion')
    if func is not None:
        parts.append(func)
    if p.s.startswith('%') and len(parts) == 1 and p.peek() == 'q':
        parts = [p.s[:p.s.index('%', 1) + 1]]     # a global function template: ILINK32 prints the mangled template part
    if parts and parts[-1] == '' and '' not in parts[:-1] and p.peek() == 'q':
        pass                                      # @A@$q: an empty member name prints as "A::()"
    elif not parts or '' in parts:
        raise _Fail('name')
    quals = []
    while p.peek() in ('x', 'w'):
        quals.append(p.take())
    mq = ''
    if quals:
        mq = ' const volatile' if len(set(quals)) == 2 else ' const' if quals[0] == 'x' else ' volatile'
    if p.take() != 'q':
        raise _Fail('function')
    cc, al = p.arglist()
    if p.i != len(p.s) and p.peek() not in '%$':   # a function template's '$<return type>' is not printed
        raise _Fail('trailing')
    return '%s(%s)%s%s' % ('::'.join(parts), al, mq, cc)


def demangle_ex(name):
    """-> (demangled, known); an unknown form comes back unchanged with known False"""
    try:
        return _demangle(name), True
    except (_Fail, ValueError, IndexError, RecursionError):
        return name, False


def demangle(name):
    return demangle_ex(name)[0]


def main(argv):
    names = argv[1:] or (l.strip() for l in sys.stdin)
    for n in names:
        if not n:
            continue
        d, ok = demangle_ex(n)
        print('%s\t%s%s' % (n, d, '' if ok else '\t?'))


if __name__ == '__main__':
    main(sys.argv)
