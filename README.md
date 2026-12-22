# Borland C++ 5.x matching kit

**Matching** means writing C++ source that, compiled with the original compiler, gives exactly the bytes of an existing
program. You then know that your source does the same as the program, because it *is* the same program. What you write is a
reconstruction: the original names and comments are gone, and the kit cannot bring them back.

This kit is for Win32 programs made with **Borland C++ 5.x** (about 1996 to 1999). It holds a step-by-step guide, small Python
tools, a worked example, and what we learned about the compiler and linker. It comes from a private project that rebuilt a
whole retail exe this way: the relinked exe is byte-equal apart from bytes the linker leaves unset.

**Is it for you?** You need basic C++ and the patience to read some x86 assembly. You do not need to know Borland's tools. If
your program was not made with Borland C++, stop here: other compilers need other kits. `tools/identify.py` tells you.

## Start here
1. Get the tools ready: [GUIDE_BY_HAND.md](GUIDE_BY_HAND.md), steps 1 and 2.
2. Do the [worked example](example/README.md). It goes from an "unknown" exe to an identical one that you linked.
3. Then choose a route for your own program:
   - **By hand:** go on with [GUIDE_BY_HAND.md](GUIDE_BY_HAND.md).
   - **With Claude:** [WITH_CLAUDE.md](WITH_CLAUDE.md), with a ready `CLAUDE.md` and two skills to copy. Read the guide too: you
     have to be able to check the work.

You need: Python 3, `capstone` (a Python disassembler), a Borland compiler you hold legally, and on Linux also Wine. **No compiler yet?** The
free Borland C++ 5.5.1 command-line tools are enough for the whole worked example ([where to get them](GUIDE_BY_HAND.md#2-set-up-the-compiler)).
They are good for learning and first tries. To finish a program made with 5.02 you need 5.02.

## What is here
| file | read it when |
|---|---|
| `GUIDE_BY_HAND.md` | first: all steps in order |
| `example/` | to learn the steps on a small program with a known answer |
| `WITH_CLAUDE.md`, `claude/` | you want Claude to do part of the work |
| `GLOSSARY.md` | a word is unknown; also the table of outside tools |
| `TOOLS.md`, `tools/` | how to call each tool, and how it was tested |
| `TOOLCHAIN_IDENTIFICATION.md` | which compiler, linker and switches made your exe |
| `MATCHING_METHOD.md` | comparing, how to search, when to stop, linking part of a program, cutting the rest out of the exe, counting progress |
| `BORLAND_CODEGEN_QUIRKS.md` | your function differs: look up the first differing instruction |
| `WHAT_SHOWS.md` | which spellings give the same code; is a stepping pointer the programmer's or the compiler's; traces of dead code |
| `REGISTERS.md` | only registers or stack slots differ: how the compiler hands them out |
| `OBJECT_AND_LINKER_QUIRKS.md` | an object or a link does not come out as expected |

## How far to trust it
Every quirk says how it was seen: on how many functions, once, on a test program, or not explained. A spelling that worked
once is something to try, not a rule. **All code-generation entries are for bcc32 5.2, the compiler of Borland C++ 5.02.** 5.0 and
5.01 were not measured by us. With 5.5.1 we ran the example and one test program, and compared 21 functions with 5.02 (`TOOLCHAIN_IDENTIFICATION.md`,
section 5); the quirks were not checked with it. Section 8 there has another project's results with 5.5.1. The
linker notes are for the ILINK32 of 5.02; the older TLINK32 was only used for small test links.

Contributions from other projects are welcome. They are kept apart from our measurements and name their author, their compiler
and what was not measured.

## Not included, and why
- **The private reconstruction**: none of its source, names, addresses or tables. Code examples were written fresh.
- **Third-party source**: not quoted.
- **Bytes or disassembly of the retail exe**: none. Instruction patterns are generic examples.
- **Compilers, linkers, libraries, or programs made with them**: none. The example is source only, because a compiled exe
  would contain Borland's library code.

## Licence
- **Tools** (`tools/`, `example/`): GPL-3.0-or-later (`LICENSE`).
- **Documentation** (`*.md`, including `claude/`): CC BY-SA 4.0 (`LICENSE-docs`).

You may use, copy and share everything. A changed version that you pass on must stay under the same licence, with its source.
If you fix a tool, confirm or refute a quirk, or measure something marked `[open]`, please open an issue or a pull request.
