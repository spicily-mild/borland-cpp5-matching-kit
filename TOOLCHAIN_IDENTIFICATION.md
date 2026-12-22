# Identifying the Borland C++ 5.x release behind an exe, and calibrating it

How the private project pinned its target to **Borland C++ 5.02** (bcc32 5.2) + **ILINK32** + **TASM32 5.2** for its
assembler modules, written as a method. Figures are that project's measurements; "not measured" marks what we only read or
inferred. Sections 1 to 7 were not measured on a TLINK32-linked target: read the TLINK32 notes (section 2) as what our test links
showed. Section 8 is another project's TLINK32-linked target.

## 1. Release map (what we read in installation trees and measured)
| release | bcc32 | RTL banner in `C0NT.ASM` (startup source) | RTL DLL | linkers in the tree | status |
|---|---|---|---|---|---|
| BC++ 4.52 | - | `Copyright 1994` | - | - | read |
| BC++ 5.0 | 5.0 | `Copyright 1995` | `CW3220*.DLL` | TLINK32 only (plus a separate optimising `BCC32I.EXE`) | read; not run |
| BC++ 5.01 | 5.01 | unknown | - | - | not in any collection we know of |
| BC++ 5.02 | 5.2 | `Copyright 1996` | `CW3230*.DLL` | TLINK32 and ILINK32 (README: "New 32-bit compiler (BCC32.EXE) provided with this release"; the incremental linker listed as new) | **our compiler**, calibrated |
| C++Builder 3 | 5.3 | `Copyright 1998` | `CW3240*.DLL` | - | installed beside 5.02 and run (section 4) |
| C++Builder 5 | - | `Copyright 1999 Inprise Corporation` | `CW3250*.DLL` | - | read |
| free command-line tools (2000) | 5.5.1 | in an exe: `Copyright 1999 Inprise Corporation` | - | ILINK32 5.0.1.1 only | run on small programs (sections 2 and 5) |

The banner string the RTL puts in the exe is `Borland C++ - Copyright <year> Borland Intl.` (5.5.1: `Borland C++ - Copyright 1999 Inprise Corporation`);
search the exe for it. An **object** names its compiler in a comment record: `Borland C++ 5.2` (that is 5.02), `Borland C++ 5.3`, `Borland C++ 5.5.1`.
Our target has the 1996 form, so 5.0 (1995) is out. Whether 5.01 says 1995 or 1996 we do not know; we ruled it out only
indirectly (the 5.02 notes call its compiler and ILINK32 new, and our target is reproduced by ILINK32). **A 1996 banner
rules out 5.0 (its RTL says 1995). 5.01 is unknown (banner not seen). 5.02 is the candidate; TLINK32 vs ILINK32 is told
apart by the PE fields in section 2.** Builds of one product can change release: a pre-release build of the same product
carries the 1998 banner and is a bcc32 5.3 build, the target the 1996 banner and 5.2 code. Check each binary you compare
against. A second project has measured a staged 5.5.1 tree and a TLINK32-linked 1996 target; that cross-project data point
is recorded in section 8 and does not change the release assignment for the target described here.

## 2. PE header: which linker
We linked one small test program with ILINK32 and with TLINK32 (both from the 5.02 tree, `-V4.0`). The values below are
those of our test links; the target matches the ILINK32 column in every row (it also has a resource section).

| field (our test links) | ILINK32 | TLINK32 |
|---|---|---|
| section names | `.text .data .tls .rdata .idata .edata .reloc` | `CODE DATA .tls .rdata .idata .edata .reloc` (+ `.debug` with `-v`) |
| `.idata` characteristics | initialised data, read-only (no write flag) | initialised data, read/write (write flag set) |
| TLS directory size | 24 bytes | 16 bytes |
| linker version / subsystem version | 2.25 / 4.0 | 2.25 / 4.0 |

**The free 5.5.1 tools (ILINK32 5.0.1.1) against the 5.02 ILINK32**, the example program linked with each. The sections, their order, the read-only `.idata` and
the TLS size of 24 are the same, so `identify.py` counts three of three signs for both. These header fields differ:

| field | ILINK32 of 5.02 | ILINK32 of 5.5.1 |
|---|---|---|
| linker version | 2.25 | 5.0 |
| file characteristics | 0x818e | 0x030e |
| OS version, major | 1 | 4 |
| time stamp | meaningless | the real time of the link |
| size of headers | 0x400 (first section at 0x600) | 0x600 |

