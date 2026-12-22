# What the spelling shows, and what it does not

Some different spellings compile to different code; others compile to exactly the same. This page saves you from trying the second kind.
It also answers two common questions: was this pointer written by the programmer, and why are two instructions in another order?

**Where this comes from.** The project [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) worked these rules out
(`reference/BCC32-ALLOCATOR.md` and `lessons/control-flow.md` there; the pages there hold more cases). On 2026-12-21 we tested the
main ones with one small function each (bcc32 5.02, `-5 -O2 -k- -x- -pr -ff`):
- **[confirmed]**: our probe gave this code.
- **[theirs]**: their finding, not re-tested by us.

`x`, `h` are `int` parameters, `f` is a `float` parameter, `t` a pointer to a struct.

## 1. Integer arithmetic
| source | code | |
|---|---|---|
| `x * 2` or `x << 1`, `x` still needed | `mov r,x` / `add r,r`: the same for both | [confirmed] |
| `x + x`, `x` still needed | `lea r,[x+x]` | [confirmed] |
| `(h + 4) * 2 + 6` | `add h,h` / `add h,14`: the product is multiplied out | [confirmed] |
| `((h + 4) << 1) + 6` | `add 4` / `add h,h` / `add 6`: a shift is not multiplied out | [confirmed] |
| `x * 28` | `shl 3` / `sub` / `shl 2`; `imul` is not used for constants | [confirmed] for 28 |
| `x / 10` | `cdq` / `idiv`; no trick with a reciprocal | [confirmed] |
| `t->a += 0` | `add [m],0` stays. So a constant with value 0 was added | [confirmed] |
| `if (x < 1)`, `x` not used later | `dec x` / `jge` | [confirmed] |
| `if (x <= 0)` | `test x,x` / `jg` | [confirmed] |
| `if (x - 1 < 0)` | `dec` / `test` / `jge` | [confirmed] |
| `if (--x < 0)` | `dec` / `jns` | [confirmed] |
| `n - 1`, `n` a named variable that is used again | `lea r,[n-1]` | [confirmed] |
| `f() - 1`, or `n - 1` when `n` is not used again | `dec` in place | [confirmed] |

**Do not try these; they give the same code** [theirs]: `x++`, `x += 1` and `x = x + 1`; `t->a += x` and `t->a = t->a + x`; the order of constant
factors (`2 * x * 3`, `x * 6`), except that it can move one scratch register when `x` is loaded from memory.

## 2. Floating point
| source | code | |
|---|---|---|
| `f * 0.5` | `fmul` with a 4-byte constant. The compiler takes the smallest type that holds the value exactly, so `0.5`, `0.5f` and `0.5L` look the same | [confirmed] for `0.5` |
| `f * 0.1` | an 8-byte constant. A value that is not exact keeps the type you wrote, so the width in the pool tells you `0.1f`, `0.1` or `0.1L` | [confirmed] for `0.1` |
| `f / 180.0f` | loads a 10-byte `1/180` first, then `fmul` | [confirmed] |
| `f * (1.0 / 180.0)` | loads `f`, then `fmul` with an 8-byte constant | [confirmed] |
| `f * 3.0f * 2.0f` | two `fmul`s | [confirmed] |
| `f * (3.0f * 2.0f)` | one `fmul` by 6 | [confirmed] |
| `f * 1.0f` | stays | [confirmed] |
| `t->f += 1.0f` | the constant is loaded first | [confirmed] |
| `t->f = t->f + 1.0f` | the member is loaded first | [confirmed] |
| `(a - b) * (a - b)` | computed twice. Computed once = there was a local, or an inline with a parameter | [confirmed] |
| `a + b * c` and `b * c + a`; `f * i` and `i * f` | the same code | [theirs] |

## 3. A pointer that steps through an array: whose is it?
With `-O2` the compiler turns `a[i]` in a loop into a stepping pointer of its own. A decompiler shows that pointer as if it were in the source.
Go through these questions in order:

1. **Is there no counter beside the pointer?** Then the programmer wrote the pointer. The compiler never removes the counter. [confirmed] in every probe
2. **Is it a `do ... while` loop?** Then the programmer wrote it. In a `do` loop `a[i]` stays `[a+4*i]`. [confirmed]
3. **Is the pointer used as a value**: passed to a call, compared, used after the loop? Then it is the programmer's. `g(&a[i])` in a loop is
   computed again each time (`lea eax,[esi+4*ebx]`). [confirmed] for the call
4. **Can the compiler do it at all?** Not if the step is a variable (`i += k`) [confirmed], and not if the array pointer is a member and the loop contains a
   call (`o->p[i]`: it is loaded again each time) [confirmed]. Not if the counter is itself a class member [theirs].
5. **Where is the step?** Compiler: `inc i`, then at once `add p,4`. Programmer's `p++` in the loop body: `add p,4` before `inc i`. [confirmed]
   Only `for (...; i++, p++)` looks like the compiler's version. [theirs]

If it is the compiler's: write `a[i]` with a plain counter. The compiler's pointer starts at the first member that the loop reads, not
at the start of the element, so an odd start offset is normal. [theirs]

