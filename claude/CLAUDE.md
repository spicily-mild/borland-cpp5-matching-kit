# <Program name>: matching reconstruction

Goal: C++ source that Borland C++ <5.02> compiles and links to the same bytes as `<path/program.exe>`.
Read `STATUS.md` first. It holds the only list of next steps.

## Facts (proven; how: see STATUS.md)
- Compiler `<kit/tools/wine/bcc32>`, switches `<-5 -O2 -k- -x->`; linker `<ILINK32>`; run-time library `<CW32.LIB>`
- Library code: `<0x...-0x...>`. Never write source for it.
- Python: `<.venv/bin/python> -I`

## Rules
- **Look up before you guess.** Start at the table "Find it by symptom" in `kit/BORLAND_CODEGEN_QUIRKS.md`. Only registers or slots differ: `kit/REGISTERS.md`.
  Loops, arithmetic, second loads, instruction order: `kit/WHAT_SHOWS.md`. Search the matched files in `src/` and `include/` before you choose a type,
  a name or a spelling. Say in a comment where it came from. Mark guessed names as guesses.
- **Only the strict compare counts.** `try_func.py` must print `SAME-SHAPE`; `REGISTERS-ONLY` and `SLOTS-ONLY` are not matches. A file is
  done when the linked exe passes `cmp_exe.py`. Quote the tool's line; never report a match from memory.
- **Stop rule:** two rounds of spellings that do not move the first difference: record what was tried and take the next function.
- An open function keeps a comment `OPEN:` with the first difference and what was tried. Read it before you try again.
- After a change to a shared file, compare every matched function that uses it. One that stops matching is repaired first.
- No inline assembly, byte arrays or fixed addresses to force a match.
- This is a reconstruction. Never call it the original source.
- Do not change a shared header inside a function job without checking again every function that uses it.
- The exe, the compiler, `.obj` files and listings are never committed.

## Cost
- Never read a whole listing or a big table. Print one function, or filter. Send long output to a file and show the last 20 lines.
- One job, one result, one commit. Then update `STATUS.md` in a few lines and start a new conversation.
- A sub-agent gets one result, the exact commands, its own files, and a limit. Someone else checks its claims with the tools.
