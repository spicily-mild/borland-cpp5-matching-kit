# When only registers or stack slots differ

Your function has the right instructions, but `ebx` and `esi` are swapped, or a value is on the stack where the target has a
register. This is the most common last problem. It is not random: bcc32 follows fixed rules. This page gives the rules
and how to use them.

**Where this comes from.** The project [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) studied
the compiler itself and wrote down how it works (`reference/BCC32-ALLOCATOR.md` there, much more detailed than this page). We had measured
a part of it before, from the outside. On 2026-12-21 we tested the main rules again with small functions. Each rule is marked:
- **[confirmed]**: confirmed by us with a probe (bcc32 5.02, `-5 -O2 -k- -x- -pr`).
- **[theirs]**: their finding, not re-tested by us.

## 1. The two kinds of registers
- **Variables**: parameters, named locals, and values the compiler makes itself (the parameters of an expanded inline, a stepping
  pointer for `a[i]`, an expression that is used twice). They are ranked once per function and get a register for their whole life, or none.
- **Scratch values**: everything short-lived, such as a loaded member on its way to a compare. They take `eax`, `edx`, `ecx` in turn.

First decide which kind differs. A register that lives across calls (`ebx`, `esi`, `edi`, `ebp`) belongs to a variable: sections 2 to 4. If
only `eax`, `edx` and `ecx` differ, start with section 5.

## 2. Weight: count the uses
Every use adds to the variable's weight, and the first assignment is a use too. The place decides how much:

| the use stands in | it counts | |
|---|---|---|
| plain code, a condition, the `else` part, after an `if` | 1 | [confirmed] for plain code and `else` |
| the statement of an `if` | about 1/2 (a tiny bit more) | [confirmed] |
| the body of a `for` or `while` | 4 | [confirmed] |
| a loop in a loop | 16 | [confirmed] for `while` |
| the body of `do ... while` | 1 in our probe | [confirmed] for one simple loop; do not rely on it for others |
| one case of a `switch` | 1 divided by the number of cases (one more if there is no `default`) | [theirs]; one probe agrees |
| after `if (c) continue;` in a loop | about half of the loop's value | [theirs] |

Three more rules:
- **Equal weight: the variable declared first wins.** [confirmed]
- **A variable whose address is taken goes to the stack** (`&v`, a reference to it, `v` passed to a function that takes a reference and is
  not expanded inline). [confirmed] for a pointer to it, the others [theirs]
- **Only about the best 30 are considered.** In a very large function all others live on the stack. [theirs]; we saw the
  effect in big functions
- The keyword `register` changes nothing. [confirmed] on one function

Uses that make no code count as well. An unused `T *q = p;` makes `p` heavier.

## 3. Who gets which register
- The heaviest variable chooses first and takes the **lowest free register** in the order `eax, edx, ecx, ebx, esi, edi, ebp`. [theirs]
- A variable that is alive during a call cannot use `eax`, `edx` or `ecx`. So it takes `ebx`, then `esi`, `edi`, `ebp`. With five such variables of
  equal weight, the one declared last is on the stack. [confirmed]
- Two variables can share a register only when they are never alive at the same time. The braces of a block do not matter for that. [theirs]
- Sometimes a heavy variable has no register although a lighter one has. Then a statement in its life needs several scratch
  registers at once, and the compiler keeps some free. [theirs]
- A small surprise: **a type conversion can force another register.** In `int t = q->get();` the pointer `q` may stay in `eax`, because it
  dies in that call. In `unsigned t = q->get();` (with `get()` returning `int`) `q` moves to `ebx`, with a `push`/`pop`, though the conversion
  needs no code. [confirmed] An extra `push ebx` can therefore mean: wrong type for the result.

**Example.** `use` and `ret` are functions in another file:
```cpp
int f() {
    int a = ret(), b = ret(), c = ret(), d = ret(), e = ret();
    use(a); use(b); use(c); use(d);     // a, b, c, d: weight 2 each
    use(e); use(e);                     // e: weight 3
    return 0;
}
```
`e` gets `ebx`; `a`, `b`, `c` get `esi`, `edi`, `ebp`; `d` goes to the stack. Remove one `use(e)` and all weigh 2: now `a` gets `ebx`, and `e`,
declared last, goes to the stack.

