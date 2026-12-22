# Borland C++ 5.02 code generation: quirks seen while matching

Entries were observed with bcc32 5.2 (Borland C++ 5.02) unless marked (C10 also uses bcc32 5.3 compiles) and the switches
`-5 -O2 -a4 -f- -ff -k- -x- -pr -Jg -V -P -tWE` (register calling convention by default), linked with ILINK32, against the
target exe. Ids are those of the private
project's table, kept for cross-reference; gaps are entries that only described that project's data or repeat another entry. Type names in the
examples are generic stand-ins: `Vec2i`/`Vec2f`/`Vec3f` (small point structs with inline members), `Rect` (four ints),
`Flags32` (a 32-bit flag set with `test()` and `operator&`), `Array<T>`/`PtrArray<T>` (two dynamic-array templates; the
second stores `T*`), `Mat` (rotation matrix + translation + flags word).

**Evidence tags.** `[n fn]` the spelling made n functions byte-exact (or n functions show it); `[n files]` seen in n source files (functions not counted); `[1]` one observation;
`[file]` seen across one file's functions by a matching agent, re-checked by the tools but not re-tested in isolation;
`[probe]` measured on generated test functions; `[open]` not explained / not reproduced; `[settled <date>]` decided by
the source project on that date; `[many]` seen across many functions and files (not counted). A pattern that matched once is a
**spelling to try**, not a rule: always confirm with a strict byte compare. Percentages are the similarity our compare tool gave before and after.

## How to use this list
1. Compile, compare strictly (fixup bytes masked). Read the FIRST differing instruction, then look it up in the table below.
2. Try 2-4 spellings from the matching entry in one round (a script that writes variants and scores them strictly saves a lot).
3. Two rounds that do not move the first difference: stop (see MATCHING_METHOD.md). Many register/slot cases are
   compiler state (C10, C25) or unexplained (C117), not a spelling.

## Find it by symptom
Look at the FIRST difference between your code and the target. Read the entries from left to right; the first ones are the most common.

| what you see | look at |
|---|---|
| **Registers** | |
| same instructions, `ebx`/`esi`/`edi`/`ebp` swapped | REGISTERS.md; WHAT_SHOWS.md section 7; C25, C144, C151, C12, C19, C157, C123, C163 |
| only `eax`/`edx`/`ecx` differ | REGISTERS.md section 5; C137, C164, C161, C117 |
| an extra or missing `push`/`pop` of a register | REGISTERS.md section 3 (type conversion); C75, C52 |
| a value is in a register, in the target on the stack (or the reverse) | C152, C25, C130, C147, C34, C15, C79 |
| wrong registers inside one `case` of a big `switch` | C147, C130, C136 |
| **Stack** | |
| slots in another order | REGISTERS.md section 6; C150, C26, C44, C22, C47 |
| the frame (`add esp,-N`) is too large or too small | WHAT_SHOWS.md section 6; C150, C33, C28, C53, C63, C136, C10, C159, C168 |
| the stack arguments are in another order, `ret N` differs | C14, C59, C95, C101, C46 |
| **Order** | |
| the same instructions, two of them swapped | WHAT_SHOWS.md section 5; REGISTERS.md section 7; C162, C159 |
| **Jumps and conditions** | |
| `jl` against `jb`, `movsx` against `movzx` | signed or unsigned type; C86, C68 |
| `jle` against `jl`, or the constant is one off, `dec` before a jump | WHAT_SHOWS.md section 1; C51, C155, C124 |
| the two arms are in opposite order | C21, C53, C107, C62 |
| an extra `jmp`, or a jump to a jump | C11, C3, C115, C71, C146 |
| `setne`/`and` where the target has jumps, or the reverse | C31, C35, C41, C43, C56, C131, C87 |
| the target tests another register after a call | C144, C98 |
| `dec`/`sub` chains or a jump table | C30, C40, C42, C64, C77, C83 |
| **Loads, stores, addresses** | |
| a member is loaded twice, or only once | WHAT_SHOWS.md section 4; C160, C113, C161, C17, C55, C69 |
| `mov` + `add` against `lea` | WHAT_SHOWS.md section 1; C140, C141, C97 |
| the value is loaded before the pointer, or the reverse | C139, C138, C149, C157, C145 |
| a loop steps a pointer where the target has an index, or the reverse | WHAT_SHOWS.md section 3; C155, C153, C44, C76, C93, C94, C110 |
| a struct is copied twice, or through other registers | C20, C31, C37, C148, C158, C27, C94 |
| temporaries on the stack before a call | C50, C51, C48, C100, C165, C41 |
| `[reg+N]` or the size given to `new` differs | C9 (class layout, not code) |
| **Constants and floating point** | |
| another constant load (`or eax,-1`, `mov` + `inc`, `xor`) | C63, C31, C75, C88, C91 |
| a float constant differs in the last bits, `fmul` against `fdiv` | WHAT_SHOWS.md section 2; C38, C57, C73, C101, C106, C112, C39 |
| `fsub` against `fsubr`, `fst` + `fstp st(0)` | C76, C78, C114, C54, C35, C29 |
| extra bytes after the function's last `ret` | WHAT_SHOWS.md section 6; C143, C73, C42, C5 |
| **Calls and missing code** | |
| a call where you have inline code, or the reverse | C13, C77, C126, C25, C36, C103, C149 |
| a destructor stores a vtable pointer more or less | O6 |
| a function is missing from your object | O5, C66, C119, C46, C28; an inline that nobody calls is not written |
| your object holds functions or data the target lacks | O3, O5, C81, C49, C30, C32 |
| a warning about `Use qualified name` | C154 |
| **Everything is shifted** | |
| all later code moved by a few bytes | C1, L2, L3, C66, C5; first find the function with the wrong length |
| all later data moved | C24, C4, O3, O3b, L1, L9; `OBJECT_AND_LINKER_QUIRKS.md`, layout of the whole exe |
| exact in the whole file, not alone (or the reverse) | C159, C10, C168, C127 |
| only `.reloc` differs | L4, L4b |