Its weight (REGISTERS.md) is 1 plus 4 for each access; a counter that only counts has 9. So the pointer passes the counter when it
is used more than twice per pass. They also measured that with ONE access the pointer comes first, because the compiler's own temporaries are ranked higher. [theirs]

## 4. Is a member loaded again?
The compiler remembers a loaded member along a straight path. It forgets it where two paths meet.

```cpp
int one(T *t) { if (t->a != 0 || t->p == 0) return 1;  return *t->p; }              // t->p: tested in memory, then loaded again
int two(T *t) { if (t->a != 0) return 1;  if (t->p == 0) return 1;  return *t->p; } // t->p: loaded once, kept in edx
```
[confirmed] So: the target loads again where you do not = join the tests with `||`. You load again and it does not = split them.

The same happens with an `else` that seems useless. After `if (t->a) { if (t->b) return 0; else return 1; }` the member `t->a` is loaded again. Without
the `else` it stays in its register. [confirmed]

They also report `if (!(!a || !p || !*p))` where `if (a && p && *p)` keeps the pointer. In our probe both forms gave the **same** code, with
reloads. It must depend on more than the spelling of the condition; try it, but do not count on it.

## 5. Two instructions are swapped
The last step of the compiler reorders instructions for the Pentium (`-O-S` turns it off). All of this section is [theirs]; they rebuilt
the step as a program and it gave the compiler's order for all 883 stretches of one file.
- It works in short stretches. A call, a jump or a label ends one, and so does a floating-point instruction with a constant from the pool.
  **Nothing moves across these.** An instruction on the wrong side of a call is therefore a source difference, not the reordering.
- The new order is used only when it is really faster. Otherwise the order is the one of your source.
- Writes to memory through pointers keep their order. A write to a local on the stack and one to a global variable can change places.
- `xor r,r` often moves up, to just behind the last use of that register. `lea` and register copies do too.
- **Compiling several files in one `bcc32` call can change a function.** When a stretch ends at a label, the step reads a leftover of an earlier
  stretch, which may come from the file before. This explains C159. If two instructions near the end of a function are swapped and nothing helps,
  compile the file together with the one that comes before it in the exe.

To test: compile with `-O-S`. If your unsorted code already has the target's statement order, look at the instructions around the stretch, not at the
two that are swapped.

## 6. What dead code leaves behind
The optimiser removes a store that nobody reads, but not everything around it. These traces tell you about lines that a decompiler cannot show.

| source | what stays | |
|---|---|---|
| `int a;` or `int a = f();`, never read | nothing | [confirmed] |
| `float a = q;`, never read | a 4-byte slot | [confirmed] |
| `float a = 2.5f;`, never read | the slot **and** the constant behind the function (C143) | [confirmed] |
| a struct local that is never used | its whole size in the frame | [confirmed] for 8 and 12 bytes |
| `const char *n = "none"; n = f();` | the string `"none"`, with no reference to it | [confirmed] |
| a member set by its constructor and again in the body of the outer constructor | both stores | [confirmed] |

So: a gap in the frame that no instruction touches = an unused float or struct, or an array that is longer than you think. A string without a
reference = a first value that was overwritten. Say in a comment that such a line is a guess.

## 7. Should this local variable exist?
The most frequent real cause behind "wrong registers" in their lessons. All [theirs]; C140 to C142, C160 and C161 are our own cases of the same kind.

| the target | try |
|---|---|
| keeps a call result in `eax`, you copy it to `ebx` or `edi` | no local: use the call directly in the next expression or in the `if` |
| computes the address of an array element again at each use | no reference and no pointer: write `v[i]` each time |
| reads a member again at each use | write the member, or the accessor, each time |
| loads a value once for a compare and two stores | a named local |
| `mov reg,imm` to a stack slot just before a float operation | a local with that start value: `float d = 4.0f; x -= d;` |
| one slot or register for two purposes | one variable, assigned twice |
| the same register for the counters of two loops | one `int i;` at the top, used by both |
| one byte-size value goes through a register and a slot around an inline | the inline takes it by value; use the inline, not its text |
| two neighbouring 4-byte slots always used together | one struct with two members |

If several functions differ in the same way, look for one common cause: an inline or a type in a header. A change that repairs one of
them and not its neighbours is probably not what the original had.

## 8. Claims that our probes did not show
So that you do not lose time on them, or can show us the case where they hold:
- A `volatile` local changes the order in which arguments are loaded in the whole function. Our probe: only the variable itself changed.
- A local array without a size (`T t[] = {...}`) gets another slot than one with a size. Our probe: the same slot.
- `char x[N] = "";` adds an empty string to the string pool. Our probe: no; its start value is one byte longer than the array, which moves later data (C24).
- `-v -vi` gives every inline temporary a 100-byte area. Our probe: no change for three small inlines. C168 is from a file with these switches.
- Equal ends of two branches are merged into one. (Seen by others with older Borland compilers.) Our probe with 5.02: both copies stay.
