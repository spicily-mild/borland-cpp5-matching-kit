# Tools

## Which tool for which step
| step | tool |
|---|---|
| Who made this exe? | `identify.py` |
| Which part is Borland's library, and what are its names? | `find_in_exe.py` with a `.LIB`, `--names` |
| Where do the functions start? | `find_functions.py` |
| Which switches? | `calibrate.py` |
| Is my function right? | `try_func.py` (compiles and compares), `funcdiff.py` (compares an object you have), `objdis.py` (shows an object) |
| Only the registers differ | `try_many.py` |
| Build the whole exe from my part and the rest | `relink.py` (uses `delink.py`, `exe_to_res.py`, `cmp_exe.py`) |

## The tools of the second edition (December 2026)
Run them with `python3 -I`; without arguments they print their usage and an example. All were run on 2026-12-21 with Borland C++ 5.02 under
Wine 9.0; the figures in the table are for 5.02. **With the free 5.5.1** the whole example ends in IDENTICAL too, and so does a test program with virtual functions, a
template and static functions when both its files are own objects; with one or both cut out it is equal except for the order of `.reloc`. The other tests in the table were not repeated with it. **Example** is the program in `example/`. **Zoo** is a second test program, written for this test and not in the kit: four C++ files with
virtual functions, a template, exceptions, static constructors, two kinds of `switch`, a callback and resources. **Large** is the 3 MB
exe of a private project, of which nothing is shown here.

| file | what it does | tested |
|---|---|---|
| `identify.py EXE` | compiler release and linker from header fields and strings | example: 1996 banner, ILINK32 3 of 3 signs: correct |
| `find_in_exe.py EXE OBJ\|LIB ..` | address of each compiled function, and where the object's data lies; or how many library modules are in the exe, and where | example: `CW32.LIB` 108 of 942 modules, `CW32MT.LIB` 87 of 955 (linked: `CW32.LIB`). `IMPORT32.LIB` always gives 0: its modules hold no code |
| `find_in_exe.py EXE --names FILE C0X32.OBJ LIB ..` | names and addresses of all library functions and variables in the exe, of imported functions and of `_main` | zoo: 400 names; 319 of them are in the linker's map, all 319 with the same address (the others, mostly imports, are not in the map) |
| `find_functions.py EXE` | all function starts and sizes, without another program | example and zoo: every function of the program itself found. Zoo with library: 243 of 244 public functions. Large: 13,440 of 13,849 (97%) in 45 seconds. A start marked `call` is sure; of the `pointer` ones 84% and of the `gap` ones 66% were names in the map of the large exe; the rest are static functions, catch blocks and data |
| `calibrate.py EXE SRC .. --bcc CMD` | tries switch sets, counts functions found in the exe | example: the true set is in the first place, shared with two sets that these functions cannot tell apart |
| `try_many.py MARKED.cpp SYM EXE ADDR SIZE` | compiles every combination of the spellings you mark, ranks them, keeps the best | example: 4 combinations, 2 different results, the right one first |
| `relink.py PROJECT.json` | cuts everything you have not written out of the exe, links it with your objects, compares, and names the function that moved first | example: IDENTICAL with `main` cut out, and with everything cut out. Zoo: eight mixtures of own and cut-out files: equal except for the order of `.reloc` (31 to 169 bytes); all four files own: IDENTICAL. **Not tried on a large exe** |
| `delink.py EXE SPEC.json OUT.obj` | the cutting alone, one object, with all names given by you | used by `relink.py`; its own command line was only used on the example's first edition |
| `exe_to_res.py EXE OUT.res` | the resources of an exe as a `.res` file | zoo (version, strings, raw data): exe linked with it IDENTICAL. Icons and dialogs not tried |
| `cmp_exe.py EXE EXE [--map MAP]` | compares two exes, skips the bytes ILINK32 leaves unset, says when only the order in `.reloc` differs | through `relink.py` |
| `omf_write.py` | module: writes Borland object records; takes inline functions out of an object that another one already holds | through `relink.py` |
| `wine/bcwine`, `wine/bcc32`, `wine/ilink32`, `wine/brcc32` | run the Borland tools under Wine | used for everything above |

On Windows the wrappers in `wine/` are not needed: put the compiler's `BIN` folder in `PATH` and use `--bcc bcc32` and `--ilink ilink32`. The
example has `.bat` files. **Neither has been tried on Windows.**