So 5.5.1 cannot rebuild the header of an exe that the 5.02 linker made.

Equal in the ILINK32 and TLINK32 test links and the target: the PE default image base, section and file alignment, header size, stack and
heap reserve/commit, and the file characteristics flags (generic PE values; not quoted). **Linker version 2.25 does not
tell TLINK32 from ILINK32** (both 5.02 linkers write it); the section names, the `.idata` flags and the TLS directory size
do. We have not measured what 5.0's TLINK32 writes. ILINK32's timestamp field is uninitialised memory (the target's
timestamp reads as a date in 2032); two ILINK32 runs of the same input differed only in the timestamp field (our notes
record 2 changed bytes; the command was not recorded). **Do not date an exe by this field**: on 2026-12-21 one test program
linked with ILINK32 and with TLINK32 (2.0.68.0) got a stamp in the year 2065 from both.

A real TLINK32-linked target agrees with the TLINK32 column: the 1996-era Win32 exe in section 8 has `CODE`/`DATA`
sections and `.idata` characteristics `0xC0000040` (the write flag set), and it has no `.text`. That is a target-side
observation: which TLINK32 release wrote that exe is not known.

Link with a response file: startup object, our objects, import and RTL libraries (why a response file: OBJECT_AND_LINKER_QUIRKS.md L6; the order seen in the target: section 3, step 2, and L1).

## 3. RTL and startup fingerprints
1. Split the candidate's static RTL (`CW32.LIB`, `CW32MT.LIB`, ...) into its OMF modules; for each module's code and data,
   search the exe with the fixup bytes as wildcards (a 16-byte fixed anchor first, then the whole contribution).
2. Count modules found exactly, per library. Ours: `CW32MT.LIB` (static multithreaded RTL) 186 of 925 modules byte-exact;
   the non-MT `CW32.LIB` 134. The higher count names the library; the startup object (`C0W32.OBJ`) is found first in the
   code, RTL modules and `IMPORT32.LIB` thunks last.
3. Also present in our target: the `**BCCxh1` exception-handling markers of the Borland RTL.
4. The RTL is linked from the original `.lib`, not reconstructed; exclude its bytes from progress figures.

