---
name: match-function
description: Match one function of a Borland C++ 5.x exe - write C++ that compiles to the same bytes, compare strictly, diagnose the first difference, stop in time. Use when asked to match, reconstruct or fix a function at an address.
---
# Match one function

Needed: address, size, target exe, compiler command and switches (`CLAUDE.md`). If the switches are not proven, use
`identify-toolchain` first.

1. **Read** only this function: `objdump -d -M intel --start-address=ADDR --stop-address=END program.exe`. Note arguments, calls, member
   offsets, constants, strings.
2. **Look up** what is known: `grep` the called addresses, offsets and strings in `src/`, `include/` and `STATUS.md`. Use existing classes.
3. **Write** plain C++ of the time. No tricks.
4. **Compare**: `python -I kit/tools/try_func.py FILE SYMBOL EXE ADDR SIZE --bcc COMMAND --flags "SWITCHES"`.
   `SAME-SHAPE`: check that every call and every global is the right one (the tool hides addresses), then go to 7.
5. **Diagnose the first difference only.** A differing `[reg+N]`: class layout. Otherwise find it in the
   table "Find it by symptom" at the top of `kit/BORLAND_CODEGEN_QUIRKS.md` and read only the entries named there. Only registers or slots
   differ: count weights with `kit/REGISTERS.md`. Loop pointers, arithmetic, second loads, swapped instructions: `kit/WHAT_SHOWS.md`
   (it also lists spellings that change nothing). Take 2 to 4 spellings (`kit/tools/try_many.py` compiles and ranks the ones you mark). Compare all strictly, keep the best.
6. **Stop** after two rounds that did not move the first difference. `-S` and `-s` may help to describe the rest; they never make a match.
7. **Record**: put the state in a comment above the function (`OPEN:` and the first difference if it does not match) and one line in `STATUS.md`. Report the tool's first line word for
   word, the first remaining difference, and what was tried.