What we met while testing (with 5.02):
- `brcc32` under Wine wrote an EMPTY `.res` (32 bytes) without any error when a folder in the path began with a dot (`.cache`). Move the files.
- ILINK32 adds 2 to the priority byte of every `_EXIT_` record (static destructors); `_INIT_` records stay as they are: 6 of 6 records
  whose object we could compare. `relink.py` takes the 2 off when it cuts.
- When an inline function is taken out of an object by giving it length 0, ILINK32 can give no room to another one that was kept (seen once).
  `omf_write.py` takes the entries out and renumbers the rest.

Limits of `relink.py`: the exe needs its `.reloc` section; TLS variables are not handled; while something is cut out, the order in `.reloc` can differ.
`delink.py` is simplified from the private project's delinker, which rebuilt a retail exe of several megabytes; the simplified form has
not been used on one.

**Objects of 5.3 and later** (5.5.1 is one) hold every function in a virtual segment. `borland_omf.py` sees this by the compiler's name in the object, and
`own_functions()` lists them; before this the tools found "0 of 0 functions". For 5.02 objects nothing changed: a test program with inline functions, virtual classes and a template
gave the same output before and after. What 5.5.1 does differently for you is in `GUIDE_BY_HAND.md`, step 2.
`find_functions.py --only` reads no code outside `--from`/`--to`: use it when you may not disassemble the library in the exe.

## Copied (in `tools/`; adapted from a private project; paths are arguments)
Python 3 standard library plus `capstone` (`pip install capstone`). Run with `python3 -I`. They read objects and exes only.

| file | what it does |
|---|---|
| `borland_omf.py` | module only; no command line. Reads bcc32 OMF objects (LNAMES, SEGDEF, EXTDEF, Borland COMDEF virtual segments, PUBDEF/LPUBDEF, LEDATA, LIDATA, FIXUPP with threads) into segment bytes, fixup masks, fixups with targets and publics; reads PE sections. |
| `objdis.py OBJ [SYM] [--head N] [--communals]` | disassembles an object's functions with fixup targets named (objdump cannot read Borland OMF). |
| `funcdiff.py OBJ SYM EXE ADDR [SIZE] [-s\|-S] [--slots] [-C N]` | aligned compiled-vs-target diff of one function, fixups masked, addresses normalised; prints only differing hunks, a similarity, or the stack-slot table. Exit 0 when identical after normalisation, 1 when different. |
| `try_func.py SRC SYM EXE ADDR [SIZE] [-s\|-S] [--bcc CMD] [--flags F] [-I DIR].. [--out DIR] [--from-parent]` | compile one file (compiler: --bcc, else $BCC32, else `bcc32`; object and log in --out, default ./try_func_obj) and compare one function; verdict on the first line (`SAME-SHAPE`, `DIFF n%`, `REGISTERS-ONLY`/`SLOTS-ONLY` with the strict figure, `COMPILE-ERROR`, `NO-SYMBOL`). |
| `borland_demangle.py [NAME..]` (or names on stdin) | demangles bcc32 5.0x names into exactly the form ILINK32 1.0 prints in its map (`mangled<TAB>demangled`; an unknown form unchanged with a third column `?`; importable `demangle(name)`), linker quirks included (a nested type name eats one following character per `@`; constructor names of templates). New in the kit, not copied; gate: 10,977 of 10,978 map names paired by address equal, 24,038 of 24,044 names equal against the linker's own output for them (the 6 are linker garbage; names the linker cuts off with `...` come back as unknown). Standard library only. |