## 4. Code generation: calibrate on functions whose source you trust
Method (the plan's exit test was "at least 10 functions byte-identical"):
1. Collect functions whose source you have (code shared with another project, library code, or functions you already
   matched) and pair each with its address and extent in the target.
2. Compile per flag set; parse the OMF object; mask fixup bytes on the compiled side; strip trailing 0xCC/0x90/0x00 on both
   sides; EXACT = same length and all unmasked bytes equal. Also count "exact apart from rel32 call targets inside the TU"
   (layout, not codegen).
3. Classify the non-exact: call targets only; extent artefacts (the extent swallowed a neighbour or a merged static);
   real differences (source or header changes, a calling convention, a table naming error such as a destructor listed under
   its constructor's name). Only real differences speak about the compiler.

Our table (199 functions; base = `-5 -O2 -a4 -f- -ff -k- -x- -pr -Jg -V -P -tWE` plus the project's `-D` defines):

| flag set | exact / 199 | mean % |
|---|---|---|
| base | 135 (157 with call targets forgiven) | 82.7 |
| `-a1` | 127 | 82.6 |
| `-O-i` | 101 | 75.6 |
| `-x` (exceptions on) | 96 | 66.4 |
| base + `-v` | 73 | 64.8 |
| `-4` / `-6` | 60 | 62.1 |
| `-O1` | 54 | 64.6 |
| `-Od` | 37 | 46.3 |
| `-k` | 17 | 25.5 |
| no `-pr` | 0 | 12.9 |

`-pr`, `-k-`, `-O2`, `-5`, `-x-`, `-a4` were pinned; `-a8`, `-vi`, `-O-b`, `-f`/`-ff`, `-Jg` made no difference on these
functions. `-V`, `-P` and `-tWE` were kept in the base throughout and not measured one by one. Later, 16 optimiser variants (`-O-e -O-c -O-v -O-l -O-m -O-p -O-g -O-i -Ot -Os -r- -rd -Ox -O1 -O-b -Oi`) on the
stuck functions: none came closer (`-O-e` changed nothing at all), so the remaining register/frame cases are source or
compiler state. That proved right: later the whole program was linked from source with the unmodified 5.02 compiler, and optimiser switches were
not the answer for any of these functions. A few files did need other NON-optimiser switches, which we set in the source with `#pragma option`:
`-x` (exceptions on), `-Jg`, and `-v -vi` (debug information with inlining kept) for two files. So calibrate per file when a whole file refuses to match. A first test on independent source (a small tool) gave 8 of 9 functions byte-equal with the same flags; 15 flag
variants made the ninth no better and most others worse. Other tool binaries matched a debug configuration instead (flags
not quoted; 17 of 21 functions).

**Telling 5.2 from 5.3 by code (measured; the source project's own figures, census of 2026-11-22):** we compiled all 466
source files matched at that date with C++Builder 3 (bcc32 5.3) too. It compiled 429 (it rejected some template code 5.2
accepts). Of 3,879 functions exact in the target: 2,997 identical under both compilers, 533 differ and only the 5.2 form is
in the target, 141 differ but both forms are found, 208 not comparable by name. So roughly one function in six compiles
differently under the two releases (674 of 3,879 exact functions), and about one in seven (533, found only in the 5.2 form) tells them apart; in three small files 6 of 107 functions did, enough to
assign every build we hold. Structural sign: bcc32 5.3 writes **every function into its own virtual segment** (COMDEF), 5.2
only inline functions, template members, vtables and type descriptors. We have no measurement of 5.0 vs 5.02 codegen.

**Precompiled headers and batch compiles** (a batch compile with one precompiled header, flags not quoted, compiling all
out-of-date files of a library in one process): one process for several files changed nothing; `-H` without an image in use changed nothing; a
header image in use changed one function's frame (quirk C10's compiler state), but not to the target's size.

## 5. Check your installation
Compare every file of your install tree (paths, sizes, hashes) with a pristine copy of the same release if you can find one.
Ours: all 10,118 paths and sizes equal a public copy of the 5.02 tree, and `BCC32.EXE`, `CPP32.EXE`, `ILINK32.EXE`,
`TLINK32.EXE`, `CW32*.LIB`, `C0W32.OBJ`, `C0X32.OBJ`, `IMPORT32.LIB`, `CW3230*.DLL` have identical hashes. A patched
compiler would show here.

Write the hashes of **every** program that takes part into your project: `BCC32.EXE`, `CPP32.EXE`, `ILINK32.EXE` or `TLINK32.EXE`, `TASM32.EXE` if you
use it, their DLLs and the `.lib` files you link. `BCC32.EXE` alone does not prove that two people have the same tools. (Advice from
LunarLaurus's notes.)

**Where a compiler comes from.** 5.02 was sold on CD; we give no download for it. The free 5.5.1 command-line tools are still on the vendor's server:
address, hashes and licence terms are in `GUIDE_BY_HAND.md`, step 2. The `BCC32.EXE`, `CPP32.EXE` and `ILINK32.EXE` in it have the hashes listed in section 8. Do not put
any compiler into your own repository.

**5.5.1 against 5.02, the same source compiled with both** (2026-12-21; equal = all bytes outside addresses). Example: the seven functions of
`example/target`. Test program: 14 functions with virtual functions, a template, static and inline functions, written for this and not in the kit.

| switches | example | test program |
|---|---|---|
| `-5 -O2 -k- -x-` | 5 of 7 | 9 of 14 |
| `-O2 -k- -x-` | not run | 11 of 14 |
| `-O2 -x-` | not run | 11 of 14 |
| `-5 -O2 -k-` | 5 of 7 | 7 of 14 |
| `-O2 -k-` | 7 of 7 | 9 of 14 |
| `-Od` (test program: `-Od -x-`) | 1 of 7 | 2 of 14 |

With `-5 -O2 -k- -x-`, function by function:

| program | equal | different (bytes with 5.02 / 5.5.1) |
|---|---|---|
| example | `main`, `clampTo`, `sumPositive`, `spread`, `average` | `boxArea` (32/32), `sizeName` (29/31) |
| test program | `main`, two member functions, a destructor the compiler made, an inline function, a template function, three plain functions | two constructors (20/21, 29/30), a destructor (40/41), a virtual function (20/22), a function that calls through a pointer (37/41) |

In the example's two, 5.5.1 loads a value into a register first (`mov ecx,[eax]` / `sub edx,ecx`) where 5.02 uses memory directly (`sub edx,[eax]`). `[guess]` 5.5.1
schedules for the Pentium differently: `-5` lowers the count in both programs. 21 small functions are no measure for a large program.

**How 5.5.1 stores and links functions** (test program and its linker map; 5.3 stores them the same way, its linker was not tried). Every function that is not `static` has a virtual segment of its own
(`COMDEF`, as 5.02 does for inline functions); nothing in the object says which ones were inline. `static` functions stand together in `_TEXT`, without names. The linker puts an object's
`_TEXT` first, then its virtual segments in object order at multiples of 4, with 0x90 between, and leaves out a function that nothing refers to. The length of `_DATA` in the map's
segment table can still count a dropped double copy (8 bytes in our test), so take data ranges from the names in the map or from `find_in_exe.py`.

**What a 5.5 tree cannot do for a 5.02 project.** Its linker is a later program and writes another header (section 2), so
do not expect it to rebuild the image of a target linked with an older linker; link with it to compare function bodies. The libraries
are later too: the module scan in section 3 must run against the candidate's own libraries, never a 5.5 `.lib` substituted for a 5.02 one.

## 6. Running the tools under Wine (Linux)
- No installer needed: copy an installed tree into a dedicated prefix (`$WINEPREFIX/drive_c/BC5`). Install another release
  beside it (`C:\CB3`), never over it, and choose one per call with an environment variable.
- A wrapper per tool, e.g.:
  ```sh
  #!/bin/sh
  : "${WINEPREFIX:=$HOME/.wine-bc5}"; export WINEPREFIX WINEDEBUG=-all
  : "${BC5_DIR:=C:\\BC5}"; export WINEPATH="$BC5_DIR\\BIN"
  exec wine "$BC5_DIR\\BIN\\BCC32.EXE" "$@"
  ```
  Unix paths relative to the current directory work as arguments; give the output folder (`-n`) with backslashes. `BCC32.CFG`
  in `BIN` holds the default `-I`/`-L`; a second release can be pointed at the 5.02 headers there (C++Builder 3's own
  `stdlib.h` rejected our sources).
- Compile each file from the folder and with the relative path the original build used: `__FILE__` strings go into `_DATA`
  as typed on the command line. The target's assert strings show a relative path of a folder and the file name; compile
  from the folder the build used (C4 in BORLAND_CODEGEN_QUIRKS.md).
- Wine paths are case-insensitive: two scratch objects differing only by case collide; give each job its own output folder.
- Linker: always a response file (one item per line). Keep object names short.
- TASM32 5.2 (not part of BC++ 5.02; we took `TASM32.EXE` alone from a later bundle without running its installer): switches
  start with `/`, so give paths with backslashes; it crashed with more than about 13 `/i` include folders; `EXTERNDEF` is a
  keyword in 5.2, so a source line `EXTERNDEF equ GLOBAL` written for an older TASM fails (patch a copy). Assembled this way,
  26 of the original assembler segments (22 code, 4 data) were found byte-identical in the target, once each.

## 7. Order of work that worked for us
1. Banner string and PE fields (minutes) -> release family and linker.
2. RTL module scan -> exact RTL library; mark its ranges as library.
3. Flag calibration on trusted source -> flag set (exit test: 10+ exact functions).
4. Second compiler only for stuck cases or other builds; record its source and hash beside the first.

## 8. Cross-project data point: a TLINK32-linked 1996 Maxis exe

Contributed by LunarLaurus (pull request #1); "we" in this section is that project, except where 5.02 is named. It rebuilt four
small C++ functions ("leaves": they call nothing) in a 1996 Maxis Win32 title and supports section 2 from the target side.
Its input is the Win95 build: 688,128 B, PE32 i386, image base `0x400000`, six sections, SHA-256
`36EAAF6E37BBFE4A2A9400360953CBC24939E555B65ED1ECD4BAE07D3C0F2F9C`. Nothing here is a claim about the 5.02-linked exe
described above.

**The target is TLINK32-linked.** Its section table matches the TLINK32 column in section 2: the sections are named
`CODE` and `DATA` (no `.text`), and `.idata` has characteristics `0xC0000040`, i.e. the write flag set. It also carries
`**BCCxh1`, a `Borland32` module name and no Rich header, and its only export is the Borland runtime's
`__GetExceptDLLinfo`. The point release that wrote the file is unknown. Its COFF timestamp reads 2023-03-15, which cannot be a
build build date. Section 2 shows that both 5.02 linkers write a meaningless stamp, so this is no contradiction.

**The rebuild used the other linker.** The staged tree is the free 5.5.1 command-line toolset from section 5 (`bcc32`
5.5.1, `cpp32`, `ilink32` 5.0.1.1). It ships no TLINK32, so the four leaves were linked into a probe DLL with ILINK32 and
compared body by body through the export table. Code was compared; whole-image layout was not, and cannot be from this
tree.

Identity-bearing files (SHA-256; no binaries or install media are redistributed here):

| file | SHA-256 |
|---|---|
| `BCC32.EXE` | `E7F7853E8C71B120839FAB6505516799EC0D4BD9AE0797DCF00A1A6656AB1E5B` |
| `CPP32.EXE` | `46516FFA018290AE0064A9472EFA4106FB0F96E116952C9AEC8A686912679F85` |
| `ILINK32.EXE` | `BA9F744ED5328A7E76F54F2BBF0064CAE72103DA157E66CF1B4751C9C1F8D5B0` |

Hash every identity-bearing binary, not just the driver. The failure is measurable in MSVC trees: `CL.EXE` is
byte-identical across 6.5, 6.5 plus the Processor Pack and 5.0, while `C2.DLL`/`C2.EXE` differs and the emitted bodies
differ. A driver-only pin cannot certify a body; record the driver, the preprocessor and the linker beside any claim.

**Four leaves, 131 regions.** Built with `bcc32 -c -3` and optimisation off, all four reproduced the target bytes:

| shape | bytes | body SHA-256 | regions |
|---|---|---|---:|
| empty stack frame | `55 8B EC 5D C3` | `7178BC05F1E5707E6C3DAE3E068488F3DF05D53B0E5EB728EDD1ABC56533F087` | 61 |
| constant true | `55 8B EC B0 01 5D C3` | `8C802CFF817FDF6FE5A54E1838577F97A5B842EA2A87EF4FAF70ABD2B500B8EB` | 36 |
| constant zero | `55 8B EC 33 C0 5D C3` | `ADF5734CB19952EF6A8FF664E1ED762459032712AD8F47669DB4E934F719EBB2` | 27 |
| first-argument identity | `55 8B EC 8B 45 08 5D C3` | `D5A2B635B0BBB254914F2641E4508361A0C95686C0422DCEBEB3ABBCCA7F1D2B` | 7 |

The 131 is not a function count: one 5-byte body sits at 61 distinct places in the inventory; the next two shapes at 36
and 27, and the last at 7. That is the case behind MATCHING_METHOD.md section 6.3.

**Flags that do not transfer.** This target was built with `-3` and optimisation off. The same sources built with `-O2` lose
the `55 8B EC` / `5D` frame, so they cannot match. We repeated this with bcc32 5.2 (5.02) on the same four shapes:

| switches | empty / true / zero | first argument | where the next function starts |
|---|---|---|---|
| `-3` | frame kept | frame kept | at once: no padding between functions |
| `-3 -k-` | no frame | frame kept (it reads the stack) | at once |
| `-3 -O2` | no frame | frame kept | next multiple of 4, filled with `nop` |
| `-3 -O2 -k` | frame kept | frame kept | next multiple of 4, filled with `nop` |

So two things tell you the switches before you match anything. **A frame in a function that does not need one** means `-k`, or no
optimisation. **No padding between functions** means no `-O2`. A project matching an unoptimised build must not start
from our `-5 -O2` base.

**What this proves, and what it does not.** The four sources compile and link to the measured bytes with the pinned tree,
so the loop from committed source to a verified body works on 5.5.1 as it does on 5.02. It does not pin the point
release (bcc32 5.2 gives the same four bodies with `-3`): 5-8 byte bodies are weak release discriminators, the 131 regions are heuristic boundaries rather than linker
symbols, and none of this upgrades the target's toolchain status beyond family.
