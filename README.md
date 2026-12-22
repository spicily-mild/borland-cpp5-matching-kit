# Borland C++ 5.x matching kit

Notes and small tools from a project that rebuilds a retail Win32 exe from C++ so that it compiles, with the original
toolchain, to a byte-identical exe. That target was built with **Borland C++ 5.02** (bcc32 5.2), linked with **ILINK32**
and has a few **TASM32** modules.

**Who it is for:** another project matching a Borland C++ 5.x Win32 exe of the same era, in particular one built in 1996
and linked with TLINK32. Most of what follows is about bcc32 5.02 code generation and the OMF objects it writes; the
linker notes were measured on ILINK32 and say where TLINK32 was not measured. **All codegen entries are bcc32 5.2; 5.0
and 5.01 codegen is not measured.**

Cross-project contributions are welcome, but they are kept separate from the measurements above: each one names its
compiler tree, evidence scope, and what was not measured. A TLINK32-linked target from another project is in
`TOOLCHAIN_IDENTIFICATION.md` section 8, and section 5 records where a free 5.5.1 tree came from and how to check it.

## Files
| file | read it when |
|---|---|
| `TOOLCHAIN_IDENTIFICATION.md` | first: which release and linker built your exe (banner, PE fields, RTL scan, codegen), flag calibration, Wine set-up |
| `MATCHING_METHOD.md` | before matching: strict vs lenient compare, stop rule, `functional` tier, partial files and the dword rule, preflight vs full relink, counting progress in bytes |
| `BORLAND_CODEGEN_QUIRKS.md` | while matching: source form -> generated code, looked up by the first differing instruction |
| `OBJECT_AND_LINKER_QUIRKS.md` | when an object or a link does not come out as expected |
| `TOOLS.md`, `tools/` | the copied tools and what the uncopied ones do |

Every entry keeps its evidence status: measured on how many functions, a single observation, a probe on generated code,
or open. A spelling that matched once is something to try, not a rule. Figures are the source project's own, at the time
of writing (December 2026): 1,277 files linked from source (67.52% of the code to reconstruct, by from-source bytes); headline
matched share 67.579% (status-table bytes). The two figures are counted differently (MATCHING_METHOD.md section 5).

## Not included, and why
- **The reconstruction itself** (our C++ sources and headers): private. Code examples here are a few lines written fresh
  for each quirk, with generic type names.
- **Third-party source** (code of another project we compile against): copyrighted; not
  quoted, and its class names are replaced by generic ones.
- **Retail bytes, disassembly of the target exe, its addresses, data files**: none. Instruction patterns are written as
  generic examples (`mov bl,1 / test / jne / xor ebx,ebx`).
- **Compilers, linkers, libraries**: none. Use copies you hold legally.
- **Project tables** (function lists, names, link list) and the tools that need them (TOOLS.md lists them by what they do).

## Licence
- **Tools** (`tools/*.py`): GPL-3.0-or-later (`LICENSE`).
- **Documentation** (`*.md`): CC BY-SA 4.0 (`LICENSE-docs`).

Free to use, copy and share. A changed version that you pass on must stay under the same licence, with its source.
Compilers, linkers and libraries are not included; use copies you hold legally.

**Improvements are welcome back:** if you fix a tool, confirm or refute a quirk, or measure something marked `[open]`
(another bcc32 release, TLINK32), please open an issue or a pull request here so every Borland project gets it.