**Changes against the private versions** (the private and kit versions were run side by side on the project's objects;
the run's command and counts were not recorded):
- paths are arguments (exe, compiler command, include folders, output folder); no project tables. The target extent is
  an argument (default: the compiled length), not looked up.
- trailing padding is stripped only down to the last fixup byte; on the target side a 00 under a compiled fixup byte is
  kept, and when the compiled function ends in a fixup the target is read up to 3 bytes past SIZE (a size measured after
  stripping padding loses an address's final 00). A trailing table of 8 or more fixup bytes (a switch table placed after
  the code) is cut from both sides. Gate on the private project's functions, old vs new: 2,000 exact functions unchanged;
  523 different ones: 499 unchanged, 24 up, none down (functions ending in `jmp [table]` now read identical).
- a symbol given as a substring prefers a _TEXT function over communals (type descriptors and members of local classes
  also contain the function's name); `NO-SYMBOL` lists the candidates.
- address normalisation uses the exe's own image range instead of a fixed base.
- dropped: the type-descriptor check (needs the project's RTTI table: it compared each `dynamic_cast`/`typeid` descriptor
  reference with the target's dword, gate 800 references, 0 false alarms; worth rebuilding from your exe's RTTI), and the
  automatic placement of a function by name.
- `funcdiff.py` (2026-12-21): when the text is equal, the bytes outside addresses are compared too, so a jump to another place is found; the
  byte table of a sparse `switch` is shown as a table, not as code. Old against new on 531 matched functions: 530 the same, one (such a
  `switch`) now correctly equal.
- added: functions in communals (virtual segments) can be named as the symbol (bcc32 5.3 puts every function there).
- `try_func.py` default flags are the private project's calibrated switches; pass your own with `--flags` or `$BCC_FLAGS`.

LIDATA (measured 2026-12-03): `borland_omf.Obj` expands 0xA2 (16-bit repeat counts) and 0xA3 (32-bit repeat counts),
nested blocks and block count 0 (counted content), and applies a FIXUPP that follows a LIDATA record to every expanded copy
of the fixed-up bytes (fixup offsets count from the first block, after the segment index and offset). Tested on:
- TASM32 5.2 objects with DUP data (`db 10 dup (5)`, `dw 3 dup (1, 2 dup (7))`, three levels of nesting, `dd 70000 dup (...)`
  as 0xA3, LIDATA between LEDATA, `dup (?)` inside data, `dd 3 dup (offset x)` and `dd 2 dup (ext, 5)`): 11 of 11 values equal
  the source, and the data section of the TLINK32 links of the two fixup-free objects equals the reader's bytes (280,367 and 55
  bytes); the fixup copies (3 + 2) land where the source puts them.
- every LIDATA record in the BC5.02 libraries CW32, CW32MT, GRAPHICS, NAFXCW, BDTOF, OWLWF and CH (339 records, all 0xA2, all
  nested two deep, none followed by a FIXUPP) and in 2,560 objects of a private project's link (116 records, one 0xA3): every
  record equals an independent decoder written from the OMF spec.
- the old and new reader give identical data, masks, fixups and publics on those 2,560 objects.
Not tested: a FIXUPP after LIDATA against linked bytes (TLINK32 refuses it: "Error: fixupps found for an LIDATA record"; bcc32
and the libraries never emit it), a LIDATA record in a virtual segment (index 0x4000 + n). The `dup (?)` of an uninitialised
segment emits no record at all, so it reads as absent bytes, as with LEDATA.

Not verified in the kit form: 16-bit-only segments, objects from compilers other than bcc32 5.2, 5.3 and 5.5.1. `borland_demangle.py` does not
know the template names of 5.5.1 (`@%largest$i%$qpxii$i` comes back marked `?`); its other names were not tested.

## Not copied (they depend on the private project's tables and link set-up); what they do
- **Per-file report**: places every public function of an object in the target (unique exact byte match with
  fixups as wildcards; then the names table; then contiguity: after a matching function the next starts at the same
  distance; then source order between placed neighbours when counts agree) and scores each. Extents run to the next public,
  so static functions count with the function before them; the target extent is taken to the next placed function.
  Validation: all 24 C++ files of the link list at the time reported 100% exact; no wider claim.
- **Preflight**: the four checks of MATCHING_METHOD.md section 4.
- **Status update / figures**: rewrite the figures block of the status page from the
  tools' own output after a passing full relink (no number is retyped).
- **Work-list audit**: every unstarted function must be in exactly one work list; whatever no list shows
  is printed as blind bytes (bookkeeping: the bucket sum is asserted equal to the unstarted total on every run). Also
  compares the functions named in the target against a second size estimate (source function count, symbols of another
  build) and flags files whose range probably ends early: on the files already matched, 34 of 45 truly-short ranges were
  flagged, 2 of 93 false flags; a hint list, not a size.
- **The private delinker**: as `relink.py`, for some thousand objects, with the masks of OBJECT_AND_LINKER_QUIRKS.md L5. Its devices for O3, O3b and
  mid-dword data are described in MATCHING_METHOD.md section 3.
- **Permuter**: makes spellings by itself from many kinds of rewriting. `try_many.py` does the same with spellings that you choose.
- **Reloc order simulator**, **object merger**, **communal data repair**: for the last bytes of a link with many objects.