## 1. Code generation (bcc32 5.2)
In the order of their ids, that is, in the order we found them. Later entries are often the better explained ones.

| id | source form -> generated pattern -> how to use it | ev. |
|---|---|---|
| C1 | Functions are emitted in source order inside an object (with `-O2` each is padded to a dword; without `-O2` there is no padding: probe, 2026-12-21, `-3` against `-3 -O2`). Use contiguity to place an object's functions in the target. | [many] (every swapped file) |
| C2 | A reference/pointer local is reloaded before every use. A stored temp whose target is then written through `this` came only from `T &r = (T &)m; (T &)m = v;`. | [1] |
| C3 | No dead-code removal: statements after a `return` are compiled. Extra bytes after a return = code the later source made unreachable. | [1] |
| C4 | `__FILE__` (asserts) goes into `_DATA` with the path exactly as on the command line: compile from the same folder with the same relative path as the original build. | [1] |
| C5 | An empty function is 1 byte (`ret`); a short function can follow another's float constants directly. Function lists from disassemblers merge these: "missing" functions are usually there. | [7 fn] |
| C6 | Equivalent C++ compiles differently (casts, temporaries, statement order). Generate spellings mechanically and score them. | method |
| C7 | The calling convention is part of the source: a helper the reference source marks `__cdecl` (stack args) was register-convention in the target. Fix it in the declaration, not the body. | [2 fn] |
| C8 | `typeid(*p).name()` (push of a type descriptor, RTL typeid + `type_info::name` calls) vs a virtual `getClassName()`: two different sources, not codegen. | [3 fn] |
| C9 | One differing operand that is a member offset or an allocation size (`[reg+N]`, `push N` before `operator new`) = class layout difference. Measure `sizeof` instead of trying spellings. | [5 cases] (files or classes) |
| C10 | **Phantom frame space with a `char x[] = "..."` local**: the frame is larger than the array needs (a multiple of 4 or 8 too many). The cause lies in text the compiler read BEFORE the function, so it is carried compiler state. In one file we could measure it: the extra bytes came from the second argument of the last macro call with two or more arguments (`CHECK(a, b)`) read before the array. The body of the macro did not matter, so a call that expands to nothing counts too. Only an argument of about 6 to 11 characters did it; its first character set the amount: for a character code b below 0x80, `(b & 0x60) + (((b & 0x0f) + 2) & ~3)` bytes. An ordinary identifier in front gave another large value, a macro name counted as its own first letter. So: if a frame is too large or too small, look for a missing or extra assert-like macro before the function, and compile the file whole and in order. | [1 file] formula fitted on about 60 first characters there; [2 fn] became exact through macro calls. A small stand-alone probe did NOT show the effect (2026-12-21), so more conditions are needed than we know |
| C11 | `if (a) { switch (x) { case K: T v; ...; return; } } else {...}`: a case declaring a local without braces gets an unreachable `jmp` past the `else`. Braces around the case body remove it. | [1] |
| C12 | Where a local is declared changes register allocation: two pointers declared inside a nested loop took registers before the loop index; declared at function scope, the index went to the stack (56.7% -> 99.7%). | [1] |
| C13 | With these switches `strcmp` is inlined as a byte loop; `stricmp` is a call. A `call` where you wrote `strcmp` means another function (often a case-insensitive compare such as `stricmp`). | [1] |
| C14 | Register convention: arg1/`this` = eax, then edx, ecx; the rest are pushed LEFT TO RIGHT, so the LAST is at `[ebp+8]` (`ret N`). Decompilers list them reversed. (Also C59, C88.) | [1] (+ C59, C88) |
| C15 | A statement that only names a parameter (`p;`, "unused" silencer) spills that parameter to the stack. Remove it when the only difference is that spill. | [1] |
| C16 | `T *p = new T(..); use(p);` moves the result through eax then a register; `use(new T(..))` moves it once. | [1] |
| C17 | `a[i]->f = v; if (a[i]->f)` -> store, a dead reload of the array base, `test` of the register that held `v`. That dead `mov` before a `test` is the sign. | [1] |
| C18 | `x = c ? a : b` vs if/else: the ternary kept x in a register and compiled `c` as `dec reg; jle`. | [1] |
| C19 | Loop indices and nesting change the whole function's allocation: an own index per loop, splitting a long `&&` into nested ifs, and declaration order of function-scope locals all moved registers. | [2 fn] |
| C20 | Struct copy `p = q` goes through one register per field; field-wise assignment differs. Only the ASSIGNMENT does this: `P p = q;` and `P p(q);` compile like field stores that share registers; `P p; p = q;` gives the one-register copy. A by-value struct parameter copied to a temporary before each store = an inline function with that parameter. | [2 fn] |
| C21 | Branch polarity follows the written compare: `!c ? K : m` and `c ? m : K` lay out the arms in opposite order. | [1] |
| C22 | A char array's declared size decides its place among spilled locals; a smaller/odd size that rounds to the same slot fixed the order. | [1] |
| C23 | A call result used as a varargs argument is pushed in place; a named local computes it first (before the other pushes). | [1] |
| C24 | `char a[64] = ""` took 68 B of `_DATA`; `= { 0 }` gave 64 B: the start value of the first form is one byte longer than the array (65) and is padded. Initialiser spelling changes data size and shifts all later data. | [1]; [probe] |
| C25 | **Which variable gets a register.** Candidates are ranked by a weighted use count, the best about 30 are kept, and then registers are given out in rank order. A use in a loop counts 4 times per nesting level; a use in the statement of a plain `if` about half; a use in a `switch` case less than that. On equal weight the variable DECLARED first wins; the place of its first or last use does not matter. A variable that finds four higher-ranked ones alive at the same time lives on the stack. So a register difference can come from a variable elsewhere in the function. The chapter REGISTERS.md explains how to use this. A function containing a loop is never inlined. | [probe]: ties 56 of 56 test functions; register-or-stack predicted right for 10 of 10 fresh functions; loop and tie rules repeated 2026-12-21 |
| C26 | A scalar's slot follows where it is declared, even against "scalars first": `bool ok = f();` at the call placed it below two struct locals. | [1] |
| C27 | Nested `if`s and `&&` allocate differently; `if (a) if (f()) if (b)` matched where `a && f() && b` did not. A struct temp copied from a named copy (`Vec2i p = s; o->m = p;`) is built before the object is loaded. | [1] |
| C28 | The frame shows declared array sizes: `T p[4]` indexed from 1 matched where `T p[3]` with `[n-1]` did not; hand-made pointers instead of indexing made it longer. An unreferenced string literal needs a file-scope array to be emitted. | [file] |
| C29 | A float ternary stored into a member differs from if/else with float locals. `!(a < b)`, `a >= b`, `b <= a` give different `fcomp` operand orders. A result tested with `test eax,eax` is `int`, not `bool`. | [file] |
| C30 | A constructor in a partial file makes bcc emit the class vtable there: keep ctors out of partial files until the class is whole. An array of a struct with an empty user ctor is built via `__vector_new` and emits a 1-byte `ret`. Small-int `switch` -> `sub r,N; je; dec r; je`. | [file] |
| C31 | `x == 0 ? A : B` -> `mov edx,A; test; je; inc edx`; `x ? B : A` loads the constant into eax first. A struct copy through eax only for `T a; a = r.m;` (not the initialising form `T a = r.m;`; see C20). | [file] |
| C32 | `arr.push_back(this)` matched only via a local copy (`T *self = this;`). `new C(args)` with an inline ctor puts vptr and member inits inside the null check. A global template object default-constructed lands in `_BSS`, with an argument in `_DATA` (C119). Case bodies follow source order. | [file], 4+ fn |
| C33 | An inline function's dead locals stay in every caller's frame: a named return value in an inline getter adds a 4-byte slot to each caller; `return m;` does not. No switch removes it (16 tried). | [probe] |
| C34 | A pointer kept in a stack slot and re-read = used again later in the source. Indexed loops are not pointer loops. A bool test through an inline accessor gives `setne` twice. | [1] |
| C35 | A bool `a && b` passed straight as an argument matches, a bool local does not; inline `return a == 0 && !b;` -> `xor eax,eax / jmp / mov eax,1`. `a = b = c = 0.0f` -> `fld / fst / fst / fstp`. | [file] |
| C36 | A `bool` member is tested with `cmp byte ptr`, a `char` member with `mov/test`. Functions of other already-swapped files must be called by their real mangled names, or the link reports unresolved externals. | [file] |
| C37 | `Mat a = b;` copies flags, `rep movsd` of 9, then the translation; `Mat a; a = b;` is one `rep movsd` of 13. `V e; e.x=0;..` gives three stores; `V e(0,0,a)` copies the args first. | [file] |
| C38 | `1.0L / 6.283185307179586` (double divisor) gives the target's long double constant; `6.28...L` does not. `x * ld * (double)lit` needs the cast for `fmul qword`. A struct local compared field by field stays on the stack. | [file] |
| C39 | A reference parameter of an inline member is kept in eax and read repeatedly. Separate locals for length and 1/length -> `fdiv`; `1.0f / len()` -> `fdivr`. | [file] |
| C40 | A template-array member gave the target's indexing where a raw pointer did not. `switch (v) { case 1: }` -> `dec al`; `if (v == 1)` -> `cmp al,1`. | [file] |
| C41 | `bool d = (f() & x) != 0; if (!d)` -> `setne dl / and edx,1 / test dl,dl`. A temp for a `const T &` param is built after the call's pushes; a named local before. | [file] |
| C42 | Inline setters with by-value floats leave the args as stack temps. A param used through repeated casts keeps its own slot; a typed local loads it into a register. `switch` over 1/2/4/8 -> `dec/dec/sub 2/sub 4`. Float constants of inlines are emitted after the function and count in its size. | [file] |
| C43 | `f(a && b)` -> `xor edx,edx / jmp / mov edx,1`; `?1:0` does not. One more header in a part can add a dynamic initialiser: include only what the original did. A new virtual in a shared header must be declared last. | [file] |
| C44 | A member array indexed in a loop gets a strength-reduced pointer temp at the LOWEST stack slot. Slot order follows declaration order of locals and of inline-parameter copies. | [file] |
| C45 | A `Flags32` returned by value from an inline, then `.test(m)` -> `lea / mov edx,[eax] / test dh,N / mov [esp],edx`. `ok &= f();` per call -> `and bl,al`. Prefer forward declarations: a header include moved a later part by 5 B. | [file] |
| C46 | A call site that loads no ecx/edx = the callee is declared with too many parameters. `obj->m = new T` straight -> edi; a named local does not. A non-inline helper must be declared, not defined inline. | [file] |
| C47 | A rounding expression matched only as a function-like macro (an inline spills its float arg). Objects with constructors sit above scalars in the frame. Callers declaring a function with different parameter lists give several mangled names. | [file] |
| C48 | A float arg of an inline goes through a stack temp: `int q = f(e); g(q, 6)` gave the target's order, the nested call did not. A statement in a `for` increment is stored after the increments. | [file] |
| C49 | An inline ctor of a class whose virtuals live elsewhere makes the TU define that class's vtable, type descriptor and destructor as communals. `PtrArray<T*>::operator[]` spills the index; `Array<T*>` gives `[edx+edi*4]`. | [file] |
| C50 | Rightmost reference param's temporary is built first. An inline `V(x,y,z)` with expression args writes three float temps at descending addresses, then copies. | [file] |
| C51 | An expression argument to a reference param of an inline is evaluated and spilled before the object is built. An inline returning int (not bool) -> `xor ecx,ecx / jmp / mov ecx,1 / test ecx,ecx` (corrected 2026-12: the two loads were listed the other way round); with bool the test is on the byte register. `g <= 3` and `g < 4` differ (`jle`/`jl`). A `char` param -> `mov cl,1`, an `int` -> `mov ecx,1`. | [file] |
| C52 | A local pointer for a cast parameter takes a register ahead of `this`; casting at each use kept `this` in ebx. `int i = c ? f() : -1;` uses one register less than if/else. | [file] |
| C53 | The branch laid out first is the source's first arm: read `else if` structure from that. `x - 0x800` -> `add eax,0xfffff800`; `w -= 0x800` -> `sub eax,0x800`. An unused `char buf[256]` local still gives its frame. | [file] |
| C54 | `float l = (d -= p).len();` compiles each inline `x -= c.x` to `fst [x]; fstp st(0)` (8 B longer than the statement form). `fst` + `fstp st(0)` in the target = a chained use of an operator's result. | [3 fn] (1 exact, 1 to size) |
| C55 | `if (p && (a || b))` loads `cmp [this],0`; early return `if (!p) return; if (a || b)` gives the hoisted load. | [file] |
| C56 | A bool member/arg from `x && y` is stored without `setne`; `(x && y) ? 1 : 0` adds one. | [file] |
| C57 | `t = c ? !t : false` is not the target's shape; a named local first is. `(1.0L / CONST)` folds in extended precision (not the correctly rounded value). | [file] |
| C58 | `Mat inv = *xf; inv.inverse(); mul(p, inv, &out)` reproduced the flags copy + `rep movsd` + inline inverse; declare `out` before `inv`. A named copy of a param adds a frame slot. | [file] |
| C59 | Stack parameters (beyond eax/edx/ecx) are in reverse of a decompiler's list. A float pair passed as `&param` is a by-value 2-float struct. | [file] |
| C60 | Small inline helpers with reference params made one function exact (a distance helper) where the open-coded form did not; an abs macro `((x) > 0 ? (x) : -(x))` was the source's form there (not shown to be the cause). | [1] |
| C61 | For a class with a destructor `delete p;` already tests for null, and `if (p) delete p;` adds a second test. For a type without one (`int *`) `delete p;` calls the delete function without any test, so a single test there WAS written. | [file]; [probe] |
| C62 | `if (*p != c) { A; return; }` then a loop gives jump-to-loop-test layout; if/else does not. | [1] |
| C63 | `r = -1; ... r += 2;` -> `or eax,-1 / add eax,2`. `int n = strlen(s); w(n, s);` gives another arg order than `w(strlen(s), s)`. A default-constructed unused local keeps its frame space. | [file] |
| C64 | A `switch` ending `default: return` places the LAST tested case body first: list the last compared case first in the source. | [1] |
| C65 | A condition evaluated twice leaves a dead `lea`/`mov` pair (12 B). `Rect r(a,b,c,d)` evaluates all four args before storing. A helper written out in two functions vs one inline member gives different registers. | [file] |
| C66 | A destructor the target has out of line right after the ctor must be declared and defined there (without it none is emitted and the next function moves). A missing registration macro changed one vtable slot. | [file] |
| C67 | Early return `if (a.empty()) return;` -> `sete/and/test/jne`; folded into the condition it does not. `if (!p \|\| p->tag() != X) return;` frees p's register where the nested form keeps it. | [file]; the second sentence [2 fn] |
| C68 | A member's `size()` matched only through a local pointer (`Array<T> *v = &o->m; v->size()`). An unsigned id type vs `int` changes compares and copies. A `for` search is top-tested, the `while (... != id)` form bottom-tested. | [file] |
| C69 | Many stack temps zeroed from one register: `int zero = 0;` then `int dN = zero;`. Of two `char[256]` locals the earlier gets the lower address. Dead reloads = the source re-indexed each time. | [file] |
| C70 | `((T*)find(id))->isX()` with inline `return !a && p->s == 3;` copies the pointer to a saved register and builds the bool in eax; a named pointer local keeps it in eax and the bool in dl/cl. `m += m` -> `add esi,esi`; `m *= 2` -> three moves. | [3 fn] |
| C71 | `if (f)` with `f` a function (missing parentheses) -> `mov edx, offset f / test / je`; if `f` is an inline function, this also makes the object hold a copy of it. A `return true` inside a case that could `break` costs `mov al,1 / jmp` per case. `0.001L * x` loads an `fld tbyte` constant. | [file] |
| C72 | One function-scope `Vec2i pt;` reused with `pt.set(x,y)` gave a single slot. Pointer-arg vs reference-arg constructors give different temporaries. | [file] |
| C73 | Float literals go into the code segment after the function. `x / 0.015f` is `fmul` by a long-double reciprocal. A local `char d[4] = "..";` puts its initialiser in `_DATA` at that point. `dynamic_cast<B*>(a)` -> RTL `__DynamicCast(ptr, vt, TD A, TD B, 0)`, descriptors in the code segment. | [file] |
| C74 | A float parameter always goes on the stack. A bool from a float compare kept in edx came from a small `static inline bool` helper. Push order shows argument order. | [file] |
| C75 | A value tested then used needs a named local for it. `int d = K; if (i) d++;` -> `mov eax,K; test; je; inc eax`. `if (f()) return 0; return 1;` has no frame; `return !f();` keeps `push ebx`. | [file] |
| C76 | `x -= y` on floats -> `fld y; fsubr x`. Repeating an indexed member expression (no reference local) gives the strength-reduced pointer. | [file] |
| C77 | An inline function containing `if`/`goto`/a loop is not inlined (it is called); a ternary-only one is. `const T &t = arr[i]` gave the induction base. One-case switch -> `mov ecx,edx; sub ecx,9; jne`; `if (a == 9)` -> `cmp edx,9`. | [file] |
| C78 | A `const T &` min/max template inlines with `lea` of both operands' slots. A switch with default last gives that jump-table order. `x = x - y` -> `fsub`. | [file] |
| C79 | A stack parameter whose address is taken (even unused) stays in memory and is re-read at each use. `near` is a macro in the Borland headers. | [1] |
| C80 | Counter declared before the pointer, both stepped in the `for` header -> `xor esi / lea ebx / inc esi / inc ebx`. A local copy of a field before a compare moves the value from edx to eax. | [2 files] |
| C81 | Including a header that instantiates templates emits their communals in every TU that includes it: keep such headers out of parts that do not use them. | [1] |
| C82 | A copy ctor `{ *this = o; }` gives default init, vtable, member-wise copy. | [1] |
| C83 | Empty cases 0..4 with work in `default` -> `sub edx,5 / jb`; `(unsigned)v >= 5` -> `cmp edx,5 / jb`. A `case 4: break;` written first gives a five-entry jump table and a `jmp end` stub. | [1] |
| C84 | An inline virtual in the class body is emitted as a communal AFTER the class's type descriptor; out of line it lands before. An explicit `virtual ~X() {}` stores the vptrs; the target's shorter form is the compiler-generated destructor: leave it undeclared. | [1 file]; the destructor sentence [2 files] (one with 24 dtors) |
| C85 | One local per use site of an inline getter (`a1..a4`) vs one shared local changes which value gets esi/edi. | [2 fn] |
| C86 | A plain `char` member compared with a char -> `cmp al,dl`; `signed char` -> `movsx`. | [1] |
| C87 | Rect/point temps: filling via `set(x,y)` pairs vs 4-arg ctors changes the frame. Int-returning inline `!(a&&b&&c)` -> `test eax,eax`; bool -> `test al,al`. A `for` in an inline blocks its expansion (warning). | [2 fn] |
| C88 | `f(c ? 29 : 28)` -> `mov edi,0x1d / je / dec edi`; `int i = 29; if (c) i = 28;` spills i. An override of a second base's virtual gets a new main-vtable slot in declaration order. | [file] |
| C89 | An element temp built through a register needs an inline ctor on the element type. | [1] |
| C90 | Two pointers cast from one parameter: cast both from the parameter (`A *a = (A*)d; B *b = (B*)d;`); casting one from the other swaps eax/edx. | [1] |
| C91 | Ten writes of one named zero local give an esi-held zero; `write(0)` does not. | [1] |
| C92 | A static inline helper keeps its two pointer arguments in esi/edi: `V d = *a; return (d -= *b).len();` as a helper matched where the same text inline did not (95-96%). | [1] |
| C93 | `q->a[k] = ...` in a counted loop becomes a spilled running pointer (`add [esp+N],4`); `*out++` gave a slot at the wrong place. | [1] |
| C94 | `a = b = *p` reproduces a struct copy through an eax pointer. `PtrArray<T*>` (not `Array<T*>`) avoids loop strength reduction of `v[i]`. | [1] |
| C95 | Pushed order differing from a header's parameter order = the header order is wrong (C14). | [1] |
| C96 | `a[i] &= m` on a byte array emits and-to-memory; the expanded form differs. | [1] |
| C97 | Backward search `n = strlen(s)-1; while (n > 0 && s[n] != '.') n--;` -> `lea eax,[esp+ebx]`; the pointer form -> `mov eax,esp / add eax,ebx`. | [1] |
| C98 | A member read as the RIGHT operand of a compare after a call is kept in a saved register for its next use; on the LEFT it is a scratch load reloaded later. | [1] |
| C99 | A member pointer copied into a local of the BASE type used for a later virtual call is kept in a stack slot (member re-read elsewhere); a local of the derived type takes a saved register (94.2% -> exact). | [1] |
| C100 | Inline point ctor/set and struct copies give stack temps; `V s(w,h)` gives two temp slots + copies. A `continue` form gives a duplicated skip tail. | [1] |
| C101 | A never-read stack parameter (`ret N`) forces the ebp frame. `0.95f - 0.75f` differs from `0.2f` in the last bit. | [1] |
| C102 | A smart handle with both `operator bool` and `operator T*`: `if (h)` is ambiguous; the target's inline test was `operator bool()`. | [1] |
| C103 | A strdup is `new char[strlen+1]` + inline strcpy. A resource load assigned in one expression hoists the `lea` of the member. | [1] |
| C104 | A column index incremented after each store (`col++; n = col;`) reproduces the counter in esi and the late store. Re-evaluating `a[row].f` per use reproduces dead index recomputations. | [1] |
| C105 | Inline `strcmp` loop: ours threads the first `jne` straight to the loop increment where the target jumps to a following `jne` (8 B longer); no spelling or permuter round moved it. | [open] 2 fn |
| C106 | `1.3333333333333333333L` assembles with a wrong low mantissa byte; `(4.0L / 3.0L)` gives the exact mantissa `0xaaaaaaaaaaaaaaab`. | [1] |
| C107 | Declaring `T *f2;` before `bool o = c;` then `f2 = o ? a : b;` keeps the bool in edx. Ternary arm order sets the jb/jae layout of a constant select. | [1] |
| C108 | A hand-written inline with the same body as a library inline is not the same code: use the library's own inline (store scheduling differed; 95.2/90.0/85.6% -> exact on 3 fn). A local declared first in a block sits below that block's inline temporaries. | [3 fn] |
| C109 | `Rect r(x, y, x2, (y + h - 1))`: parentheses around the last argument changed the inline-ctor argument temp order. | [1] |
| C110 | Pointers the source never wrote: (a) two pointers into one array, one stepping by element size, a negative member offset from the loop pointer = induction pointer + hoisted indexed address: write the indices. (b) `mov reg,[tmp] / test rh,N` after storing a by-value `Flags32` = unnamed temp of `o->flags() & N`. (c) size and element reloaded per compare, index as `shl r,2 / add r,[array]` = `PtrArray<T*>`. (d) a stack arg pushed BEFORE an earlier argument's values are read = a temp built inside the call (`f(o, &V(x,y,0), 0)`). | [3 fn] |
| C111 | Inline `operator==` with a temporary `V(0,0,0)` evaluates `this` first; a named local reverses it. `return b==0 ? 0.0 : x` in a float inline loads a double zero. | [1] |
| C112 | `1/1.3089969f` folds in extended precision only as `1.0L / 1.3089969f`. A matrix temporary inside a call gives a 40-byte `rep movsd`. | [1] |
| C113 | Two reads of one pointer member are unified with the direct load for one-use accessors (by value, pointer or reference), casts, base-class members and constant indices. NOT unified: a pointer `this` or pointer parameter of an inline that uses it twice is a temporary loaded at the inline's entry; a temporary set after a direct load in the same block is a register copy, not a second load. The target's back-to-back double loads came from two variable-indexed accesses through one member, two reference locals from `v[i]->m`, or a virtual call on a member of a pointed-to object. A flat `a && a->id==x && y<a2->f` chain reloads both pointers; the nested form loads each once, as the target. `min`/`max` are `const T &` templates. bcc32 takes `#include "x.h"` from the include path, not the source's folder. | [probe] 44 + 33 spellings; nested chain [2 fn]; one double load [open] |
| C114 | `a.x = a.y = false` -> byte stores from dl. for vs do-while moves counter init and increment. `x -= c` -> const-first `fsubr`; `x = x - c` -> `fld/fsub`. | [1] |
| C115 | Three bool tests needed three bool locals. `x *= f` gives a by-value float temp. A dead `jmp` follows an if-block of returns only with `else if`. | [2 files] |
| C116 | A helper taking the reference first and the by-value operand second, returning `a -= b`, gave the one-copy form. | [1] |
| C117 | Inline event ctor: zero registers `ecx,edx,ecx` in the target vs `edx,ecx,edx` in ours; the same ctor gives different choices in different functions; 14 declaration variants changed nothing. Treat as functional (stop); cause not found. | [open] 6 fn |
| C118 | An inline distance on two positions loads both pointers (esi, edi) before the copy. A struct local at function scope sits at the low slot; in a case block 100 B higher. | [2 files] |
| C119 | Global with explicit seed arg -> `_DATA`; default-constructed -> `_BSS`. An explicit template instantiation emits a communal no code calls. | [1] |
| C120 | Iterator copy before erase (`It e = it; v.erase(e);` after the `delete`) moved register setup into place (not exact); a file-static inline erase helper and a local struct holding an iterator each made one function exact. | [2 fn]; [open] 2 fn |
| C121 | `char q = m; switch (q)` uses al; switching on the member directly uses cl. A helper with BYTE params kept an int in edi and the BYTE copy in ebx. | [1] |
| C122 | `Flags32 t = f; if (w(t & M))` converts to bool once; `.test()` returning UInt32 converts twice. A local for a shifted value moves the shift to eax. | [1] |
| C123 | An extra use of a pointer raises its register priority: `if (!p) return; p->f();` (or a later `p = 0;`) gave p edi where `if (p) p->f();` did not. | [1] |
| C124 | `unsigned t = e->id; if (t == (unsigned)id)` -> `cmp target, id`; `int == int` -> `cmp id, target`. Inverted if/else chains (else block first) were the target's form. `&V(0,0,0)` as an arg builds after the other args load. | [2-3 fn] (source row ambiguous) |
| C126 | An array local in an inline grows the caller's frame only if touched. Local classes in inline functions block inlining. | [1] |
| C127 | A helper defined in another part of the same original file must be declared `extern` (not `static`) in a partial file, or call bytes differ. | [1] |
| C128 | A comma expression `m = (sprintf(b, f, i), G->get(b));` loads the global `G` before the call setup; two statements load it after. | [1] |
| C129 | A global template array reached through a local pointer keeps its address in a register (`mov edx, imm` then `[edx+N]`); the plain global folds to absolute addresses. Helped one function, not its sibling. | [1] (not exact) |
| C130 | **A very large `switch` function keeps its case locals on the stack.** With hundreds of variables, most fall below the cut of about 30 (C25). A case compiled alone then shows registers where the target has stack slots. Do not try spellings on such a case before all cases are there. For scoring one case alone, `#pragma option -r-` (no register variables) comes closer, but it also moves `this`. | [2 fn] (functions of 30 KB and more) |
| C131 | A comparison has type `bool`. `m = a || b;` into a `bool` or `char` member gives `setne`/`and` or `xor/jmp/mov`. A target pattern `mov al,1 ... dec eax` came only from the written-out `(a || b) ? true : false`. | [file] |
| C134 | In a very large function, temporaries of floating-point conversions take the first frame slots; pointers that lost their register get slots beside the aggregates of their own block. One temporary too many moves all later slots. | [1] |
| C135 | A loop counter that is only used as an index can lose its register: the compiler replaces `a[i]` by a stepping pointer (C44), and then few uses of `i` are left. Another use that cannot be replaced (a call argument, a compare) keeps it in a register. `(void)i;` and `register` did not help. | [1]; `register` ignored: [probe] |
| C136 | **Frame slots add up over the whole function.** A case can look exact with slot numbers masked and still use one slot more, which moves every later case. Check the running frame size, not only the masked compare. Locals declared in sibling blocks each get their OWN slot, they are never shared: many small blocks with the same local may have been one declaration at the top. A named copy of a memory variable gives a store and a reload. `__LINE__` in an included body needs a `#line` to give the right number. | [1 fn, many cases]; sibling blocks: [probe] |
| C137 | **Scratch registers rotate through the function.** If one block uses `ecx, eax` where the target has `eax, ecx`, the cause can be an EARLIER block: something there asked for one register more or less. Naming a value in the block before (`{ T *t = p->m; t->f(); }` for `p->m->f();`) set it right. REGISTERS.md gives the rule. | [1] exact; rule: [probe] |
| C138 | A by-value struct temporary that is stored BEFORE the object pointer is loaded = an inline member with a by-value parameter: `o->setPos(P(1,2))`, not `o->pos = P(1,2)`. It shows only when the pointer lies in memory; with the pointer in a register both forms gave the same bytes in our probe. | [1] exact; [probe] for the second sentence |
| C139 | `mov al,[v] / mov edx,[obj] / mov [edx+N],al` (value first, then the pointer) = an inline helper whose VALUE parameter comes first: `setFlag(v, o)`. The direct `o->flag = v;` loads the pointer first. | [1] exact; [probe] |
| C140 | `mov esi,edi / add esi,N` for the address of a member passed by value = the source reads the pointer member again at each use (`m_info->pos`). A named local pointer (`I *d = m_info; d->pos`) gives `lea esi,[edi+N]`. | [2 fn] |
| C141 | The same copy-and-add marks an inline or member call on an UNNAMED pointer expression: `a->owner()->kind()`. A named pointer gives `lea`. The lever: delete the named pointer and write the expression at each use. | [3 fn] exact |
| C142 | A sum used twice: write it twice. `a += h + 3; b += h + 3;` lets the compiler share the sum late; `int d = h + 3;` moves it to another register, before the next call's arguments. | [1] exact |
| C143 | **Unexplained bytes before a pooled constant can be a dead constant, not padding.** With `float a = 0;` that is overwritten before it is read, the store goes away but its `0.0f` stays in the pool after the function, before the next constant. The pool itself is only 4-aligned. Try an initialiser before you blame alignment. | [1] exact; [probe] (four zero bytes before the double) |
| C144 | `T *p; if ((p = f()) != 0)` ranks variables otherwise than `T *p = f(); if (p)`, and tests another register: the first form tests `eax` (the result), the second the register of `p`. Try both when a found pointer and a loop variable have swapped registers. (Includes the private table's C156.) | [2 fn]; which register is tested: [probe] |
| C145 | When the size of an array is loaded before its base, the address may have been an integer sum cast back to a pointer. A stored and reloaded `atoi` result can be an inline wrapper with a local: `{ int r = atoi(s); return r; }`; `return atoi(s);` leaves no trace. Apply per place, not everywhere. | [1] |
| C146 | Some console-like `switch` cases matched only with the failure branch first and the success path last, ending in a bare `return` without a following `break`. | [26 cases] of one function |
| C147 | **A register in one `case` can be decided by another `case`**, because the ranking covers the whole function (C25). To find the other one, empty the cases one at a time and compile: the case whose removal repairs the register holds the competitor. Then change the spelling there. | [2 fn] |
| C148 | **A function returning a struct** gets a hidden pointer to the result. `P c = f(x);` passes the address of `c` itself. `P c; c = f(x);` builds a temporary and copies it. So a call that seems to take an output pointer may be a by-value return with initialisation. | [2 fn]; [probe] |
| C149 | Parameters copied into registers or stack slots BEFORE anything of a block's body = an inline function took them. Look for an inline in the headers you have before you write the body out. | [1] (78% -> exact) |
| C150 | **One slot where the target has two:** when only stack slots differ, pair your slots with the target's (`--slots`). One of yours paired with two of theirs = the source had two variables: `float d = dot(a,b); float x = -clamp(d);`, not `x = dot(a,b); x = -clamp(x);`. The declaration order then picks the slots. A frame larger than every used slot = an unused struct or array local (an unused `int` gets no slot). | [2 fn] exact |
| C151 | `if (p == 0) return;` against a body wrapped in `if (p != 0) { ... }` can swap the registers of `this` and a loop counter. Our small probe did not show it: weights must be close for it to matter (REGISTERS.md). | [2 fn] exact |
| C152 | **A local that is stored and reloaded at once (`mov [esp+3],al / mov dl,[esp+3]`) while registers are free = its address is taken.** `bool *pa = &a;`, never used, is enough. An inline helper that takes the address is not. | [1] exact; the first two sentences also [probe] |
| C153 | A loop over `list[i]` that recomputes `shl/add` and reloads the base in each pass, instead of stepping a pointer = the index went through an `operator[]` that calls another inline `operator[]` (a pointer-array template on top of a general one), or through any inline that returns a reference. | [3 fn] exact |
| C154 | Defining a member outside its namespace (`void Cls::f()` for a class in `namespace N`) can compile with only a warning (`Use qualified name to access member type`), and become an error after an unrelated header change. Wrap the definition in `namespace N { ... }`; the object stayed the same. | [1] |
| C155 | **Walking pointers in decompiled code are often indexed loops in the source.** Write `a[i].x` and let the compiler make the pointers. A reference to the element (`T &e = a[i];`) stops that for this array. `if (x > 0) x--;` and `if (x < 1) ...` compile differently. Two loops can have had two counters. | [1] (35% -> 98.5%) |
| C157 | A mention that makes no code still counts as a use: an unused `T *self = p;` raises the weight of `p`. It can be real old code, but you cannot prove it. Mark it as a guess. | [1] exact |
| C158 | A small struct written field by field into one slot and then copied whole into another = the result of an `operator-` (or `+`) by value: `V d = a - b;`. | [1] exact; [probe] |
| C159 | **Earlier code in the same file can change a later function**, its frame (C10) or the order of its loop pointers. If a function matches in the whole file but not alone, or the reverse, that is why. In one file the frame of the last function was right only with the original NUMBER of functions before it; their content did not matter. One constructor matched only when its file was compiled in the same `bcc32` call right after another file. | [3 fn], one of each kind |
| C160 | **The order of an expression decides how often a member pointer is loaded.** `p->a + p->b * (x / p->c)` and `x / p->c * p->b + p->a` compute the same but load `p` a different number of times. After many spellings with temporaries, change the operand order. | [5 sites] |
| C161 | An accessor called twice, or held in a local: both occur. Look at the function's nearest already matched relative first; the habit is per file. | [3 fn] |
| C162 | `for (int j = 0; ...)` against an `int j;` at the top of the function can change the instruction order without changing the instructions. | [1] exact |
| C163 | When a late temporary is spilled, look EARLIER: one variable used for two purposes is one candidate, two variables are two. Merging two short-lived bools freed the register. | [1] exact |
| C164 | `else { t = q.m; if (t) ... }` and `else if ((t = q.m) != 0) ...` leave the scratch registers at a different point of their rotation (C137), which shows only at a later call. | [1] exact |
| C165 | `draw(&P(x, y), &P(u, v))`: temporaries whose address is passed directly each get their own slot, and the push order follows. Named points give another order. Old code did this; newer compilers reject it. | [1] (57% -> exact) |
| C167 | **Several changes can be needed together.** Three rewrites each made the score worse, and all three together brought it from 81% to 94%. Trying one at a time rejects true forms when weights interact. | [1] |
| C168 | A dead block of temporaries at the top of the frame can depend on what the file EMITTED before (functions, objects with constructors). Declarations and comments do not change it. | [4 fn] of one file, compiled with `-v -vi`; [open] |

Also seen (traps list): a garbage-looking instruction after `ret` in a diff is usually a literal-pool constant; decode it as a
float/double before trying spellings (pi typed as `3.14159265358979` instead of `M_PI` differed in the last bits). A `-S`
"identical" function can still fail the link: normalisation hides wrong call targets and wrong type descriptors (MATCHING_METHOD.md section 1, normalisation).

Ids that are not in this list: C125 repeats C121, C132 and C133 are part of C130, C156 is part of C144, C166 concerned one program only.

Object-file and linker quirks (O1-O8, L1-L10, T1): OBJECT_AND_LINKER_QUIRKS.md.