## 4. How to use it
1. List the variables of your function with their register in your code and in the target.
2. Find the first two that are swapped. In the target, the one with the "earlier" register (`ebx` before `esi`) had **more weight**, or the same
   weight and an **earlier declaration**.
3. Count the weights in your source. If they are equal, move the declaration. If they are not, ask which use is too many or missing:

| to make a variable heavier or lighter | example |
|---|---|
| read a member again, or keep it in a local | `p->m` twice, or `T *t = p->m;` |
| call an accessor twice, or once with a local | C161 |
| early `return`, or a block around everything | `if (!p) return;` or `if (p) { ... }` (the use moves out of the `if` statement) |
| put a statement into the `else`, or behind the `if` | half weight or full weight |
| one variable for two jobs, or two variables | C163, C155 |
| assignment inside the condition, or before it | C144 |
| write the inline function's body out, or call the inline | each expanded parameter is a variable of its own |

4. A variable is on the stack in the target although registers are free: its address is taken (C152), or it is too light.
5. In a function with many cases, the cause can be in another case. Empty the cases one at a time to find it (C147).
6. Several changes may be needed together (C167). Compute the weights first and then change the set, not one at a time.

Prefer the change that looks like normal code of the time. A line that is only there to add weight is a guess: say so in a comment.

## 5. Scratch registers go round
Short-lived values take the lowest free one of `eax`, `edx`, `ecx` **that was not yet used in this round**. When none is left, a new round starts. The
round goes on through the whole function: a call, an `if` or a loop does not reset it. [confirmed] for plain stores and across a call; the rest [theirs]

```cpp
void z(T *p) { p->a = 0; p->b = 0; p->c = 0; }   // p is in eax: the zeros go through edx, ecx, edx
```
So if only scratch registers differ, some EARLIER place asked for one register more or less than the original. Go backwards from the first
difference and look at the statement before it: a named local that should not be there, a missing one, an assignment in a condition
(C137, C164). The condition you are staring at is often innocent.

## 6. Stack slots
- Slots follow the **order of declaration**, not of use. In a function without `ebp` frame the first declared variable is at `[esp]`; with an `ebp` frame
  it is nearest to `ebp`. [confirmed] for the `esp` frame
- Variables of **more than 10 bytes come after all smaller ones**, whatever the order in the source. [confirmed] with arrays of 10 and 11 bytes
- Two named variables never share a slot, even in blocks that exclude each other. [confirmed]
- The parameters and locals of an expanded inline get slots at the place of the call, between your locals before and after it. [confirmed] for a parameter whose
  address is taken
- A `bool` or `char` takes one byte, and two of them lie side by side; everything of 4 bytes or more starts at a multiple of 4. [confirmed]
- Every `float` variable has a slot, also a `float` parameter of an inline. [confirmed] A `float` that is never read keeps its slot; an `int` does not
  (WHAT_SHOWS.md section 6)
- Temporaries of expressions come after the variables, and every statement uses the same area again. [theirs]

So a frame 4 bytes too large is one variable too many. A slot in the wrong place is a declaration in the wrong place, or an inline that was written
out. For frames that no spelling explains see C10, C159 and C168.

## 7. Same instructions, other order
At the end bcc32 reorders instructions within short stretches, for the Pentium. The switch `-O-S` turns this off and `-O-v` turns off
the stepping pointers of loops. [confirmed] Both are useful to look at your OWN code: compile once with and once without. If the
difference to the target is only order, compare the unsorted form with your source and think about which statement came first.

## 8. Test it yourself
The compiler writes assembly with `-S`. That is the quickest way to check a rule:
```sh
tools/wine/bcc32 -5 -O2 -k- -x- -pr -S probe.cpp      # writes probe.asm
```
Our method: five variables that all live across calls, four registers. The one that is on the stack is the lightest. Add uses to four of them
until the fifth loses its register; then you know what its uses weigh.
