---
name: identify-toolchain
description: Find out which Borland compiler, linker, run-time library and switches made a Win32 exe, with proof. Use at the start of a matching project, for a new exe or build, or when good source refuses to match everywhere.
---
# Identify the toolchain

1. `python -I kit/tools/identify.py EXE`. No Borland banner or marker: say so and stop. Do not use the time stamp.
2. `python -I kit/tools/find_in_exe.py EXE CW32.LIB CW32MT.LIB` (full paths). Most modules found = the linked library. Note its range.
   With `--names FILE` it also names the library functions; `kit/tools/find_functions.py EXE` lists where functions start.
   Exe built with the free 5.5.1: its licence forbids disassembling the library, so always give `--from`, `--to` and `--only`.
3. Read three small functions. Arguments in `eax`, `edx`, `ecx`: `-pr`. A frame that is not needed: `-k` or no optimisation. Starts not at
   multiples of 4: no `-O2`.
4. Get source you trust: public source of a library inside the exe, or tiny functions whose C++ is beyond doubt. Never use source that
   was bent until it matched.
5. `python -I kit/tools/calibrate.py EXE FILES --bcc COMMAND`, then again with `--base "BEST SET"`.
6. **Gate:** ten or more functions byte-equal with one set. Fewer: get more source, do not start matching. Switches that score equal
   are not known: write that down.
7. A function that resists later is hardly ever a reason to doubt proven switches: look in the symptom table of
   `kit/BORLAND_CODEGEN_QUIRKS.md` and in `kit/REGISTERS.md` first.
8. Write compiler, linker, library with range, switches, the count (for example 14 of 16) and the open points into `CLAUDE.md` and `STATUS.md`.
