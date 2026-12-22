# Glossary and outside tools

| word | meaning |
|---|---|
| bcc32 | Borland's 32-bit C++ compiler. Version 5.2 came with Borland C++ 5.02 |
| ILINK32, TLINK32 | Borland's newer and older linker: they join object files into an exe |
| object file (`.obj`) | the compiler's output for one source file |
| OMF | the format of Borland's object files. Microsoft's is COFF; most modern tools read only COFF or ELF |
| segment | a part of an object: `_TEXT` is code, `_DATA` filled variables and texts, `_BSS` empty variables |
| symbol, public, external | a name in an object; public: others may use it; external: it is defined elsewhere |
| mangled name | a C++ name with its argument types packed in: `@clampTo$qiii` is `clampTo(int, int, int)` |
| fixup | a place in an object where the linker must fill in an address. The bytes there never count in a comparison |
| relocation, `.reloc` | the exe's own list of absolute addresses. It tells a delinker where the fixups were |
| communal | code or data that several objects may contain and the linker keeps once: inline functions, template members, vtables |
| RTL | run-time library: Borland's own code (`printf`, `new`, exceptions) that is linked into your program |
| thunk | a small jump to a function in a DLL |
| delinking | cutting an exe back into object files that can be linked again |
| calibrate | find the compiler switches by trying them on source you trust |
| strict / lenient compare | strict: every byte except fixups. Lenient: also ignores registers or stack places; only a hint |
| stack slot, frame | the place of a local variable on the stack; all of them together |
| response file | a text file with the linker's arguments (`ilink32 @link.rsp`) |

## Outside tools
Licences were read from each project's GitHub page on 2026-12-21, unless the table says otherwise.

| tool | what for | licence | works with Borland? |
|---|---|---|---|
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) | function list, assembly, C-like view of the exe | Apache-2.0 | reads the exe |
| `objdump` (GNU binutils) | quick view of the exe: `objdump -d -M intel` | not checked here | reads the exe; **not** Borland objects ("file format not recognized"). Use `tools/objdis.py` |
| [capstone](https://github.com/capstone-engine/capstone) | disassembler used by our tools | own licence file in the repository | yes |
| [Wine](https://www.winehq.org) | runs the compiler on Linux | not checked here | yes; Wine 9.0 used here |
| [wibo](https://github.com/decompals/wibo) | a small, faster alternative to Wine for command-line compilers | MIT | not tried by us with bcc32 |
| [reccmp](https://github.com/isledecomp/reccmp) | compares an exe with its rebuild | AGPL-3.0 | no: its README says old Microsoft compilers and a PDB file |
| [objdiff](https://github.com/encounter/objdiff) | shows differences between object files | Apache-2.0 | not tried; convert or use `tools/funcdiff.py` |
| [decomp-permuter](https://github.com/simonlindholm/decomp-permuter) | tries source variants by itself | MIT | not as it is: its README lists MIPS, PowerPC and ARM32, not x86 |
| [Game Decompilation Skill For Claude](https://github.com/lemiur/Game-Decompilation-Skill-For-Claude) by lemiur | general Claude skills for matching a game: rules for the source, sorting differences, searching, working with several agents | CC BY 4.0 | knows nothing special about Borland; not tried by us |
| [starsiege-decompilation](https://github.com/leechristensen/starsiege-decompilation) | another bcc32 5.02 matching project, with long notes on the compiler's register allocation and on ILINK32 | no licence file: read it, ask before you copy | yes |
| Borland C++ 5.5.1 command-line tools | free later compiler: enough for the worked example, not for finishing a 5.02 program | Borland's own licence: personal, no passing on, no disassembling; read it first | yes; the vendor's address is in `GUIDE_BY_HAND.md`, step 2 |
